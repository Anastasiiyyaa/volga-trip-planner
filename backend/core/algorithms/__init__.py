"""Algorithms package scaffold."""

# Реализации алгоритмов — следующий этап (часть 2). Здесь только интерфейс и реестр.

from __future__ import annotations

from typing import Dict, Type

from .base import BaseOptimizer, Optimizer

# Реестр алгоритмов пуст до реализации части 2.
ALGORITHMS: Dict[str, Type[BaseOptimizer]] = {}

__all__ = ["ALGORITHMS", "BaseOptimizer", "Optimizer"]
