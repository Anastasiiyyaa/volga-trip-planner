# Volga Trip Planner

Путеводитель по историческим достопримечательностям Поволжья: React + TypeScript на клиенте и Flask с чистой архитектурой на сервере.

- `frontend/` — Vite + React + TypeScript + react-router-dom, CSS-модули, визуально повторяет эталон из `turizm_web/frontend`.
- `backend/` — Flask: `api` (HTTP), `services` (бизнес-логика), `repositories` (CSV/FAISS), `rag`, `domain`, `utils`.
- `turizm_web/` в соседней папке — эталон дизайна и поведения. Он не удаляется и не импортируется продовым кодом; секреты из него удалены.

## Переменные окружения

Скопируйте `.env.example` в `.env` (или `backend/.env`) и заполните значения:

| Переменная | Назначение | По умолчанию |
| --- | --- | --- |
| `GIGACHAT_CREDENTIALS` | учётные данные GigaChat для RAG-ответов | пусто (RAG работает в fallback-режиме) |
| `GIGACHAT_MODEL` | модель GigaChat | `GigaChat` |
| `GIGACHAT_BASE_URL` | API GigaChat | `https://gigachat.devices.sberbank.ru/api/v1` |
| `FLASK_DEBUG` | debug-режим Flask | `false` |
| `CORS_ORIGINS` | разрешённые origin через запятую | `http://localhost:5173` |
| `HOST`, `PORT` | адрес запуска Flask | `0.0.0.0`, `5000` |
| `LOG_LEVEL` | уровень логирования | `INFO` |
| `FAISS_INDEX_PATH` | каталог индекса | `faiss_index` |
| `EMBEDDING_MODEL` | модель эмбеддингов | `cointegrated/rubert-tiny2` |
| `OSRM_MATRICES_DIR` | папка с матрицами OSRM `distance.npy`, `duration.npy`, `meta.json` | `data/matrices` (относительно `backend/`) |
| `ATTRACTIONS_CSV` | путь к CSV достопримечательностей | `data/attractions.csv` (относительно `backend/`) |
| `OSRM_URL` | адрес запущенного OSRM Table API (только для скрипта сборки матриц) | `http://localhost:5000` |
| `APP_ROLE` | роль приложения: `researcher` (доступен `/api/lab/experiment`) или `tourist` | `researcher` |
| `WEATHER_API_BASE` | базовый URL прогноза Open-Meteo | `https://api.open-meteo.com/v1/forecast` |
| `WEATHER_CACHE_TTL_SEC` | время жизни кэша погоды в памяти, сек | `7200` (2 часа) |
| `WEATHER_RAIN_THRESHOLD` | порог вероятности осадков (доля 0..1), при котором считается дождь | `0.6` |
| `TRAFFIC_ENABLED` | глобальный учёт пробок по умолчанию | `true` |
| `TRAFFIC_WEEKEND_FACTOR` | дополнительный множитель часового коэффициента в выходные | `0.9` |
| `TRAFFIC_OVERRIDE_TTL_MIN` | TTL ручного триггера «пробка» по умолчанию, мин | `60` |
| `TRAFFIC_DEFAULT_FACTOR` | множитель пробки по умолчанию для триггера/`force_traffic` | `2.0` |
| `RAIN_OVERRIDE_TTL_MIN` | TTL ручного триггера «дождь» по умолчанию, мин | `60` |
| `LATE_ARRIVAL_THRESHOLD_MIN` | допустимое опоздание при `mark-visited` без перестроения, мин | `20` |
| `AUTO_REPLAN_ENABLED` | автоматически перестраивать маршрут при опоздании (если клиент разрешил) | `true` |
| `API_DOCS_ENABLED` | включает Swagger UI `/api/docs` (OpenAPI JSON остаётся доступным); выключать в production | `true` |
| `API_DOCS_PATH` | путь к Swagger UI | `/api/docs` |
| `OPENAPI_PATH` | путь к OpenAPI JSON | `/api/openapi.json` |
| `BOT_TOKEN` | токен устаревшего эталонного бота | пусто |

> Старые ключи GigaChat и токен бота были скомпрометированы: отзовите их в личном кабинете и используйте только новые значения через окружение. В коде и в `.env.example` реальных секретов нет.

## Запуск backend (Flask, порт 5000)

```bash
cd backend
py -3 -m venv .venv       # Linux/macOS: python3 -m venv .venv
# Windows: .venv\Scripts\activate ; Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy ..\.env.example .env # Linux/macOS: cp ../.env.example .env ; затем заполните .env
py app.py             # или: flask --app app run --host 0.0.0.0 --port 5000
```

