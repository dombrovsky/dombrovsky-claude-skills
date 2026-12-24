"""Cron schedule helpers."""


def parse_field(text, low, high):
    """Parse one cron field. Only '*' and a single number are supported today."""
    if text == "*":
        return set(range(low, high + 1))
    return {int(text)}
