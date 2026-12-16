"""CLI tool for building OSRM distance/duration matrices.

The script only talks to an already running OSRM service over HTTP; it never
starts Docker or OSRM itself. OSRM must be launched separately by the user.

Outputs ``distance.npy`` (km), ``duration.npy`` (minutes) and ``meta.json``
into ``OSRM_MATRICES_DIR`` (default ``backend/data/matrices``).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import config  # noqa: E402
from core.data import load_attractions  # noqa: E402
from core.graph import haversine_km  # noqa: E402
from core.models import Attraction  # noqa: E402
from utils.logging import configure_logging  # noqa: E402

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 100
DEFAULT_TIMEOUT = 60.0
OSRM_DRIVING_SPEED_KMH = 60.0
POST_FALLBACK_STATUSES = {400, 404, 405, 411, 501}


class OSRMError(RuntimeError):
    """Raised when the OSRM service cannot provide a table."""


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build OSRM matrices (.npy + meta.json) using a running OSRM server"
    )
    parser.add_argument("--csv", type=Path, default=config.ATTRACTIONS_CSV)
    parser.add_argument("--out-dir", type=Path, default=config.OSRM_MATRICES_DIR)
    parser.add_argument("--osrm-url", default=config.OSRM_URL)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite existing matrices without asking for confirmation",
    )
    return parser.parse_args(argv)


def _log(message: str) -> None:
    logger.info(message)


def _parse_response(response: Any) -> Dict[str, Any]:
    payload = response.read().decode("utf-8")
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise OSRMError(f"OSRM returned invalid JSON: {payload[:200]!r}") from exc
    if data.get("code") != "Ok":
        raise OSRMError(
            f"OSRM returned code={data.get('code')!r}: {data.get('message', '')}"
        )
    return data


def request_json(url: str, timeout: float = DEFAULT_TIMEOUT) -> Dict[str, Any]:
    """Call OSRM with POST and fall back to GET if POST is not accepted."""
    post_request = urllib.request.Request(
        url,
        data=b"",
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(post_request, timeout=timeout) as response:
            return _parse_response(response)
    except urllib.error.HTTPError as exc:
        if exc.code not in POST_FALLBACK_STATUSES:
            body = exc.read().decode("utf-8", errors="replace")[:300]
            raise OSRMError(f"OSRM HTTP {exc.code}: {body}") from exc
        logger.debug("OSRM rejected POST with HTTP %s; retrying with GET", exc.code)
    except urllib.error.URLError as exc:
        base = url.split("/table/", 1)[0]
        raise OSRMError(
            f"OSRM is not reachable at {base}: {exc.reason}. "
            "OSRM must be started separately before running this script."
        ) from exc

    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return _parse_response(response)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        raise OSRMError(f"OSRM HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        base = url.split("/table/", 1)[0]
        raise OSRMError(
            f"OSRM is not reachable at {base}: {exc.reason}. "
            "OSRM must be started separately before running this script."
        ) from exc


def _table_url(
    base_url: str,
    coords: List[str],
    indices: Sequence[int],
    sources: Optional[Sequence[int]] = None,
    destinations: Optional[Sequence[int]] = None,
) -> str:
    coords_part = ";".join(coords[index] for index in indices)
    params = ["annotations=distance,duration"]
    if sources is not None:
        params.append("sources=" + ";".join(str(value) for value in sources))
    if destinations is not None:
        params.append("destinations=" + ";".join(str(value) for value in destinations))
    return (
        f"{base_url}/table/v1/driving/{coords_part}?" + "&".join(params)
    )


def _validate_payload(
    data: Dict[str, Any], rows: int, cols: int, label: str
) -> Tuple[List[List[Any]], List[List[Any]]]:
    distances = data.get("distances")
    durations = data.get("durations")
    if distances is None or durations is None:
        raise OSRMError(f"OSRM response for {label} lacks distances/durations")
    if (
        len(distances) != rows
        or len(durations) != rows
        or any(len(row) != cols for row in distances)
        or any(len(row) != cols for row in durations)
    ):
        raise OSRMError(
            f"OSRM response for {label} has unexpected shape "
            f"({len(distances)}x{len(distances[0]) if distances else 0})"
        )
    return distances, durations


def _convert_pair(
    distance_m: Any,
    duration_s: Any,
    first: Attraction,
    second: Attraction,
) -> Tuple[float, float, bool]:
    """Convert OSRM metres/seconds to km/minutes; fall back to Haversine."""
    if distance_m is None or duration_s is None:
        haversine = haversine_km(first.lat, first.lon, second.lat, second.lon)
        distance_km = (
            haversine if distance_m is None else float(distance_m) / 1000.0
        )
        duration_min = (
            haversine / OSRM_DRIVING_SPEED_KMH * 60.0
            if duration_s is None
            else float(duration_s) / 60.0
        )
        return distance_km, duration_min, True
    return float(distance_m) / 1000.0, float(duration_s) / 60.0, False


def fetch_matrices(
    attractions: List[Attraction],
    osrm_url: str,
    batch_size: int = DEFAULT_BATCH_SIZE,
    timeout: float = DEFAULT_TIMEOUT,
) -> Tuple[List[List[float]], List[List[float]]]:
    """Fetch full distance (km) and duration (minute) matrices from OSRM."""
    n = len(attractions)
    if n == 0:
        raise OSRMError("No valid attractions to build matrices for")
    base_url = osrm_url.rstrip("/")
    coords = [f"{attraction.lon},{attraction.lat}" for attraction in attractions]

    distance_matrix: List[List[float]] = [[0.0] * n for _ in range(n)]
    duration_matrix: List[List[float]] = [[0.0] * n for _ in range(n)]
    null_pairs = 0

    if n <= batch_size:
        url = _table_url(base_url, coords, range(n))
        _log(f"OSRM table request: {n} points")
        data = request_json(url, timeout=timeout)
        distances, durations = _validate_payload(data, n, n, "single request")
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                dist_km, dur_min, used_fallback = _convert_pair(
                    distances[i][j], durations[i][j], attractions[i], attractions[j]
                )
                null_pairs += int(used_fallback)
                distance_matrix[i][j] = dist_km
                duration_matrix[i][j] = dur_min
    else:
        batches = [
            list(range(start, min(start + batch_size, n)))
            for start in range(0, n, batch_size)
        ]
        _log(
            f"OSRM table requests: {n} points in {len(batches)} batch(es) "
            f"of up to {batch_size}"
        )
        for batch_i_index, batch_i in enumerate(batches):
            for batch_j_index, batch_j in enumerate(batches):
                combined = batch_i + batch_j
                sources = list(range(len(batch_i)))
                destinations = list(
                    range(len(batch_i), len(batch_i) + len(batch_j))
                )
                url = _table_url(
                    base_url, coords, combined, sources=sources, destinations=destinations
                )
                _log(
                    f"OSRM batch [{batch_i_index + 1}/{len(batches)}] x "
                    f"[{batch_j_index + 1}/{len(batches)}]: "
                    f"{len(batch_i)}x{len(batch_j)}"
                )
                data = request_json(url, timeout=timeout)
                distances, durations = _validate_payload(
                    data, len(batch_i), len(batch_j), "batch request"
                )
                for source_pos, global_i in enumerate(batch_i):
                    for destination_pos, global_j in enumerate(batch_j):
                        if global_i == global_j:
                            continue
                        dist_km, dur_min, used_fallback = _convert_pair(
                            distances[source_pos][destination_pos],
                            durations[source_pos][destination_pos],
                            attractions[global_i],
                            attractions[global_j],
                        )
                        null_pairs += int(used_fallback)
                        distance_matrix[global_i][global_j] = dist_km
                        duration_matrix[global_i][global_j] = dur_min

    if null_pairs:
        _log(f"Replaced {null_pairs} null OSRM pair(s) with Haversine (60 km/h)")
    return distance_matrix, duration_matrix


def _confirm_overwrite(out_dir: Path, force: bool) -> bool:
    targets = [out_dir / "distance.npy", out_dir / "duration.npy", out_dir / "meta.json"]
    existing = [path.name for path in targets if path.exists()]
    if not existing or force:
        return True
    if not sys.stdin.isatty():
        _log(
            f"Existing files in {out_dir} ({', '.join(existing)}); "
            "pass --force to overwrite non-interactively"
        )
        return False
    try:
        answer = input(
            f"Matrices already exist in {out_dir} ({', '.join(existing)}). "
            "Overwrite? [y/N]: "
        )
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes", "д", "да"}


def save_matrices(
    out_dir: Path,
    attractions: List[Attraction],
    distance: List[List[float]],
    duration: List[List[float]],
    osrm_url: str,
    source_csv: Path,
) -> None:
    try:
        import numpy as np
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise OSRMError(
            "numpy is required to save matrices; install backend requirements"
        ) from exc

    out_dir.mkdir(parents=True, exist_ok=True)
    size = len(attractions)
    np.save(out_dir / "distance.npy", np.array(distance, dtype=np.float64))
    np.save(out_dir / "duration.npy", np.array(duration, dtype=np.float64))
    meta = {
        "attraction_ids": [attraction.id for attraction in attractions],
        "n_attractions": size,
        "shape": [size, size],
        "units": {"distance": "km", "duration": "min"},
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "osrm_url": osrm_url,
        "source_csv": str(source_csv),
    }
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    configure_logging(config.LOG_LEVEL)
    args = parse_args(argv)
    if args.batch_size <= 0:
        _log("ERROR: --batch-size must be positive")
        return 2
    if not _confirm_overwrite(args.out_dir, args.force):
        _log("Aborted; existing matrices were left untouched")
        return 0
    try:
        attractions = load_attractions(args.csv)
        _log(f"Loaded {len(attractions)} attractions from {args.csv}")
        distance, duration = fetch_matrices(
            attractions,
            osrm_url=args.osrm_url,
            batch_size=args.batch_size,
            timeout=args.timeout,
        )
        save_matrices(
            args.out_dir,
            attractions,
            distance,
            duration,
            osrm_url=args.osrm_url,
            source_csv=args.csv,
        )
    except OSRMError as exc:
        _log(f"ERROR: {exc}")
        return 1
    _log(
        f"Saved matrices ({len(attractions)}x{len(attractions)}) to {args.out_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
