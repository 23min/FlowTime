"""Services computed step by step, for the premise check (rewrite/spec.md, Stage A, A2).

A service limited by a CPU share has one server, that share (rule 7): a request that needs `cpu`
seconds of CPU takes cpu / cores seconds of it, so the service completes cores / cpu requests a
second, and the share's queue sets the wait. A request's own time is its work at full speed, which
is measured; without a measurement it is cpu / cores, one server at the share's speed. A request's
time at a service is its own time plus its wait, plus the time of each synchronous call it makes,
one after another (rule 8). Each step has constant arrivals.

The wait has two parts (rule 6): the random queue below capacity, from a standard formula at the
step's utilization, and the fluid backlog, which grows when arrivals exceed capacity and is carried
from step to step. At or above capacity the standard formulas don't apply, and only the backlog
counts. Times are in seconds, rates per second.
"""

from dataclasses import dataclass, field
from typing import Literal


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
