"""Core types shared across modules."""

from __future__ import annotations

from dataclasses import dataclass


RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
SUITS = ["hearts", "diamonds", "clubs", "spades"]

CHALLENGE_CARDS = {"J": 1, "Q": 2, "K": 3, "A": 4}


@dataclass(frozen=True)
class Card:
    rank: str
    suit: str

    def is_special(self) -> bool:
        return self.rank in CHALLENGE_CARDS

    def challenge_count(self) -> int:
        return CHALLENGE_CARDS.get(self.rank, 0)

    def __repr__(self) -> str:
        return f"{self.rank}{self.suit[0]}"
