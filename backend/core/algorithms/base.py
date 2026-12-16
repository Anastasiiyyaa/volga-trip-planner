"""Optimizer protocol and base class (no algorithm implementations yet)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

try:  # imported as ``backend.core.algorithms`` from the repository root
    from backend.core.models import Solution
    from backend.core.problem import Problem
except ImportError:  # imported as ``core.algorithms`` with backend on sys.path
    from ..models import Solution
    from ..problem import Problem


@runtime_checkable
class Optimizer(Protocol):
    """Common interface for all route optimisation algorithms."""

    name: str

    def solve(self, problem: Problem) -> Solution:
        ...


class BaseOptimizer:
    """Convenience base class; algorithms are implemented on the next stage."""

    name: str = "base"

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed

    def solve(self, problem: Problem) -> Solution:
        raise NotImplementedError
