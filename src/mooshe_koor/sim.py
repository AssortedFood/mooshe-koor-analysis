"""Simulation runner — batch games and collect results."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import csv
import io
import random
from typing import Any

from .engine import GameConfig, GameStats, Winner, make_deck, deal, play_game
from .player import Player, Strategy, ReactiveStrategy


@dataclass
class RunConfig:
    """Everything needed to reproduce a run."""
    num_games: int
    max_turns: int
    primed_reaction_range: tuple[float, float]
    p1_reaction_range: tuple[float, float]
    p2_reaction_range: tuple[float, float]
    p1_strategy_name: str
    p1_strategy_params: dict[str, Any]
    p2_strategy_name: str
    p2_strategy_params: dict[str, Any]
    seed: int | None


def run_batch(
    num_games: int,
    p1_reaction_range: tuple[float, float] = (200.0, 300.0),
    p2_reaction_range: tuple[float, float] = (200.0, 300.0),
    p1_strategy: Strategy | None = None,
    p2_strategy: Strategy | None = None,
    max_turns: int = 10_000,
    primed_reaction_range: tuple[float, float] = (10.0, 50.0),
    seed: int | None = None,
) -> tuple[RunConfig, list[GameStats]]:
    p1_strat = p1_strategy or ReactiveStrategy()
    p2_strat = p2_strategy or ReactiveStrategy()

    run_config = RunConfig(
        num_games=num_games,
        max_turns=max_turns,
        primed_reaction_range=primed_reaction_range,
        p1_reaction_range=p1_reaction_range,
        p2_reaction_range=p2_reaction_range,
        p1_strategy_name=p1_strat.name,
        p1_strategy_params=p1_strat.params,
        p2_strategy_name=p2_strat.name,
        p2_strategy_params=p2_strat.params,
        seed=seed,
    )

    results = []
    for i in range(num_games):
        game_seed = (seed + i) if seed is not None else None
        rng = random.Random(game_seed)

        deck = make_deck()
        d1, d2 = deal(deck, rng)

        p1 = Player.create(d1, p1_reaction_range, p1_strat)
        p2 = Player.create(d2, p2_reaction_range, p2_strat)

        config = GameConfig(
            max_turns=max_turns,
            primed_reaction_range=primed_reaction_range,
            seed=game_seed,
        )
        results.append(play_game(p1, p2, config, rng=rng))

    return run_config, results


def summarise(results: list[GameStats]) -> dict[str, Any]:
    total = len(results)
    p1_wins = sum(1 for r in results if r.winner == Winner.P1)
    p2_wins = sum(1 for r in results if r.winner == Winner.P2)
    draws = sum(1 for r in results if r.winner == Winner.DRAW)

    finished = [r for r in results if r.winner != Winner.DRAW]
    avg_turns = sum(r.turns for r in finished) / len(finished) if finished else 0

    avg_slaps_p1 = sum(r.slaps_won_p1 for r in results) / total
    avg_slaps_p2 = sum(r.slaps_won_p2 for r in results) / total
    avg_pred_p1 = sum(r.predicted_slaps_p1 for r in results) / total
    avg_pred_p2 = sum(r.predicted_slaps_p2 for r in results) / total
    avg_false_p1 = sum(r.false_slaps_p1 for r in results) / total
    avg_false_p2 = sum(r.false_slaps_p2 for r in results) / total
    avg_challenges_p1 = sum(r.challenges_won_p1 for r in results) / total
    avg_challenges_p2 = sum(r.challenges_won_p2 for r in results) / total

    avg_specials_p1 = sum(r.p1_initial_specials for r in results) / total
    avg_specials_p2 = sum(r.p2_initial_specials for r in results) / total

    return {
        "total_games": total,
        "p1_wins": p1_wins,
        "p2_wins": p2_wins,
        "draws": draws,
        "p1_win_pct": p1_wins / total * 100,
        "p2_win_pct": p2_wins / total * 100,
        "draw_pct": draws / total * 100,
        "avg_turns_finished": round(avg_turns, 1),
        "avg_slaps_p1": round(avg_slaps_p1, 2),
        "avg_slaps_p2": round(avg_slaps_p2, 2),
        "avg_predicted_slaps_p1": round(avg_pred_p1, 2),
        "avg_predicted_slaps_p2": round(avg_pred_p2, 2),
        "avg_false_slaps_p1": round(avg_false_p1, 2),
        "avg_false_slaps_p2": round(avg_false_p2, 2),
        "avg_challenges_p1": round(avg_challenges_p1, 2),
        "avg_challenges_p2": round(avg_challenges_p2, 2),
        "avg_initial_specials_p1": round(avg_specials_p1, 2),
        "avg_initial_specials_p2": round(avg_specials_p2, 2),
    }


def results_to_csv(results: list[GameStats]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=[
        "winner", "turns", "slaps_won_p1", "slaps_won_p2",
        "predicted_slaps_p1", "predicted_slaps_p2",
        "false_slaps_p1", "false_slaps_p2",
        "challenges_won_p1", "challenges_won_p2",
        "p1_initial_specials", "p2_initial_specials",
    ])
    writer.writeheader()
    for r in results:
        d = asdict(r)
        d["winner"] = r.winner.name
        writer.writerow(d)
    return buf.getvalue()
