"""Service composition root. No Flask imports live in this package."""

from __future__ import annotations

from dataclasses import dataclass

import config
from core.traffic import TrafficModel, TrafficOverrides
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
from services.route_optimization_service import RouteOptimizationService
from services.translation_service import TranslationService
from services.weather_service import WeatherService


@dataclass(frozen=True)
class ServiceContainer:
    translation: TranslationService
    content: ContentService
    geo: GeoService
    audio: AudioService
    comments: CommentsService
    ratings: RatingsService
    route_generation: RouteGenerationService
    overrides: TrafficOverrides
    weather: WeatherService
    traffic_model: TrafficModel
    route_optimizer: RouteOptimizationService


def create_services() -> ServiceContainer:
    """Build repositories and services with configuration injected."""
    content = ContentService(
        attractions=AttractionsRepository(config.ATTRACTIONS_CSV),
        routes=RoutesRepository(config.ROUTES_CSV),
        civilizations=CivilizationsRepository(config.CIVILIZATIONS_CSV),
        regions=RegionsRepository(config.REGIONS_DETAIL_CSV),
    )
    overrides = TrafficOverrides(
        default_ttl_min=int(getattr(config, "TRAFFIC_OVERRIDE_TTL_MIN", 60))
    )
    weather = WeatherService(
        cache_ttl_sec=int(getattr(config, "WEATHER_CACHE_TTL_SEC", 7200)),
        rain_threshold=float(getattr(config, "WEATHER_RAIN_THRESHOLD", 0.6)),
        overrides=overrides,
        api_base=getattr(config, "WEATHER_API_BASE", None) or None,
    )
    traffic_model = TrafficModel(
        weekend_factor=float(getattr(config, "TRAFFIC_WEEKEND_FACTOR", 0.9))
    )
    route_optimizer = RouteOptimizationService(
        overrides=overrides,
        weather=weather,
        traffic_model=traffic_model,
    )
    return ServiceContainer(
        translation=TranslationService(),
        content=content,
        geo=GeoService(),
        audio=AudioService(config.AUDIO_DIR),
        comments=CommentsService(CommentsRepository(config.COMMENTS_CSV), config.UPLOAD_COMMENTS_DIR),
        ratings=RatingsService(RatingsRepository(config.RATINGS_CSV)),
        route_generation=RouteGenerationService(content),
        overrides=overrides,
        weather=weather,
        traffic_model=traffic_model,
        route_optimizer=route_optimizer,
    )


__all__ = ["ServiceContainer", "create_services"]
