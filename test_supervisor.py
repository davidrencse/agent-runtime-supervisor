import random
import unittest

from ollama_agent import last_check
from simulation import (DURATION, MAX_DELAY, STRATEGIES, make_server,
                        make_checks, make_requests, new_results,
                        run_simulation)
from supervisor import decide, adaptive_threshold


def run_one(strategy, max_age, busy_from, refresh_works=True, delay=1):
    server = [time < busy_from for time in range(DURATION + MAX_DELAY)]
    checks = {0: True}
    requests = {10: {"delay": delay, "refresh_works": refresh_works,
                     "restart_works": True}}
    results = new_results()
    run_simulation(strategy, max_age, server, checks, requests, results)
    return results


class TestSupervisor(unittest.TestCase):
    def test_decisions(self):
        self.assertEqual(decide(True, 3, 10), "ALLOW")
        self.assertEqual(decide(False, 3, 10), "BLOCK")
        self.assertEqual(decide(True, 10, 10), "ALLOW")
        self.assertEqual(decide(True, 11, 10), "REFRESH")
        self.assertEqual(decide(False, 15, 10), "REFRESH")
        self.assertEqual(decide(None, 2, 10), "REFRESH")

    def test_adaptive_threshold(self):
        self.assertEqual(adaptive_threshold(0, 0), 5)
        self.assertEqual(adaptive_threshold(4, 100), 20)
        self.assertEqual(adaptive_threshold(10, 100), 10)
        self.assertEqual(adaptive_threshold(30, 100), 10)
        self.assertEqual(adaptive_threshold(45, 100), 3)


class TestSimulation(unittest.TestCase):
    def test_old_information_is_unsafe(self):
        self.assertEqual(run_one("fixed", 10, busy_from=5)["unsafe"], 1)

    def test_refresh_blocks_unsafe_restart(self):
        results = run_one("fixed", 9, busy_from=5)
        self.assertEqual(results["blocked"], 1)
        self.assertEqual(results["refreshes"], 1)

    def test_failed_refresh_is_held(self):
        results = run_one("always", None, busy_from=5, refresh_works=False)
        self.assertEqual(results["held"], 1)

    def test_server_can_change_during_refresh(self):
        results = run_one("always", None, busy_from=11, delay=2)
        self.assertEqual(results["unsafe"], 1)

    def test_every_request_has_one_outcome(self):
        random.seed(3)
        for run in range(20):
            server = make_server()
            checks = make_checks(server)
            requests = make_requests()
            for name, strategy, max_age in STRATEGIES:
                results = new_results()
                run_simulation(strategy, max_age, server, checks, requests, results)
                total = (results["unsafe"] + results["completed"] + results["failed"]
                         + results["blocked"] + results["held"])
                self.assertEqual(total, len(requests))


class TestAgent(unittest.TestCase):
    def test_agent_only_sees_last_successful_check(self):
        checks = {0: True, 20: None, 40: False}
        self.assertEqual(last_check(checks, 25), (True, 25))
        self.assertEqual(last_check(checks, 45), (False, 5))
        self.assertEqual(last_check({0: None}, 5), (None, None))


if __name__ == "__main__":
    unittest.main()
