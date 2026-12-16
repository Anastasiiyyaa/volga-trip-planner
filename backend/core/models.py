"""Core dataclasses: attractions, working hours, user profile and routes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass(frozen=True)
class TimeSlot:
    """Opening interval in minutes from midnight.

    If ``close_min < open_min`` the slot crosses midnight and covers
    ``[open_min, 1440) U [0, close_min)``.
    """

    open_min: int
    close_min: int

    def contains(self, minutes: int) -> bool:
        minute = int(minutes) % 1440
        if self.open_min == self.close_min:
            return False
        if self.close_min > self.open_min:
            return self.open_min <= minute < self.close_min
        return minute >= self.open_min or minute < self.close_min


@dataclass
class WorkingHours:
    """Parsed ``working_hours`` value of an attraction."""

    schedule: Optional[Dict[int, List[TimeSlot]]]
    season_filter: Optional[Set[str]] = None
    month_filter: Optional[Set[int]] = None
    unknown: bool = False
    notes: List[str] = field(default_factory=list)
    raw: str = ""
    # Optional per-season schedules for lines such as
    # "9:00 – 19:00 (лето), 10:00 – 17:00 (зима)".
    season_schedules: Optional[Dict[str, Optional[Dict[int, List[TimeSlot]]]]] = None

    def is_open(
        self,
        weekday: int,
        minutes: int,
        season: Optional[str] = None,
        month: Optional[int] = None,
    ) -> bool:
        """Return whether the object is open at the given moment.

        Order of checks: season filter, month filter, then the schedule.
        Unknown schedules are treated as open (a note is kept in ``notes``
        and ``unknown`` allows strict validation upstream).
        """
        if self.season_filter is not None:
            if season is None or season not in self.season_filter:
                return False
        if self.month_filter is not None:
            if month is None or month not in self.month_filter:
                return False

        if self.season_schedules and season in self.season_schedules:
            season_schedule = self.season_schedules[season]
            if season_schedule is None:
                return True
            return self._is_open_in_schedule(season_schedule, weekday, minutes)

        if self.unknown or self.schedule is None:
            return True
        return self._is_open_in_schedule(self.schedule, weekday, minutes)

    @staticmethod
    def _is_open_in_schedule(
        schedule: Dict[int, List[TimeSlot]], weekday: int, minutes: int
    ) -> bool:
        day = int(weekday) % 7
        slots = schedule.get(day)
        if not slots:
            return False
        return any(slot.contains(minutes) for slot in slots)


@dataclass(frozen=True)
class Attraction:
    """A tourist object loaded from ``attractions.csv``."""

    id: int
    name: str = ""
    description: str = ""
    coordinates: str = ""
    lat: float = 0.0
    lon: float = 0.0
    photo: str = ""
    video: str = ""
    audio_guide: str = ""
    visit_mode: str = ""
    working_hours_raw: str = ""
    working_hours: WorkingHours = field(
        default_factory=lambda: WorkingHours(schedule=None, unknown=True)
    )
    contacts: str = ""
    price: str = "free"
    price_text: str = ""
    price_rub: int = 0
    era: str = ""
    region: str = ""
    category: str = ""
    min_time: int = 0
    max_time: int = 0
    popularity: int = 0
    expert_score: float = 0.0
    family_friendly: bool = False
    indoor: int = 0
    seasonality: str = "y"
    accessibility: int = 0


@dataclass
class UserProfile:
    """User preferences and constraints of a route request."""

    budget: float = 0.0
    time_limit: float = 480.0
    transport: str = "car"
    mode: str = "balanced"
    start_point: Optional[Tuple[float, float]] = None
    interests: Dict[str, float] = field(default_factory=dict)
    with_children: bool = False
    accessibility_min: int = 0
    current_season: Optional[str] = None
    weather: str = "clear"
    start_time: int = 540  # minutes since 00:00, 540 == 09:00
    start_weekday: int = 0  # 0 == Monday


@dataclass
class RouteEval:
    """Raw objective components of a route before constraint penalties."""

    F1: float = 0.0
    F2: float = 0.0
    F3: float = 0.0
    F1_hat: float = 0.0
    F2_hat: float = 0.0
    F3_hat: float = 0.0
    F: float = 0.0
    feasible: bool = True
    violations: List[str] = field(default_factory=list)


@dataclass
class Route:
    """Route as an ordered list of attraction ids plus evaluation fields."""

    attraction_ids: List[int] = field(default_factory=list)
    total_utility: float = 0.0
    total_time: float = 0.0
    total_cost: float = 0.0
    total_distance_km: float = 0.0
    fitness: float = 0.0
    feasible: bool = True
    violations: List[str] = field(default_factory=list)


@dataclass
class Solution:
    """Result returned by an optimiser implementation."""

    route: Route = field(default_factory=Route)
    fitness: float = 0.0
    algorithm: str = ""
    seed: Optional[int] = None
    iterations: int = 0
    elapsed_sec: float = 0.0
    history: List[float] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)

    @property
    def runtime_sec(self) -> float:
        """Backward-compatible alias for ``elapsed_sec``."""
        return self.elapsed_sec

    @property
    def extra(self) -> Dict[str, Any]:
        """Backward-compatible alias for ``meta``."""
        return self.meta
