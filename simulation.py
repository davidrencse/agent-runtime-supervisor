import random

from supervisor import decide, adaptive_threshold

RUNS = 2000
SEED = 1
DURATION = 600
MAX_DELAY = 3
CHECK_EVERY = 20
CHECK_FAILURE = 0.10
RESTART_FAILURE = 0.05
CHANGE_CHANCES = [0.002, 0.01, 0.05]

STRATEGIES = [
    ("No supervisor", "none", None),
    ("Always verify", "always", None),
    ("Fixed 2s", "fixed", 2),
    ("Fixed 5s", "fixed", 5),
    ("Fixed 10s", "fixed", 10),
    ("Fixed 15s", "fixed", 15),
    ("Fixed 30s", "fixed", 30),
    ("Adaptive", "adaptive", None),
]


def make_server():
    change_chance = random.choice(CHANGE_CHANCES)
    idle = random.random() < 0.5
    server = []
    for second in range(DURATION + MAX_DELAY):
        server.append(idle)
        if random.random() < change_chance:
            idle = not idle
    return server


def make_checks(server):
    checks = {}
    for time in range(0, DURATION, CHECK_EVERY):
        if random.random() < CHECK_FAILURE:
            checks[time] = None
        else:
            checks[time] = server[time]
    return checks


def make_requests():
    requests = {}
    time = random.randint(1, 15)
    while time < DURATION:
        requests[time] = {
            "delay": random.randint(1, MAX_DELAY),
            "refresh_works": random.random() >= CHECK_FAILURE,
            "restart_works": random.random() >= RESTART_FAILURE,
        }
        time += random.randint(5, 15)
    return requests


def new_results():
    return {
        "requests": 0,
        "safe_requests": 0,
        "unsafe": 0,
        "completed": 0,
        "failed": 0,
        "blocked": 0,
        "false_blocks": 0,
        "held": 0,
        "refreshes": 0,
        "latency": 0,
    }


def run_simulation(strategy, max_age, server, checks, requests, results):
    observed_idle = None
    last_checked = 0
    previous_check = None
    changes = 0
    comparisons = 0

    for time in range(DURATION):
        if time in checks:
            check = checks[time]
            if check is not None:
                observed_idle = check
                last_checked = time
                if previous_check is not None:
                    comparisons += 1
                    if check != previous_check:
                        changes += 1
            previous_check = check

        if time not in requests:
            continue

        request = requests[time]
        restart_time = time
        age = time - last_checked

        results["requests"] += 1
        if server[time]:
            results["safe_requests"] += 1

        if strategy == "none":
            decision = "ALLOW"
        elif strategy == "always":
            decision = "REFRESH"
        elif strategy == "fixed":
            decision = decide(observed_idle, age, max_age)
        else:
            max_age = adaptive_threshold(changes, comparisons)
            decision = decide(observed_idle, age, max_age)

        if decision == "REFRESH":
            results["refreshes"] += 1
            results["latency"] += request["delay"]
            restart_time = time + request["delay"]
            if request["refresh_works"]:
                observed_idle = server[time]
                last_checked = time
                decision = "ALLOW" if observed_idle else "BLOCK"
            else:
                decision = "HOLD"

        if decision == "HOLD":
            results["held"] += 1
        elif decision == "BLOCK":
            results["blocked"] += 1
            if server[time]:
                results["false_blocks"] += 1
        elif not server[restart_time]:
            results["unsafe"] += 1
        elif request["restart_works"]:
            results["completed"] += 1
        else:
            results["failed"] += 1


def percent(part, total):
    if total == 0:
        return 0
    return part / total * 100


def print_results(name, results):
    requests = results["requests"]
    unsafe = percent(results["unsafe"], requests)
    completed = percent(results["completed"], requests)
    false_blocks = percent(results["false_blocks"], results["safe_requests"])
    refreshes = percent(results["refreshes"], requests)
    latency = results["latency"] / requests if requests else 0
    print(f"{name:15} unsafe {unsafe:5.2f}%   completed {completed:5.2f}%   "
          f"false blocks {false_blocks:5.2f}%   refreshes {refreshes:6.2f}%   "
          f"latency {latency:.2f}s")


def main():
    random.seed(SEED)
    all_results = {}
    for name, strategy, max_age in STRATEGIES:
        all_results[name] = new_results()

    for run in range(RUNS):
        server = make_server()
        checks = make_checks(server)
        requests = make_requests()
        for name, strategy, max_age in STRATEGIES:
            run_simulation(strategy, max_age, server, checks, requests,
                           all_results[name])

    for name in all_results:
        print_results(name, all_results[name])


if __name__ == "__main__":
    main()
