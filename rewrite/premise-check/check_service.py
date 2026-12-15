"""Checks for service.py: each one against a closed form, a law, or a number rewrite/spec.md states.

Run: python3 rewrite/premise-check/check_service.py
"""
import random

from service import (
    Service,
    erlang_c,
    fluid_step,
    mean_wait_fcfs,
    mean_wait_ps,
    replay_step,
)


def close(a, b, rel=1e-9, abs_=1e-12):
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))


def check_erlang_c():
    # One server: the probability of waiting is the utilization.
    for a in (0.1, 0.5, 0.9, 0.99):
        assert close(erlang_c(1, a), a), a
    # Two servers, M/M/2: 2 rho^2 / (1 + rho), rho = offered / 2.
    for a in (0.2, 1.0, 1.8):
        rho = a / 2
        assert close(erlang_c(2, a), 2 * rho**2 / (1 + rho)), a


def check_mean_wait_fcfs():
    s = 0.010
    for rho in (0.3, 0.7, 0.95):
        lam = rho / s
        # M/M/1: rho S / (1 - rho).
        assert close(mean_wait_fcfs(lam, s, 1, 1, 1), rho * s / (1 - rho)), rho
        # M/D/1, Pollaczek-Khinchine: rho S / (2 (1 - rho)).
        assert close(mean_wait_fcfs(lam, s, 1, 1, 0), rho * s / (2 * (1 - rho))), rho
        # D/D/1: no wait.
        assert mean_wait_fcfs(lam, s, 1, 0, 0) == 0, rho
    assert mean_wait_fcfs(0, s, 1, 1, 1) == 0


def check_rule_7_example():
    # rewrite/spec.md, rule 7: at a capacity of 100 a second and a load of 90, one server taking
    # 10 ms gives 100 ms per request, and 100 servers taking 1 s each give about 1,022 ms.
    one = 0.010 + mean_wait_fcfs(90, 0.010, 1, 1, 1)
    hundred = 1.0 + mean_wait_fcfs(90, 1.0, 100, 1, 1)
    assert close(one, 0.100), one
    assert round(hundred * 1000) == 1022, hundred


def check_mean_wait_ps():
    s = 0.00625
    for rho in (0.3, 0.7, 0.95):
        lam = rho / s
        # M/G/1-PS: time at the server is S / (1 - rho), whatever the spread of service times,
        # and equal to M/M/1 first come first served.
        assert close(s + mean_wait_ps(lam, s), s / (1 - rho)), rho
        assert close(mean_wait_ps(lam, s), mean_wait_fcfs(lam, s, 1, 1, 1)), rho


def check_fluid_spike():
    # rewrite/spec.md, the oracle's worked example: demand of 300 against capacity 200 builds the
    # queue by 100 per bin; it drains by 100 per bin once demand falls back to 100.
    demand = [100] * 3 + [300] * 3 + [100] * 6
    backlog, path = 0.0, []
    for d in demand:
        backlog, _ = fluid_step(backlog, d, 200, 1)
        path.append(backlog)
    assert path == [0, 0, 0, 100, 200, 300, 200, 100, 0, 0, 0, 0], path


def check_fluid_laws():
    rng = random.Random(7)
    for _ in range(2000):
        q0 = rng.uniform(0, 50)
        lam, mu, d = rng.uniform(0, 30), rng.uniform(1, 30), rng.uniform(0.1, 5)
        q1, mean = fluid_step(q0, lam, mu, d)
        served = q0 + lam * d - q1
        assert q1 >= 0 and mean >= 0
        assert served <= mu * d + 1e-9, (q0, lam, mu, d)
        assert min(q0, q1) - 1e-9 <= mean <= max(q0, q1) + 1e-9
        # More capacity never lengthens the queue.
        q1_more, _ = fluid_step(q0, lam, mu * 1.5, d)
        assert q1_more <= q1 + 1e-9


def check_capacity_of_a_cpu_share():
    # rewrite/spec.md, rule 7: 200 millicores at about 1.25 ms of CPU per request serve 160 a second.
    s = Service("receiver", cores=0.2)
    assert close(s.capacity(0.00125), 160)


