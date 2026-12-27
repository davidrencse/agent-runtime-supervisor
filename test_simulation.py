import random
import unittest

from simulation import (
    DURATION, MAX_DELAY, AdaptiveThreshold, AlwaysVerify, Episode,
    FixedThreshold, NoSupervisor, Request, compare, make_episode, run_episode,
)


def episode(changes_at, time, start=True, refresh_works=True, delay=1):
    idle = [start if t < changes_at else not start
            for t in range(DURATION + MAX_DELAY + 1)]
    return Episode(idle, {0}, [Request(time, refresh_works, delay, True)])


class SimulationTests(unittest.TestCase):
    def test_same_seed_same_results(self):
        self.assertEqual(compare([NoSupervisor], 5, 7), compare([NoSupervisor], 5, 7))

    def test_different_seed_changes_history(self):
        self.assertNotEqual(make_episode(random.Random(1)), make_episode(random.Random(2)))

    def test_stale_reading_is_unsafe(self):
        self.assertEqual(run_episode(episode(5, 10), FixedThreshold(10))["unsafe"], 1)

    def test_refresh_prevents_unsafe_call(self):
        result = run_episode(episode(5, 10), FixedThreshold(9))
        self.assertEqual((result["unsafe"], result["refreshes"]), (0, 1))

    def test_stale_busy_reading_causes_false_block(self):
        result = run_episode(episode(5, 10, start=False), FixedThreshold(10))
        self.assertEqual(result["false_blocks"], 1)

    def test_failed_refresh_holds(self):
        result = run_episode(episode(5, 10, refresh_works=False), AlwaysVerify())
        self.assertEqual((result["holds"], result["unsafe"]), (1, 0))

    def test_change_during_refresh_is_unsafe(self):
        result = run_episode(episode(11, 10, delay=2), AlwaysVerify())
        self.assertEqual(result["unsafe"], 1)

    def test_every_request_has_one_outcome(self):
        policies = [NoSupervisor, AlwaysVerify, lambda: FixedThreshold(10),
                    lambda: AdaptiveThreshold(0.1)]
        for total in compare(policies, 50, 3).values():
            outcomes = ["unsafe", "completed", "failed", "blocks", "holds"]
            self.assertEqual(sum(total[key] for key in outcomes), total["requests"])

    def test_adaptive_tightens_when_state_changes(self):
        calm, volatile = AdaptiveThreshold(0.1), AdaptiveThreshold(0.1)
        for step in range(10):
            calm.observe(step * 20, True)
            volatile.observe(step * 20, step % 2 == 0)
        self.assertLess(volatile.max_age(), calm.max_age())


if __name__ == "__main__":
    unittest.main()
