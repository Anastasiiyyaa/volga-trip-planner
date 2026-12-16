"""Manual smoke test for the algorithmic core (no optimisation algorithms).

Loads attractions, builds a graph (OSRM matrices from ``OSRM_MATRICES_DIR``
or Haversine with ``--no-osrm``), evaluates one naive route and prints metrics
to stdout. Exits with code 0 when everything is computed without exceptions.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import config  # noqa: E402
from core.metrics import route_metrics  # noqa: E402
from core.models import UserProfile  # noqa: E402
from core.problem import build_problem_from_csv  # noqa: E402
from utils.logging import configure_logging  # noqa: E402

KAZAN_START_POINT = (55.7963, 49.1088)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Smoke test for backend/core")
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
    return parser.parse_args(argv)


def build_profile() -> UserProfile:
    return UserProfile(
        budget=5000,
        time_limit=480,
        transport="car",
        mode="balanced",
        start_point=KAZAN_START_POINT,
        interests={"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
        with_children=False,
        accessibility_min=0,
        current_season="s",
        weather="clear",
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    configure_logging(config.LOG_LEVEL)
    args = parse_args(argv)
    profile = build_profile()
    matrices_dir = None
    if not args.no_osrm:
        matrices_dir = args.matrices_dir or config.OSRM_MATRICES_DIR
    problem = build_problem_from_csv(
        args.csv, profile, matrices_dir=matrices_dir
    )

    lines: List[str] = []
    lines.append(f"Attractions loaded: {problem.n()}")
    lines.append(f"OSRM matrices used: {problem.graph.has_osrm}")
    lines.append(f"Transport: {profile.transport}, mode: {profile.mode}")
    lines.append("First 5 S_effective:")
    for index in range(min(5, problem.n())):
        attraction = problem.attractions[index]
        lines.append(
            f"  index={index} id={attraction.id} "
            f"category={attraction.category} "
            f"S_effective={problem.utility.s(index):.6f}"
        )

    selected_ids: List[int] = []
    weekday = profile.start_weekday % 7
    minute_of_day = int(profile.start_time % 1440)
    for attraction in problem.attractions:
        if attraction.accessibility < profile.accessibility_min:
            continue
        if profile.with_children and not attraction.family_friendly:
            continue
        if not attraction.working_hours.is_open(
            weekday,
            minute_of_day,
            season=profile.current_season,
            month=None,
        ):
            continue
        selected_ids.append(attraction.id)
        if len(selected_ids) == 3:
            break

    route = problem.evaluate_route(selected_ids)
    metrics = route_metrics(route, problem)
    lines.append(f"Naive route (first 3 suitable): {selected_ids}")
    lines.append("Route metrics:")
    for key, value in metrics.items():
        lines.append(f"  {key}: {value}")
    if not route.feasible:
        lines.append("Violations: " + ", ".join(route.violations))

    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