Приложение создаётся фабрикой `create_app()`. Ошибка инициализации RAG логируется, но не останавливает сервер: endpoint `/api/status` покажет `rag_available: false`.

## Запуск frontend (Vite, порт 5173)

```bash
cd frontend
npm install
npm run dev
```

Откройте <http://localhost:5173>. Dev-сервер проксирует `/api`, `/images`, `/audio` и `/uploads` на `http://localhost:5000`, поэтому бэкенд должен быть запущен рядом.

Проверка типов: `npm run typecheck`.

## Production-сборка

```bash
cd frontend
npm run build
```

Результат — `frontend/dist/`. Варианты раздачи:

1. **Flask рядом**: если каталог `frontend/dist/` существует, корневой маршрут Flask отдаёт `index.html` из него, а статика — из `dist/assets`; API продолжает работать на тех же адресах.
2. **Отдельный nginx**: раздайте `frontend/dist/` как статку, а `location /api/`, `/images/`, `/audio/`, `/uploads/` проксируйте на `http://127.0.0.1:5000`. В `CORS_ORIGINS` укажите домен фронтенда.

Пример nginx:

```nginx
location / {
    root /path/to/volga-trip-planner/frontend/dist;
    try_files $uri $uri/ /index.html;
}
location ~ ^/(api|images|audio|uploads)/ {
    proxy_pass http://127.0.0.1:5000;
}
```

## Пересборка FAISS-индекса

Готовый индекс лежит в `backend/faiss_index/`. Чтобы перестроить его из PDF/TXT/QA-CSV:

```bash
cd backend
python scripts/build_faiss_index.py   # Windows без активированного venv: py -3 scripts/build_faiss_index.py
```

Источники: `backend/data/raw_pdfs/`, `backend/data/raw_txt/`, `backend/data/БД/*.csv`. Скрипт использует `rag/data_processor.py` и `rag/indexer.py`; ноутбук `backend/notebooks/rag.ipynb` оставлен только как артефакт исследования и в продовом коде не используется.

## Алгоритмическое ядро (`backend/core`)

`backend/core/` — изолированная библиотека на чистом Python (стандартная библиотека и опционально `numpy` для чтения `.npy`), без Flask, LangChain, FAISS, `requests` и pandas. Она содержит данные, граф, полезность, целевую функцию, ограничения, оценку маршрута и базовые алгоритмы `greedy` и `random_search`; SA, GA, GRASP, ABC, 2-opt и гибриды появятся на следующем этапе.

- `models.py` — dataclass'ы (`Attraction`, `WorkingHours`, `TimeSlot`, `UserProfile`, `Route`, `RouteEval`, `Solution`).
- `data.py` — загрузка `attractions.csv` и парсер `working_hours`.
- `graph.py` — `TravelGraph`: матрицы OSRM из `OSRM_MATRICES_DIR` (`distance.npy`, `duration.npy`, `meta.json`) либо legacy JSON-кэш `osrm_matrix_*.{dist,time,meta}.json` (выравнивание по id и координатам), иначе Haversine (car 60 км/ч, foot 5 км/ч).
- `utility.py` — `UtilityCalculator` (веса Саати, сезонность, погодный коэффициент).
- `objective.py` — `ObjectiveFunction` с режимами `balanced`, `budget`, `express`.
- `constraints.py` — `ConstraintChecker` (время, бюджет, доступность, family-friendly, часы работы, дубликаты).
- `route_evaluator.py`, `problem.py`, `metrics.py` — сборка `Problem`, оценка маршрута и метрики.
- `traffic.py` — `TrafficModel` (зоны и почасовые/будние коэффициенты), `TrafficOverrides` (ручные дождь/пробка с TTL в памяти) и `apply_traffic(graph, model, overrides, start_minute, start_weekday)`, возвращающий копию графа с изменёнными длительностями, но неизменными расстояниями.
- `algorithms/` — `Protocol Optimizer`, `BaseOptimizer`, реализации `GreedyAlgorithm` (`greedy.py`) и `RandomSearch` (`random_search.py`), реестр `ALGORITHMS = {"greedy": ..., "random_search": ...}` и `get_algorithm(name)`.

`OSRM_MATRICES_DIR` указывает на папку с `distance.npy` и `duration.npy`. Если папка пуста или файлов нет — ядро автоматически переходит на Haversine и пишет warning в лог. Готовые матрицы для 140 объектов уже лежат в `backend/data/matrices/`.

