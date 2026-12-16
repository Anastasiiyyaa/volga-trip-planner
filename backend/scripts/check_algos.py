"""Demo comparing greedy and random_search on several user profiles.

Loads attractions, builds a Problem per profile (OSRM matrices from
``OSRM_MATRICES_DIR`` or Haversine with ``--no-osrm``), runs both registered
algorithms and prints a summary table, per-profile winners, average fitness
and pairwise Jaccard similarity of the greedy routes.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import textwrap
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
BASE_SEED = 42

CATEGORY_RU = {
    "administrative_building": "административное здание",
    "ancient_sites": "древние городища и памятники",
    "belfry": "колокольня",
    "churches": "церкви и соборы",
    "ethno_centers": "этнографические центры",
    "festivals": "фестивальные площадки",
    "fortresses": "крепости и кремли",
    "holy_places": "святые места",
    "kurgans": "курганы",
    "monument": "памятники и монументы",
    "museums": "музеи",
    "natural_object": "природные объекты",
    "necropolis": "некрополи",
    "public_space": "парки и общественные пространства",
    "walking street": "пешеходные улицы",
    "walking_street": "пешеходные улицы",
}

MODE_RU = {
    "balanced": "сбалансированный",
    "budget": "экономный (бюджетный)",
    "express": "экспресс",
}

TRANSPORT_RU = {"car": "автомобиль", "foot": "пешком"}

WEATHER_RU = {"clear": "ясно", "rain": "дождь"}

SEASON_RU = {"s": "лето", "w": "зима", "sp": "весна", "a": "осень"}

INDOOR_RU = {0: "закрытый (в помещении)", 1: "открытый (на воздухе)", 2: "смешанный"}

PROFILE_INFO = {
    "balanced_tourist": (
        "сбалансированный турист",
        "универсальная автомобильная поездка на целый день: максимум пользы "
        "при разумных времени и бюджете.",
    ),
    "budget_tourist": (
        "экономный турист",
        "жёсткий бюджет 1000 ₽ и режим budget сильнее всего штрафуют стоимость; "
        "интересуют древние городища и курганы.",
    ),
    "express_tourist": (
        "турист-экспресс",
        "всего 240 минут и режим express: важнее успеть больше объектов с высокой "
        "полезностью, транспортные и ценовые затраты влияют слабее.",
    ),
    "rainy_family": (
        "семья с детьми в дождливую погоду",
        "поездка с детьми (только family-friendly и доступные объекты) под дождём: "
        "погодный коэффициент снижает привлекательность открытых мест, поэтому "
        "выбираются преимущественно закрытые объекты.",
    ),
    "foot_center": (
        "короткий маршрут по центру",
        "короткий маршрут на 180 минут в режиме express по центру: расстояния "
        "считаются для выбранного транспорта, поэтому маршрут компактный и "
        "сильно отличается от длинных маршрутов на целый день.",
    ),
}

VIOLATION_RU = {
    "time": "превышен лимит времени",
    "budget": "превышен бюджет",
    "duplicates": "в маршруте есть повторяющиеся объекты",
}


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
                transport="car",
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


def profile_seed(profile_name: str, base_seed: int = BASE_SEED) -> int:
    """Deterministic per-profile seed: ``base_seed + hash(profile_name)``.

    The first 8 hex digits of MD5 give a stable 32-bit hash: unlike the
    built-in ``hash()`` it is not randomised between Python processes, so the
    demo stays reproducible while every profile gets its own seed.
    """
    digest = hashlib.md5(profile_name.encode("utf-8")).hexdigest()[:8]
    return base_seed + int(digest, 16)


def format_violations(violations: Sequence[str]) -> str:
    """Translate constraint violation codes to human-readable Russian."""
    parts: List[str] = []
    for violation in violations:
        if violation in VIOLATION_RU:
            parts.append(VIOLATION_RU[violation])
            continue
        if ":" in violation:
            kind, raw = violation.split(":", 1)
            if kind == "hours":
                parts.append(f"объект {raw} закрыт в момент посещения (часы работы)")
            elif kind == "hours_unknown":
                parts.append(f"часы работы объекта {raw} неизвестны (строгий режим)")
            elif kind == "accessibility":
                parts.append(f"объект {raw} недостаточно доступен")
            elif kind == "family":
                parts.append(f"объект {raw} не подходит для поездки с детьми")
            else:
                parts.append(violation)
            continue
        parts.append(violation)
    return "; ".join(parts)


def format_category(category: str) -> str:
    ru = CATEGORY_RU.get(category)
    if ru:
        return f"{category} ({ru})"
    fallback = category.replace("_", " ") if category else "не указана"
    return f"{category} ({fallback})" if category else fallback


def format_clock(minutes: float) -> str:
    total = int(round(minutes)) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


def format_start_label(profile: UserProfile) -> str:
    if profile.start_point is None:
        return "не задана (маршрут начинается сразу с первого объекта)"
    lat, lon = profile.start_point
    if (
        abs(lat - KAZAN_START_POINT[0]) < 1e-6
        and abs(lon - KAZAN_START_POINT[1]) < 1e-6
    ):
        return f"Казань ({lat:.4f}, {lon:.4f})"
    return f"точка ({lat:.4f}, {lon:.4f})"


def format_profile_block(profile_name: str, profile: UserProfile) -> List[str]:
    title, summary = PROFILE_INFO.get(
        profile_name, (profile_name, "пользовательский профиль без описания.")
    )
    mode_ru = MODE_RU.get(profile.mode, profile.mode)
    transport_ru = TRANSPORT_RU.get(profile.transport, profile.transport)
    weather_ru = WEATHER_RU.get(profile.weather, profile.weather)
    season_raw = profile.current_season
    if season_raw is None:
        season_text = "не указан"
    else:
        season_text = f"{season_raw} ({SEASON_RU.get(str(season_raw), season_raw)})"
    if profile.interests:
        interests_text = "; ".join(
            f"{CATEGORY_RU.get(category, category)} ({category}) — вес {weight:g}"
            for category, weight in profile.interests.items()
        )
    else:
        interests_text = "не заданы"
    start_time = 540 if profile.start_time is None else profile.start_time
    lines = [
        f"ПРОФИЛЬ {profile_name} — {title}",
        f"  Описание: {summary}",
        (
            f"  Бюджет: {profile.budget:.0f} ₽ | "
            f"Лимит времени: {profile.time_limit:.0f} мин "
            f"({profile.time_limit / 60.0:.1f} ч) | "
            f"Режим: {profile.mode} ({mode_ru})"
        ),
        (
            f"  Транспорт: {profile.transport} ({transport_ru}) | "
            f"Старт: {format_start_label(profile)}, отправление в {format_clock(float(start_time))}"
        ),
        f"  Интересы: {interests_text}",
        (
            f"  С детьми: {'да' if profile.with_children else 'нет'} | "
            f"Мин. доступность: {profile.accessibility_min} | "
            f"Сезон: {season_text} | "
            f"Погода: {profile.weather} ({weather_ru})"
        ),
    ]
    return lines


def format_solution_details(
    problem: Problem,
    solution: Solution,
    algorithm_name: str,
) -> List[str]:
    """Build a Russian step-by-step description of one solution."""
    route = solution.route
    graph = problem.graph
    attractions_by_id = {a.id: a for a in problem.attractions}
    if algorithm_name == "greedy":
        algorithm_ru = (
            "жадный алгоритм: на каждом шаге добавляет объект с лучшей "
            "полезностью на минуту в пределах времени и бюджета"
        )
    else:
        algorithm_ru = (
            "случайный перебор: пробует случайные наборы совместимых объектов "
            "и оставляет лучший по fitness (baseline)"
        )
    feasible_ru = "да" if route.feasible else "нет"
    if route.violations:
        feasible_ru += f" ({format_violations(route.violations)})"
    seed_text = solution.seed if solution.seed is not None else "-"
    lines = [
        f"  Алгоритм: {algorithm_name} — {algorithm_ru}",
        (
            f"  Итог: seed {seed_text} | объектов {len(route.attraction_ids)} | "
            f"fitness {route.fitness:.4f} | допустим: {feasible_ru} | "
            f"время {route.total_time:.1f} мин | "
            f"стоимость {route.total_cost:.0f} ₽ | "
            f"расстояние {route.total_distance_km:.1f} км | "
            f"работа {solution.elapsed_sec:.4f} с"
        ),
    ]
    if not route.attraction_ids:
        lines.append("  Маршрут пуст: ни один объект не прошёл ограничения.")
        return lines

    start_label = format_start_label(problem.profile)
    start_clock = 540.0 if problem.profile.start_time is None else float(problem.profile.start_time)
    lines.append("  Маршрут по шагам:")
    previous_index: Optional[int] = graph.start_index
    previous_name = f"старта — {start_label}"
    cumulative_time = 0.0
    cumulative_cost = 0.0
    cumulative_distance = 0.0
    for number, attraction_id in enumerate(route.attraction_ids, start=1):
        index = graph.index_by_id(attraction_id)
        attraction = attractions_by_id.get(attraction_id)
        if previous_index is not None:
            leg_distance = graph.distance(previous_index, index)
            leg_duration = graph.duration(previous_index, index)
            leg_text = (
                f"от {previous_name}: {leg_distance:.2f} км, "
                f"{leg_duration:.1f} мин в пути"
            )
        else:
            leg_distance = 0.0
            leg_duration = 0.0
            leg_text = "стартовая точка не задана — расстояние до объекта не считается"
        visit_duration = problem.objective.s_duration(index)
        cumulative_distance += leg_distance
        cumulative_time += leg_duration + visit_duration
        if attraction is not None:
            name = attraction.name or f"объект {attraction_id}"
            price_rub = attraction.price_rub
            cumulative_cost += float(price_rub)
            category_text = format_category(attraction.category)
            family_text = "да" if attraction.family_friendly else "нет"
            indoor_text = INDOOR_RU.get(
                attraction.indoor, f"тип {attraction.indoor}"
            )
            lines.append(f"    {number}) [{attraction_id}] {name}")
            lines.append(
                f"       категория: {category_text} | билет: {price_rub} ₽ | "
                f"осмотр: {visit_duration:.1f} мин | "
                f"S_eff (привлекательность): {problem.utility.s(index):.4f}"
            )
            lines.append(
                f"       доступность: {attraction.accessibility} | "
                f"для детей: {family_text} | тип объекта: {indoor_text}"
            )
        else:
            lines.append(f"    {number}) [{attraction_id}] объект отсутствует в CSV")
        lines.append(
            f"       {leg_text}; накоплено: ~{format_clock(start_clock + cumulative_time)} "
            f"(в пути и осмотре {cumulative_time:.1f} мин), "
            f"билетов на {cumulative_cost:.0f} ₽, пройдено {cumulative_distance:.1f} км"
        )
        previous_index = index
        previous_name = f"[{attraction_id}] {name}" if attraction is not None else f"[{attraction_id}]"
    lines.append(
        f"  Проверка итогов: суммарно в пути и на осмотр {cumulative_time:.1f} мин "
        f"при лимите {problem.profile.time_limit:.0f} мин, "
        f"билеты {cumulative_cost:.0f} ₽ при бюджете {problem.profile.budget:.0f} ₽, "
        f"общее расстояние {cumulative_distance:.1f} км."
    )
    return lines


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


def aggregate_algorithm_stats(
    profiles: Sequence[Tuple[str, UserProfile]],
    results: Dict[str, Dict[str, Solution]],
    profile_limits: Dict[str, float],
    algorithm_name: str,
) -> Dict[str, float]:
    """Feasibility rate and averages over feasible routes for one algorithm."""
    total_profiles = len(profiles)
    feasible_pairs = [
        (profile_name, results[profile_name][algorithm_name])
        for profile_name, _ in profiles
        if results[profile_name][algorithm_name].route.feasible
    ]
    feasible_count = len(feasible_pairs)
    stats: Dict[str, float] = {
        "feasible_count": float(feasible_count),
        "total_profiles": float(total_profiles),
        "feasibility_rate": (
            feasible_count / total_profiles if total_profiles else 0.0
        ),
        "avg_n_visited": 0.0,
        "avg_fitness": 0.0,
        "avg_time_ratio": 0.0,
    }
    if not feasible_pairs:
        return stats
    stats["avg_n_visited"] = sum(
        len(solution.route.attraction_ids) for _, solution in feasible_pairs
    ) / feasible_count
    stats["avg_fitness"] = sum(
        solution.fitness for _, solution in feasible_pairs
    ) / feasible_count
    ratios = [
        solution.route.total_time / profile_limits[profile_name]
        for profile_name, solution in feasible_pairs
        if profile_limits.get(profile_name, 0.0) > 0.0
    ]
    stats["avg_time_ratio"] = sum(ratios) / len(ratios) if ratios else 0.0
    return stats


def build_conclusion_lines(
    profiles: Sequence[Tuple[str, UserProfile]],
    results: Dict[str, Dict[str, Solution]],
    aggregates: Dict[str, Dict[str, float]],
) -> List[str]:
    """Short plain-text interpretation of the comparison."""
    total = len(profiles)
    greedy = aggregates["greedy"]
    random_stats = aggregates["random_search"]
    greedy_feasible = int(greedy["feasible_count"])
    greedy_losses = [
        profile_name
        for profile_name, _ in profiles
        if results[profile_name]["random_search"].fitness
        > results[profile_name]["greedy"].fitness
    ]
    sentences: List[str] = []
    if greedy_feasible == total:
        sentences.append(
            f"greedy устойчиво feasible ({greedy_feasible}/{total}) и покрывает "
            f"в среднем {greedy['avg_n_visited']:.1f} объекта на допустимый "
            f"маршрут, заполняя около {greedy['avg_time_ratio']:.0%} лимита "
            "времени (time_ratio)."
        )
    else:
        sentences.append(
            f"greedy feasible на {greedy_feasible}/{total} профилях и покрывает "
            f"в среднем {greedy['avg_n_visited']:.1f} объекта на допустимый "
            f"маршрут, заполняя около {greedy['avg_time_ratio']:.0%} лимита "
            "времени (time_ratio)."
        )
    if greedy_losses:
        listed = ", ".join(greedy_losses)
        sentences.append(
            f"При этом на {len(greedy_losses)}/{total} профилях ({listed}) он "
            "проигрывает random_search по fitness."
        )
    else:
        sentences.append(
            f"При этом на всех {total} профилях он выигрывает у random_search "
            "по fitness."
        )
    sentences.append(
        "Это связано с тем, что greedy оптимизирует локальный критерий "
        "S/время, а не глобальную F: исчерпывая лимиты времени и бюджета, он "
        "получает штраф по F̂2 и F̂3."
    )
    random_feasible = int(random_stats["feasible_count"])
    if random_feasible:
        random_detail = (
            f"средний fitness по допустимым маршрутам "
            f"{random_stats['avg_fitness']:.4f}"
        )
    else:
        random_detail = "допустимых маршрутов нет"
    sentences.append(
        f"random_search как baseline остаётся feasible только на "
        f"{random_feasible}/{total} профилях ({random_detail}) и часто "
        "нарушает время, бюджет или часы работы."
    )
    sentences.append(
        "Вывод: для оптимизации F нужны метаэвристики (SA/GA/ABC), которые "
        "умеют работать с глобальной целевой функцией."
    )
    return textwrap.wrap(" ".join(sentences), width=96)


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
    profile_limits: Dict[str, float] = {
        name: float(profile.time_limit or 0.0) for name, profile in profiles
    }

    for profile_name, profile in profiles:
        problem = build_problem_from_csv(
            args.csv, profile, matrices_dir=matrices_dir
        )
        problems[profile_name] = problem
        random_seed = profile_seed(profile_name)
        profile_results = {
            "greedy": greedy_cls(seed=BASE_SEED).solve(problem),
            "random_search": random_cls(seed=random_seed, k=args.k_random).solve(problem),
        }
        results[profile_name] = profile_results
        for algorithm_name in ("greedy", "random_search"):
            rows.append((profile_name, algorithm_name, profile_results[algorithm_name]))

    has_osrm = problems[profiles[0][0]].graph.has_osrm
    lines: List[str] = []
    lines.append("Algorithm comparison: greedy vs random_search")
    lines.append(
        f"Attractions: {problems[profiles[0][0]].n()} | "
        f"OSRM matrices used: {has_osrm} | random_search k={args.k_random} | "
        f"base seed={BASE_SEED}, random_search seed=base+hash(profile)"
    )
    lines.append(
        "Пояснения на русском: ниже для каждого профиля показаны его параметры, "
        "выбранные объекты и расстояния между соседними точками."
    )
    lines.append("")
    lines.append("=" * 80)
    lines.append("ПОДРОБНОЕ ОПИСАНИЕ ПРОФИЛЕЙ И МАРШРУТОВ")
    lines.append("=" * 80)
    for profile_name, profile in profiles:
        lines.append("")
        lines.extend(format_profile_block(profile_name, profile))
        problem = problems[profile_name]
        for algorithm_name in ("greedy", "random_search"):
            lines.append("")
            lines.extend(
                format_solution_details(
                    problem, results[profile_name][algorithm_name], algorithm_name
                )
            )
        lines.append("-" * 80)

    lines.append("")
    lines.append("=" * 80)
    lines.append("СВОДНАЯ ТАБЛИЦА И СРАВНЕНИЕ")
    lines.append("=" * 80)
    lines.append("")
    header = (
        f"{'profile':<18} | {'algorithm':<13} | {'seed':>10} | {'n_visited':>9} | "
        f"{'fitness':>10} | {'feasible':<8} | {'time_min':>8} | "
        f"{'time_ratio':>10} | {'cost_rub':>8} | {'distance_km':>11} | "
        f"{'elapsed_sec':>11} | route_ids"
    )
    lines.append(header)
    lines.append("-" * len(header))
    for profile_name, algorithm_name, solution in rows:
        route = solution.route
        time_limit = profile_limits.get(profile_name, 0.0)
        time_ratio = route.total_time / time_limit if time_limit > 0.0 else 0.0
        seed_value = solution.seed if solution.seed is not None else "-"
        lines.append(
            f"{profile_name:<18} | {algorithm_name:<13} | "
            f"{str(seed_value):>10} | "
            f"{len(route.attraction_ids):>9} | {route.fitness:>10.4f} | "
            f"{str(route.feasible):<8} | {route.total_time:>8.1f} | "
            f"{time_ratio:>10.2f} | "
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
    lines.append("Агрегаты по алгоритмам (средние по feasible-маршрутам):")
    agg_header = (
        f"{'algorithm':<13} | {'feasible':>8} | {'feasibility_rate':>16} | "
        f"{'avg_n_visited':>13} | {'avg_fitness':>11} | {'avg_time_ratio':>14}"
    )
    lines.append(agg_header)
    lines.append("-" * len(agg_header))
    aggregates: Dict[str, Dict[str, float]] = {}
    for algorithm_name in ("greedy", "random_search"):
        stats = aggregate_algorithm_stats(
            profiles, results, profile_limits, algorithm_name
        )
        aggregates[algorithm_name] = stats
        if stats["feasible_count"] > 0:
            avg_n_text = f"{stats['avg_n_visited']:.2f}"
            avg_fit_text = f"{stats['avg_fitness']:.4f}"
            avg_ratio_text = f"{stats['avg_time_ratio']:.2f}"
        else:
            avg_n_text = avg_fit_text = avg_ratio_text = "n/a"
        lines.append(
            f"{algorithm_name:<13} | "
            f"{int(stats['feasible_count'])}/{int(stats['total_profiles']):<6} | "
            f"{stats['feasibility_rate']:>16.2f} | "
            f"{avg_n_text:>13} | "
            f"{avg_fit_text:>11} | "
            f"{avg_ratio_text:>14}"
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

    lines.append("")
    lines.append("=" * 80)
    lines.append("ИТОГОВЫЙ ВЫВОД")
    lines.append("=" * 80)
    lines.extend(build_conclusion_lines(profiles, results, aggregates))

    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
