import unittest

from agent_demo import experiment, last_reading, propose
from simulation import DURATION, MAX_DELAY, Episode, Request


class AgentTests(unittest.TestCase):
    def test_agent_sees_last_reading_not_true_state(self):
        idle = [t < 5 for t in range(DURATION + MAX_DELAY + 1)]
        episode = Episode(idle, {0, 20}, [])
        self.assertEqual(last_reading(episode, 10), (True, 10))
        self.assertEqual(last_reading(episode, 25), (False, 5))

    def test_missing_reading(self):
        self.assertEqual(last_reading(Episode([], {20}, []), 10), (None, None))

    def test_only_restart_becomes_request(self):
        idle = [t < 30 for t in range(DURATION + MAX_DELAY + 1)]
        requests = [Request(t, True, 1, True) for t in (5, 45)]
        episode = propose(Episode(idle, {0, 40}, requests),
                          lambda idle, age: "restart" if idle else "wait", {})
        self.assertEqual([request.time for request in episode.requests], [5])

    def test_policies_get_same_proposals(self):
        _, chances, proposals, results = experiment(
            lambda idle, age: "restart" if idle else "wait", 10, 1)
        self.assertLess(proposals, chances)
        self.assertEqual({r["requests"] for r in results.values()}, {proposals})


if __name__ == "__main__":
    unittest.main()
