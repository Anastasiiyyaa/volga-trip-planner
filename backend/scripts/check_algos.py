"""Demo comparing greedy and random_search on several user profiles.

Loads attractions, builds a Problem per profile (OSRM matrices from
``OSRM_MATRICES_DIR`` or Haversine with ``--no-osrm``), runs both registered
algorithms and prints a summary table, per-profile winners, average fitness
and pairwise Jaccard similarity of the greedy routes.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import config  # noqa: E402
from core.algorithms import get_algorithm  # noqa: E402
from core.models import Solution, UserProfile  # noqa: E402
from core.problem import Problem, build_problem_from_csv  # noqa: E402
from utils.logging import configure_logging  # noqa: E402

KAZAN_START_POINT = (55.7963, 49.1088)


def build_profiles() -> List[Tuple[str, UserProfile]]:
    """Four required profiles plus a short walking profile for diversity."""
    return [
        (
            "balanced_tourist",
            UserProfile(
                budget=5000,
                time_limit=480,
                mode="balanced",
                transport="car",
                start_point=KAZAN_START_POINT,
                interests={
                    "museums": 0.8,
                    "ancient_sites": 0.6,
                    "churches": 0.4,
                },
                with_children=False,
                accessibility_min=0,
                current_season="s",
                weather="clear",
            ),
        ),
        (
            "budget_tourist",
            UserProfile(
                budget=1000,
                time_limit=480,
                mode="budget",
                transport="car",
                start_point=KAZAN_START_POINT,
                interests={"ancient_sites": 0.7, "kurgans": 0.5},
                with_children=False,
                accessibility_min=0,
                current_season="s",
                weather="clear",
            ),
        ),
        (
            "express_tourist",
            UserProfile(
                budget=10000,
                time_limit=240,
                mode="express",
                transport="car",
                start_point=KAZAN_START_POINT,
                interests={"museums": 1.0, "fortresses": 0.8},
                with_children=False,
                accessibility_min=0,
                current_season="s",
                weather="clear",
            ),
        ),
        (
            "rainy_family",
            UserProfile(
                budget=5000,
                time_limit=360,
                mode="balanced",
                transport="car",
                start_point=KAZAN_START_POINT,
                interests={"museums": 1.0, "churches": 0.6},
                with_children=True,
                accessibility_min=1,
                current_season="s",
                weather="rain",
            ),
        ),
        (
            "foot_center",
            UserProfile(
                budget=3000,
                time_limit=180,
                mode="express",
                transport="foot",
                start_point=KAZAN_START_POINT,
                interests={
                    "museums": 0.9,
                    "walking_street": 0.7,
                    "churches": 0.5,
                },
                with_children=False,
                accessibility_min=0,
                current_season="s",
                weather="clear",
            ),
        ),
    ]


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare greedy and random_search across profiles"
    )
    parser.add_argument("--csv", type=Path, default=config.ATTRACTIONS_CSV)
    parser.add_argument(
        "--matrices-dir",
        type=Path,
        default=None,
        help="OSRM matrices directory (default: config.OSRM_MATRICES_DIR)",
    )
    parser.add_argument(
        "--no-osrm",
        action="store_true",
        help="ignore OSRM matrices and use the Haversine fallback",
    )
    parser.add_argument(
        "--k-random",
        type=int,
        default=200,
        help="number of random_search attempts (default: 200)",
    )
    return parser.parse_args(argv)


def format_route_ids(ids: Sequence[int], limit: int = 6) -> str:
    if not ids:
        return "-"
    shown = ",".join(str(value) for value in ids[:limit])
    if len(ids) > limit:
        return f"{shown},...(+{len(ids) - limit})"
    return shown


def jaccard(first: Iterable[int], second: Iterable[int]) -> float:
    set_a: Set[int] = set(first)
    set_b: Set[int] = set(second)
    union = set_a | set_b
    if not union:
        return 1.0
    return len(set_a & set_b) / len(union)


def main(argv: Optional[Sequence[str]] = None) -> int:
    configure_logging(config.LOG_LEVEL)
    args = parse_args(argv)
    profiles = build_profiles()
    matrices_dir = None
    if not args.no_osrm:
        matrices_dir = args.matrices_dir or config.OSRM_MATRICES_DIR

    greedy_cls = get_algorithm("greedy")
    random_cls = get_algorithm("random_search")

    problems: Dict[str, Problem] = {}
    results: Dict[str, Dict[str, Solution]] = {}
    rows: List[Tuple[str, str, Solution]] = []

    for profile_name, profile in profiles:
        problem = build_problem_from_csv(
            args.csv, profile, matrices_dir=matrices_dir
        )
        problems[profile_name] = problem
        profile_results = {
            "greedy": greedy_cls(seed=42).solve(problem),
            "random_search": random_cls(seed=42, k=args.k_random).solve(problem),
        }
        results[profile_name] = profile_results
        for algorithm_name in ("greedy", "random_search"):
            rows.append((profile_name, algorithm_name, profile_results[algorithm_name]))

    has_osrm = problems[profiles[0][0]].graph.has_osrm
    lines: List[str] = []
    lines.append("Algorithm comparison: greedy vs random_search")
    lines.append(
        f"Attractions: {problems[profiles[0][0]].n()} | "
        f"OSRM matrices used: {has_osrm} | random_search k={args.k_random}"
    )
    lines.append("")
    header = (
        f"{'profile':<18} | {'algorithm':<13} | {'n_visited':>9} | "
        f"{'fitness':>10} | {'feasible':<8} | {'time_min':>8} | "
        f"{'cost_rub':>8} | {'distance_km':>11} | {'elapsed_sec':>11} | "
        "route_ids"
    )
    lines.append(header)
    lines.append("-" * len(header))
    for profile_name, algorithm_name, solution in rows:
        route = solution.route
        lines.append(
            f"{profile_name:<18} | {algorithm_name:<13} | "
            f"{len(route.attraction_ids):>9} | {route.fitness:>10.4f} | "
            f"{str(route.feasible):<8} | {route.total_time:>8.1f} | "
            f"{route.total_cost:>8.0f} | {route.total_distance_km:>11.1f} | "
            f"{solution.elapsed_sec:>11.4f} | "
            f"{format_route_ids(route.attraction_ids)}"
        )

    infeasible = [
        (profile_name, algorithm_name, solution.route.violations)
        for profile_name, algorithm_name, solution in rows
        if not solution.route.feasible
    ]
    if infeasible:
        lines.append("")
        lines.append("Non-feasible routes:")
        for profile_name, algorithm_name, violations in infeasible:
            lines.append(
                f"  {profile_name}/{algorithm_name}: {', '.join(violations)}"
            )

    lines.append("")
    lines.append("Per-profile winners (fitness):")
    greedy_sum = 0.0
    random_sum = 0.0
    greedy_wins = 0
    for profile_name, _ in profiles:
        greedy_solution = results[profile_name]["greedy"]
        random_solution = results[profile_name]["random_search"]
        greedy_fit = greedy_solution.fitness
        random_fit = random_solution.fitness
        greedy_sum += greedy_fit
        random_sum += random_fit
        if greedy_fit >= random_fit:
            winner = "greedy"
            greedy_wins += 1
        else:
            winner = "random_search"
        delta = abs(greedy_fit - random_fit)
        lines.append(
            f"  {profile_name}: winner={winner}, delta={delta:.4f} "
            f"(greedy={greedy_fit:.4f}, random_search={random_fit:.4f})"
        )
    profile_count = len(profiles)
    lines.append(
        f"Average fitness: greedy={greedy_sum / profile_count:.4f}, "
        f"random_search={random_sum / profile_count:.4f}; "
        f"greedy wins {greedy_wins}/{profile_count}"
    )

    lines.append("")
    lines.append("Greedy route similarity (Jaccard, pairwise):")
    min_jaccard: Optional[Tuple[float, str, str]] = None
    for i in range(len(profiles)):
        first_name = profiles[i][0]
        first_ids = set(results[first_name]["greedy"].route.attraction_ids)
        for j in range(i + 1, len(profiles)):
            second_name = profiles[j][0]
            second_ids = set(results[second_name]["greedy"].route.attraction_ids)
            score = jaccard(first_ids, second_ids)
            intersection = len(first_ids & second_ids)
            union = len(first_ids | second_ids)
            lines.append(
                f"  {first_name} vs {second_name}: {score:.4f} "
                f"(|A|={len(first_ids)}, |B|={len(second_ids)}, "
                f"|A∩B|={intersection}, |A∪B|={union})"
            )
            if min_jaccard is None or score < min_jaccard[0]:
                min_jaccard = (score, first_name, second_name)
    if min_jaccard is not None:
        lines.append(
            f"Minimum Jaccard: {min_jaccard[0]:.4f} "
            f"({min_jaccard[1]} vs {min_jaccard[2]})"
        )

    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
