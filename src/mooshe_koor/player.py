"""Player, memory, and strategy abstractions.

Memory model:
    - An Observation is a sequence of card ranks seen entering a player's deck.
    - Observation.size = number of ranks in it.
    - Memory has a fixed capacity measured in total rank slots.
    - Strategy decides what to observe and what to evict when full.

When memory pays off:
    - After every card play, the engine calls should_slap().
    - If the strategy sees a double and finds a matching observation,
      it returns SlapDecision(predicted=True).
    - The engine uses the primed reaction range (10-50ms) instead of
      the normal range (200-300ms). With equal normal ranges, a
      predicted slap is essentially a guaranteed win.

Burn penalty:
    - If a player slaps when there is no valid double, they burn their
      top card to the bottom of the pile. Strategies must check for
      doubles themselves — the engine asks after every card, not just
      on doubles.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any

from .types import Card


# ---------------------------------------------------------------------------
# Game events
# ---------------------------------------------------------------------------

class EventKind(Enum):
    GAME_START = auto()
    CARD_PLAYED = auto()
    SLAP = auto()
    FALSE_SLAP = auto()   # player slapped with no double — burned a card
    CHALLENGE_WON = auto()
    PILE_COLLECTED = auto()


@dataclass(frozen=True)
class GameEvent:
    kind: EventKind
    actor: int                            # 1 or 2 (0 for GAME_START)
    turn: int = 0                         # monotonic card-play counter
    card: Card | None = None              # the card involved (burned card for FALSE_SLAP)
    pile: tuple[Card, ...] = ()
    pile_size: int = 0
    deck_sizes: tuple[int, int] = (0, 0)


# ---------------------------------------------------------------------------
# Observation
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Observation:
    player: int
    ranks: tuple[str, ...]
    turn: int

    @property
    def size(self) -> int:
        return len(self.ranks)


# ---------------------------------------------------------------------------
# Memory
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
        if obs.size > self.remaining:
            raise ValueError(
                f"Observation size {obs.size} exceeds remaining capacity {self.remaining}"
            )
        return Memory(self.capacity, self.observations + (obs,))

    def drop_oldest(self) -> Memory:
        if not self.observations:
            return self
        return Memory(self.capacity, self.observations[1:])

    def drop(self, index: int) -> Memory:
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
        """Called after every card play when pile has >= 2 cards.

        The strategy must check for a valid double itself. If it returns
        attempt=True on a non-double, the player burns their top card
        to the bottom of the pile.

        last_actors: (who played pile[-2], who played pile[-1]).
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
    placement_delay_ms: float = 0.0  # penalty imposed on opponent's reaction

    @staticmethod
    def create(
        deck: deque[Card],
        reaction_range: tuple[float, float],
        strategy: Strategy,
    ) -> Player:
        # Check if the strategy (or a modifier in the chain) sets placement_delay
        delay = 0.0
        s = strategy
        while hasattr(s, 'placement_delay_ms'):
            delay = s.placement_delay_ms
            break
        return Player(
            deck=deck,
            reaction_range=reaction_range,
            strategy=strategy,
            memory=strategy.create_memory(),
            placement_delay_ms=delay,
        )

    def observe(self, event: GameEvent) -> None:
        self.memory = self.strategy.observe(event, self.memory)

    def should_slap(self, pile: tuple[Card, ...], last_actors: tuple[int, int]) -> SlapDecision:
        return self.strategy.should_slap(pile, self.memory, last_actors)


# ---------------------------------------------------------------------------
# ReactiveStrategy — baseline: slaps only on visible doubles, no memory
# ---------------------------------------------------------------------------

class ReactiveStrategy(Strategy):

    @property
    def name(self) -> str:
        return "reactive"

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
        if len(pile) >= 2 and pile[-1].rank == pile[-2].rank:
            return SlapDecision(attempt=True, predicted=False)
        return SlapDecision(attempt=False, predicted=False)
