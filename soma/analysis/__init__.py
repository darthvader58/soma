"""Lunar orbit tracks, geometric access windows and observation statistics.

Access, revisit and coincidence helpers use only the base install. Track
functions need the analysis extra (NumPy, SpiceyPy) and load on first use.
"""

from typing import TYPE_CHECKING

from .access import compute_access_periods, compute_revisit_statistics, find_coincident_observations

if TYPE_CHECKING:
    from .tracks import collect_ground_track, collect_orbit_track

__all__ = [
    "collect_orbit_track", "collect_ground_track", "compute_access_periods",
    "compute_revisit_statistics", "find_coincident_observations",
]
_TRACKS = ("collect_orbit_track", "collect_ground_track")


def __getattr__(name):
    if name in _TRACKS:
        from . import tracks
        return getattr(tracks, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted({*globals(), *__all__})
