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
