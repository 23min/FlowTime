"""Services computed step by step, for the premise check (rewrite/spec.md, Stage A, A2).

A service limited by a CPU share has one server, that share (rule 7): a request that needs `cpu`
seconds of CPU takes cpu / cores seconds of it, so the service completes cores / cpu requests a
second, and the share's queue sets the wait. A request's own time is its work at full speed, which
is measured; without a measurement it is cpu / cores, one server at the share's speed. A request's
time at a service is its own time plus its wait, plus the time of each synchronous call it makes,
one after another (rule 8). Each step has constant arrivals.

Linux enforces such a limit with an allowance of CPU time for every tenth of a second, and one slow server
overstates the wait that gives. `run_limited` computes the wait from the allowance.

The wait has two parts (rule 6): the random queue below capacity, from a standard formula at the
step's utilization, and the fluid backlog, which grows when arrivals exceed capacity and is carried
from step to step. At or above capacity the standard formulas don't apply, and only the backlog
counts. Times are in seconds, rates per second.
"""

import math
from dataclasses import dataclass, field
from itertools import accumulate
from typing import Literal

PERIOD = 0.1  # seconds: how often Linux hands out a new allowance of CPU time, by default
SAVED = 0.001  # seconds of CPU time that Linux lets each core keep from what it took and didn't use
PARTS = 4  # run_limited counts work in quarters of a request's average; finer parts give nearly the same
NEGLIGIBLE = 1e-9  # a chance this small is left out of run_limited


def erlang_c(servers: int, offered: float) -> float:
    """Probability that an arriving request waits (M/M/k), for `servers` servers and offered load
    arrival rate x service time, below `servers`. Erlang B by its recursion, then Erlang C."""
    b = 1.0
    for n in range(1, servers + 1):
        b = offered * b / (n + offered * b)
    return servers * b / (servers - offered * (1 - b))


def mean_wait_fcfs(arrival_rate: float, service_time: float, servers: int, ca2: float, cs2: float) -> float:
    """Mean wait before service, first come first served, below capacity: Allen-Cunneen, with the
    squared coefficients of variation of arrivals (ca2) and service (cs2). Exact for M/M/k, and
    with one server it is Pollaczek-Khinchine's M/G/1 result."""
    if arrival_rate == 0:
        return 0.0
    offered = arrival_rate * service_time
    return erlang_c(servers, offered) * service_time / (servers - offered) * (ca2 + cs2) / 2


def mean_wait_ps(arrival_rate: float, service_time: float) -> float:
    """Mean extra time from sharing one server among requests in progress, processor sharing,
    below capacity: the time at the server is service_time / (1 - utilization) (M/G/1-PS)."""
    rho = arrival_rate * service_time
    return service_time * rho / (1 - rho)


def fluid_step(backlog: float, arrival_rate: float, capacity: float, duration: float) -> tuple[float, float]:
    """The backlog at the end of a step, and its mean over the step: it changes at
    arrivals - capacity and never goes below zero."""
    rate = arrival_rate - capacity
    end = backlog + rate * duration
    if end >= 0:
        return end, (backlog + end) / 2
    empty_at = backlog / -rate
    return 0.0, backlog / 2 * empty_at / duration


@dataclass
class Service:
    name: str
    cores: float
    calls: list[str] = field(default_factory=list)  # services or external dependencies, in call order
    ca2: float = 1.0  # squared coefficient of variation of arrivals
    cs2: float = 1.0  # squared coefficient of variation of service
    discipline: Literal["fcfs", "ps"] = "fcfs"
    own: float | None = None  # a request's own time, measured; None means cpu / cores

    def capacity(self, cpu: float) -> float:
        return self.cores / cpu

    def wait(self, arrival_rate: float, cpu: float) -> float:
        s = cpu / self.cores
        if self.discipline == "ps":
            return mean_wait_ps(arrival_rate, s)
        return mean_wait_fcfs(arrival_rate, s, 1, self.ca2, self.cs2)


@dataclass
class Step:
    latency: dict[str, float]  # mean time a request spends at each service, its calls included
    backlog: dict[str, float]  # fluid backlog at each service at the end of the step


def replay_step(
    system: dict[str, Service],
    entry: str,
    arrival_rate: float,
    cpu: dict[str, float],
    external: dict[str, float],
    backlog: dict[str, float],
    duration: float,
) -> Step:
    """One step of a system of services. Every request enters at `entry` and each service makes each
    of its calls once per request, so every service sees the entry's arrival rate. `cpu` gives each
    service's CPU per request, `external` the time of each dependency outside the system, and
    `backlog` each service's backlog at the start of the step (missing means none)."""
    latency: dict[str, float] = {}
    ends: dict[str, float] = {}

    def time_at(name: str) -> float:
        if name in external:
            return external[name]
        service = system[name]
        mu = service.capacity(cpu[name])
        ends[name], mean_backlog = fluid_step(backlog.get(name, 0.0), arrival_rate, mu, duration)
        at_service = (cpu[name] / service.cores if service.own is None else service.own) + mean_backlog / mu
        if arrival_rate < mu:
            at_service += service.wait(arrival_rate, cpu[name])
        latency[name] = at_service + sum(time_at(callee) for callee in service.calls)
        return latency[name]

    time_at(entry)
    return Step(latency, ends)


