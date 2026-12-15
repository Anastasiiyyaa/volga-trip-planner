"""Service composition root. No Flask imports live in this package."""

from __future__ import annotations

from dataclasses import dataclass

import config
from repositories.attractions_repo import AttractionsRepository
from repositories.civilizations_repo import CivilizationsRepository
from repositories.comments_repo import CommentsRepository
from repositories.ratings_repo import RatingsRepository
from repositories.regions_repo import RegionsRepository
from repositories.routes_repo import RoutesRepository
from services.audio_service import AudioService
from services.comments_service import CommentsService
from services.content_service import ContentService
from services.geo_service import GeoService
from services.ratings_service import RatingsService
from services.route_generation_service import RouteGenerationService
from services.translation_service import TranslationService


@dataclass(frozen=True)
class ServiceContainer:
    translation: TranslationService
    content: ContentService
    geo: GeoService
    audio: AudioService
    comments: CommentsService
    ratings: RatingsService
    route_generation: RouteGenerationService


def create_services() -> ServiceContainer:
    """Build repositories and services with configuration injected."""
    content = ContentService(
        attractions=AttractionsRepository(config.ATTRACTIONS_CSV),
        routes=RoutesRepository(config.ROUTES_CSV),
        civilizations=CivilizationsRepository(config.CIVILIZATIONS_CSV),
        regions=RegionsRepository(config.REGIONS_DETAIL_CSV),
    )
    return ServiceContainer(
        translation=TranslationService(),
        content=content,
        geo=GeoService(),
        audio=AudioService(config.AUDIO_DIR),
        comments=CommentsService(CommentsRepository(config.COMMENTS_CSV), config.UPLOAD_COMMENTS_DIR),
        ratings=RatingsService(RatingsRepository(config.RATINGS_CSV)),
        route_generation=RouteGenerationService(content),
    )


__all__ = ["ServiceContainer", "create_services"]
