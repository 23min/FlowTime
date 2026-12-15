"""Tests for service.py: each one against a closed form, a law, or a number rewrite/spec.md states.

Run from this folder: uv run pytest
"""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from service import (
    Service,
    erlang_c,
    fluid_step,
    mean_wait_fcfs,
    mean_wait_ps,
    replay_step,
)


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
