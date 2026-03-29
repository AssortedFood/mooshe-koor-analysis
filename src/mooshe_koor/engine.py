"""Egyptian Rat Screw game engine."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .player import Player, SlapDecision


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
    challenges_won_p1: int = 0
    challenges_won_p2: int = 0
    p1_initial_specials: int = 0
    p2_initial_specials: int = 0


def make_deck() -> list[Card]:
    return [Card(rank, suit) for suit in SUITS for rank in RANKS]


def deal(deck: list[Card]) -> tuple[deque[Card], deque[Card]]:
    shuffled = deck[:]
    random.shuffle(shuffled)
    mid = len(shuffled) // 2
    return deque(shuffled[:mid]), deque(shuffled[mid:])


def _deck_sizes(p1: Player, p2: Player) -> tuple[int, int]:
    return (len(p1.deck), len(p2.deck))


def _emit(p1: Player, p2: Player, event) -> None:
    p1.observe(event)
    p2.observe(event)


def _reaction_time(
    player: Player,
    decision: SlapDecision,
    config: GameConfig,
    rng: random.Random,
) -> float:
    """Roll a reaction time for a slap attempt.

    THIS IS THE ONLY PLACE MEMORY AFFECTS GAME STATE.

    If the strategy predicted the double (decision.predicted=True), the player
    uses primed_reaction_range (default 10-50ms) instead of their normal range
    (default 200-300ms). With equal normal ranges, a predicted slap is
    essentially a guaranteed win of that pile.
    """
    if decision.predicted:
        return rng.uniform(*config.primed_reaction_range)
    return rng.uniform(*player.reaction_range)


def _resolve_slap(
    p1: Player, p2: Player, pile: list[Card],
    pile_actors: list[int],
    config: GameConfig, rng: random.Random,
) -> tuple[int, bool, bool]:
    """Both players decide. Returns (winner: 0/1/2, p1_predicted, p2_predicted)."""
    from .player import GameEvent, EventKind

    pile_tuple = tuple(pile)
    last_actors = (pile_actors[-2], pile_actors[-1])
    d1 = p1.should_slap(pile_tuple, last_actors)
    d2 = p2.should_slap(pile_tuple, last_actors)

    if d1.attempt and d2.attempt:
        t1 = _reaction_time(p1, d1, config, rng)
        t2 = _reaction_time(p2, d2, config, rng)
        if t1 == t2:
            winner = rng.choice([1, 2])
        else:
            winner = 1 if t1 < t2 else 2
        return winner, d1.predicted, d2.predicted
    elif d1.attempt:
        return 1, d1.predicted, d2.predicted
    elif d2.attempt:
        return 2, d1.predicted, d2.predicted
    else:
        return 0, d1.predicted, d2.predicted


def _collect_pile(player: Player, pile: list[Card]) -> None:
    player.deck.extend(pile)


def play_game(p1: Player, p2: Player, config: GameConfig) -> GameStats:
    from .player import GameEvent, EventKind

    rng = random.Random(config.seed)
    if config.seed is not None:
        random.seed(config.seed)

    stats = GameStats()
    stats.p1_initial_specials = sum(1 for c in p1.deck if c.is_special())
    stats.p2_initial_specials = sum(1 for c in p2.deck if c.is_special())

    players = {1: p1, 2: p2}

    _emit(p1, p2, GameEvent(
        kind=EventKind.GAME_START,
        actor=0,
        turn=0,
        deck_sizes=_deck_sizes(p1, p2),
    ))

    pile: list[Card] = []
    pile_actors: list[int] = []  # who played each card in pile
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
            kind=EventKind.CARD_PLAYED,
            actor=turn,
            turn=stats.turns,
            card=card,
            deck_sizes=_deck_sizes(p1, p2),
        ))

        # Doubles — slap opportunity
        if len(pile) >= 2 and pile[-1].rank == pile[-2].rank:
            slap_winner, p1_pred, p2_pred = _resolve_slap(
                p1, p2, pile, pile_actors, config, rng,
            )

            if slap_winner == 0:
                turn = other_turn
                continue

            if slap_winner == 1:
                stats.slaps_won_p1 += 1
                if p1_pred:
                    stats.predicted_slaps_p1 += 1
            else:
                stats.slaps_won_p2 += 1
                if p2_pred:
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

            pile = []
            pile_actors = []
            turn = slap_winner
            continue

        # Special card challenge
        if card.is_special():
            challenger = turn
            required = card.challenge_count()
            responder = 3 - challenger

            challenge_resolved = False
            while not challenge_resolved:
                responder_player = players[responder]

                for i in range(required):
                    if not responder_player.deck:
                        stats.winner = Winner(challenger)
                        return stats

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

                    # Doubles during challenge
                    if len(pile) >= 2 and pile[-1].rank == pile[-2].rank:
                        slap_winner, p1_pred, p2_pred = _resolve_slap(
                            p1, p2, pile, pile_actors, config, rng,
                        )

                        if slap_winner == 0:
                            if resp_card.is_special():
                                challenger, responder = responder, challenger
                                required = resp_card.challenge_count()
                                break
                            continue

                        if slap_winner == 1:
                            stats.slaps_won_p1 += 1
                            if p1_pred:
                                stats.predicted_slaps_p1 += 1
                        else:
                            stats.slaps_won_p2 += 1
                            if p2_pred:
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

                        pile = []
                        pile_actors = []
                        turn = slap_winner
                        challenge_resolved = True
                        break

                    if resp_card.is_special():
                        challenger, responder = responder, challenger
                        required = resp_card.challenge_count()
                        break
                else:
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

                    pile = []
                    pile_actors = []
                    turn = challenger
                    challenge_resolved = True

            continue

        turn = other_turn

    stats.winner = Winner.DRAW
    return stats
