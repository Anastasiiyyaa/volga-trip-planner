"""CSV loading and field parsers for the algorithmic core."""

from __future__ import annotations

import csv
import logging
import math
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple, Union

from .models import Attraction, TimeSlot, WorkingHours

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Basic scalar parsers
# ---------------------------------------------------------------------------


def parse_coordinates(raw: str) -> Optional[Tuple[float, float]]:
    """Parse ``"lat, lon"`` into a finite ``(lat, lon)`` pair."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    parts = text.split(",")
    if len(parts) != 2:
        return None
    try:
        lat = float(parts[0].strip())
        lon = float(parts[1].strip())
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None
    return lat, lon


def parse_price(price: str, price_text: str) -> int:
    """Return ticket price in roubles.

    ``free`` or ``Бесплатно`` mean zero; non-numeric values such as
    ``Уточнять`` are treated as zero as well.
    """
    price_norm = (price or "").strip().lower()
    text_norm = (price_text or "").strip().lower()
    if price_norm == "free" or text_norm in {"бесплатно", "free", "0", ""}:
        return 0
    compact = text_norm.replace(" ", "").replace("\u00a0", "")
    match = re.search(r"\d+(?:[.,]\d+)?", compact)
    if not match:
        return 0
    try:
        return int(round(float(match.group(0).replace(",", "."))))
    except ValueError:
        return 0


def _parse_bool(raw: str) -> bool:
    return str(raw or "").strip().lower() in {"1", "true", "yes", "y", "да"}


def _safe_int(raw: str, default: int = 0) -> int:
    text = str(raw or "").strip()
    if not text:
        return default
    try:
        return int(text)
    except ValueError:
        try:
            return int(float(text.replace(",", ".")))
        except ValueError:
            return default


def _safe_float(raw: str, default: float = 0.0) -> float:
    text = str(raw or "").strip().replace(",", ".")
    if not text:
        return default
    try:
        value = float(text)
    except ValueError:
        return default
    return value if math.isfinite(value) else default


def _parse_required_int(raw: str) -> Optional[int]:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        try:
            return int(float(text.replace(",", ".")))
        except ValueError:
            return None


def _parse_id(raw: str) -> Optional[int]:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        try:
            value = float(text.replace(",", "."))
        except ValueError:
            return None
        if value.is_integer():
            return int(value)
        return None


# ---------------------------------------------------------------------------
# working_hours parser
# ---------------------------------------------------------------------------

_DAY_STEMS = (
    r"понедельник\w*|пн|"
    r"вторник\w*|вт|"
    r"сред\w*|ср|"
    r"четверг\w*|чт|"
    r"пятниц\w*|пт|"
    r"суббот\w*|сб|"
    r"воскресен\w*|вс|"
    r"monday|mon|tuesday|tue|wednesday|wed|thursday|thu|"
    r"friday|fri|saturday|sat|sunday|sun"
)
_DAY_WORD_RE = re.compile(
    rf"(?<![а-яёa-z])(?P<d>{_DAY_STEMS})(?![а-яёa-z])"
)
_DAY_RANGE_RE = re.compile(
    rf"(?<![а-яёa-z])(?P<a>{_DAY_STEMS})\s*-\s*(?P<b>{_DAY_STEMS})(?![а-яёa-z])"
)
_DAY_TOKEN = rf"(?:{_DAY_STEMS})"
_CLOSED_WORD = r"выходн\w*|закрыт\w*|закрыто|не\s+работает"
_CLOSED_RE = re.compile(
    rf"(?P<days>(?:{_DAY_TOKEN})(?:\s*(?:,|и)\s*(?:{_DAY_TOKEN}))*)"
    rf"\s*(?:-\s*)?(?P<word>{_CLOSED_WORD})"
)

_TIME_TOKEN = r"\d{2}:\d{2}"
_RANGE_DASH_RE = re.compile(
    rf"(?<!\d)(?P<a>{_TIME_TOKEN})\s*-\s*(?P<b>{_TIME_TOKEN})(?!\d)"
)
_RANGE_WORD_RE = re.compile(
    rf"(?<![а-яёa-z])с\s+(?P<a>{_TIME_TOKEN})\s+до\s+(?P<b>{_TIME_TOKEN})"
)
_TIME_RE = re.compile(r"(?<!\d)(\d{1,2})\s*[:.]\s*(\d{2})(?!\d)")

_MONTH_PATTERNS: Tuple[Tuple[int, re.Pattern], ...] = tuple(
    (
        number,
        re.compile(rf"(?<![а-яёa-z])(?:{pattern})(?![а-яёa-z])"),
    )
    for number, pattern in (
        (1, r"январ\w*|jan\w*"),
        (2, r"феврал\w*|feb\w*"),
        (3, r"март\w*|mar(?:ch)?"),
        (4, r"апрел\w*|apr\w*"),
        (5, r"ма[йяе]\w*|may"),
        (6, r"июн\w*|jun\w*"),
        (7, r"июл\w*|jul\w*"),
        (8, r"август\w*|aug\w*"),
        (9, r"сентябр\w*|sep\w*"),
        (10, r"октябр\w*|oct\w*"),
        (11, r"ноябр\w*|nov\w*"),
        (12, r"декабр\w*|dec\w*"),
    )
)

_SEASON_PATTERNS: Tuple[Tuple[str, re.Pattern], ...] = tuple(
    (
        code,
        re.compile(rf"(?<![а-яёa-z])(?:{pattern})(?![а-яёa-z])"),
    )
    for code, pattern in (
        ("s", r"лето|летом|лета|летн\w*|summer"),
        ("w", r"зима|зимой|зимы|зимн\w*|winter"),
        ("sp", r"весна|весной|весны|весен\w*|spring"),
        ("au", r"осень|осенью|осени|осен\w*|autumn|fall"),
    )
)


def _normalize_hours_text(raw: str) -> str:
    text = raw.lower().replace("\u00a0", " ")
    for dash in ("–", "—", "−", "‑", "‒"):
        text = text.replace(dash, "-")
    text = re.sub(r"\s+", " ", text).strip()

    def _normalize_time(match: re.Match) -> str:
        hours = int(match.group(1))
        minutes = int(match.group(2))
        if 0 <= hours <= 24 and 0 <= minutes <= 59:
            return f"{hours:02d}:{minutes:02d}"
        return match.group(0)

    return _TIME_RE.sub(_normalize_time, text)


def _day_from_word(word: str) -> Optional[int]:
    token = word.lower().strip(".")
    if token.startswith(("пн", "понед", "mon")):
        return 0
    if token.startswith(("вт", "втор", "tue")):
        return 1
    if token.startswith(("ср", "сред", "wed")):
        return 2
    if token.startswith(("чт", "четв", "thu")):
        return 3
    if token.startswith(("пт", "пятн", "fri")):
        return 4
    if token.startswith(("сб", "субб", "sat")):
        return 5
    if token.startswith(("вс", "воскр", "sun")):
        return 6
    return None


def _extract_days(text: str) -> Set[int]:
    days: Set[int] = set()
    for match in _DAY_RANGE_RE.finditer(text):
        start = _day_from_word(match.group("a"))
        end = _day_from_word(match.group("b"))
        if start is None or end is None:
            continue
        if start <= end:
            days.update(range(start, end + 1))
        else:
            days.update(range(start, 7))
            days.update(range(0, end + 1))
    for match in _DAY_WORD_RE.finditer(text):
        day = _day_from_word(match.group("d"))
        if day is not None:
            days.add(day)
    return days


def _extract_closed(text: str) -> Tuple[Set[int], str]:
    closed: Set[int] = set()

    def _remove(match: re.Match) -> str:
        days = _extract_days(match.group("days"))
        closed.update(days)
        return " "

    remaining = _CLOSED_RE.sub(_remove, text)
    return closed, remaining


def _extract_months(text: str) -> Set[int]:
    months: Set[int] = set()
    for number, pattern in _MONTH_PATTERNS:
        if pattern.search(text):
            months.add(number)
    return months


def _extract_seasons(text: str) -> Set[str]:
    seasons: Set[str] = set()
    for code, pattern in _SEASON_PATTERNS:
        if pattern.search(text):
            seasons.add(code)
    return seasons


def _time_to_minutes(token: str) -> Optional[int]:
    try:
        hours_text, minutes_text = token.split(":")
        hours = int(hours_text)
        minutes = int(minutes_text)
    except (ValueError, AttributeError):
        return None
    if hours == 24 and minutes == 0:
        return 1440
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        return None
    return hours * 60 + minutes


def _make_slot(start_token: str, end_token: str) -> Optional[TimeSlot]:
    start = _time_to_minutes(start_token)
    end = _time_to_minutes(end_token)
    if start is None or end is None:
        return None
    if end == 0 and start > 0:
        end = 1440
    if start == end:
        return None
    return TimeSlot(open_min=start, close_min=end)


def _find_ranges(text: str) -> List[TimeSlot]:
    found: List[Tuple[int, TimeSlot]] = []
    for match in _RANGE_DASH_RE.finditer(text):
        slot = _make_slot(match.group("a"), match.group("b"))
        if slot is not None:
            found.append((match.start(), slot))
    for match in _RANGE_WORD_RE.finditer(text):
        slot = _make_slot(match.group("a"), match.group("b"))
        if slot is not None:
            found.append((match.start(), slot))
    found.sort(key=lambda item: item[0])
    slots: List[TimeSlot] = []
    for _, slot in found:
        if slot not in slots:
            slots.append(slot)
    return slots


def _full_week(slots: Iterable[TimeSlot]) -> Dict[int, List[TimeSlot]]:
    base = list(slots)
    return {day: list(base) for day in range(7)}


def _add_note(notes: List[str], note: str) -> None:
    if note not in notes:
        notes.append(note)


def _append_notes_from_text(text: str, notes: List[str]) -> None:
    if (
        "по заявк" in text
        or "по предварительной записи" in text
        or "по записи" in text
        or "по договор" in text
    ):
        _add_note(notes, "by_appointment")
    if "пещер" in text and "расписан" in text:
        _add_note(notes, "caves_schedule_unknown")
    if "смотровая" in text:
        tail = text[text.find("смотровая"):]
        match = re.search(rf"до\s+({_TIME_TOKEN})", tail)
        if match:
            _add_note(
                notes,
                f"observation_deck_until_{match.group(1).replace(':', '')}",
            )
        else:
            _add_note(notes, "observation_deck_hours_note")


def _slot_to_intervals(slot: TimeSlot) -> List[Tuple[int, int]]:
    if slot.open_min == slot.close_min:
        return []
    if slot.close_min > slot.open_min:
        return [(slot.open_min, slot.close_min)]
    intervals = [(slot.open_min, 1440)]
    if slot.close_min > 0:
        intervals.append((0, slot.close_min))
    return intervals


def _subtract_slots(slots: List[TimeSlot], cut: TimeSlot) -> List[TimeSlot]:
    cuts = _slot_to_intervals(cut)
    result: List[TimeSlot] = []
    for slot in slots:
        pieces = _slot_to_intervals(slot)
        for start, end in pieces:
            current = [(start, end)]
            for cut_start, cut_end in cuts:
                next_current: List[Tuple[int, int]] = []
                for left, right in current:
                    if cut_end <= left or cut_start >= right:
                        next_current.append((left, right))
                    else:
                        if cut_start > left:
                            next_current.append((left, cut_start))
                        if cut_end < right:
                            next_current.append((cut_end, right))
                current = next_current
            for left, right in current:
                if right > left:
                    result.append(TimeSlot(open_min=left, close_min=right))
    result.sort(key=lambda item: (item.open_min, item.close_min))
    return result


def _try_seasonal_parts(
    text: str, notes: List[str], raw: str
) -> Optional[WorkingHours]:
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if len(parts) < 2:
        return None
    rules: List[Tuple[str, Dict[int, List[TimeSlot]]]] = []
    for part in parts:
        slots = _find_ranges(part)
        seasons = _extract_seasons(part)
        if not slots or len(seasons) != 1:
            return None
        days = _extract_days(part)
        if days:
            schedule = {
                day: (list(slots) if day in days else []) for day in range(7)
            }
        else:
            schedule = _full_week(slots)
        rules.append((next(iter(seasons)), schedule))
    if len(rules) < 2:
        return None
    season_schedules: Dict[str, Optional[Dict[int, List[TimeSlot]]]] = {}
    for season, schedule in rules:
        season_schedules[season] = schedule
    return WorkingHours(
        schedule=None,
        season_filter=set(season_schedules.keys()),
        unknown=False,
        notes=list(notes),
        raw=raw,
        season_schedules=season_schedules,
    )


def _try_day_segments(
    text: str, notes: List[str], raw: str
) -> Optional[WorkingHours]:
    segments = [segment.strip() for segment in text.split(";") if segment.strip()]
    if len(segments) < 2:
        return None
    parsed: List[Tuple[Set[int], List[TimeSlot]]] = []
    for segment in segments:
        match = re.match(r"^\s*([^:]+?)\s*:\s*(.+)$", segment)
        if not match:
            return None
        left, right = match.group(1), match.group(2)
        if re.search(r"\d", left):
            return None
        days = _extract_days(left)
        if not days:
            return None
        slots = _find_ranges(right)
        if not slots:
            if re.search(_CLOSED_WORD, right):
                parsed.append((days, []))
                continue
            return None
        parsed.append((days, slots))
    if not parsed:
        return None
    schedule: Dict[int, List[TimeSlot]] = {day: [] for day in range(7)}
    for days, slots in parsed:
        for day in days:
            schedule[day].extend(slots)
    for day in schedule:
        schedule[day].sort(key=lambda item: (item.open_min, item.close_min))
    return WorkingHours(schedule=schedule, notes=list(notes), raw=raw)


def _try_break_segments(
    text: str, notes: List[str], raw: str
) -> Optional[WorkingHours]:
    if "перерыв" not in text or ";" not in text:
        return None
    segments = [segment.strip() for segment in text.split(";") if segment.strip()]
    schedule: Optional[Dict[int, List[TimeSlot]]] = None
    extra_notes = list(notes)
    for segment in segments:
        _append_notes_from_text(segment, extra_notes)
        ranges = _find_ranges(segment)
        if "перерыв" in segment:
            if schedule is None:
                continue
            break_days = _extract_days(segment) or set(range(7))
            for break_slot in ranges:
                for day in break_days:
                    schedule[day] = _subtract_slots(schedule[day], break_slot)
            continue
        if ranges:
            if schedule is None:
                days = (
                    set(range(7))
                    if "ежедневно" in segment
                    else (_extract_days(segment) or set(range(7)))
                )
                schedule = {
                    day: (list(ranges) if day in days else []) for day in range(7)
                }
        elif "смотровая" in segment:
            match = re.search(rf"до\s+({_TIME_TOKEN})", segment)
            if match:
                _add_note(
                    extra_notes,
                    f"observation_deck_until_{match.group(1).replace(':', '')}",
                )
    if schedule is None:
        return None
    _append_notes_from_text(text, extra_notes)
    return WorkingHours(schedule=schedule, notes=extra_notes, raw=raw)


def _parse_working_hours(raw: str) -> WorkingHours:
    text = _normalize_hours_text(raw)
    notes: List[str] = []
    _append_notes_from_text(text, notes)

    # Explicit daylight/outdoor heuristics.
    if "дневное время" in text:
        _add_note(notes, "guessed_daytime")
        return WorkingHours(
            schedule=_full_week([TimeSlot(8 * 60, 20 * 60)]),
            unknown=False,
            notes=notes,
            raw=raw,
        )
    if "осмотр снаружи" in text:
        _add_note(notes, "outdoor_only")
        return WorkingHours(
            schedule=_full_week([TimeSlot(0, 1440)]),
            unknown=False,
            notes=notes,
            raw=raw,
        )

    # "круглосуточно" in the first clause wins over any other details.
    first_clause = text.split(",", 1)[0]
    if "круглосуточно" in first_clause:
        return WorkingHours(
            schedule=_full_week([TimeSlot(0, 1440)]),
            unknown=False,
            notes=notes,
            raw=raw,
        )

    ranges = _find_ranges(text)

    # Recognised descriptions without concrete hours.
    if "ограниченный доступ" in text:
        _add_note(notes, "restricted_access")
        return WorkingHours(schedule=None, unknown=True, notes=notes, raw=raw)
    if "по расписанию намазов" in text and not ranges:
        _add_note(notes, "prayer_schedule")
        return WorkingHours(schedule=None, unknown=True, notes=notes, raw=raw)
    if "по расписанию экскурсий" in text and not ranges:
        _add_note(notes, "excursion_schedule")
        return WorkingHours(schedule=None, unknown=True, notes=notes, raw=raw)
    if not ranges and (
        "по заявке" in text
        or "по заявк" in text
        or "по записи" in text
        or "по расписанию" in text
        or "уточн" in text
    ):
        _add_note(notes, "schedule_unknown")
        return WorkingHours(schedule=None, unknown=True, notes=notes, raw=raw)

    months = _extract_months(text)
    if months and not ranges:
        _add_note(notes, "month_only")
        return WorkingHours(
            schedule=None,
            month_filter=set(months),
            unknown=True,
            notes=notes,
            raw=raw,
        )

    if not ranges:
        if "круглосуточно" in text:
            return WorkingHours(
                schedule=_full_week([TimeSlot(0, 1440)]),
                unknown=False,
                notes=notes,
                raw=raw,
            )
        logger.warning("Could not parse working_hours %r; treating as unknown", raw)
        return WorkingHours(
            schedule=None, unknown=True, notes=["parse_failed"], raw=raw
        )

    seasonal = _try_seasonal_parts(text, notes, raw)
    if seasonal is not None:
        return seasonal

    day_segments = _try_day_segments(text, notes, raw)
    if day_segments is not None:
        return day_segments

    break_segments = _try_break_segments(text, notes, raw)
    if break_segments is not None:
        return break_segments

    closed_days, remaining = _extract_closed(text)
    open_days = _extract_days(remaining)
    seasons = _extract_seasons(text)

    if "ежедневно" in text:
        target_days = set(range(7))
    elif open_days:
        target_days = open_days
    elif closed_days:
        target_days = set(range(7)) - closed_days
    else:
        target_days = set(range(7))

    schedule: Dict[int, List[TimeSlot]] = {day: [] for day in range(7)}
    for day in target_days:
        schedule[day] = list(ranges)
    for day in closed_days:
        schedule[day] = []

    return WorkingHours(
        schedule=schedule,
        season_filter=set(seasons) if seasons else None,
        month_filter=set(months) if months else None,
        unknown=False,
        notes=notes,
        raw=raw,
    )


def parse_working_hours(raw: str) -> WorkingHours:
    """Parse the heterogeneous ``working_hours`` field without raising."""
    raw_text = "" if raw is None else str(raw).strip()
    if not raw_text:
        return WorkingHours(
            schedule=None, unknown=True, notes=["empty"], raw=raw_text
        )
    try:
        return _parse_working_hours(raw_text)
    except Exception:  # pragma: no cover - defensive fallback
        logger.exception("Failed to parse working_hours %r", raw_text)
        return WorkingHours(
            schedule=None, unknown=True, notes=["parse_failed"], raw=raw_text
        )


# ---------------------------------------------------------------------------
# CSV loader
# ---------------------------------------------------------------------------

_REQUIRED_FIELDS = ("id", "coordinates", "category", "min_time", "max_time")


def _cell(row: Dict[str, str], name: str) -> str:
    value = row.get(name)
    return "" if value is None else str(value).strip()


def load_attractions(csv_path: Union[str, Path]) -> List[Attraction]:
    """Load attractions preserving CSV row order.

    Rows with missing/invalid required fields are skipped with a warning.
    """
    path = Path(csv_path)
    attractions: List[Attraction] = []
    skipped = 0
    seen_ids: Set[int] = set()

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            logger.warning("Attractions CSV %s has no header", path)
            return attractions
        for row_number, row in enumerate(reader, start=2):
            raw_values = {field: _cell(row, field) for field in _REQUIRED_FIELDS}
            missing = [field for field in _REQUIRED_FIELDS if not raw_values[field]]
            if missing:
                skipped += 1
                logger.warning(
                    "Skipping CSV row %d (id=%r): missing required field(s): %s",
                    row_number,
                    raw_values.get("id"),
                    ", ".join(missing),
                )
                continue

            attraction_id = _parse_id(raw_values["id"])
            if attraction_id is None:
                skipped += 1
                logger.warning(
                    "Skipping CSV row %d: invalid id %r",
                    row_number,
                    raw_values["id"],
                )
                continue
            if attraction_id in seen_ids:
                skipped += 1
                logger.warning(
                    "Skipping CSV row %d: duplicate id %s",
                    row_number,
                    attraction_id,
                )
                continue

            coordinates = parse_coordinates(raw_values["coordinates"])
            if coordinates is None:
                skipped += 1
                logger.warning(
                    "Skipping CSV row %d (id=%s): invalid coordinates %r",
                    row_number,
                    attraction_id,
                    raw_values["coordinates"],
                )
                continue

            min_time = _parse_required_int(raw_values["min_time"])
            max_time = _parse_required_int(raw_values["max_time"])
            if min_time is None or max_time is None:
                skipped += 1
                logger.warning(
                    "Skipping CSV row %d (id=%s): invalid min_time/max_time %r/%r",
                    row_number,
                    attraction_id,
                    raw_values["min_time"],
                    raw_values["max_time"],
                )
                continue

            working_hours_raw = _cell(row, "working_hours")
            lat, lon = coordinates
            price = _cell(row, "price")
            price_text = _cell(row, "price_text")
            seasonality = _cell(row, "seasonality") or "y"

            attraction = Attraction(
                id=attraction_id,
                name=_cell(row, "name"),
                description=_cell(row, "description"),
                coordinates=raw_values["coordinates"],
                lat=lat,
                lon=lon,
                photo=_cell(row, "photo"),
                video=_cell(row, "video"),
                audio_guide=_cell(row, "audio_guide"),
                visit_mode=_cell(row, "visit_mode"),
                working_hours_raw=working_hours_raw,
                working_hours=parse_working_hours(working_hours_raw),
                contacts=_cell(row, "contacts"),
                price=price,
                price_text=price_text,
                price_rub=parse_price(price, price_text),
                era=_cell(row, "era"),
                region=_cell(row, "region"),
                category=raw_values["category"],
                min_time=min_time,
                max_time=max_time,
                popularity=_safe_int(_cell(row, "popularity"), 0),
                expert_score=_safe_float(_cell(row, "expert_score"), 0.0),
                family_friendly=_parse_bool(_cell(row, "family_friendly")),
                indoor=_safe_int(_cell(row, "indoor"), 0),
                seasonality=seasonality,
                accessibility=_safe_int(_cell(row, "accessibility"), 0),
            )
            attractions.append(attraction)
            seen_ids.add(attraction_id)

    if skipped:
        logger.warning(
            "Skipped %d row(s) while loading attractions from %s", skipped, path
        )
    logger.info("Loaded %d attractions from %s", len(attractions), path)
    return attractions
