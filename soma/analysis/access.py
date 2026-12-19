"""Bounded geometric event searches and target-specific interval statistics.

These products are geometric observations, not usable radio contacts. Geometry
callbacks must implement their declared constraints; no terrain or FOV is inferred.
Durations use Python UTC civil-time subtraction (86400-second days), not SPICE
ET/TAI elapsed time. Windows spanning leap seconds therefore omit inserted leap
seconds; use separately segmented non-leap windows for physical SI durations.
"""
from __future__ import annotations

from datetime import timedelta
from heapq import merge
from math import ceil, isfinite
from typing import Callable, Iterable

from soma.time import format_utc, parse_utc


def _window(start, end):
    a, b = parse_utc(start), parse_utc(end)
    if b <= a:
        raise ValueError("end must follow start")
    return a, b


def _union(intervals, start, end):
    result = []
    for item in intervals:
        a, b = parse_utc(item["start"]), parse_utc(item["end"])
        if b < a:
            raise ValueError("interval end precedes start")
        a, b = max(a, start), min(b, end)
        if b > a:
            result.append((a, b))
    return _merge_sorted(sorted(result))


def _merge_sorted(intervals):
    merged = []
    for a, b in intervals:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


def _records(intervals, target_id, timeline, status="known"):
    return [
        {"start": format_utc(a), "end": format_utc(b), "target_id": target_id,
         "timeline": timeline, "status": status}
        for a, b in intervals
    ]


def _gaps(intervals, start, end):
    gaps, cursor = [], start
    for a, b in intervals:
        if a > cursor:
            gaps.append((cursor, a))
        cursor = b
    if cursor < end:
        gaps.append((cursor, end))
    return gaps


def _difference(intervals, covered):
    """Subtract sorted disjoint intervals with a forward-only covered cursor."""
    result = []
    j = 0
    for a, b in intervals:
        cursor = a
        while j < len(covered) and covered[j][1] <= cursor:
            j += 1
        while j < len(covered) and covered[j][0] < b:
            left, right = covered[j]
            if left > cursor:
                result.append((cursor, left))
            cursor = max(cursor, right)
            if right >= b:
                break
            j += 1
        if cursor < b:
            result.append((cursor, b))
    return result


def _partition(rows, target_id, timeline):
    """Split one target's observation records into known and unknown lists."""
    known, unknown = [], []
    for row in rows:
        if "target_id" not in row or "timeline" not in row:
            raise ValueError("observations require target_id and timeline")
        if row["target_id"] != target_id:
            continue
        if row["timeline"] != timeline:
            raise ValueError("mixed observation timelines")
        status = row.get("status", "known")
        if status not in ("known", "unknown"):
            raise ValueError("observation status must be known or unknown")
        (unknown if status == "unknown" else known).append(row)
    return known, unknown


def _bracketed_gap_bounds(known, uncertain, possible, tolerance_seconds):
    """Bound each internal gap when unknowns are only event-boundary brackets.

    Every unresolved interval must be no wider than the declared bracket
    tolerance and touch exactly one known event, so it can move that event's
    edge but cannot add, join or split events. Otherwise the gaps are unknown.
    """
    starts = {left for left, _ in known}
    ends = {right for _, right in known}
    if any((right - left).total_seconds() > tolerance_seconds
           or (left not in ends and right not in starts) for left, right in uncertain):
        return None
    if len(possible) != len(known):
        return None
    return [[(following[0] - previous[1]).total_seconds(), (later[0] - earlier[1]).total_seconds()]
            for (previous, following), (earlier, later)
            in zip(zip(possible, possible[1:]), zip(known, known[1:]))]


def _intersect(first, second):
    i = j = 0
    result = []
    while i < len(first) and j < len(second):
        left = max(first[i][0], second[j][0])
        right = min(first[i][1], second[j][1])
        if right > left:
            result.append((left, right))
        if first[i][1] < second[j][1]:
            i += 1
        else:
            j += 1
    return result


