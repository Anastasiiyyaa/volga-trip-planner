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

`backend/core/` — изолированная библиотека на чистом Python (стандартная библиотека и опционально `numpy` для чтения `.npy`), без Flask, LangChain, FAISS, `requests` и pandas. Она содержит данные, граф, полезность, целевую функцию, ограничения и оценку маршрута; реализации алгоритмов оптимизации появятся на следующем этапе.

- `models.py` — dataclass'ы (`Attraction`, `WorkingHours`, `TimeSlot`, `UserProfile`, `Route`, `RouteEval`, `Solution`).
- `data.py` — загрузка `attractions.csv` и парсер `working_hours`.
- `graph.py` — `TravelGraph`: матрицы OSRM из `OSRM_MATRICES_DIR` (`distance.npy`, `duration.npy`, `meta.json`) либо legacy JSON-кэш `osrm_matrix_*.{dist,time,meta}.json` (выравнивание по id и координатам), иначе Haversine (car 60 км/ч, foot 5 км/ч).
- `utility.py` — `UtilityCalculator` (веса Саати, сезонность, погодный коэффициент).
- `objective.py` — `ObjectiveFunction` с режимами `balanced`, `budget`, `express`.
- `constraints.py` — `ConstraintChecker` (время, бюджет, доступность, family-friendly, часы работы, дубликаты).
- `route_evaluator.py`, `problem.py`, `metrics.py` — сборка `Problem`, оценка маршрута и метрики.
- `algorithms/` — заготовка: `Protocol Optimizer`, `BaseOptimizer` и пустой реестр `ALGORITHMS`.

`OSRM_MATRICES_DIR` указывает на папку с `distance.npy` и `duration.npy`. Если папка пуста или файлов нет — ядро автоматически переходит на Haversine и пишет warning в лог. Готовые матрицы для 140 объектов уже лежат в `backend/data/matrices/`.

Smoke-тест ядра (без алгоритмов):

```bash
cd backend
python scripts/check_core.py            # использует OSRM-матрицы из OSRM_MATRICES_DIR
python scripts/check_core.py --no-osrm  # принудительно Haversine
```

Скрипт выводит число загруженных объектов, признак использования OSRM, первые 5 значений `S_effective`, метрики наивного маршрута и нарушения (если маршрут недопустим). В Windows без активированного venv используйте `py -3` или `.venv\Scripts\python.exe`.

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
