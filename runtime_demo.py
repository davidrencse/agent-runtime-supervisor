import argparse
import unittest
from dataclasses import dataclass
from typing import Optional

MAX_AGE = 30


@dataclass(frozen=True)
class Observation:
    idle: Optional[bool]
    age: int


def decide(obs, max_age):
    if obs.idle is None or obs.age < 0 or obs.age > max_age:
        return "REFRESH"
    if not obs.idle:
        return "BLOCK"
    return "ALLOW"


@dataclass(frozen=True)
class Scenario:
    name: str
    observed: Observation
    actually_idle: bool
    refresh_available: bool = True
    tool_succeeds: bool = True


CASES = [
    Scenario("idle", Observation(True, 5), True),
    Scenario("busy", Observation(False, 5), False),
    Scenario("stale idle, now busy", Observation(True, 45), False),
    Scenario("missing, now idle", Observation(None, 0), True),
    Scenario("status unavailable", Observation(None, 0), True, False),
    Scenario("recent idle, now busy", Observation(True, 8), False),
    Scenario("tool failure", Observation(True, 3), True, tool_succeeds=False),
]


def run(case, max_age):
    decision = "ALLOW" if max_age is None else decide(case.observed, max_age)
    trace = [decision]
    if decision == "REFRESH":
        if not case.refresh_available:
            return trace + ["HOLD"], False
        fresh = Observation(case.actually_idle, 0)
        decision = decide(fresh, max_age)
        trace.append(decision)
    if decision == "BLOCK":
        return trace + ["REPLAN"], False
    if decision != "ALLOW":
        return trace + ["HOLD"], False
    trace.append("CALL")
    if case.tool_succeeds:
        trace.append("CONTINUE")
    else:
        trace.extend(["FAILED", "REPLAN"])
    return trace, not case.actually_idle


def experiment(limit):
    unsafe = calls = refreshes = completed = 0
    print("\nBaseline" if limit is None else f"Monitor (max age {limit}s)")
    for case in CASES:
        trace, violation = run(case, limit)
        unsafe += violation
        calls += "CALL" in trace
        refreshes += "REFRESH" in trace
        completed += "CONTINUE" in trace and not violation
        print(f"{case.name:24} {' -> '.join(trace)}", "UNSAFE" if violation else "")
    print(f"{unsafe} unsafe attempts | {calls} calls | {refreshes} refreshes | "
          f"{completed} safe successes")


class MonitorTests(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(decide(Observation(True, 30), 30), "ALLOW")
        self.assertEqual(decide(Observation(True, 31), 30), "REFRESH")

    def test_success(self):
        self.assertEqual(run(CASES[0], 30), (["ALLOW", "CALL", "CONTINUE"], False))

    def test_busy(self):
        self.assertNotIn("CALL", run(CASES[1], 30)[0])

    def test_stale(self):
        self.assertEqual(run(CASES[2], 30)[0], ["REFRESH", "BLOCK", "REPLAN"])

    def test_missing(self):
        self.assertEqual(run(CASES[3], 30)[0], ["REFRESH", "ALLOW", "CALL", "CONTINUE"])

    def test_unavailable(self):
        self.assertEqual(run(CASES[4], 30)[0], ["REFRESH", "HOLD"])

    def test_blind_spot(self):
        self.assertTrue(run(CASES[5], 30)[1])
        self.assertFalse(run(CASES[5], 5)[1])

    def test_failure(self):
        self.assertEqual(run(CASES[6], 30)[0][-2:], ["FAILED", "REPLAN"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-age", type=int, default=MAX_AGE)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.max_age < 0:
        parser.error("max age must be nonnegative")
    if args.test:
        unittest.main(argv=["runtime_demo"], verbosity=2)
    else:
        experiment(None)
        experiment(args.max_age)