def compute_access_periods(
    margin: Callable[[str], float | None], start: str, end: str, *,
    target_id: str, constraint_definition: str, discovery_step_seconds: float,
    minimum_event_duration_seconds: float, tolerance_seconds: float = 0.001,
    max_evaluations: int = 100_000,
) -> dict:
    """Discover and refine positive-margin geometric access on a UTC window.

    Parameters
    ----------
    margin : callable
        Maps UTC epoch strings to a signed constraint margin, positive for
        access, or None for unknown geometry. For multiple constraints return
        their minimum after compatible normalization. The caller supplies
        trajectories, finite-segment body/terrain tests and FOV as appropriate.
        Continuous known segments are assumed; split discontinuous inputs.
    start, end : str
        Timezone-qualified UTC bounds of the half-open search window.
    target_id : str
        Stable identity of the observed surface target or object.
    constraint_definition : str
        Explicit model, frame, trajectory provenance and constraint description.
    discovery_step_seconds : float
        Maximum grid spacing. An additional half-step grid is searched.
    minimum_event_duration_seconds : float
        Declared minimum positive event duration sought; must exceed the fine
        grid spacing. Shorter events may be missed, even with converged grids.
    tolerance_seconds : float, optional
        Boundary bracket width; minimum one microsecond (UTC resolution).
    max_evaluations : int, optional
        Hard callback evaluation budget, including root refinement.

    Returns
    -------
    dict
        Target identity, same-epoch geometric timeline, access periods, unknown
        intervals, numerical settings and discovery limitations. Unknown sample
        cells remain unknown; known boundaries are bracket-refined. Every
        interval includes target_id, timeline and status for direct composition.
        Durations use UTC civil days of 86400 seconds, omitting leap seconds.

    Raises
    ------
    ValueError
        Invalid bounds, limits, callback values or exhausted evaluation budget.
        Callback exceptions propagate rather than becoming clear geometry.

    Examples
    --------
    >>> r = compute_access_periods(lambda t: 1.0, "2026-01-01T00:00:00Z",
    ...     "2026-01-01T00:00:10Z", target_id="site", constraint_definition=
    ...     "synthetic constant margin", discovery_step_seconds=2,
    ...     minimum_event_duration_seconds=2)
    >>> len(r["access_periods"])
    1
    """
    a, b = _window(start, end)
    if not target_id or not constraint_definition:
        raise ValueError("target_id and constraint_definition are required")
    values = (discovery_step_seconds, minimum_event_duration_seconds, tolerance_seconds)
    if any(isinstance(x, bool) or not isfinite(x) or x <= 0 for x in values):
        raise ValueError("steps, minimum event duration and tolerance must be finite and positive")
    if discovery_step_seconds < 2e-6:
        raise ValueError("discovery half-step must resolve one microsecond")
    if tolerance_seconds < 1e-6:
        raise ValueError("UTC boundary resolution is one microsecond")
    if minimum_event_duration_seconds <= discovery_step_seconds / 2:
        raise ValueError("minimum event duration must exceed fine discovery spacing")
    if isinstance(max_evaluations, bool) or not isinstance(max_evaluations, int) or max_evaluations < 2:
        raise ValueError("max_evaluations must be an integer >= 2")
    duration = (b - a).total_seconds()
    count = max(1, ceil(duration / (discovery_step_seconds / 2)))
    if count + 1 > max_evaluations:
        raise ValueError("discovery grid exceeds evaluation budget")
    cache = {}
    def evaluate(t):
        if t not in cache:
            if len(cache) >= max_evaluations:
                raise ValueError("access evaluation budget exhausted")
            value = margin(format_utc(t))
            if value is not None and (isinstance(value, bool) or not isinstance(value, (float, int)) or not isfinite(value)):
                raise ValueError("margin must be finite numeric or None")
            cache[t] = value
        return cache[t]
    def classify(left, right, lv, rv):
        if lv is None or rv is None:
            unknown.append((left, right))
            return
        if (lv > 0) == (rv > 0):
            if lv > 0:
                access.append((left, right))
            return
        lo, hi, vlo = left, right, lv
        while (hi - lo).total_seconds() > tolerance_seconds:
            mid = lo + (hi - lo)/2
            vm = evaluate(mid)
            if vm is None:
                unknown.append((left, right))
                return
            if (vm > 0) == (vlo > 0):
                lo, vlo = mid, vm
            else:
                hi = mid
        # Keep only the proven positive side of a boundary bracket.
        if lv > 0 and lo > left:
            access.append((left, lo))
        elif rv > 0 and right > hi:
            access.append((hi, right))
        unknown.append((lo, hi))
    access, unknown = [], []
    times = [a + timedelta(seconds=duration * i / count) for i in range(count + 1)]
    for left, right in zip(times, times[1:]):
        classify(left, right, evaluate(left), evaluate(right))
    return {
        "target_id": target_id,
        "timeline": "same_epoch_geometric",
        "constraint_definition": constraint_definition,
        "window": {"start": format_utc(a), "end": format_utc(b)},
        "access_periods": _records(_merge_sorted(access), target_id, "same_epoch_geometric"),
        "unknown_intervals": _records(
            _merge_sorted(unknown), target_id, "same_epoch_geometric", "unknown"
        ),
        "elapsed_time_convention": "UTC_civil_86400_second_days_without_leap_seconds",
        "evaluations": len(cache),
        "boundary_tolerance_seconds": tolerance_seconds,
        "discovery_step_seconds": duration / count,
        "minimum_event_duration_seconds": minimum_event_duration_seconds,
        "limitations": [
            "Continuous margins assumed on known segments; shorter events and unsampled data gaps can be missed.",
            "Geometric access does not establish a usable contact or data delivery.",
        ],
    }



