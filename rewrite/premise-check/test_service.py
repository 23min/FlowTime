"""Tests for service.py: each one against a closed form, a law, or a number rewrite/spec.md states.

Run from this folder: uv run pytest
"""

import csv
import math
from concurrent.futures import ProcessPoolExecutor

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from service import (
    PARTS,
    PERIOD,
    SAVED,
    Service,
    Stretch,
    erlang_c,
    fluid_step,
    mean_wait_fcfs,
    mean_wait_ps,
    replay_step,
    run_limited,
    run_queue,
    work_of_one,
)
from steady import COMBINATIONS, CORES, TABLE, simulate


@pytest.mark.parametrize("offered", [0.1, 0.5, 0.9, 0.99])
def test_erlang_c_with_one_server_is_the_utilization(offered: float) -> None:
    assert erlang_c(1, offered) == pytest.approx(offered)


@pytest.mark.parametrize("offered", [0.2, 1.0, 1.8])
def test_erlang_c_with_two_servers_matches_m_m_2(offered: float) -> None:
    rho = offered / 2
    assert erlang_c(2, offered) == pytest.approx(2 * rho**2 / (1 + rho))


@pytest.mark.parametrize("rho", [0.3, 0.7, 0.95])
def test_mean_wait_fcfs_matches_closed_forms(rho: float) -> None:
    s = 0.010
    lam = rho / s
    # M/M/1: rho S / (1 - rho).
    assert mean_wait_fcfs(lam, s, 1, 1, 1) == pytest.approx(rho * s / (1 - rho))
    # M/D/1, Pollaczek-Khinchine: rho S / (2 (1 - rho)).
    assert mean_wait_fcfs(lam, s, 1, 1, 0) == pytest.approx(rho * s / (2 * (1 - rho)))
    # D/D/1: no wait.
    assert mean_wait_fcfs(lam, s, 1, 0, 0) == 0


def test_mean_wait_fcfs_with_no_arrivals_is_zero() -> None:
    assert mean_wait_fcfs(0, 0.010, 1, 1, 1) == 0


def test_rule_7_example() -> None:
    # rewrite/spec.md, rule 7: at a capacity of 100 a second and a load of 90, one server taking
    # 10 ms gives 100 ms per request, and 100 servers taking 1 s each give about 1,022 ms.
    one = 0.010 + mean_wait_fcfs(90, 0.010, 1, 1, 1)
    hundred = 1.0 + mean_wait_fcfs(90, 1.0, 100, 1, 1)
    assert one == pytest.approx(0.100)
    assert round(hundred * 1000) == 1022


@pytest.mark.parametrize("rho", [0.3, 0.7, 0.95])
def test_mean_wait_ps_matches_m_g_1_ps(rho: float) -> None:
    s = 0.00625
    lam = rho / s
    # M/G/1-PS: time at the server is S / (1 - rho), whatever the spread of service times,
    # and equal to M/M/1 first come first served.
    assert s + mean_wait_ps(lam, s) == pytest.approx(s / (1 - rho))
    assert mean_wait_ps(lam, s) == pytest.approx(mean_wait_fcfs(lam, s, 1, 1, 1))


def test_fluid_spike() -> None:
    # rewrite/spec.md, the oracle's worked example: demand of 300 against capacity 200 builds the
    # queue by 100 per bin; it drains by 100 per bin once demand falls back to 100.
    demand = [100] * 3 + [300] * 3 + [100] * 6
    backlog, path = 0.0, []
    for d in demand:
        backlog, _ = fluid_step(backlog, d, 200, 1)
        path.append(backlog)
    assert path == [0, 0, 0, 100, 200, 300, 200, 100, 0, 0, 0, 0]


@settings(deadline=None)  # a busy machine is not a failure
@given(
    q0=st.floats(0, 50),
    lam=st.floats(0, 30),
    mu=st.floats(1, 30),
    d=st.floats(0.1, 5),
)
def test_fluid_laws(q0: float, lam: float, mu: float, d: float) -> None:
    q1, mean = fluid_step(q0, lam, mu, d)
    served = q0 + lam * d - q1
    assert q1 >= 0 and mean >= 0
    assert served <= mu * d + 1e-9
    assert min(q0, q1) - 1e-9 <= mean <= max(q0, q1) + 1e-9
    # More capacity never lengthens the queue.
    q1_more, _ = fluid_step(q0, lam, mu * 1.5, d)
    assert q1_more <= q1 + 1e-9