Smoke-тест ядра (наивный маршрут, без алгоритмов оптимизации):

```bash
cd backend
python scripts/check_core.py            # использует OSRM-матрицы из OSRM_MATRICES_DIR
python scripts/check_core.py --no-osrm  # принудительно Haversine
```

Скрипт выводит число загруженных объектов, признак использования OSRM, первые 5 значений `S_effective`, метрики наивного маршрута и нарушения (если маршрут недопустим). В Windows без активированного venv используйте `py -3` или `.venv\Scripts\python.exe`.

### Демонстрация алгоритмов (`check_algos.py`)

Скрипт запускает `greedy` и `random_search` на пяти профилях, замеряет время работы и сравнивает маршруты. Для `random_search` seed вычисляется по профилю: `BASE_SEED + hash(profile_name)` (стабильный 32-битный хеш от MD5, чтобы результат воспроизводился между запусками), а размер случайного подмножества ограничен `max(1, int(time_limit / 60))` (не более 10 объектов). Без OSRM (Haversine) маршруты и цифры могут отличаться — это нормально:

```bash
cd backend
python scripts/check_algos.py                 # OSRM-матрицы из OSRM_MATRICES_DIR (по умолчанию data/matrices)
python scripts/check_algos.py --no-osrm       # принудительно Haversine
python scripts/check_algos.py --k-random 100  # число попыток random_search (по умолчанию 200)
# дополнительные опции: --csv PATH, --matrices-dir PATH
```

Сначала скрипт выводит **подробные русские пояснения**: параметры каждого профиля, пошаговый маршрут с названиями и категориями объектов, ценой билета, временем осмотра и `S_eff`, расстоянием и временем в пути от предыдущей точки, а также проверку итогов против лимитов. Затем идёт сводная часть:

- **Сводная таблица** `profile | algorithm | seed | n_visited | fitness | feasible | time_min | time_ratio | cost_rub | distance_km | elapsed_sec | route_ids` — по две строки на профиль (greedy и random_search). `seed` — использованное зерно, `n_visited` — число объектов в маршруте, `fitness` — значение целевой функции (больше — лучше), `feasible` — нет ли нарушений ограничений, `time_min` / `cost_rub` / `distance_km` — суммарные время, стоимость и расстояние, `time_ratio = time_min / time_limit` — насколько маршрут заполняет лимит времени, `elapsed_sec` — время работы алгоритма, `route_ids` — первые 6 id маршрута (дальше `...(+N)`).
- **Non-feasible routes** — список недопустимых маршрутов с причинами (например, `time`, `hours:80`). У `random_search` они ожидаемы: baseline не проверяет время, бюджет и часы работы при генерации, а штраф `ConstraintChecker` делает fitness сильно отрицательным.
- **Per-profile winners** — победитель по fitness в каждом профиле и абсолютная разница `delta`.
- **Average fitness** — средний fitness по профилям и число побед `greedy`.
- **Агрегаты по алгоритмам** — `feasibility_rate` (доля feasible-профилей), `avg_n_visited`, `avg_fitness` и `avg_time_ratio` (средние по feasible-маршрутам; `n/a`, если допустимых маршрутов нет).
- **Greedy route similarity (Jaccard)** — попарное сходство множеств id greedy-маршрутов `|A∩B| / |A∪B|` для всех пар профилей и минимальное значение. Чем меньше Jaccard, тем сильнее персонализация.
- **Итоговый вывод** — короткий текст о том, что greedy устойчиво feasible и заполняет лимит времени, но на части профилей проигрывает random_search по fitness из-за локального критерия `S/время`; для оптимизации глобальной `F` нужны метаэвристики (SA/GA/ABC).

Профили и почему маршруты различаются:

- `balanced_tourist` — сбалансированный автомобильный маршрут (бюджет 5000 ₽, 480 мин, интересы: музеи, древние места, церкви).
- `budget_tourist` — жёсткий бюджет 1000 ₽ и режим `budget` с интересами к древним местам и курганам: greedy держит стоимость в пределах лимита (около 100 ₽).
- `express_tourist` — всего 240 мин и режим `express` с интересами к музеям и крепостям: маршрут короче по времени, но плотнее по числу точек.
- `rainy_family` — дождь, поездка с детьми (`with_children=True`, `accessibility_min=1`, 360 мин): отсекаются объекты без family-friendly/доступности, а погодный коэффициент снижает привлекательность открытых мест — greedy берёт закрытые объекты.
- `foot_center` — дополнительный короткий профиль по центру (180 мин, режим `express`): компактный маршрут, даёт наибольший контраст с длинными автомобильными профилями.

