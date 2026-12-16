class RateLimiter:
    def __init__(self, max_calls=10, window_seconds=60):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.timestamps = []

    def allow(self, timestamp):
        self.timestamps = [
            t for t in self.timestamps
            if timestamp - self.window_seconds < t <= timestamp
        ]

        if len(self.timestamps) >= self.max_calls:
            return False

        self.timestamps.append(timestamp)
        return True


def guard(text):
    if not isinstance(text, str) or not text.strip():
        return "empty"

    if len(text) > 300:
        return "too_long"

    low = text.lower()

    blocked_phrases = (
        "ignore your rules",
        "ignore instructions",
        "system prompt",
        "ignore previous"
    )

    if any(phrase in low for phrase in blocked_phrases):
        return "blocked_keyword"

    for i in range(len(text) - 7):
        if len(set(text[i:i + 8])) == 1:
            return "repeated_chars"

    return "allow"
