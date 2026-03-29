"""Egyptian Rat Screw game engine."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from enum import Enum
import random

from .types import Card, RANKS, SUITS, CHALLENGE_CARDS
from .player import Player, SlapDecision, GameEvent, EventKind


class Winner(Enum):
    P1 = 1
    P2 = 2
    DRAW = 0


@dataclass
class GameConfig:
    max_turns: int = 10_000
    primed_reaction_range: tuple[float, float] = (10.0, 50.0)
    seed: int | None = None


@dataclass
class GameStats:
    winner: Winner = Winner.DRAW
    turns: int = 0
    slaps_won_p1: int = 0
    slaps_won_p2: int = 0
    predicted_slaps_p1: int = 0
    predicted_slaps_p2: int = 0
    false_slaps_p1: int = 0
    false_slaps_p2: int = 0
    challenges_won_p1: int = 0
    challenges_won_p2: int = 0
    p1_initial_specials: int = 0
    p2_initial_specials: int = 0


# ---------------------------------------------------------------------------
# Deck helpers
# ---------------------------------------------------------------------------

def make_deck() -> list[Card]:
    return [Card(rank, suit) for suit in SUITS for rank in RANKS]


def deal(deck: list[Card], rng: random.Random) -> tuple[deque[Card], deque[Card]]:
    shuffled = deck[:]
    rng.shuffle(shuffled)
    mid = len(shuffled) // 2
    return deque(shuffled[:mid]), deque(shuffled[mid:])


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _deck_sizes(p1: Player, p2: Player) -> tuple[int, int]:
    return (len(p1.deck), len(p2.deck))


def _emit(p1: Player, p2: Player, event: GameEvent) -> None:
    p1.observe(event)
    p2.observe(event)


def _lognormal_reaction(mean: float, spread: float, rng: random.Random) -> float:
    """Sample a log-normal reaction time.

    mean: centre of the distribution (ms).
    spread: half-width that covers ~80% of draws.

    The (mean - spread, mean + spread) range maps to roughly the 10th–90th
    percentile of the underlying log-normal.  This gives "usually near the
    mean, occasionally much slower" which matches real human reaction data.
    """
    lo = max(mean - spread, 1.0)
    hi = mean + spread
    mu = (math.log(lo) + math.log(hi)) / 2
    sigma = (math.log(hi) - math.log(lo)) / (2 * 1.28)  # 1.28 ≈ z for 80%
    return rng.lognormvariate(mu, sigma)


def _reaction_time(
    player: Player,
    decision: SlapDecision,
    config: GameConfig,
    rng: random.Random,
) -> float:
    """Roll a reaction time for a slap attempt.

    THIS IS THE ONLY PLACE MEMORY AFFECTS GAME STATE.

    If the strategy predicted the double (decision.predicted=True), the player
    uses primed_reaction_range instead of their normal range. With equal
    normal ranges, a predicted slap is essentially a guaranteed win.

    Uses log-normal distribution: right-skewed, "usually fast, sometimes slow".
    """
    if decision.predicted:
        lo, hi = config.primed_reaction_range
    else:
        lo, hi = player.reaction_range
    mean = (lo + hi) / 2
    spread = (hi - lo) / 2
    return _lognormal_reaction(mean, spread, rng)


def _burn(
    player: Player, player_id: int,
    p1: Player, p2: Player,
    pile: list[Card], pile_actors: list[int],
    stats: GameStats,
) -> None:
    """Burn penalty: top card from player's deck goes to bottom of pile."""
    if not player.deck:
        return
    card = player.deck.popleft()
    pile.insert(0, card)
    pile_actors.insert(0, player_id)

    if player_id == 1:
        stats.false_slaps_p1 += 1
    else:
        stats.false_slaps_p2 += 1

    _emit(p1, p2, GameEvent(
        kind=EventKind.FALSE_SLAP,
        actor=player_id,
        turn=stats.turns,
        card=card,
        deck_sizes=_deck_sizes(p1, p2),
    ))


def _attempt_slaps(
    p1: Player, p2: Player, players: dict[int, Player],
    pile: list[Card], pile_actors: list[int],
    stats: GameStats, config: GameConfig, rng: random.Random,
) -> int:
    """Ask both players if they want to slap.

    Called after every card play when pile has >= 2 cards.

    If valid double and someone slaps: resolve reaction times, winner
    collects pile. Returns winner (1 or 2).

    If no double and someone slaps: burn for each false slapper.
    Returns 0.

    If nobody slaps: returns 0.
    """
    pile_tuple = tuple(pile)
    last_actors = (pile_actors[-2], pile_actors[-1])
    d1 = p1.should_slap(pile_tuple, last_actors)
    d2 = p2.should_slap(pile_tuple, last_actors)

    if not d1.attempt and not d2.attempt:
        return 0

    is_double = pile[-1].rank == pile[-2].rank

    if not is_double:
        # False slap — burn for each player who attempted
        if d1.attempt:
            _burn(p1, 1, p1, p2, pile, pile_actors, stats)
        if d2.attempt:
            _burn(p2, 2, p1, p2, pile, pile_actors, stats)
        return 0

    # Valid double — resolve reaction times.
    # Fast placement: the player who played the last card imposes a delay
    # on the opponent (they had less time to see the card).
    card_player = last_actors[1]
    if d1.attempt and d2.attempt:
        t1 = _reaction_time(p1, d1, config, rng)
        t2 = _reaction_time(p2, d2, config, rng)
        # Apply placement delay penalty from the card player to the opponent
        if card_player == 1:
            t2 += p1.placement_delay_ms
        else:
            t1 += p2.placement_delay_ms
        if t1 == t2:
            slap_winner = rng.choice([1, 2])
        else:
            slap_winner = 1 if t1 < t2 else 2
    elif d1.attempt:
        slap_winner = 1
    else:
        slap_winner = 2

    # Update stats
    if slap_winner == 1:
        stats.slaps_won_p1 += 1
        if d1.predicted:
            stats.predicted_slaps_p1 += 1
    else:
        stats.slaps_won_p2 += 1
        if d2.predicted:
            stats.predicted_slaps_p2 += 1

    _emit(p1, p2, GameEvent(
        kind=EventKind.SLAP,
        actor=slap_winner,
        turn=stats.turns,
        pile=tuple(pile),
        pile_size=len(pile),
        deck_sizes=_deck_sizes(p1, p2),
    ))

    _collect_pile(players[slap_winner], pile)

    _emit(p1, p2, GameEvent(
        kind=EventKind.PILE_COLLECTED,
        actor=slap_winner,
        turn=stats.turns,
        pile=tuple(pile),
        pile_size=len(pile),
        deck_sizes=_deck_sizes(p1, p2),
    ))

    return slap_winner


