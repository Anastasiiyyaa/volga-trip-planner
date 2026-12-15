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
| `BOT_TOKEN` | токен устаревшего эталонного бота | пусто |

> Старые ключи GigaChat и токен бота были скомпрометированы: отзовите их в личном кабинете и используйте только новые значения через окружение. В коде и в `.env.example` реальных секретов нет.

## Запуск backend (Flask, порт 5000)

```bash
cd backend
py -3 -m venv .venv       # Linux/macOS: python3 -m venv .venv
# Windows: .venv\Scripts\activate ; Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy ..\.env.example .env # Linux/macOS: cp ../.env.example .env ; затем заполните .env
python app.py             # или: flask --app app run --host 0.0.0.0 --port 5000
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

## API

Контракт сохранён полностью: `/api/attractions`, `/api/attractions/<id>`, `/api/routes`, `/api/routes/<id>`, `/api/civilizations`, `/api/civilizations/<id>`, `/api/regions/<id>`, `/api/audio`, `/api/nearby`, `/api/question`, `/api/comments`, `/api/rate-answer`, `/api/generate-route`, `/api/status`, а также раздача файлов `/images/...`, `/audio/...`, `/uploads/comments/...`.
