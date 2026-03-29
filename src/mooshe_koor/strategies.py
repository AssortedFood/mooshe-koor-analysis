"""Concrete strategy implementations.

Strategies come in two flavours:

  Base strategies:  Make slap decisions from scratch.
      ReactiveStrategy, PairMemoryStrategy, RiskSlapStrategy

  Modifiers:  Wrap another strategy and adjust its decisions.
      PileConcessionModifier, ConditionalRiskModifier, FastPlacementModifier

Modifiers compose: you can stack them via CompositeStrategy.
"""

from __future__ import annotations

from typing import Any

from .types import Card, CHALLENGE_CARDS
from .player import (
    EventKind, GameEvent, Memory, Observation, SlapDecision, Strategy,
)


# ===========================================================================
# Base strategies
# ===========================================================================

class PairMemoryStrategy(Strategy):
    """Remembers adjacent same-rank number cards from collected piles.

    Predicts same-player doubles during challenge responses.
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
        if len(pile) < 2 or pile[-1].rank != pile[-2].rank:
            return SlapDecision(attempt=False, predicted=False)

        if last_actors[0] != last_actors[1]:
            return SlapDecision(attempt=True, predicted=False)

        double_rank = pile[-1].rank
        double_player = last_actors[0]

        predicted = any(
            obs.player == double_player and obs.ranks[0] == double_rank
            for obs in memory.observations
        )

        return SlapDecision(attempt=True, predicted=predicted)


class RiskSlapStrategy(Strategy):
    """Anticipatory slapper — pre-commits after face cards for primed reaction.

    Parameters:
        anticipate_after: "all" = J/Q/K/A, "high" = K/A only
        false_slap_rate: chance of accidentally slapping on non-doubles
            when in anticipatory state (0.0-1.0)
    """

    def __init__(self, anticipate_after: str = "all", false_slap_rate: float = 0.05):
        self._anticipate_after = anticipate_after
        self._false_slap_rate = false_slap_rate

        if anticipate_after == "all":
            self._trigger_ranks = frozenset(CHALLENGE_CARDS.keys())
        elif anticipate_after == "high":
            self._trigger_ranks = frozenset(["K", "A"])
        else:
            raise ValueError(f"Unknown anticipate_after: {anticipate_after!r}")

    @property
    def name(self) -> str:
        return "risk_slap"

    @property
    def params(self) -> dict[str, Any]:
        return {
            "anticipate_after": self._anticipate_after,
            "false_slap_rate": self._false_slap_rate,
        }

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
        if len(pile) < 2:
            return SlapDecision(attempt=False, predicted=False)

        is_double = pile[-1].rank == pile[-2].rank
        was_anticipating = pile[-2].rank in self._trigger_ranks

        if is_double:
            return SlapDecision(attempt=True, predicted=was_anticipating)

        if was_anticipating and self._false_slap_rate > 0:
            h = hash(pile) & 0xFFFF
            if (h / 0xFFFF) < self._false_slap_rate:
                return SlapDecision(attempt=True, predicted=False)

        return SlapDecision(attempt=False, predicted=False)


# ===========================================================================
# Modifiers — wrap an inner strategy and adjust its decisions
# ===========================================================================

class PileConcessionModifier(Strategy):
    """Vetoes slaps on piles with low face-card density.

    Lets the opponent win junk piles, polluting their deck with filler
    and preserving your face-card density for challenge survival.

    Parameters:
        inner: the base strategy to wrap
        min_face_ratio: minimum ratio of face cards in the pile to bother
            slapping (0.0 = slap everything, 0.5 = need half face cards)
        min_pile: don't concede piles smaller than this (small piles
            aren't worth the analysis)
    """

    def __init__(self, inner: Strategy, min_face_ratio: float = 0.2, min_pile: int = 6):
        self._inner = inner
        self._min_face_ratio = min_face_ratio
        self._min_pile = min_pile

    @property
    def name(self) -> str:
        return f"concede+{self._inner.name}"

    @property
    def params(self) -> dict[str, Any]:
        return {
            "min_face_ratio": self._min_face_ratio,
            "min_pile": self._min_pile,
            "inner": self._inner.params,
        }

    def create_memory(self) -> Memory:
        return self._inner.create_memory()

    def observe(self, event: GameEvent, memory: Memory) -> Memory:
        return self._inner.observe(event, memory)

    def should_slap(
        self,
        pile: tuple[Card, ...],
        memory: Memory,
        last_actors: tuple[int, int],
    ) -> SlapDecision:
        decision = self._inner.should_slap(pile, memory, last_actors)

        if not decision.attempt:
            return decision

        # Only apply concession logic on large-enough piles
        if len(pile) < self._min_pile:
            return decision

        # Count face cards in the pile
        face_count = sum(1 for c in pile if c.rank in CHALLENGE_CARDS)
        face_ratio = face_count / len(pile)

        if face_ratio < self._min_face_ratio:
            # Junk pile — let the opponent have it
            return SlapDecision(attempt=False, predicted=False)

        return decision


class ConditionalRiskModifier(Strategy):
    """Adds anticipatory priming only when game conditions are favourable.

    Wraps any strategy and upgrades its slap decisions to predicted=True
    (primed reaction) when conditions are met and the previous card was
    a face card.

    Parameters:
        inner: the base strategy to wrap
        min_pile: only prime on piles at least this large
        min_card_lead: only prime when you have at least this many more
            cards than the opponent (0 = always, negative = even when behind)
        anticipate_after: "all" = J/Q/K/A, "high" = K/A only
    """

    def __init__(
        self,
        inner: Strategy,
        min_pile: int = 6,
        min_card_lead: int = 0,
        anticipate_after: str = "all",
    ):
        self._inner = inner
        self._min_pile = min_pile
        self._min_card_lead = min_card_lead

        if anticipate_after == "all":
            self._trigger_ranks = frozenset(CHALLENGE_CARDS.keys())
        elif anticipate_after == "high":
            self._trigger_ranks = frozenset(["K", "A"])
        else:
            raise ValueError(f"Unknown anticipate_after: {anticipate_after!r}")

        self._anticipate_after = anticipate_after

    @property
    def name(self) -> str:
        return f"cond_risk+{self._inner.name}"

    @property
    def params(self) -> dict[str, Any]:
        return {
            "min_pile": self._min_pile,
            "min_card_lead": self._min_card_lead,
            "anticipate_after": self._anticipate_after,
            "inner": self._inner.params,
        }

    def create_memory(self) -> Memory:
        return self._inner.create_memory()

    def observe(self, event: GameEvent, memory: Memory) -> Memory:
        return self._inner.observe(event, memory)

    def should_slap(
        self,
        pile: tuple[Card, ...],
        memory: Memory,
        last_actors: tuple[int, int],
    ) -> SlapDecision:
        decision = self._inner.should_slap(pile, memory, last_actors)

        if len(pile) < 2:
            return decision

        # If already predicted or not attempting, pass through
        if not decision.attempt or decision.predicted:
            return decision

        is_double = pile[-1].rank == pile[-2].rank
        if not is_double:
            return decision

        # Upgrade to primed if conditions are met
        was_anticipating = pile[-2].rank in self._trigger_ranks
        if not was_anticipating:
            return decision

        pile_big_enough = len(pile) >= self._min_pile

        if pile_big_enough:
            return SlapDecision(attempt=True, predicted=True)

        return decision


class FastPlacementModifier(Strategy):
    """Models a player who places cards quickly, reducing opponent reaction window.

    In real play, fast card placement means the opponent has less time to
    recognise and react to slap opportunities. This is modelled as a
    penalty added to the opponent's reaction time.

    The engine reads player.placement_delay_ms and adds it to the
    opponent's reaction roll. This modifier sets that value.

    Parameters:
        inner: the base strategy to wrap
        placement_delay_ms: how many ms of delay this player's fast
            placement imposes on the opponent (default 50). Higher =
            faster placement = more opponent penalty.
    """

    def __init__(self, inner: Strategy, placement_delay_ms: float = 50.0):
        self._inner = inner
        self._placement_delay_ms = placement_delay_ms

    @property
    def name(self) -> str:
        return f"fast+{self._inner.name}"

    @property
    def params(self) -> dict[str, Any]:
        return {
            "placement_delay_ms": self._placement_delay_ms,
            "inner": self._inner.params,
        }

    @property
    def placement_delay_ms(self) -> float:
        return self._placement_delay_ms

    def create_memory(self) -> Memory:
        return self._inner.create_memory()

    def observe(self, event: GameEvent, memory: Memory) -> Memory:
        return self._inner.observe(event, memory)

    def should_slap(
        self,
        pile: tuple[Card, ...],
        memory: Memory,
        last_actors: tuple[int, int],
    ) -> SlapDecision:
        return self._inner.should_slap(pile, memory, last_actors)


# ===========================================================================
# Strategy registry
# ===========================================================================

def parse_strategy(spec: str) -> Strategy:
    """Parse a strategy spec string.

    Base strategies:
        "reactive"
        "pair_memory:capacity=10"
        "risk_slap:anticipate_after=all,false_slap_rate=0.05"

    Modifiers are prefixed with + and wrap the base:
        "+concede:min_face_ratio=0.2,min_pile=6 risk_slap"
        "+cond_risk:min_pile=6 pair_memory:capacity=10"
        "+fast:placement_delay_ms=50 reactive"

    Multiple modifiers chain (leftmost is outermost):
        "+concede:min_face_ratio=0.2 +cond_risk:min_pile=6 pair_memory"
    """
    from .player import ReactiveStrategy

    parts = spec.strip().split()

    # Parse modifiers (prefixed with +) and the base strategy (last part)
    modifier_specs: list[str] = []
    base_spec = ""
    for part in parts:
        if part.startswith("+"):
            modifier_specs.append(part[1:])  # strip the +
        else:
            base_spec = part

    if not base_spec:
        raise ValueError(f"No base strategy found in: {spec!r}")

    # Parse base strategy
    strategy = _parse_base(base_spec)

    # Apply modifiers inside-out (last modifier spec wraps first)
    for mod_spec in reversed(modifier_specs):
        strategy = _parse_modifier(mod_spec, strategy)

    return strategy


def _parse_kv(spec: str) -> tuple[str, dict[str, str]]:
    """Split 'name:k=v,k=v' into (name, {k: v})."""
    if ":" in spec:
        name, params_str = spec.split(":", 1)
        raw = {}
        for kv in params_str.split(","):
            k, v = kv.split("=", 1)
            raw[k.strip()] = v.strip()
    else:
        name = spec.strip()
        raw = {}
    return name, raw


def _parse_base(spec: str) -> Strategy:
    from .player import ReactiveStrategy

    name, raw = _parse_kv(spec)

    if name == "reactive":
        return ReactiveStrategy()

    if name == "pair_memory":
        capacity = int(raw.get("capacity", "10"))
        skip_specials = raw.get("skip_specials", "true").lower() == "true"
        return PairMemoryStrategy(capacity=capacity, skip_specials=skip_specials)

    if name == "risk_slap":
        anticipate_after = raw.get("anticipate_after", "all")
        false_slap_rate = float(raw.get("false_slap_rate", "0.05"))
        return RiskSlapStrategy(
            anticipate_after=anticipate_after,
            false_slap_rate=false_slap_rate,
        )

    raise ValueError(f"Unknown base strategy: {name!r}")


def _parse_modifier(spec: str, inner: Strategy) -> Strategy:
    name, raw = _parse_kv(spec)

    if name == "concede":
        min_face_ratio = float(raw.get("min_face_ratio", "0.2"))
        min_pile = int(raw.get("min_pile", "6"))
        return PileConcessionModifier(inner, min_face_ratio=min_face_ratio, min_pile=min_pile)

    if name == "cond_risk":
        min_pile = int(raw.get("min_pile", "6"))
        min_card_lead = int(raw.get("min_card_lead", "0"))
        anticipate_after = raw.get("anticipate_after", "all")
        return ConditionalRiskModifier(
            inner, min_pile=min_pile, min_card_lead=min_card_lead,
            anticipate_after=anticipate_after,
        )

    if name == "fast":
        placement_delay_ms = float(raw.get("placement_delay_ms", "50"))
        return FastPlacementModifier(inner, placement_delay_ms=placement_delay_ms)

    raise ValueError(f"Unknown modifier: {name!r}")