def _collect_pile(player: Player, pile: list[Card]) -> None:
    """Move pile to bottom of player's deck in play order."""
    player.deck.extend(pile)


def _run_challenge(
    p1: Player, p2: Player, players: dict[int, Player],
    pile: list[Card], pile_actors: list[int],
    stats: GameStats, config: GameConfig, rng: random.Random,
    challenger: int, required: int,
) -> tuple[list[Card], list[int], int]:
    """Run the challenge sub-loop.

    Returns (pile, pile_actors, next_turn).
    pile/pile_actors will be empty if a slap or challenge-win collected it.
    May set stats.winner if a player runs out of cards.
    """
    responder = 3 - challenger

    while True:
        responder_player = players[responder]

        for _i in range(required):
            if not responder_player.deck:
                stats.winner = Winner(challenger)
                return pile, pile_actors, challenger

            resp_card = responder_player.deck.popleft()
            pile.append(resp_card)
            pile_actors.append(responder)
            stats.turns += 1

            _emit(p1, p2, GameEvent(
                kind=EventKind.CARD_PLAYED,
                actor=responder,
                turn=stats.turns,
                card=resp_card,
                deck_sizes=_deck_sizes(p1, p2),
            ))

            # Slap opportunity after every card
            if len(pile) >= 2:
                slap_winner = _attempt_slaps(
                    p1, p2, players, pile, pile_actors,
                    stats, config, rng,
                )
                if slap_winner != 0:
                    return [], [], slap_winner

            # Special card reverses the challenge
            if resp_card.is_special():
                challenger, responder = responder, challenger
                required = resp_card.challenge_count()
                break
        else:
            # Responder played all required cards without a special
            if challenger == 1:
                stats.challenges_won_p1 += 1
            else:
                stats.challenges_won_p2 += 1

            _emit(p1, p2, GameEvent(
                kind=EventKind.CHALLENGE_WON,
                actor=challenger,
                turn=stats.turns,
                pile=tuple(pile),
                pile_size=len(pile),
                deck_sizes=_deck_sizes(p1, p2),
            ))

            _collect_pile(players[challenger], pile)

            _emit(p1, p2, GameEvent(
                kind=EventKind.PILE_COLLECTED,
                actor=challenger,
                turn=stats.turns,
                pile=tuple(pile),
                pile_size=len(pile),
                deck_sizes=_deck_sizes(p1, p2),
            ))

            return [], [], challenger


# ---------------------------------------------------------------------------
# Main game loop
# ---------------------------------------------------------------------------

def play_game(
    p1: Player, p2: Player, config: GameConfig,
    rng: random.Random | None = None,
) -> GameStats:
    if rng is None:
        rng = random.Random(config.seed)

    stats = GameStats()
    stats.p1_initial_specials = sum(1 for c in p1.deck if c.is_special())
    stats.p2_initial_specials = sum(1 for c in p2.deck if c.is_special())

    players = {1: p1, 2: p2}

    _emit(p1, p2, GameEvent(
        kind=EventKind.GAME_START, actor=0, turn=0,
        deck_sizes=_deck_sizes(p1, p2),
    ))

    pile: list[Card] = []
    pile_actors: list[int] = []
    turn = 1

    for _ in range(config.max_turns):
        stats.turns += 1
        current = players[turn]
        other_turn = 3 - turn

        if not current.deck:
            stats.winner = Winner(other_turn)
            return stats

        card = current.deck.popleft()
        pile.append(card)
        pile_actors.append(turn)

        _emit(p1, p2, GameEvent(
            kind=EventKind.CARD_PLAYED, actor=turn, turn=stats.turns,
            card=card, deck_sizes=_deck_sizes(p1, p2),
        ))

        # Slap opportunity after every card
        if len(pile) >= 2:
            slap_winner = _attempt_slaps(
                p1, p2, players, pile, pile_actors,
                stats, config, rng,
            )
            if slap_winner != 0:
                pile, pile_actors = [], []
                turn = slap_winner
                continue

        # Special card — challenge
        if card.is_special():
            pile, pile_actors, turn = _run_challenge(
                p1, p2, players, pile, pile_actors,
                stats, config, rng,
                challenger=turn,
                required=card.challenge_count(),
            )
            if stats.winner != Winner.DRAW:
                return stats
            continue

        turn = other_turn

    stats.winner = Winner.DRAW
    return stats