def check_synchronous_calls():
    # rule 8: a request's time at a service is its own time plus each call's time, in order.
    system = {
        "receiver": Service("receiver", 0.2, calls=["encryption", "storage"]),
        "encryption": Service("encryption", 0.2, calls=["vault"]),
        "storage": Service("storage", 0.2, calls=["postgres", "blobstore"]),
        "postgres": Service("postgres", 0.2),
        "blobstore": Service("blobstore", 0.2),
    }
    cpu = {"receiver": 0.0012, "encryption": 0.0008, "storage": 0.0010, "postgres": 0.0003, "blobstore": 0.0003}
    out = replay_step(system, "receiver", arrival_rate=0, cpu=cpu, external={"vault": 0.004},
                      backlog={}, duration=60)
    own = {name: cpu[name] / 0.2 for name in system}
    assert close(out.latency["postgres"], own["postgres"])
    assert close(out.latency["encryption"], own["encryption"] + 0.004)
    assert close(out.latency["storage"], own["storage"] + own["postgres"] + own["blobstore"])
    assert close(out.latency["receiver"],
                 own["receiver"] + out.latency["encryption"] + out.latency["storage"])


def check_replay_step_under_and_over_capacity():
    system = {"a": Service("a", 0.2)}
    cpu = {"a": 0.00125}  # capacity 160 a second, service time 6.25 ms
    # Under capacity: service time plus the queueing wait, and no backlog.
    out = replay_step(system, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60)
    assert out.backlog["a"] == 0
    assert close(out.latency["a"], 0.00625 + mean_wait_fcfs(80, 0.00625, 1, 1, 1))
    # Over capacity: the backlog grows by (arrivals - capacity) x duration, and its wait is added.
    out = replay_step(system, "a", arrival_rate=200, cpu=cpu, external={}, backlog={}, duration=60)
    assert close(out.backlog["a"], 40 * 60)
    assert close(out.latency["a"], 0.00625 + (40 * 60 / 2) / 160)
    # Processor sharing: the time at the server is S / (1 - rho), even with no variability, where
    # first come first served would have no wait at all.
    shared = {"a": Service("a", 0.2, ca2=0, cs2=0, discipline="ps")}
    out = replay_step(shared, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60)
    assert close(out.latency["a"], 0.00625 / (1 - 0.5))


def check_own_time():
    # Option 2 (rewrite/spec.md, rule 7): a request's own time is its work at full speed, measured;
    # the CPU share sets the capacity and the wait. Without an own time, the service is one server
    # at the share's speed, so the slow server is the special case own = CPU / share.
    cpu = {"a": 0.00125}  # capacity 160 a second; the slow server's service time 6.25 ms
    measured = {"a": Service("a", 0.2, own=0.002)}
    idle = replay_step(measured, "a", arrival_rate=0, cpu=cpu, external={}, backlog={}, duration=60)
    assert close(idle.latency["a"], 0.002)
    busy = replay_step(measured, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60)
    assert close(busy.latency["a"], 0.002 + mean_wait_fcfs(80, 0.00625, 1, 1, 1))
    slow = replay_step({"a": Service("a", 0.2)}, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60)
    same = replay_step({"a": Service("a", 0.2, own=0.00625)}, "a", arrival_rate=80, cpu=cpu, external={}, backlog={}, duration=60)
    assert close(slow.latency["a"], same.latency["a"])


CHECKS = [
    check_erlang_c,
    check_mean_wait_fcfs,
    check_rule_7_example,
    check_mean_wait_ps,
    check_fluid_spike,
    check_fluid_laws,
    check_capacity_of_a_cpu_share,
    check_synchronous_calls,
    check_replay_step_under_and_over_capacity,
    check_own_time,
]

if __name__ == "__main__":
    for check in CHECKS:
        check()
        print(f"ok    {check.__name__}")
    print(f"-- {len(CHECKS)} checks passed")