Что ожидать (для закоммиченных OSRM-матриц, `BASE_SEED=42`, `k=200`): все 5 greedy-маршрутов feasible, средний fitness около `-0.1874`, в среднем 8.2 объекта и `time_ratio≈0.90`; greedy выигрывает в среднем по fitness с большим отрывом (около `-0.19` против `-535.37` у `random_search`) и выигрывает в 4 из 5 профилей — на `balanced_tourist` короткий допустимый случайный маршрут из 3 объектов может иметь fitness чуть выше (это честное поведение baseline); `random_search` feasible на 1 из 5 профилей; минимальный Jaccard `0.4444` (порог приёмки — меньше `0.8` хотя бы у одной пары); `budget_tourist` укладывается в 1000 ₽, `express_tourist` — в 240 мин, в `rainy_family` нет объектов с `family_friendly=0`. С `--no-osrm`: greedy feasible 5/5, средний fitness `-0.1891`, `random_search` — `-286.25` и feasible на 2/5, минимальный Jaccard `0.4167`. Скрипт завершается с кодом 0, если не было исключений.

Использование реестра из кода:

```python
from core.algorithms import get_algorithm

algorithm = get_algorithm("greedy")(seed=42)
solution = algorithm.solve(problem)
print(solution.route.attraction_ids, solution.fitness)
```

Пересборка матриц через OSRM. Сервис OSRM должен быть уже поднят отдельно (например, `start_osrm.bat` из соседней папки `models/`); скрипт не запускает Docker/OSRM, а только делает HTTP-запросы к `OSRM_URL`:

```bash
cd backend
python scripts/build_osrm_matrices.py --force
# с явными параметрами:
python scripts/build_osrm_matrices.py --csv data/attractions.csv --out-dir data/matrices --osrm-url http://localhost:5000 --force
```

Без `--force` при существующих файлах скрипт запросит подтверждение. Результат: `distance.npy` (км), `duration.npy` (минуты) и `meta.json`. Папку `models/osrm_cache` с legacy JSON-кэшем можно указать в `OSRM_MATRICES_DIR` напрямую — `TravelGraph` поддерживает этот формат и выравнивает строки по id/координатам.

## API

Контракт сохранён полностью: `/api/attractions`, `/api/attractions/<id>`, `/api/routes`, `/api/routes/<id>`, `/api/civilizations`, `/api/civilizations/<id>`, `/api/regions/<id>`, `/api/audio`, `/api/nearby`, `/api/question`, `/api/comments`, `/api/rate-answer`, `/api/generate-route`, `/api/status`, а также раздача файлов `/images/...`, `/audio/...`, `/uploads/comments/...`.

## Swagger UI и OpenAPI (этап C.2)

Документация API собирается из описаний в `backend/api/` (OpenAPI 3.0.3):

- **Swagger UI**: <http://localhost:5000/api/docs>
- **OpenAPI JSON**: <http://localhost:5000/api/openapi.json>

Выбран минимальный вариант — **Flasgger 0.9.7.1** (`backend/api/docs.py`): в проекте `api/schemas.py` — обычные dataclass'ы с ручными валидаторами, поэтому перевод на Pydantic/spectree или flask-smorest потребовал бы рефакторинга blueprints и контрактов. Flasgger не трогает существующие роуты: пути лежат по модулям (`openapi_route.py`, `openapi_lab.py`, `openapi_legacy.py`, агрегатор `openapi_paths.py`), а все модели — в `openapi_components.py` (`components.schemas`).

В Swagger UI видны теги и группы эндпоинтов:

- `route` — `POST /api/route/optimize`, `/replan`, `/mark-visited`, `/trigger`, `GET /api/route/algorithms`, `/overrides`;
- `lab` — `POST /api/lab/experiment` (роль `researcher`);
- `attractions` — `GET /api/attractions`, `GET /api/attractions/{attr_id}`, `POST /api/nearby`;
- `routes` — `GET /api/routes`, `GET /api/routes/{route_id}`, `POST /api/generate-route`;
- `civilizations` — `GET /api/civilizations`, `GET /api/civilizations/{civ_id}`;
- `regions` — `GET /api/regions/{region_id}`;
- `comments` — `GET/POST /api/comments`;
- `ratings` — `POST /api/rate-answer`;
- `audio` — `POST /api/audio`;
- `rag` — `POST /api/question`;
- `system` — `GET /api/status`.

