"""Player, memory, and strategy abstractions.

Memory model:
    - An Observation is a sequence of card ranks seen entering a player's deck.
    - Observation.size = number of ranks in it.
    - Memory has a fixed capacity measured in total rank slots.
    - Strategy decides what to observe and what to evict when full.

When memory pays off:
    - A double appears on the pile.
    - The engine calls should_slap().
    - If the strategy finds an observation that predicted this double,
      it returns SlapDecision(predicted=True).
    - The engine uses the primed reaction range (10-50ms) instead of
      the normal range (200-300ms). With equal normal ranges, a
      predicted slap is essentially a guaranteed win.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any

from .engine import Card


# ---------------------------------------------------------------------------
# Game events
# ---------------------------------------------------------------------------

class EventKind(Enum):
    GAME_START = auto()
    CARD_PLAYED = auto()
    SLAP = auto()
    CHALLENGE_WON = auto()
    PILE_COLLECTED = auto()


@dataclass(frozen=True)
class GameEvent:
    kind: EventKind
    actor: int                            # 1 or 2 (0 for GAME_START)
    turn: int = 0                         # monotonic card-play counter
    card: Card | None = None
    pile: tuple[Card, ...] = ()
    pile_size: int = 0
    deck_sizes: tuple[int, int] = (0, 0)


# ---------------------------------------------------------------------------
# Observation — one thing a player is remembering
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Observation:
    player: int                # whose deck these ranks are in
    ranks: tuple[str, ...]     # card ranks in deck order
    turn: int                  # game turn when this was observed

    @property
    def size(self) -> int:
        return len(self.ranks)


# ---------------------------------------------------------------------------
# Memory — immutable, fixed-capacity buffer of observations
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Memory:
    capacity: int
    observations: tuple[Observation, ...] = ()

    @property
    def used(self) -> int:
        return sum(o.size for o in self.observations)

    @property
    def remaining(self) -> int:
        return self.capacity - self.used

    def add(self, obs: Observation) -> Memory:
        """Return new Memory with obs appended. Raises if it won't fit."""
        if obs.size > self.remaining:
            raise ValueError(
                f"Observation size {obs.size} exceeds remaining capacity {self.remaining}"
            )
        return Memory(self.capacity, self.observations + (obs,))

    def drop_oldest(self) -> Memory:
        """Return new Memory with the oldest observation removed."""
        if not self.observations:
            return self
        return Memory(self.capacity, self.observations[1:])

    def drop(self, index: int) -> Memory:
        """Return new Memory with the observation at index removed."""
        obs = list(self.observations)
        obs.pop(index)
        return Memory(self.capacity, tuple(obs))


# ---------------------------------------------------------------------------
# Slap decision
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SlapDecision:
    attempt: bool
    predicted: bool


# ---------------------------------------------------------------------------
# Strategy
# ---------------------------------------------------------------------------

class Strategy(ABC):

    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def params(self) -> dict[str, Any]: ...

    @abstractmethod
    def create_memory(self) -> Memory: ...

    @abstractmethod
    def observe(self, event: GameEvent, memory: Memory) -> Memory: ...

    @abstractmethod
    def should_slap(
        self,
        pile: tuple[Card, ...],
        memory: Memory,
        last_actors: tuple[int, int],
    ) -> SlapDecision:
        """Decide whether to slap.

        last_actors: (actor of pile[-2], actor of pile[-1]) — who played
        the two cards forming the double. Same-player doubles (from challenge
        responses) are the only ones predictable from deck-adjacency observations.
        """
        ...


# ---------------------------------------------------------------------------
# Player
# ---------------------------------------------------------------------------

@dataclass
class Player:
    deck: deque[Card]
    reaction_range: tuple[float, float]
    strategy: Strategy
    memory: Memory

    @staticmethod
    def create(
        deck: deque[Card],
        reaction_range: tuple[float, float],
        strategy: Strategy,
    ) -> Player:
        return Player(
            deck=deck,
            reaction_range=reaction_range,
            strategy=strategy,
            memory=strategy.create_memory(),
        )

    def observe(self, event: GameEvent) -> None:
        self.memory = self.strategy.observe(event, self.memory)

    def should_slap(self, pile: tuple[Card, ...], last_actors: tuple[int, int]) -> SlapDecision:
        return self.strategy.should_slap(pile, self.memory, last_actors)


# ---------------------------------------------------------------------------
# AlwaysSlapStrategy — baseline: zero memory, always attempts, never predicts
# ---------------------------------------------------------------------------

class AlwaysSlapStrategy(Strategy):

    @property
    def name(self) -> str:
        return "always_slap"

    @property
    def params(self) -> dict[str, Any]:
        return {}

    def create_memory(self) -> Memory:
        return Memory(capacity=0)

    def observe(self, event: GameEvent, memory: Memory) -> Memory:
        return memory

    def should_slap(
        self,
        pile: tuple[Card, ...],
        memory: Memory,
        last_actors: tuple[int, int],
    ) -> SlapDecision:
        return SlapDecision(attempt=True, predicted=False)
