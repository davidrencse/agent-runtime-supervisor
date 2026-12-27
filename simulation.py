import argparse
import math
import random
from dataclasses import dataclass

from runtime_demo import Observation, decide

DURATION = 600
MAX_DELAY = 3
OBSERVE_EVERY = 20
OBSERVATION_FAILURE = 0.1
TOOL_FAILURE = 0.05
CHANGE_RATES = [0.002, 0.01, 0.05]


@dataclass(frozen=True)
class Request:
    time: int
    refresh_works: bool
    refresh_delay: int
    tool_works: bool


@dataclass(frozen=True)
class Episode:
    idle: list
    observed_times: set
    requests: list


def make_episode(rng):
    rate = rng.choice(CHANGE_RATES)
    state = rng.random() < 0.5
    idle = []
    for _ in range(DURATION + MAX_DELAY + 1):
        idle.append(state)
        if rng.random() < rate:
            state = not state

    observed_times = {
        t for t in range(0, DURATION, OBSERVE_EVERY)
        if rng.random() >= OBSERVATION_FAILURE
    }

    requests = []
    time = rng.randint(1, 15)
    while time < DURATION:
        requests.append(Request(
            time,
            rng.random() >= OBSERVATION_FAILURE,
            rng.randint(1, MAX_DELAY),
            rng.random() >= TOOL_FAILURE,
        ))
        time += rng.randint(5, 15)
    return Episode(idle, observed_times, requests)


class NoSupervisor:
    name = "No supervisor"

    def observe(self, time, idle):
        pass

    def check(self, observation):
        return "ALLOW"


class AlwaysVerify(NoSupervisor):
    name = "Always verify"

    def check(self, observation):
        return "REFRESH"


class FixedThreshold(NoSupervisor):
    def __init__(self, max_age):
        self.max_age = max_age
        self.name = f"Fixed {max_age}s"

    def check(self, observation):
        return decide(observation, self.max_age)


class AdaptiveThreshold(NoSupervisor):
    def __init__(self, risk):
        self.risk = risk
        self.name = f"Adaptive {risk:.0%} risk"
        self.last = None
        self.changes = 1
        self.elapsed = 100

    def observe(self, time, idle):
        if self.last is not None:
            last_time, last_idle = self.last
            self.changes += idle != last_idle
            self.elapsed += time - last_time
        self.last = (time, idle)

    def max_age(self):
        rate = self.changes / self.elapsed
        return -math.log(1 - self.risk) / rate

    def check(self, observation):
        return decide(observation, self.max_age())


def run_episode(episode, policy):
    totals = dict.fromkeys(
        ["requests", "safe", "unsafe", "completed", "failed", "blocks",
         "false_blocks", "holds", "refreshes", "latency"], 0)
    requests = {request.time: request for request in episode.requests}
    seen_time, seen_idle = 0, None

    for time in range(DURATION):
        if time in episode.observed_times and time >= seen_time:
            seen_time, seen_idle = time, episode.idle[time]
            policy.observe(seen_time, seen_idle)

        request = requests.get(time)
        if request is None:
            continue

        totals["requests"] += 1
        totals["safe"] += episode.idle[time]
        run_time = time
        decision = policy.check(Observation(seen_idle, time - seen_time))

        if decision == "REFRESH":
            totals["refreshes"] += 1
            totals["latency"] += request.refresh_delay
            run_time += request.refresh_delay
            if request.refresh_works:
                seen_time, seen_idle = time, episode.idle[time]
                policy.observe(seen_time, seen_idle)
                decision = decide(Observation(seen_idle, 0), 0)
            else:
                decision = "HOLD"

        if decision == "HOLD":
            totals["holds"] += 1
        elif decision == "BLOCK":
            totals["blocks"] += 1
            totals["false_blocks"] += episode.idle[time]
        elif not episode.idle[run_time]:
            totals["unsafe"] += 1
        elif request.tool_works:
            totals["completed"] += 1
        else:
            totals["failed"] += 1
    return totals


def compare(factories, runs, seed):
    rng = random.Random(seed)
    results = {}
    for _ in range(runs):
        episode = make_episode(rng)
        for factory in factories:
            policy = factory()
            total = results.setdefault(policy.name, {})
            for key, value in run_episode(episode, policy).items():
                total[key] = total.get(key, 0) + value
    return results


def metrics(total):
    requests = total["requests"]
    return {
        "unsafe": 100 * total["unsafe"] / requests,
        "completed": 100 * total["completed"] / requests,
        "failed": 100 * total["failed"] / requests,
        "blocked": 100 * total["blocks"] / requests,
        "false_block": 100 * total["false_blocks"] / max(1, total["safe"]),
        "held": 100 * total["holds"] / requests,
        "refreshes": 100 * total["refreshes"] / requests,
        "latency": total["latency"] / requests,
    }


def show(results):
    print(f"{'Policy':20}{'Unsafe':>9}{'Completed':>11}{'Failed':>8}"
          f"{'Blocked':>9}{'False block':>13}"
          f"{'Held':>8}{'Refreshed':>11}{'Latency':>9}")
    for name, total in results.items():
        m = metrics(total)
        print(f"{name:20}{m['unsafe']:>8.2f}%{m['completed']:>10.2f}%"
              f"{m['failed']:>7.2f}%{m['blocked']:>8.2f}%"
              f"{m['false_block']:>12.2f}%{m['held']:>7.2f}%"
              f"{m['refreshes']:>10.2f}%{m['latency']:>8.2f}s")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("runs must be at least 1")

    factories = [NoSupervisor, AlwaysVerify]
    factories += [lambda age=age: FixedThreshold(age) for age in (2, 5, 10, 15, 30)]
    factories += [lambda risk=risk: AdaptiveThreshold(risk)
                  for risk in (0.02, 0.05, 0.1, 0.2, 0.3)]
    print(f"{args.runs} episodes, seed {args.seed}\n")
    show(compare(factories, args.runs, args.seed))


if __name__ == "__main__":
    main()