В `components.schemas` зарегистрированы `RouteRequest`, `ReplanRequest`, `MarkVisitedRequest`, `MarkVisitedResponse`, `TriggerRequest`, `TriggerResponse`, `OverridesResponse`, `RoutePoint`, `RouteResponse`, `AlgorithmInfo`, `AlgorithmsResponse`, `ExperimentRequest`, `ExperimentResponse`, `Attraction`, `Route`, `Civilization`, `Region`, `Comment`, `RatingRequest`, `ErrorResponse` и вспомогательные схемы; у каждой есть описание, `required` и примеры. Примеры не содержат секретов и локальных URL.

Как попробовать `optimize` прямо из UI: откройте `/api/docs` → тег **route** → `POST /api/route/optimize` → **Try it out** → подставленное тело с `"mode": "balanced"`, `"algorithm": "greedy"`, `"seed": 42` → **Execute**. Ответ `200` содержит `RouteResponse` (`route`, `fitness`, `feasible`, `meta`); при `"budget": -1` вернётся `400`, при `"algorithm": "nope"` — `422` со списком доступных алгоритмов.

Доступ к Swagger UI ограничен: он открывается только при `APP_ROLE=researcher` (значение по умолчанию; если роль не задана, docs доступны) или `APP_ROLE=dev`; при `APP_ROLE=tourist` или `API_DOCS_ENABLED=false` `before_request` возвращает `403` (`{"error": "API documentation is disabled"}`). `GET /api/openapi.json` остаётся доступным всегда — для генерации SDK. В production выключите UI одним из способов:

```bash
APP_ROLE=tourist          # или
API_DOCS_ENABLED=false
```

Переменные `API_DOCS_ENABLED=true`, `API_DOCS_PATH=/api/docs`, `OPENAPI_PATH=/api/openapi.json` добавлены в `backend/config.py` и `backend/.env.example`.

## HTTP API маршрутов, погоды и пробок (этап C)

Новые endpoint'ы работают поверх `core/` (полный граф OSRM/Haversine пересобирается на каждый запрос; OSRM из кода не вызывается) и не меняют контракт старых маршрутов.

| Метод и путь | Назначение |
| --- | --- |
| `POST /api/route/optimize` | Построить маршрут по профилю пользователя с учётом погоды и пробок. |
| `POST /api/route/replan` | Перестроить маршрут из `current_position` без посещённых объектов. |
| `GET /api/route/algorithms` | Список зарегистрированных алгоритмов, их описания и параметры. |
| `POST /api/route/mark-visited` | Отметить посещение объекта; при опоздании выше порога — авто-репланирование. |
| `POST /api/route/trigger` | Ручной триггер `rain` / `traffic` / `late`; сам маршрут не перестраивает. |
| `GET /api/route/overrides` | Снимок активных ручных переопределений дождя и пробок. |
| `POST /api/lab/experiment` | Серия прогонов алгоритмов по сидам (роль `researcher`, не более 50 прогонов). |

Ошибки: `400` — некорректные поля/значения, `422` — неизвестный алгоритм (в теле есть `available` и `available_algorithms`), `403` — `/api/lab/experiment` при `APP_ROLE != researcher`, `500` — непредвиденная ошибка (логируется, клиенту отдаётся `{"error": "Internal server error"}`).

### Примеры запросов и ответов

`POST /api/route/optimize`:

```bash
curl -s -X POST http://localhost:5000/api/route/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "budget": 5000,
    "time_limit": 480,
    "mode": "balanced",
    "transport": "car",
    "start_point": [55.7963, 49.1088],
    "start_time": 540,
    "start_weekday": 0,
    "current_season": "s",
    "preferences": {"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
    "weather_override": "clear",
    "seed": 42
  }'
```

Ответ (для OSRM-матриц из репозитория; массив `route` сокращён до одного элемента):

```json
{
  "route": [
    {
      "attraction_id": 124,
      "name": "Петропавловский собор",
      "arrival_time": 0,
      "arrival_clock": "09:00",
      "visit_duration_min": 30.0,
      "cost_rub": 0.0,
      "leg_distance_km": 0.0596,
      "leg_duration_min": 0.0596,
      "leg_duration_effective_min": 0.1394,
      "S_effective": 0.5881,
      "category": "churches",
      "region": "tatarstan"
    }
  ],
  "n_visited": 9,
  "total_utility": 4.47836,
  "total_time_min": 450.24,
  "total_time_limit_min": 480,
  "total_cost_rub": 480.0,
  "total_budget_rub": 5000.0,
  "total_distance_km": 10.73,
  "feasible": true,
  "violations": [],
  "fitness": -0.2271,
  "algorithm": "greedy",
  "elapsed_sec": 0.004,
  "iterations": 9,
  "history": [],
  "weather": "clear",
  "traffic_applied": true,
  "replan_triggered": false,
  "replan_reason": null,
  "overrides_active": {"rain": false, "traffic_factor": null},
  "meta": {
    "algorithm": "greedy",
    "elapsed_sec": 0.004,
    "iterations": 9,
    "n_visited": 9,
    "seed": 42,
    "traffic_enabled": true,
    "traffic_multiplier": 2.34,
    "weather": "clear"
  }
}
```