@dataclass(frozen=True)
class Stretch:
    """What is expected to happen in one stretch of time at a place where people wait in one queue."""

    waiting: float  # seconds of waiting, everyone's added up
    finished: float
    left: float
    # state[k]: the chance that k pieces are inside when the stretch ends, or that a service under a CPU limit
    # is k parts of work behind (run_limited).
    state: list[float]


def run_queue(
    state: list[float],
    arrival_rate: float,
    servers: int,
    service_time: float,
    patience: float,
    seconds: float,
) -> Stretch:
    """One queue for `servers` servers over a stretch of time, starting from how many may be inside.

    Arrivals are random (Poisson). The time work takes and the time people put up with waiting are random
    around their means (exponential); `patience` is math.inf if nobody gives up and 0 if nobody waits at all.
    The chances are carried forward exactly, by uniformization: the queue changes at most as often as a
    Poisson clock of rate `clock` ticks, and each tick moves the chances by one small step.
    """
    left = 0.0
    if patience == 0 and len(state) > servers + 1:
        left = sum((k - servers) * p for k, p in enumerate(state[servers:], servers))
        state = [*state[:servers], sum(state[servers:])]

    def leaving_rate(inside: int) -> float:
        waiting = max(inside - servers, 0)
        return min(inside, servers) / service_time + (waiting / patience if patience > 0 else 0)

    waiting = finished = 0.0
    while seconds > 0:
        expected = arrival_rate * seconds
        most = max(len(state), servers + 1) + math.ceil(expected + 8 * math.sqrt(expected)) + 20
        clock = arrival_rate + leaving_rate(most)
        step = min(seconds, 400 / clock) if clock > 0 else seconds
        seconds -= step

        entering = [0.0, *[arrival_rate / clock if clock > 0 else 0.0] * most]
        if patience == 0:
            entering[servers + 1] = 0.0
        ending = [leaving_rate(k) / clock if clock > 0 else 0.0 for k in range(1, most + 2)]
        staying = [1 - e - (ending[k - 1] if k else 0) for k, e in enumerate(entering[1:])]

        ticks = clock * step
        chance, later = math.exp(-ticks), -math.expm1(-ticks)
        now, end, spent = state, [0.0] * most, [0.0] * most
        tick = 0
        while True:
            seconds_here = later / clock if clock > 0 else step
            for k, p in enumerate(now):
                end[k] += chance * p
                spent[k] += seconds_here * p
            if later < 1e-12:
                break
            tick += 1
            chance *= ticks / tick
            later -= chance
            now = [
                before * e + here * s + above * d
                for before, here, above, e, s, d in zip(
                    [0.0, *now], [*now, 0.0], [*now[1:], 0.0, 0.0], entering, staying, ending, strict=False
                )
            ]
            while now[-1] < 1e-16:
                now.pop()

        waiting += sum((k - servers) * t for k, t in enumerate(spent) if k > servers)
        finished += sum(min(k, servers) * t for k, t in enumerate(spent)) / service_time
        if patience == 0:
            left += arrival_rate * spent[servers]
        while end[-1] < 1e-16:
            end.pop()
        total = sum(end)
        state = [p / total for p in end]
    if patience > 0:
        left += waiting / patience
    return Stretch(waiting, finished, left, state)


def poisson(mean: float) -> list[float]:
    """The chances of 0, 1, 2, ... random events when `mean` are expected, until the rest is negligible."""
    if mean == 0:
        return [1.0]
    most = math.ceil(mean + 8 * math.sqrt(mean)) + 20
    return [math.exp(n * math.log(mean) - mean - math.lgamma(n + 1)) for n in range(most)]


def first_likely(chances: list[float]) -> int:
    """The lowest number whose chance isn't negligible."""
    return next((k for k, chance in enumerate(chances) if chance >= NEGLIGIBLE), 0)


def average(chances: list[float]) -> float:
    return sum(k * chance for k, chance in enumerate(chances))


def total(one: list[float], other: list[float]) -> list[float]:
    """The chances of the sum of two counts, from the chances of each."""
    least = first_likely(one), first_likely(other)
    short, long = sorted((one[least[0] :], other[least[1] :]), key=len)
    flipped, zeros = short[::-1], [0.0] * (len(short) - 1)
    padded = [*zeros, *long, *zeros]
    chances = [math.sumprod(flipped, padded[i : i + len(short)]) for i in range(len(zeros) + len(long))]
    while len(chances) > 1 and chances[-1] < NEGLIGIBLE:
        chances.pop()
    return [0.0] * sum(least) + chances


def total_work(requests: list[float], one: list[float]) -> list[float]:
    """The chances of 0, 1, 2, ... parts of work together: requests[n] is the chance that n requests come,
    and one[k] that a request brings k parts."""
    chances = [0.0]
    for p in reversed(requests):
        chances = total(chances, one)
        chances[0] += p
    return chances