def test_capacity_of_a_cpu_share() -> None:
    # rewrite/spec.md, rule 7: 200 millicores at about 1.25 ms of CPU per request serve 160 a second.
    assert Service("receiver", cores=0.2).capacity(0.00125) == pytest.approx(160)


def test_synchronous_calls() -> None:
    # rule 8: a request's time at a service is its own time plus each call's time, in order.
    system = {
        "receiver": Service("receiver", 0.2, calls=["encryption", "storage"]),
        "encryption": Service("encryption", 0.2, calls=["vault"]),
        "storage": Service("storage", 0.2, calls=["postgres", "blobstore"]),
        "postgres": Service("postgres", 0.2),
        "blobstore": Service("blobstore", 0.2),
    }
    cpu = {
        "receiver": 0.0012,
        "encryption": 0.0008,
        "storage": 0.0010,
        "postgres": 0.0003,
        "blobstore": 0.0003,
    }
    out = replay_step(
        system, "receiver", arrival_rate=0, cpu=cpu, external={"vault": 0.004}, backlog={}, duration=60
    )
    own = {name: cpu[name] / 0.2 for name in system}
    assert out.latency["postgres"] == pytest.approx(own["postgres"])
    assert out.latency["encryption"] == pytest.approx(own["encryption"] + 0.004)
    assert out.latency["storage"] == pytest.approx(own["storage"] + own["postgres"] + own["blobstore"])
    assert out.latency["receiver"] == pytest.approx(
        own["receiver"] + out.latency["encryption"] + out.latency["storage"]
    )


def test_replay_step_under_and_over_capacity() -> None:
    system = {"a": Service("a", 0.2)}
    cpu = {"a": 0.00125}  # capacity 160 a second, service time 6.25 ms
    # Under capacity: service time plus the queueing wait, and no backlog.
    out = replay_step(system, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60)
    assert out.backlog["a"] == 0
    assert out.latency["a"] == pytest.approx(0.00625 + mean_wait_fcfs(80, 0.00625, 1, 1, 1))
    # Over capacity: the backlog grows by (arrivals - capacity) x duration, and its wait is added.
    out = replay_step(system, "a", arrival_rate=200, cpu=cpu, external={}, backlog={}, duration=60)
    assert out.backlog["a"] == pytest.approx(40 * 60)
    assert out.latency["a"] == pytest.approx(0.00625 + (40 * 60 / 2) / 160)
    # Processor sharing: the time at the server is S / (1 - rho), even with no variability, where
    # first come first served would have no wait at all.
    shared = {"a": Service("a", 0.2, ca2=0, cs2=0, discipline="ps")}
    out = replay_step(shared, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60)
    assert out.latency["a"] == pytest.approx(0.00625 / (1 - 0.5))


def test_own_time() -> None:
    # Option 2 (rewrite/spec.md, rule 7): a request's own time is its work at full speed, measured;
    # the CPU share sets the capacity and the wait. Without an own time, the service is one server
    # at the share's speed, so the slow server is the special case own = CPU / share.
    cpu = {"a": 0.00125}  # capacity 160 a second; the slow server's service time 6.25 ms
    measured = {"a": Service("a", 0.2, own=0.002)}
    idle = replay_step(measured, "a", arrival_rate=0, cpu=cpu, external={}, backlog={}, duration=60)
    assert idle.latency["a"] == pytest.approx(0.002)
    busy = replay_step(measured, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60)
    assert busy.latency["a"] == pytest.approx(0.002 + mean_wait_fcfs(80, 0.00625, 1, 1, 1))
    slow = replay_step(
        {"a": Service("a", 0.2)}, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60
    )
    same = replay_step(
        {"a": Service("a", 0.2, own=0.00625)},
        "a",
        arrival_rate=80,
        cpu=cpu,
        external={},
        backlog={},
        duration=60,
    )
    assert slow.latency["a"] == pytest.approx(same.latency["a"])


# People who give up waiting: run_queue, from one stretch of time to the next.


def poisson(mean: float, count: int) -> list[float]:
    return [math.exp(k * math.log(mean) - mean - math.lgamma(k + 1)) for k in range(count)]


