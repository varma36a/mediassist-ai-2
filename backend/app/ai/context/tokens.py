"""Token budgeting."""

import math


class TokenManager:
    """Estimates tokens from text length.

    Every model splits text differently, so an exact count needs that model's own
    tokenizer. We assume 3 characters per token. English usually averages nearer 4, so
    this tends to overestimate, which is the safe direction. The API reports the real
    count after each call, so the estimate can be checked.
    """

    CHARS_PER_TOKEN = 3

    def __init__(self, budget: int) -> None:
        self.budget = budget

    def estimate(self, text: str) -> int:
        return math.ceil(len(text) / self.CHARS_PER_TOKEN)

    def fits(self, text: str) -> bool:
        return self.estimate(text) <= self.budget