def compute_revisit_statistics(observations: Iterable[dict], start: str, end: str, *,
                               target_id: str, unknown_intervals: Iterable[dict] = (),
                               timeline: str = "same_epoch_geometric",
                               boundary_tolerance_seconds: float | None = None) -> dict:
    """Union observations and measure end-to-start gaps within a bounded window.

    Parameters
    ----------
    observations : iterable of dict
        Each record requires start, end, target_id and timeline. Records for
        other targets are excluded. Mixed timelines for this target fail.
    start, end : str
        Timezone-qualified UTC half-open study bounds.
    target_id : str
        Target whose observation intervals are unioned.
    unknown_intervals : iterable of dict, optional
        Unresolved coverage intervals with start/end, for this target/timeline.
    timeline : str, optional
        Named epoch convention; transmit and arrival epochs cannot be mixed.
    boundary_tolerance_seconds : float, optional
        Declared width of event-boundary brackets, such as the access search's
        boundary_tolerance_seconds. Unknowns no wider than this that touch one
        known event bound its edge, so revisit gaps receive lower/upper bounds.

    Returns
    -------
    dict
        Union duration, coverage fraction bounds, longest within-window gap
        bounds, censored boundary gaps and internal end-to-start gaps. Exact
        gaps and mean revisit are None for fewer than two events or any
        unresolved coverage. Gap and mean bounds are None when an unknown could
        add, join or split events, or when no bracket tolerance is declared.
        Durations use UTC civil days of 86400 seconds, omitting leap seconds.

    Raises
    ------
    ValueError
        Invalid intervals, tolerance, missing identity or inconsistent timeline.

    Examples
    --------
    >>> compute_revisit_statistics([], "2026-01-01T00:00:00Z",
    ...     "2026-01-01T00:01:00Z", target_id="site")["mean_revisit_seconds"] is None
    True
    """
    a, b = _window(start, end)
    if not target_id or not timeline:
        raise ValueError("target and timeline are required")
    tolerance = boundary_tolerance_seconds
    if tolerance is not None and (isinstance(tolerance, bool) or not isinstance(tolerance, (int, float))
                                  or not isfinite(tolerance) or tolerance <= 0):
        raise ValueError("boundary tolerance must be finite and positive")
    unresolved = list(unknown_intervals)
    for row in unresolved:
        if row.get("target_id", target_id) != target_id or row.get("timeline", timeline) != timeline:
            raise ValueError("unknown interval identity or timeline mismatch")
    selected, unknown_observations = _partition(observations, target_id, timeline)
    unresolved += unknown_observations
    known = _union(selected, a, b)
    uncertain = _difference(_union(unresolved, a, b), known)
    possible = _merge_sorted(merge(known, uncertain))
    def seconds(intervals):
        return sum((right - left).total_seconds() for left, right in intervals)

    def longest(intervals):
        return max(((right - left).total_seconds() for left, right in intervals), default=0.0)

    internal = [
        (following[0] - previous[1]).total_seconds()
        for previous, following in zip(known, known[1:])
    ]
    length = (b - a).total_seconds()
    if not uncertain:
        gap_bounds = [[gap, gap] for gap in internal]
    elif tolerance is not None:
        gap_bounds = _bracketed_gap_bounds(known, uncertain, possible, tolerance)
    else:
        gap_bounds = None
    mean_bounds = None
    if gap_bounds:
        mean_bounds = [sum(lower for lower, _ in gap_bounds) / len(gap_bounds),
                       sum(upper for _, upper in gap_bounds) / len(gap_bounds)]
    return {
        "target_id": target_id,
        "timeline": timeline,
        "revisit_definition": "internal_end_to_start_of_union_intervals",
        "elapsed_time_convention": "UTC_civil_86400_second_days_without_leap_seconds",
        "observation_periods": _records(known, target_id, timeline),
        "observation_duration_seconds": seconds(known),
        "coverage_fraction_bounds": [seconds(known) / length, seconds(possible) / length],
        "longest_gap_seconds_bounds": [
            longest(_gaps(possible, a, b)), longest(_gaps(known, a, b))
        ],
        "internal_gaps_seconds": internal if not uncertain else None,
        "mean_revisit_seconds": sum(internal) / len(internal) if internal and not uncertain else None,
        "internal_gaps_seconds_bounds": gap_bounds,
        "mean_revisit_seconds_bounds": mean_bounds,
        "boundary_tolerance_seconds": tolerance,
        "boundary_gaps_censored": True,
        "left_boundary_gap_seconds": (known[0][0] - a).total_seconds() if known else length,
        "right_boundary_gap_seconds": (b - known[-1][1]).total_seconds() if known else length,
        "unknown_intervals": _records(uncertain, target_id, timeline, "unknown"),
    }



