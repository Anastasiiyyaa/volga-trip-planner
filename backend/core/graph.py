"""Travel graph built on cached OSRM matrices with a Haversine fallback.

The graph stores full ``distance`` (km) and ``duration`` (minutes) matrices.
Two matrix sources are supported:

* new-style NumPy cache: ``<dir>/distance.npy``, ``<dir>/duration.npy`` and an
  optional ``<dir>/meta.json`` with ``attraction_ids`` used to validate row
  order;
* legacy JSON cache produced by the ``models/`` prototype:
  ``<dir>/osrm_matrix_<hash>.{dist,time,meta}.json`` (rows are aligned by
  attraction id and coordinates, so stale/broken rows can be skipped).

When no cache is available the graph falls back to Haversine distances with
average speeds (car 60 km/h, foot 5 km/h) and logs a warning.
"""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from .models import Attraction

logger = logging.getLogger(__name__)

EARTH_RADIUS_KM = 6371.0
TRANSPORT_SPEEDS_KMH: Dict[str, float] = {"car": 60.0, "foot": 5.0}
DEFAULT_TRANSPORT_SPEED_KMH = 60.0
DURATION_SECONDS_THRESHOLD = 10000.0
COORD_TOLERANCE = 1e-3


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


class TravelGraph:
    """Complete directed graph over attractions plus an optional start point."""

    def __init__(
        self,
        attractions: List[Attraction],
        matrices_dir: Optional[Union[str, Path]] = None,
        transport: str = "car",
        start_point: Optional[Tuple[float, float]] = None,
    ) -> None:
        self.attractions: List[Attraction] = list(attractions)
        self.transport: str = (transport or "car").strip().lower()
        self.speed_kmh: float = TRANSPORT_SPEEDS_KMH.get(
            self.transport, DEFAULT_TRANSPORT_SPEED_KMH
        )
        self.matrices_dir: Optional[Path] = (
            Path(matrices_dir) if matrices_dir is not None else None
        )
        self.start_point: Optional[Tuple[float, float]] = (
            (float(start_point[0]), float(start_point[1]))
            if start_point is not None
            else None
        )

        self._id_to_index: Dict[int, int] = {
            attraction.id: index for index, attraction in enumerate(self.attractions)
        }
        self.start_index: Optional[int] = None
        self.has_osrm: bool = False
        self.source: str = "haversine"

        base_dist: Optional[List[List[float]]] = None
        base_dur: Optional[List[List[float]]] = None
        if self.matrices_dir is not None:
            base_dist, base_dur = self._try_load_npy(self.matrices_dir)
            if base_dist is None or base_dur is None:
                base_dist, base_dur = self._try_load_legacy_json(self.matrices_dir)

        if base_dist is not None and base_dur is not None:
            self.has_osrm = True
            self.source = "osrm"
            self.distance_matrix: List[List[float]] = base_dist
            self.duration_matrix: List[List[float]] = base_dur
            logger.info(
                "TravelGraph: loaded OSRM matrices (%dx%d) from %s",
                len(base_dist),
                len(base_dist),
                self.matrices_dir,
            )
        else:
            if self.matrices_dir is not None:
                logger.warning(
                    "TravelGraph: OSRM matrices not found or invalid in %s; "
                    "falling back to Haversine (transport=%s, %.0f km/h)",
                    self.matrices_dir,
                    self.transport,
                    self.speed_kmh,
                )
            self.distance_matrix = []
            self.duration_matrix = []
            self._build_haversine_matrices()

        if self.start_point is not None:
            self._append_start_point(self.start_point)

    # ------------------------------------------------------------------
    # Matrix loading
    # ------------------------------------------------------------------

    def _expected_ids(self) -> List[int]:
        return [attraction.id for attraction in self.attractions]

    def _validate_shape(
        self,
        distance: List[List[float]],
        duration: List[List[float]],
        label: str,
    ) -> bool:
        n = len(self.attractions)
        if len(distance) != n or any(len(row) != n for row in distance):
            logger.warning(
                "TravelGraph: %s distance matrix shape does not match %d attractions",
                label,
                n,
            )
            return False
        if len(duration) != n or any(len(row) != n for row in duration):
            logger.warning(
                "TravelGraph: %s duration matrix shape does not match %d attractions",
                label,
                n,
            )
            return False
        return True

    @staticmethod
    def _convert_duration_units(duration: List[List[float]], label: str) -> List[List[float]]:
        max_value = max((value for row in duration for value in row), default=0.0)
        if max_value > DURATION_SECONDS_THRESHOLD:
            logger.warning(
                "TravelGraph: %s duration matrix looks like seconds (max %.1f); "
                "converting to minutes",
                label,
                max_value,
            )
            return [[value / 60.0 for value in row] for row in duration]
        return duration

    @staticmethod
    def _to_float_matrix(raw: Any) -> List[List[float]]:
        return [[float(value) for value in row] for row in raw]

    def _try_load_npy(
        self, directory: Path
    ) -> Tuple[Optional[List[List[float]]], Optional[List[List[float]]]]:
        distance_path = directory / "distance.npy"
        duration_path = directory / "duration.npy"
        if not (distance_path.exists() and duration_path.exists()):
            return None, None

        try:
            import numpy as np  # lazy import: numpy is optional for the core
        except ImportError:
            logger.warning(
                "TravelGraph: numpy is not installed, cannot read %s", distance_path
            )
            return None, None

        try:
            distance_raw = np.load(str(distance_path))
            duration_raw = np.load(str(duration_path))
            distance = self._to_float_matrix(distance_raw.tolist())
            duration = self._to_float_matrix(duration_raw.tolist())
        except Exception as exc:  # pragma: no cover - corrupted files
            logger.warning("TravelGraph: failed to read .npy matrices: %s", exc)
            return None, None

        if not self._validate_shape(distance, duration, "npy"):
            return None, None

        meta_path = directory / "meta.json"
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception as exc:
                logger.warning("TravelGraph: failed to read %s: %s", meta_path, exc)
                meta = {}
            meta_ids = meta.get("attraction_ids")
            if meta_ids is not None:
                if [int(value) for value in meta_ids] != self._expected_ids():
                    logger.warning(
                        "TravelGraph: meta.json attraction_ids do not match current "
                        "attractions order; ignoring %s",
                        directory,
                    )
                    return None, None
            elif meta.get("n_attractions") not in (None, len(self.attractions)):
                logger.warning(
                    "TravelGraph: meta.json n_attractions does not match %d",
                    len(self.attractions),
                )
                return None, None

        duration = self._convert_duration_units(duration, "npy")
        return distance, duration

    def _try_load_legacy_json(
        self, directory: Path
    ) -> Tuple[Optional[List[List[float]]], Optional[List[List[float]]]]:
        meta_files = sorted(directory.glob("osrm_matrix_*.meta.json"))
        if not meta_files:
            return None, None

        attractions_by_id = {attraction.id: attraction for attraction in self.attractions}
        for meta_path in meta_files:
            prefix = meta_path.name[: -len(".meta.json")]
            dist_path = directory / f"{prefix}.dist.json"
            time_path = directory / f"{prefix}.time.json"
            if not (dist_path.exists() and time_path.exists()):
                continue
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                vertices = meta.get("vertices") or []
                index_by_id: Dict[int, int] = {}
                coords_ok = True
                for index, vertex in enumerate(vertices):
                    vertex_id = int(vertex["id"])
                    index_by_id[vertex_id] = index
                    attraction = attractions_by_id.get(vertex_id)
                    if attraction is None:
                        continue
                    lat = float(vertex.get("lat", attraction.lat))
                    lon = float(vertex.get("lon", attraction.lon))
                    if (
                        abs(lat - attraction.lat) > COORD_TOLERANCE
                        or abs(lon - attraction.lon) > COORD_TOLERANCE
                    ):
                        coords_ok = False
                        logger.warning(
                            "TravelGraph: legacy cache %s coordinates differ for id=%s",
                            meta_path.name,
                            vertex_id,
                        )
                if not coords_ok:
                    continue
                missing = [
                    attraction.id
                    for attraction in self.attractions
                    if attraction.id not in index_by_id
                ]
                if missing:
                    logger.warning(
                        "TravelGraph: legacy cache %s lacks attractions %s",
                        meta_path.name,
                        missing[:5],
                    )
                    continue
                if any(
                    vertex_id not in attractions_by_id for vertex_id in index_by_id
                ):
                    pass  # extra vertices (e.g. broken rows) are simply skipped

                dist_raw = json.loads(dist_path.read_text(encoding="utf-8"))
                time_raw = json.loads(time_path.read_text(encoding="utf-8"))
                size = len(vertices)
                if len(dist_raw) != size or len(time_raw) != size:
                    logger.warning(
                        "TravelGraph: legacy cache %s has inconsistent matrix size",
                        meta_path.name,
                    )
                    continue

                order = [index_by_id[attraction.id] for attraction in self.attractions]
                distance = [
                    [float(dist_raw[src][dst]) for dst in order] for src in order
                ]
                duration = [
                    [float(time_raw[src][dst]) for dst in order] for src in order
                ]
                if not self._validate_shape(distance, duration, "legacy json"):
                    continue
                duration = self._convert_duration_units(duration, "legacy json")
                logger.info(
                    "TravelGraph: aligned legacy OSRM cache %s to %d attractions "
                    "(skipped %d extra vertices)",
                    meta_path.name,
                    len(self.attractions),
                    size - len(self.attractions),
                )
                return distance, duration
            except Exception as exc:  # pragma: no cover - corrupted files
                logger.warning(
                    "TravelGraph: failed to read legacy cache %s: %s",
                    meta_path.name,
                    exc,
                )
                continue
        return None, None

    # ------------------------------------------------------------------
    # Fallback / start point
    # ------------------------------------------------------------------

    def _haversine_pair(
        self, lat1: float, lon1: float, lat2: float, lon2: float
    ) -> Tuple[float, float]:
        distance = haversine_km(lat1, lon1, lat2, lon2)
        duration = distance / self.speed_kmh * 60.0 if self.speed_kmh > 0 else 0.0
        return distance, duration

    def _build_haversine_matrices(self) -> None:
        n = len(self.attractions)
        distance = [[0.0] * n for _ in range(n)]
        duration = [[0.0] * n for _ in range(n)]
        for i in range(n):
            first = self.attractions[i]
            for j in range(i + 1, n):
                second = self.attractions[j]
                dist, dur = self._haversine_pair(
                    first.lat, first.lon, second.lat, second.lon
                )
                distance[i][j] = distance[j][i] = dist
                duration[i][j] = duration[j][i] = dur
        self.distance_matrix = distance
        self.duration_matrix = duration

    def _append_start_point(self, start_point: Tuple[float, float]) -> None:
        n = len(self.attractions)
        start_lat, start_lon = start_point
        for matrix in (self.distance_matrix, self.duration_matrix):
            for row in matrix:
                row.append(0.0)
            matrix.append([0.0] * (n + 1))
        for index, attraction in enumerate(self.attractions):
            dist, dur = self._haversine_pair(
                start_lat, start_lon, attraction.lat, attraction.lon
            )
            self.distance_matrix[n][index] = dist
            self.distance_matrix[index][n] = dist
            self.duration_matrix[n][index] = dur
            self.duration_matrix[index][n] = dur
        self.start_index = n

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def n(self) -> int:
        """Number of vertices, including the dummy start point if present."""
        return len(self.distance_matrix)

    @property
    def n_attractions(self) -> int:
        return len(self.attractions)

    def distance(self, i: int, j: int) -> float:
        """Distance in kilometres between vertices ``i`` and ``j``."""
        if i == j:
            return 0.0
        self._check_index(i)
        self._check_index(j)
        return float(self.distance_matrix[i][j])

    def duration(self, i: int, j: int) -> float:
        """Travel duration in minutes between vertices ``i`` and ``j``."""
        if i == j:
            return 0.0
        self._check_index(i)
        self._check_index(j)
        return float(self.duration_matrix[i][j])

    def _check_index(self, index: int) -> None:
        size = self.n
        if not isinstance(index, int) or index < 0 or index >= size:
            raise IndexError(f"Vertex index {index!r} out of range [0, {size})")

    def attraction_by_index(self, i: int) -> Attraction:
        """Return the attraction for a non-start vertex index."""
        if i == self.start_index:
            raise IndexError("Start point vertex has no attraction")
        return self.attractions[i]

    def index_by_id(self, attraction_id: int) -> int:
        """Return vertex index for an attraction CSV id (``-1`` is start)."""
        if attraction_id == -1 and self.start_index is not None:
            return self.start_index
        return self._id_to_index[attraction_id]
