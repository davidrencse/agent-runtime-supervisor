def decide(observed_idle, age, max_age):
    if observed_idle is None:
        return "REFRESH"

    if age > max_age:
        return "REFRESH"

    if observed_idle:
        return "ALLOW"

    return "BLOCK"


def adaptive_threshold(changes, comparisons):
    if comparisons == 0:
        return 5

    frequency = changes / comparisons

    if frequency > 0.30:
        return 3

    if frequency >= 0.10:
        return 10

    return 20
