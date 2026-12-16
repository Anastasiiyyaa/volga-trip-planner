"""Isolated algorithmic core for tourist route optimisation.

The package depends only on the Python standard library (and, optionally,
numpy for loading precomputed OSRM matrices). It must not import Flask,
LangChain, FAISS, requests or pandas.
"""

from .models import (
    Attraction,
    Route,
    RouteEval,
    Solution,
    TimeSlot,
    UserProfile,
    WorkingHours,
)

__all__ = [
    "Attraction",
    "Route",
    "RouteEval",
    "Solution",
    "TimeSlot",
    "UserProfile",
    "WorkingHours",
]