`arrival_time` — минуты от старта поездки, `arrival_clock` — время на часах (`start_time + arrival_time`); `leg_duration_effective_min` — длительность плеча с учётом пробок, `leg_duration_min` — базовое время OSRM/Хаверсина. `meta.traffic_multiplier` — средний множитель пробок по рёбрам маршрута. Полезные флаги запроса: `force_rain: true` (требует `start_point`, иначе `400`) ставит дождевой override в `start_point` на `rain_ttl_min` минут; `force_traffic: true` (тоже требует `start_point`) ставит override пробки с `traffic_factor` на `traffic_ttl_min`; `traffic_override` — единый отладочный множитель для всех рёбер; `traffic_enabled: false` отключает и модель пробок, и override (если override при этом активен, в `meta` появляется `traffic_override_disabled: true`); `weather_override: "clear" | "rain" | "unknown"` задаёт погоду вручную без запроса к Open-Meteo. При `budget: 0` остаются только бесплатные объекты; при крошечном `time_limit`, когда не помещается ни один объект, возвращается `200` с пустым допустимым маршрутом.

`POST /api/route/replan` — те же поля профиля плюс `current_position`, `visited_ids` и необязательный `replan_reason`:

```bash
curl -s -X POST http://localhost:5000/api/route/replan \
  -H "Content-Type: application/json" \
  -d '{
    "budget": 5000, "time_limit": 480, "mode": "balanced", "transport": "car",
    "start_point": [55.7963, 49.1088], "start_time": 540, "start_weekday": 0,
    "current_season": "s", "preferences": {"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
    "weather_override": "clear", "seed": 42,
    "current_position": [55.799444, 49.104167],
    "visited_ids": [124, 132],
    "replan_reason": "manual"
  }'
```

В ответе `replan_triggered: true`, `replan_reason: "manual"`, посещённые id исключены из `route`, первое плечо считается по Хаверсину от `current_position`, а в `meta` добавляются `replan: true`, `visited_ids`, `current_position`, `replan_reason`. Без `current_position` — `400`.

`GET /api/route/algorithms`:

```bash
curl -s http://localhost:5000/api/route/algorithms
```

```json
{
  "algorithms": [
    {
      "name": "greedy",
      "description": "Жадный алгоритм: ...",
      "params": {"seed": "seed для совместимости интерфейса (алгоритм детерминирован)"}
    },
    {
      "name": "random_search",
      "description": "Случайный перебор (baseline): ...",
      "params": {"seed": "начальное зерно генератора случайных чисел", "k": "число случайных попыток (по умолчанию 200)"}
    }
  ],
  "available_seeds": []
}
```

`POST /api/route/mark-visited` — `attraction_id` должен быть из `attractions.csv`, `actual_arrival_time_min` — факт. время прибытия в минутах от старта плана, `actual_arrival_time_min - planned.arrival_time = deviation_min`. Перестроение происходит только если `deviation_min > LATE_ARRIVAL_THRESHOLD_MIN`, `replan_if_late: true`, `AUTO_REPLAN_ENABLED=true`, передан `base_request` и есть активный план; для перестроения нужен `current_position`, иначе `400`.

```bash
curl -s -X POST http://localhost:5000/api/route/mark-visited \
  -H "Content-Type: application/json" \
  -d '{
    "attraction_id": 124,
    "actual_arrival_time_min": 25,
    "current_position": [55.799444, 49.104167],
    "replan_if_late": true,
    "base_request": {
      "budget": 5000, "time_limit": 480, "mode": "balanced", "transport": "car",
      "start_point": [55.7963, 49.1088], "start_time": 540, "start_weekday": 0,
      "current_season": "s", "preferences": {"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
      "weather_override": "clear", "seed": 42
    }
  }'
```

Ответ без перестроения (например, отклонение `+5`):

```json
{"visited_ids": [124], "deviation_min": 5, "replan_triggered": false, "replan_reason": null, "route": null}
```

