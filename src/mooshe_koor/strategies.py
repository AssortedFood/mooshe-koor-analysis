"""Concrete strategy implementations."""

from __future__ import annotations

from typing import Any

from .engine import Card, CHALLENGE_CARDS
from .player import (
    EventKind, GameEvent, Memory, Observation, SlapDecision, Strategy,
)


class PairMemoryStrategy(Strategy):
    """Watches collected piles for adjacent same-rank cards.

    On PILE_COLLECTED: scans the pile for adjacent same-rank pairs and
    stores observations like ("3", "3") for the collecting player.

    skip_specials=True (default): only stores number-card pairs (2-10).
    This is the correct behaviour — special cards can never produce
    same-player doubles because playing a special always redirects the
    challenge to the other player. Storing them wastes memory capacity.

    skip_specials=False: also stores special-card pairs (J/Q/K/A).
    These observations can never produce a valid prediction, but they
    consume memory slots and evict useful observations.

    On should_slap: a prediction only fires when the double came from
    a single player playing consecutive cards (same actor for both cards)
    AND we have an observation of that rank for that player.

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

        # Extract adjacent same-rank pairs of NUMBER cards only.
        # These cards are now sequential in the collector's deck and can
        # produce doubles during challenge responses.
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
        if len(pile) < 2:
            return SlapDecision(attempt=True, predicted=False)

        # Only predict same-player doubles — cross-player doubles
        # can't be predicted from deck-adjacency observations.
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
        "always_slap"
        "pair_memory"
        "pair_memory:capacity=10"
    """
    from .player import AlwaysSlapStrategy

    if ":" in spec:
        name, params_str = spec.split(":", 1)
        raw = {}
        for kv in params_str.split(","):
            k, v = kv.split("=", 1)
            raw[k.strip()] = v.strip()
    else:
        name = spec.strip()
        raw = {}

    if name == "always_slap":
        return AlwaysSlapStrategy()

    if name == "pair_memory":
        capacity = int(raw.get("capacity", "10"))
        skip_specials = raw.get("skip_specials", "true").lower() == "true"
        return PairMemoryStrategy(capacity=capacity, skip_specials=skip_specials)

    raise ValueError(f"Unknown strategy: {name!r}")
