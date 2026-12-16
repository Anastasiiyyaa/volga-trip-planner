"""Application factory for the Volga Trip Planner Flask backend.

Run from the ``backend`` directory (e.g. ``py -3 app.py`` or
``flask --app app run``). All routes live in ``api`` blueprints.
"""

from __future__ import annotations

import logging
from typing import Any

from flask import Flask
from flask_cors import CORS

import config
from api import register_blueprints
from api.docs import register_openapi
from repositories.faiss_repo import FaissRepository
from services import ServiceContainer, create_services
from services.rag_service import RagService
from utils.logging import configure_logging, get_logger

logger = get_logger("app")


def create_app() -> Flask:
    """Create and configure a Flask application instance."""
    configure_logging(config.LOG_LEVEL)
    logging.info("Starting application with log level %s", config.LOG_LEVEL)

    app = Flask(__name__, static_folder=None)
    CORS(app, origins=config.CORS_ORIGINS)

    services: ServiceContainer = create_services()
    app.extensions["services"] = services

    try:
        app.extensions["rag"] = RagService(
            faiss_repository=FaissRepository(),
            index_path=config.FAISS_INDEX_PATH,
            embedding_model=config.EMBEDDING_MODEL,
            credentials=config.GIGACHAT_CREDENTIALS,
            model=config.GIGACHAT_MODEL,
            base_url=config.GIGACHAT_BASE_URL,
        )
        logger.info("RAG service initialised")
    except Exception as exc:
        logger.exception("Failed to initialise RAG service: %s", exc)
        app.extensions["rag"] = None

    register_blueprints(app)
    register_openapi(app)
    logger.info("Registered %d URL rules", len(list(app.url_map.iter_rules())))
    return app


if __name__ == "__main__":
    application: Flask = create_app()
    application.run(debug=config.FLASK_DEBUG, host=config.HOST, port=config.PORT)