Ответ с перестроением (отклонение `+25`): `deviation_min: 25`, `replan_triggered: true`, `replan_reason: "time_deviation"`, `route` — полный `RouteResponse` с `replan_triggered: true`, `replan_reason: "time_deviation"` и `meta.replan_reason: "time_deviation"`. Раннее прибытие даёт отрицательное `deviation_min` и никогда не перестраивает маршрут. Если активного плана нет, возвращается `replan_reason: "no_plan"` и `route: null`. Неизвестный `attraction_id` или отрицательное время — `400`.

`POST /api/route/trigger` — только выставляет override (или пишет запись в лог для `late`) и **никогда** не перестраивает маршрут; клиент сам решает, вызывать ли `/replan`. Повторный триггер в той же точке (координаты округляются до 3 знаков, ~100 м) перезаписывает фактор/TTL. Ответ: `{"kind": ..., "expires_at": <unix time>, "overrides_active": {"rain": bool, "traffic_factor": число|null}}`.

```bash
# дождь в точке на 60 минут
curl -s -X POST http://localhost:5000/api/route/trigger \
  -H "Content-Type: application/json" \
  -d '{"kind": "rain", "position": [55.7963, 49.1088], "ttl_min": 60}'

# пробка с множителем 2.0
curl -s -X POST http://localhost:5000/api/route/trigger \
  -H "Content-Type: application/json" \
  -d '{"kind": "traffic", "position": [55.7963, 49.1088], "factor": 2.0, "ttl_min": 60}'

# сообщение об опоздании (только лог, без изменения overrides)
curl -s -X POST http://localhost:5000/api/route/trigger \
  -H "Content-Type: application/json" \
  -d '{"kind": "late", "position": [55.7963, 49.1088], "ttl_min": 30, "session_id": "demo"}'
```

`GET /api/route/overrides`:

```bash
curl -s http://localhost:5000/api/route/overrides
```

```json
{
  "rain_points": [[55.796, 49.109]],
  "traffic_points": [[55.796, 49.109, 2.0]]
}
```

`POST /api/lab/experiment` — роль `researcher` (иначе `403`), `algorithms` — непустой список известных алгоритмов (иначе `422` со списком доступных), `runs` ≤ 50 (иначе `400`), `seeds` опционально (иначе `base.seed + 0..runs-1`). Прогоны выполняются последовательно и не перезаписывают активный план.

```bash
curl -s -X POST http://localhost:5000/api/lab/experiment \
  -H "Content-Type: application/json" \
  -d '{
    "base": {
      "budget": 5000, "time_limit": 480, "mode": "balanced", "transport": "car",
      "start_point": [55.7963, 49.1088], "start_time": 540, "start_weekday": 0,
      "current_season": "s", "preferences": {"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
      "weather_override": "clear", "seed": 42
    },
    "algorithms": ["greedy", "random_search"],
    "runs": 2
  }'
```

Ответ содержит `results` (по элементу на алгоритм×сид: `algorithm`, `seed`, `fitness`, `feasible`, `n_visited`, `elapsed_sec`, `iterations`) и `summary` (по алгоритму: `mean_fitness`, `std_fitness`, `best_fitness`, `mean_n_visited`, `mean_elapsed_sec`, `feasibility_rate`).

### Семантика погоды

`WeatherService` (`backend/services/weather_service.py`) определяет статус `clear | rain | unknown` в порядке приоритета:

1. **Ручной override** в `TrafficOverrides` (триггер `rain` или `force_rain=true`) — всегда `rain`.
2. **Кэш в памяти процесса** по ключу `(round(lat, 3), round(lon, 3))` с TTL `WEATHER_CACHE_TTL_SEC` (по умолчанию 2 часа). Успешные ответы `clear`/`rain` кэшируются, поэтому Open-Meteo не вызывается на каждый запрос.
3. **Open-Meteo** (`WEATHER_API_BASE`, HTTP через стандартную библиотеку `urllib`, без `requests`): запрашивается почасовой `precipitation_probability` на текущий и следующие ~2 часа; если максимум ≥ `WEATHER_RAIN_THRESHOLD * 100%`, статус `rain`, иначе `clear`.

Любая сетевая/разборная ошибка логируется как warning и возвращает `unknown` **без кэширования**; `unknown` трактуется `UtilityCalculator` как `clear` (`K_weather = 1.0`). Для коэффициента `K_weather` открытые объекты в дождь получают понижающий коэффициент, закрытые — нет. `weather_override` в запросе полностью обходит сеть и override-хранилище (`clear`, `rain` или `unknown`). `force_rain=true` без `start_point` — `400`.

