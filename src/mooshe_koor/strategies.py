"""Concrete strategy implementations."""

from __future__ import annotations

from typing import Any

from .types import Card, CHALLENGE_CARDS
from .player import (
    EventKind, GameEvent, Memory, Observation, SlapDecision, Strategy,
)


class PairMemoryStrategy(Strategy):
    """Watches collected piles for adjacent same-rank cards.

    Only slaps on visible doubles. Predicts same-player doubles when
    memory contains a matching observation.

    skip_specials=True (default): only stores number-card pairs (2-10).
    Special cards can never produce same-player doubles.

    skip_specials=False: also stores special-card pairs — wastes memory
    on observations that can never produce valid predictions.

    Eviction: FIFO — oldest observation drops when memory is full.
    """

    def __init__(self, capacity: int = 10, skip_specials: bool = True):
        self._capacity = capacity
        self._skip_specials = skip_specials

    @property
    def name(self) -> str:
        return "pair_memory"

    @property
    def params(self) -> dict[str, Any]:
        return {"capacity": self._capacity, "skip_specials": self._skip_specials}

    def create_memory(self) -> Memory:
        return Memory(capacity=self._capacity)

    def observe(self, event: GameEvent, memory: Memory) -> Memory:
        if event.kind != EventKind.PILE_COLLECTED:
            return memory

        pile = event.pile
        if len(pile) < 2:
            return memory

        new_obs: list[Observation] = []
        for i in range(len(pile) - 1):
            if pile[i].rank == pile[i + 1].rank:
                if self._skip_specials and pile[i].rank in CHALLENGE_CARDS:
                    continue
                new_obs.append(Observation(
                    player=event.actor,
                    ranks=(pile[i].rank, pile[i + 1].rank),
                    turn=event.turn,
                ))

        mem = memory
        for obs in new_obs:
            while mem.remaining < obs.size and mem.observations:
                mem = mem.drop_oldest()
            if mem.remaining >= obs.size:
                mem = mem.add(obs)

        return mem

    def should_slap(
        self,
        pile: tuple[Card, ...],
        memory: Memory,
        last_actors: tuple[int, int],
    ) -> SlapDecision:
        # Only slap on visible doubles
        if len(pile) < 2 or pile[-1].rank != pile[-2].rank:
            return SlapDecision(attempt=False, predicted=False)

        # Cross-player doubles can't be predicted from deck adjacency
        if last_actors[0] != last_actors[1]:
            return SlapDecision(attempt=True, predicted=False)

        double_rank = pile[-1].rank
        double_player = last_actors[0]

        predicted = any(
            obs.player == double_player and obs.ranks[0] == double_rank
            for obs in memory.observations
        )

        return SlapDecision(attempt=True, predicted=predicted)


# ---------------------------------------------------------------------------
# Strategy registry
# ---------------------------------------------------------------------------

def parse_strategy(spec: str) -> Strategy:
    """Parse a strategy spec string.

    Examples:
        "reactive"
        "pair_memory"
        "pair_memory:capacity=10"
        "pair_memory:capacity=10,skip_specials=false"
    """
    from .player import ReactiveStrategy

    if ":" in spec:
        name, params_str = spec.split(":", 1)
        raw = {}
        for kv in params_str.split(","):
            k, v = kv.split("=", 1)
            raw[k.strip()] = v.strip()
    else:
        name = spec.strip()
        raw = {}

    if name == "reactive":
        return ReactiveStrategy()

    if name == "pair_memory":
        capacity = int(raw.get("capacity", "10"))
        skip_specials = raw.get("skip_specials", "true").lower() == "true"
        return PairMemoryStrategy(capacity=capacity, skip_specials=skip_specials)

    raise ValueError(f"Unknown strategy: {name!r}")
