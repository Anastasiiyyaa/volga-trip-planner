"""Persistence layer: CSV repositories and the lazy FAISS loader."""

from __future__ import annotations

from repositories.attractions_repo import AttractionsRepository
from repositories.civilizations_repo import CivilizationsRepository
from repositories.comments_repo import CommentsRepository
from repositories.csv_repository import CsvRepository
from repositories.faiss_repo import FaissRepository
from repositories.ratings_repo import RatingsRepository
from repositories.regions_repo import RegionsRepository
from repositories.routes_repo import RoutesRepository

__all__ = [
    "AttractionsRepository",
    "CivilizationsRepository",
    "CommentsRepository",
    "CsvRepository",
    "FaissRepository",
    "RatingsRepository",
    "RegionsRepository",
    "RoutesRepository",
]