def work_of_one(spread: float) -> list[float]:
    """The chances that a request brings 0, 1, 2, ... parts of work: PARTS on average, with a standard
    deviation of `spread` x PARTS, in a gamma distribution. Work between two whole parts is shared between
    them so that the average stays right."""
    if spread < 0.01:  # far less than a part, so it counts as none
        return [*[0.0] * PARTS, 1.0]
    shape, steps = 1 / spread**2, 1000
    # In equal steps of log(work / average), between the ends beyond which a chance is negligible: 21 is
    # -log(NEGLIGIBLE), and 6.5 is the root of twice that.
    low, high = -1 - 21 * spread**2, 6.5 * spread
    chances = [0.0]
    for step in range(steps):
        x = low + (step + 0.5) / steps * (high - low)
        chance = math.exp(shape * (x - math.exp(x) + 1))
        if chance > NEGLIGIBLE:
            whole = int(PARTS * math.exp(x))
            over = PARTS * math.exp(x) - whole
            chances += [0.0] * (whole + 2 - len(chances))
            chances[whole] += chance * (1 - over)
            chances[whole + 1] += chance * over
    everything = sum(chances)
    return [chance / everything for chance in chances]


def beyond(limit: float, chances: list[float]) -> float:
    """How far a number goes beyond a limit on average, when chances[k] is the chance that it is k."""
    return sum((k - limit) * chance for k, chance in enumerate(chances) if k > limit)


def run_limited(
    state: list[float],
    arrival_rate: float,
    work: float,
    spread: float,
    limit: float,
    cores: int,
    periods: int,
) -> Stretch:
    """A service under a CPU limit over a number of periods, starting from how much work may be left over.

    In every period the service may use `limit` x PERIOD of CPU time, and what its cores have saved. Work
    within that is done at once here, and what goes beyond it is left over for the next period. A request
    needs `work` CPU seconds on average, and `spread` is their standard deviation as a share of that average.

    state[k] is the chance that the service is k parts behind, a part being `work` / PARTS. The first parts
    are saved time that it has used up, and only what goes beyond that is work left over. An allowance first
    does that work and then fills the saved time.

    How many requests wait follows from the work and from what a stopped request still needs. That is taken
    to be what is left on average of work that is met at a random moment: half of it if work is constant, and
    more the more it differs, because long work is met more often (the mean residual life of renewal theory).

    While the service is so far behind that it is never idle, two periods are like one that is twice as long.
    A long queue then takes a few steps instead of one for every period.

    A limit of all the cores or more never stops the service: nothing is left over, and the only wait is for a
    core. The cores then have to be able to do all the work that arrives.
    """
    if min(arrival_rate * work, limit) >= cores:
        raise ValueError(f"{arrival_rate * work:g} cores of work arrive, and there are {cores} cores")
    # The wait for a core. The limit lets no more work through than this.
    core = mean_wait_fcfs(min(arrival_rate, limit / work), work, cores, 1, spread**2)
    waiting = arrival_rate * periods * PERIOD * core
    saved = SAVED * cores / work * PARTS
    before = beyond(saved, state)
    if limit < cores:
        one = work_of_one(spread)
        expected = arrival_rate * PERIOD
        requests = poisson(expected)
        # The chance that n requests have come by a moment picked at random in the period.
        by_now = [(1 - c) / expected for c in accumulate(requests)] if expected else [1.0]
        # An allowance of 8.3 parts is 8 parts, and 9 three times out of ten. It counts as 9 here, with one
        # more part of work the other seven times.
        whole = math.floor(limit * PERIOD / work * PARTS)
        extra = limit * PERIOD / work * PARTS - whole
        allowance = whole + 1
        during = total([extra, 1 - extra], total_work(by_now, one))
        by_the_end = [total([extra, 1 - extra], total_work(requests, one))]  # of 1, 2, 4, ... periods
        growth = average(by_the_end[0]) - allowance  # how much further behind it gets in a period
        needed = PARTS * (1 + spread**2) / 2  # by a stopped request
        to_do = periods
        while to_do:
            behind, step = first_likely(state), 0
            while 2 ** (step + 1) <= to_do and 2 ** (step + 1) * allowance + saved <= behind:
                step += 1
            while step >= len(by_the_end):
                by_the_end.append(total(by_the_end[-1], by_the_end[-1]))
            together = 2**step
            if together == 1:
                stopped = beyond(allowance + saved, total(during, state))
            else:
                stopped = average(state) + average(during) - allowance - saved + growth * (together - 1) / 2
            waiting += together * PERIOD / needed * stopped
            left = total(by_the_end[step], state)
            state = [sum(left[: together * allowance + 1]), *left[together * allowance + 1 :]]
            to_do -= together
            everything = sum(state)
            state = [p / everything for p in state]
    left_over = beyond(saved, state) - before
    return Stretch(waiting, arrival_rate * periods * PERIOD - left_over / PARTS, 0.0, state)
