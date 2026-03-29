"""CLI entry point for running simulations."""

import argparse
from pathlib import Path

from .db import save_run, list_runs, DEFAULT_DB
from .sim import run_batch, summarise, results_to_csv
from .strategies import parse_strategy


def parse_reaction(s: str) -> tuple[float, float]:
    lo, hi = s.split(",")
    return (float(lo), float(hi))


def cmd_run(args):
    p1_strat = parse_strategy(args.p1_strategy)
    p2_strat = parse_strategy(args.p2_strategy)

    print(f"Running {args.num_games} games...")
    print(f"  P1: {p1_strat.name} {p1_strat.params}")
    print(f"  P2: {p2_strat.name} {p2_strat.params}")
    print(f"  Reaction: {args.p1_reaction[0]}-{args.p1_reaction[1]} ms (both)")
    print(f"  Primed:   {args.primed_reaction[0]}-{args.primed_reaction[1]} ms")
    print(f"  Max turns: {args.max_turns}")
    print()

    run_config, results = run_batch(
        num_games=args.num_games,
        p1_reaction_range=args.p1_reaction,
        p2_reaction_range=args.p2_reaction,
        p1_strategy=p1_strat,
        p2_strategy=p2_strat,
        max_turns=args.max_turns,
        primed_reaction_range=args.primed_reaction,
        seed=args.seed,
    )
    summary = summarise(results)

    print("=== Results ===")
    print(f"  P1 wins: {summary['p1_wins']} ({summary['p1_win_pct']:.1f}%)")
    print(f"  P2 wins: {summary['p2_wins']} ({summary['p2_win_pct']:.1f}%)")
    print(f"  Draws:   {summary['draws']} ({summary['draw_pct']:.1f}%)")
    print(f"  Avg turns (finished): {summary['avg_turns_finished']}")
    print()
    print("=== Pile wins ===")
    print(f"  Avg slaps won      - P1: {summary['avg_slaps_p1']}  P2: {summary['avg_slaps_p2']}")
    print(f"  Avg predicted slaps - P1: {summary['avg_predicted_slaps_p1']}  P2: {summary['avg_predicted_slaps_p2']}")
    print(f"  Avg false slaps    - P1: {summary['avg_false_slaps_p1']}  P2: {summary['avg_false_slaps_p2']}")
    print(f"  Avg challenges won - P1: {summary['avg_challenges_p1']}  P2: {summary['avg_challenges_p2']}")
    print()
    print("=== Initial specials ===")
    print(f"  Avg P1: {summary['avg_initial_specials_p1']}  Avg P2: {summary['avg_initial_specials_p2']}")

    if args.csv:
        with open(args.csv, "w") as f:
            f.write(results_to_csv(results))
        print(f"\nCSV written to {args.csv}")

    db_path = Path(args.db)
    run_id = save_run(run_config, results, summary, path=db_path)
    print(f"\nSaved to DB as run #{run_id} ({db_path})")


def cmd_runs(args):
    runs = list_runs(path=Path(args.db))
    if not runs:
        print("No runs yet.")
        return
    print(f"{'ID':>4}  {'Games':>6}  {'P1 strat':<16} {'P2 strat':<16} {'P1W':>5} {'P2W':>5} {'Draw':>5}  {'Avg turns':>9}  Created")
    print("-" * 100)
    for r in runs:
        print(
            f"{r['id']:>4}  {r['num_games']:>6}  "
            f"{r['p1_strategy']:<16} {r['p2_strategy']:<16} "
            f"{r['p1_wins']:>5} {r['p2_wins']:>5} {r['draws']:>5}  "
            f"{r['avg_turns']:>9.1f}  {r['created_at'][:19]}"
        )


def main():
    parser = argparse.ArgumentParser(description="Egyptian Rat Screw Simulator")
    parser.add_argument("--db", type=str, default=str(DEFAULT_DB),
                        help=f"Path to SQLite DB (default: {DEFAULT_DB})")
    sub = parser.add_subparsers(dest="command")

    # run
    p_run = sub.add_parser("run", help="Run a simulation batch")
    p_run.add_argument("-n", "--num-games", type=int, default=1000)
    p_run.add_argument("--p1-reaction", type=parse_reaction, default="200,300")
    p_run.add_argument("--p2-reaction", type=parse_reaction, default="200,300")
    p_run.add_argument("--primed-reaction", type=parse_reaction, default="10,50")
    p_run.add_argument("--max-turns", type=int, default=10_000)
    p_run.add_argument("--seed", type=int, default=None)
    p_run.add_argument("--p1-strategy", type=str, default="reactive",
                        help="P1 strategy spec (default: reactive)")
    p_run.add_argument("--p2-strategy", type=str, default="reactive",
                        help="P2 strategy spec (default: reactive)")
    p_run.add_argument("--csv", type=str, default=None)

    # runs (list)
    p_runs = sub.add_parser("runs", help="List all saved runs")

    args = parser.parse_args()

    if args.command == "run":
        cmd_run(args)
    elif args.command == "runs":
        cmd_runs(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