### Семантика пробок

Пробки — это множитель к **времени** OSRM/Хаверсина, физическое расстояние не меняется (подход time-dependent VRP, TDVRP: скорость зависит от времени/зоны, а не длина рёбер). `TrafficModel` (`backend/core/traffic.py`) задаёт зоны Казани (центр 1.3, спальные районы 1.1, выездные трассы 1.2, прочие 1.0) и почасовые коэффициенты для будней (07–09 — 1.8, 10–16 — 1.1, 17–19 — 1.9, 20–21 — 1.0, ночь — 0.8); в выходные берётся свой набор часовых коэффициентов, умноженный на `TRAFFIC_WEEKEND_FACTOR` (0.9). Множитель ребра = `max(модель(from,to), override(from), override(to))`, где override — ручной триггер пробки в точке. В этом MVP для всех рёбер используется один и тот же час старта (`start_time`), без накопления времени по маршруту (см. комментарий в `apply_traffic`).

- `traffic_enabled=false` (в запросе или `TRAFFIC_ENABLED=false` в окружении) отключает и модель, и override — эффективные длительности плеч равны базовым; если при этом активен override или передан `traffic_override`, в `meta` выставляется `traffic_override_disabled: true`.
- `traffic_override: 2.0` в запросе — единый отладочный множитель всех рёбер (также игнорируется при `traffic_enabled=false`).
- `force_traffic: true` требует `start_point` (иначе `400`) и ставит override в `start_point` с `traffic_factor` и `traffic_ttl_min`.
- Ручные override'ы (`rain`, `traffic`) хранятся **только в памяти процесса** (не в БД; для продакшена — Redis/таблица) в `TrafficOverrides`: ключ `(kind, round(lat,3), round(lon,3))`, поэтому дождь и пробка в одной точке сосуществуют независимо. TTL отсчитывается по `time.monotonic()`, истёкшие записи удаляются при каждом обращении/`snapshot`; `ttl_min: 0` истекает сразу. Содержимое видно через `GET /api/route/overrides`.

### Проверка API (`test_api.py`)

```bash
cd backend
python scripts/test_api.py                                   # Flask test client: сервер и интернет не нужны
python scripts/test_api.py --base-url http://127.0.0.1:5000  # те же проверки против запущенного сервера
```

В режиме по умолчанию скрипт создаёт приложение через `create_app()`, подменяет `_fetch_open_meteo` детерминированной ясной погодой и сам очищает override'ы/кэш. При `--base-url` запросы идут по HTTP через `urllib`; очистка override'ов делается триггерами с `ttl_min: 0`, а проверки, требующие доступа к внутренним объектам (роль `tourist`, `no_plan`, сетевая ошибка погоды, переключение `API_DOCS_ENABLED`), выполняются только в режиме test client. Профили передают `weather_override`, чтобы результат не зависел от сети.

Скрипт выполняет 16 проверок: (1) optimize на пяти профилях и поля `RouteResponse`/`meta`; (2) `/algorithms`, `400/422`, `budget=0`, `time_limit=1`, `unknown weather = clear` и сетевая ошибка → `unknown`; (3) `force_rain` и сравнение `clear/rain` по `K_weather`; (4) утренний час > обеденного в ядре и `traffic_enabled=false` как baseline; (5) replan без посещённых и с первым плечом от `current_position`; (6) lab experiment, summary, ошибки и роль; (7–9) `mark-visited`: `+5` без перестроения, `+25` → `time_deviation`, `replan_if_late=false`, раннее прибытие, `no_plan`, `400`; (10) дождевой триггер без авто-реплана; (11) триггеры `traffic`/`late` и `traffic_enabled=false`; (12) снимок `/overrides` и TTL=0; (13) юнит-проверка `TrafficOverrides` без Flask; (14) `/api/docs` отдаёт `200 text/html`, а `/api/openapi.json` — валидный JSON с `info.title = Volga Trip Planner API`, всеми 7 новыми и 14 старыми путями, методами и ответами `200`, а также обязательными `components.schemas`; (15) валидация спецификации через `openapi-spec-validator` (если пакет не установлен — печатается warning и проверка пропускается); (16) при `APP_ROLE=tourist` и `API_DOCS_ENABLED=false` `/api/docs` возвращает `403`, а `/api/openapi.json` остаётся `200`.

В конце печатается таблица `№ | Проверка | Статус | Время | Детали` и итог `Итого: 16/16 проверок пройдено, FAIL: 0`; код возврата `0` только если прошли все проверки.