def find_coincident_observations(first: Iterable[dict], second: Iterable[dict], *,
                                 target_id: str, start: str, end: str,
                                 timeline: str = "same_epoch_geometric",
                                 minimum_overlap_seconds: float = 0.0) -> dict:
    """Intersect unioned observations of one target on one epoch timeline.

    Parameters
    ----------
    first, second : iterable of dict
        Observation records requiring target_id, timeline, start and end.
        An optional status='unknown' marks unresolved observation coverage.
    target_id : str
        Shared observed target; different target identities never coincide.
    start, end : str
        Timezone-qualified UTC study window.
    timeline : str, optional
        Required common epoch convention (no propagation-delay conversion).
    minimum_overlap_seconds : float, optional
        Minimum accepted positive overlap duration. This is a duration filter,
        not padding: near misses never become simultaneous observations.

    Returns
    -------
    dict
        Deduplicated exact overlap intervals and possible unknown coincidences.
        Duration filtering applies to whole possible events; known fragments of
        a potentially qualifying event remain unknown until duration is known.
        Durations use UTC civil days of 86400 seconds, omitting leap seconds.

    Raises
    ------
    ValueError
        Invalid overlap tolerance, bounds, identity or timeline.

    Examples
    --------
    >>> find_coincident_observations([], [], target_id="site",
    ...     start="2026-01-01T00:00:00Z", end="2026-01-01T00:01:00Z")["overlaps"]
    []
    """
    if not isfinite(minimum_overlap_seconds) or minimum_overlap_seconds < 0:
        raise ValueError("minimum overlap must be finite and nonnegative")
    a, b = _window(start, end)
    if not target_id or not timeline:
        raise ValueError("target and timeline are required")
    sets = []
    for rows in (first, second):
        known, unknown = _partition(rows, target_id, timeline)
        sets.append((_union(known, a, b), _union(unknown, a, b)))
    known_overlap = _intersect(sets[0][0], sets[1][0])
    first_possible = _merge_sorted(merge(*sets[0]))
    second_possible = _merge_sorted(merge(*sets[1]))
    possible_overlap = _intersect(first_possible, second_possible)
    qualifies = lambda pair: (pair[1] - pair[0]).total_seconds() >= minimum_overlap_seconds
    overlaps = [pair for pair in known_overlap if qualifies(pair)]
    possible_eligible = [pair for pair in possible_overlap if qualifies(pair)]
    # The duration requirement applies to the complete event. A short known
    # overlap adjacent to unknown time can belong to a qualifying longer event.
    unknown = _difference(possible_eligible, overlaps)
    return {
        "target_id": target_id,
        "timeline": timeline,
        "overlaps": _records(overlaps, target_id, timeline),
        "unknown_intervals": _records(unknown, target_id, timeline, "unknown"),
        "minimum_overlap_seconds": minimum_overlap_seconds,
        "elapsed_time_convention": "UTC_civil_86400_second_days_without_leap_seconds",
    }