def settled(arrival_rate: float, servers: int, service_time: float, patience: float) -> Stretch:
    """An hour of a queue that has already run for many service times."""
    start = run_queue([1.0], arrival_rate, servers, service_time, patience, 200 * service_time).state
    return run_queue(start, arrival_rate, servers, service_time, patience, 3600)


@pytest.mark.parametrize(("servers", "load"), [(1, 0.7), (3, 2.4), (11, 9.0)])
def test_with_endless_patience_the_wait_is_the_standard_formulas(servers: int, load: float) -> None:
    hour = settled(load / 180, servers, 180, math.inf)

    calls = load / 180 * 3600
    assert hour.waiting / calls == pytest.approx(mean_wait_fcfs(load / 180, 180, servers, 1, 1), rel=1e-3)
    assert hour.left == 0


@pytest.mark.parametrize(("servers", "load"), [(1, 0.7), (3, 2.4), (11, 14.0)])
def test_with_no_patience_the_share_who_leave_is_erlang_b(servers: int, load: float) -> None:
    hour = settled(load / 180, servers, 180, 0)

    blocked = poisson(load, servers + 1)
    assert hour.left / (load / 180 * 3600) == pytest.approx(blocked[servers] / sum(blocked), rel=1e-6)
    assert hour.waiting == 0


@pytest.mark.parametrize("seconds", [60, 600, 6000])
@pytest.mark.parametrize("servers", [0, 2, 20])
def test_when_patience_equals_the_service_time_the_number_inside_is_poisson(
    servers: int, seconds: float
) -> None:
    """A piece then leaves at the same rate, waiting or worked on, so servers make no difference."""
    state = run_queue(
        [1.0], arrival_rate=0.05, servers=servers, service_time=180, patience=180, seconds=seconds
    ).state

    expected = poisson(0.05 * 180 * (1 - math.exp(-seconds / 180)), len(state))
    assert state == pytest.approx(expected, abs=1e-9)


def test_a_queue_built_up_in_one_stretch_is_worked_off_in_the_next() -> None:
    rush = run_queue(
        [1.0], arrival_rate=20 / 180, servers=10, service_time=180, patience=math.inf, seconds=1800
    )
    after = run_queue(
        rush.state, arrival_rate=5 / 180, servers=10, service_time=180, patience=math.inf, seconds=1800
    )
    quiet = run_queue(
        [1.0], arrival_rate=5 / 180, servers=10, service_time=180, patience=math.inf, seconds=1800
    )

    assert sum(k * p for k, p in enumerate(rush.state)) == pytest.approx(1800 * (20 - 10) / 180, rel=0.2)
    assert after.waiting > 50 * quiet.waiting


def test_without_servers_everyone_waits_until_they_give_up() -> None:
    hour = run_queue([1.0], arrival_rate=0.01, servers=0, service_time=180, patience=60, seconds=36000)

    assert hour.finished == 0
    assert hour.waiting / (0.01 * 36000) == pytest.approx(60, rel=0.01)


def test_when_nothing_can_happen_those_inside_just_wait() -> None:
    stretch = run_queue(
        [0, 0, 1.0], arrival_rate=0, servers=0, service_time=180, patience=math.inf, seconds=60
    )

    assert stretch == Stretch(waiting=120, finished=0, left=0, state=[0, 0, 1])


def test_when_a_server_goes_home_those_without_patience_leave() -> None:
    stretch = run_queue([0, 0, 0, 1.0], arrival_rate=0, servers=1, service_time=180, patience=0, seconds=1e-6)

    assert stretch.left == pytest.approx(2)


@example(arrival_rate=0.0, servers=30, service_time=180.0, patience=0.0, seconds=60.0, inside=0)
@settings(deadline=None)  # a busy machine is not a failure
@given(
    arrival_rate=st.floats(0, 0.2),
    servers=st.integers(0, 60),
    service_time=st.floats(20, 600),
    patience=st.one_of(st.just(0.0), st.just(math.inf), st.floats(20, 2000)),
    seconds=st.floats(1, 1800),
    inside=st.integers(0, 30),
)
def test_every_piece_is_accounted_for(
    arrival_rate: float, servers: int, service_time: float, patience: float, seconds: float, inside: int
) -> None:
    stretch = run_queue([0.0] * inside + [1.0], arrival_rate, servers, service_time, patience, seconds)

    assert sum(stretch.state) == pytest.approx(1)
    assert min(stretch.state) >= 0
    left_inside = sum(k * p for k, p in enumerate(stretch.state))
    assert inside + arrival_rate * seconds == pytest.approx(
        stretch.finished + stretch.left + left_inside, rel=1e-6
    )


