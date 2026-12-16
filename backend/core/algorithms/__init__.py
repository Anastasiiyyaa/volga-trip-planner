"""Algorithms package: optimiser protocol, registry and implementations."""

from __future__ import annotations

from .base import BaseOptimizer, Optimizer
from .greedy import GreedyAlgorithm
from .random_search import RandomSearch

ALGORITHMS: dict[str, type] = {
    "greedy": GreedyAlgorithm,
    "random_search": RandomSearch,
}


def get_algorithm(name: str) -> type:
    if name not in ALGORITHMS:
        raise KeyError(f"Unknown algorithm: {name}")
    return ALGORITHMS[name]


__all__ = [
    "ALGORITHMS",
    "BaseOptimizer",
    "GreedyAlgorithm",
    "Optimizer",
    "RandomSearch",
    "get_algorithm",
]