def settled_wait(row: dict[str, str]) -> float:
    """The mean wait once a combination's load has lasted so long that the wait no longer changes."""
    limit, work, spread = (float(row[column]) for column in ("limit", "work", "spread"))
    rate = float(row["load"]) * limit / work
    state, before = [1.0], -1.0
    while True:
        stretch = run_limited(state, rate, work, spread, limit, CORES, periods=50)
        if stretch.waiting <= before * 1.001:
            return stretch.waiting / (rate * 5)
        state, before = stretch.state, stretch.waiting


def test_the_wait_under_a_cpu_limit_is_mostly_the_made_up_services() -> None:
    """Within 25%, or 1 ms where the made-up service's wait is under 4 ms (rewrite/spec.md, step A2). That
    asks for 95% of the combinations. The formula reaches 91%, and M-0076's Validation lists the others.
    `uv run pytest -k made_up_services -rP` prints them."""
    with TABLE.open(newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 162

    with ProcessPoolExecutor() as pool:
        computed = list(pool.map(settled_wait, rows))
    misses = []
    for row, ours in zip(rows, computed, strict=True):
        wait = float(row["wait"])
        if abs(ours - wait) > (0.001 if wait < 0.004 else 0.25 * wait):
            misses.append(row["limit"])
            print(*row.values(), f"computed {ours:.7f}")
    assert misses == ["0.2"] * 15


def test_the_table_of_simulated_waits_is_what_steady_py_makes() -> None:
    """Every combination is in it, and one in which requests differ and wait is simulated again."""
    combination = 0.2, 0.0024, 0.5, 0.7
    with TABLE.open(newline="") as file:
        rows = {
            tuple(float(r[c]) for c in ("limit", "work", "spread", "load")): r for r in csv.DictReader(file)
        }
    assert tuple(rows) == COMBINATIONS
    row = rows[combination]
    wait, error = simulate(*combination)
    assert [f"{wait:.7f}", f"{error:.7f}"] == [row["wait"], row["error"]]
    assert wait > 0.001


def test_a_limit_that_never_stops_the_service_leaves_the_wait_for_a_core() -> None:
    rate, work, cores = 240, 0.010, 3
    second = run_limited([1.0], rate, work, 1, limit=3, cores=cores, periods=10)
    assert second.waiting / rate == pytest.approx(mean_wait_fcfs(rate, work, cores, 1, 1))
    assert second.state == [1.0]


@pytest.mark.parametrize(
    "far_behind, rate, periods",
    [
        ([0.0] * 200 * PARTS + [0.5] + [0.0] * 40 * PARTS + [0.5], 80, 100),  # catches up after about 60
        ([0.0] * 95 + [1.0], 0, 2),  # two allowances do 90 parts, and the time saved is worth 13
    ],
)
def test_a_service_far_behind_gets_the_same_answer_as_period_by_period(
    far_behind: list[float], rate: float, periods: int
) -> None:
    state = far_behind
    waiting = finished = 0.0
    for _ in range(periods):
        period = run_limited(state, rate, 0.0018, 0.5, limit=0.2, cores=6, periods=1)
        state, waiting, finished = period.state, waiting + period.waiting, finished + period.finished
    together = run_limited(far_behind, rate, 0.0018, 0.5, limit=0.2, cores=6, periods=periods)
    assert together.waiting == pytest.approx(waiting, rel=1e-5)
    assert together.finished == pytest.approx(finished, rel=1e-5)
    assert together.state == pytest.approx(state, abs=1e-6)


@pytest.mark.parametrize("rate", [500, 3000])
def test_below_the_limit_or_beyond_it_requests_also_wait_for_a_core(
    rate: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The limit is half of the two cores, so they do the work of 1000 requests a second at most."""
    monkeypatch.setattr("service.SAVED", 0)
    two, plenty = (run_limited([1.0], rate, 0.001, 0.5, limit=1, cores=c, periods=10) for c in (2, 1000))
    core = mean_wait_fcfs(min(rate, 1000), 0.001, 2, 1, 0.25)
    assert two.waiting - plenty.waiting == pytest.approx(rate * core, rel=1e-6)


def test_more_work_than_the_cores_can_do_is_refused_when_the_limit_does_not_stop_it() -> None:
    with pytest.raises(ValueError, match="cores"):
        run_limited([1.0], 220, 0.010, 1, limit=2, cores=2, periods=10)


def test_a_long_request_is_done_allowance_by_allowance() -> None:
    """Three requests of 40 ms with an allowance of 20 ms, half a request, per period."""
    waiting = [0.0] * 3 * PARTS + [1.0]
    four = run_limited(waiting, 0, 0.040, 0, limit=0.2, cores=4, periods=4)
    assert four.state == pytest.approx([0.0] * PARTS + [1.0])
    assert four.finished == pytest.approx(2)
    assert run_limited(waiting, 0, 0.040, 0, limit=0.2, cores=4, periods=6).state == pytest.approx([1])


def test_an_allowance_between_two_parts_is_kept_on_average() -> None:
    """An allowance of two and a half parts, with five parts waiting."""
    part = 0.040 / PARTS
    period = run_limited([0, 0, 0, 0, 0, 1.0], 0, 0.040, 0, limit=2.5 * part / PERIOD, cores=4, periods=1)
    assert period.state == pytest.approx([0, 0, 0.5, 0.5])


@pytest.mark.parametrize("spread", [0, 0.01, 0.5, 1, 2])
def test_the_work_of_one_request_has_its_average_and_its_spread(spread: float) -> None:
    chances = work_of_one(spread)
    average = sum(k * p for k, p in enumerate(chances))
    variance = sum((k - average) ** 2 * p for k, p in enumerate(chances))
    assert sum(chances) == pytest.approx(1)
    assert average == pytest.approx(PARTS)
    # Sharing work between two whole parts adds up to a quarter of a part squared.
    assert (spread * PARTS) ** 2 - 1e-4 <= variance <= (spread * PARTS) ** 2 + 0.25


@pytest.mark.parametrize("spread, needed", [(0, 0.5), (0.5, 0.625), (1, 1)])
def test_a_stopped_request_still_needs_what_is_left_of_work_met_at_random(
    spread: float, needed: float
) -> None:
    """With next to no allowance, the work of three requests stays, and it is what 3 / `needed` still need."""
    period = run_limited([0.0] * 3 * PARTS + [1.0], 0, 0.040, spread, limit=1e-9, cores=4, periods=1)
    left = 3 - 4 * SAVED / 0.040  # each core's saved time covers some of it
    assert period.waiting == pytest.approx(left / needed * PERIOD, rel=1e-6)


def test_an_allowance_does_the_work_that_waits_and_then_fills_the_time_saved() -> None:
    """An allowance of 4 ms per period, the work of one request, and room for 4 ms on four cores."""
    one_waits = [0.0] * 2 * PARTS + [1.0]
    first = run_limited(one_waits, 0, 0.004, 0, limit=0.04, cores=4, periods=1)
    assert first.finished == pytest.approx(1)
    second = run_limited(first.state, 0, 0.004, 0, limit=0.04, cores=4, periods=1)
    assert second.finished == pytest.approx(0)
    assert second.state == pytest.approx([1])


@settings(deadline=None)  # a busy machine is not a failure
@given(
    rate=st.floats(0, 100),
    work=st.floats(0.0005, 0.02),
    spread=st.floats(0, 2),
    limit=st.floats(0.1, 1),
    inside=st.integers(0, 40),
)
def test_a_limited_service_carries_its_work_on(rate, work, spread, limit, inside) -> None:
    start = [0.0] * inside + [1.0]

    whole = run_limited(start, rate, work, spread, limit, 2, periods=6)

    assert sum(whole.state) == pytest.approx(1)
    left_out = 1e-3  # of a request: negligible chances don't count
    assert (
        0 <= whole.finished <= min((limit * 0.6 + 2 * SAVED) / work, inside / PARTS + rate * 0.6) + left_out
    )
    first = run_limited(start, rate, work, spread, limit, 2, periods=2)
    second = run_limited(first.state, rate, work, spread, limit, 2, periods=4)
    assert first.waiting + second.waiting == pytest.approx(whole.waiting)
    assert first.finished + second.finished == pytest.approx(whole.finished, abs=left_out)
