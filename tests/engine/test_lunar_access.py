"""Analytic event and independent interval-cell checks."""
import pytest
from soma.analysis.access import (compute_access_periods, compute_revisit_statistics,
                                  find_coincident_observations)
from soma.time import parse_utc, format_utc
from datetime import timedelta

BASE = parse_utc("2026-01-01T00:00:00Z")
def epoch(t):
    return format_utc(BASE + timedelta(seconds=t))
def interval(a,b,**extra):
    return {"start":epoch(a),"end":epoch(b),"target_id":"site",
            "timeline":"same_epoch_geometric","status":"known",**extra}
def seconds(epoch_string):
    return (parse_utc(epoch_string)-BASE).total_seconds()
def search(callback,**extra):
    return compute_access_periods(callback,epoch(0),epoch(10),target_id="site",
        constraint_definition="synthetic analytic margin, no terrain",discovery_step_seconds=1,
        minimum_event_duration_seconds=1,**extra)

def test_short_pass_discovered_without_endpoint_sign_change():
    result=search(lambda t: 1-(seconds(t)-5)**2,tolerance_seconds=1e-6)
    period=result["access_periods"][0]
    assert seconds(period["start"]) == pytest.approx(4,abs=1.01e-6)
    assert seconds(period["end"]) == pytest.approx(6,abs=1.01e-6)
    assert result["unknown_intervals"]
    assert result["timeline"] == "same_epoch_geometric"

def test_grazing_is_not_positive_duration_event():
    assert search(lambda t: -(seconds(t)-5)**2)["access_periods"] == []

def test_unknown_cells_never_become_clear_access():
    result=search(lambda t: None if 4 <= seconds(t) <= 6 else 1)
    assert result["unknown_intervals"]
    assert all(seconds(r["end"]) <= 4 or seconds(r["start"]) >= 6
               for r in result["access_periods"])

def test_event_budget_and_invalid_margins():
    with pytest.raises(ValueError,match="budget"):
        search(lambda t: 1,max_evaluations=3)
    with pytest.raises(ValueError,match="finite"):
        search(lambda t: float("nan"))
    with pytest.raises(ValueError,match="minimum"):
        compute_access_periods(lambda t: 1,epoch(0),epoch(10),target_id="site",
            constraint_definition="synthetic",discovery_step_seconds=10,
            minimum_event_duration_seconds=1)

def test_statistics_union_and_unknown_bounds_against_cell_oracle():
    rows=[interval(a,b) for a,b in [(10,20),(15,30),(30,35),(60,70),(62,65),(25,25)]]
    result=compute_revisit_statistics(rows,epoch(0),epoch(100),target_id="site")
    cells=set().union(*(set(range(a,b)) for a,b in [(10,20),(15,30),(30,35),(60,70),(62,65)]))
    assert result["observation_duration_seconds"] == len(cells) == 35
    assert result["internal_gaps_seconds"] == [25]
    assert result["mean_revisit_seconds"] == 25
    result=compute_revisit_statistics(rows,epoch(0),epoch(100),target_id="site",
        unknown_intervals=[interval(40,55),interval(80,90)])
    assert result["coverage_fraction_bounds"] == [0.35,0.60]
    assert result["longest_gap_seconds_bounds"] == [10,30]
    assert result["mean_revisit_seconds"] is None

def test_no_events_all_unknown_and_clipping():
    empty=compute_revisit_statistics([],epoch(0),epoch(100),target_id="site")
    assert empty["mean_revisit_seconds"] is None
    assert empty["longest_gap_seconds_bounds"] == [100,100]
    unknown=compute_revisit_statistics([],epoch(0),epoch(100),target_id="site",
        unknown_intervals=[interval(-10,110)])
    assert unknown["coverage_fraction_bounds"] == [0,1]
    assert unknown["longest_gap_seconds_bounds"] == [0,100]
    full=compute_revisit_statistics([interval(-10,110)],epoch(0),epoch(100),target_id="site")
    assert full["observation_duration_seconds"] == 100

def test_coincidence_target_identity_timeline_and_deduplication():
    result=find_coincident_observations([interval(10,30),interval(15,25)],
        [interval(20,40),interval(21,22),interval(0,100,target_id="other")],
        target_id="site",start=epoch(0),end=epoch(100))
    assert result["overlaps"] == [interval(20,30)]
    with pytest.raises(ValueError,match="timelines"):
        find_coincident_observations([interval(10,30,timeline="receiver_arrival")],[],
            target_id="site",start=epoch(0),end=epoch(100))

def test_coincidence_near_miss_and_unknown():
    result=find_coincident_observations([interval(10,20),interval(30,40,status="unknown")],
        [interval(21,35)],target_id="site",start=epoch(0),end=epoch(100),minimum_overlap_seconds=2)
    assert result["overlaps"] == []
    assert result["unknown_intervals"] == [interval(30,35,status="unknown")]

def test_step_refinement_and_boundary_censoring():
    periods=[]
    for step in (2, 1, 0.5):
        result=compute_access_periods(lambda t: 0.49-(seconds(t)-5.17)**2,
            epoch(0),epoch(10),target_id="site",constraint_definition="synthetic quadratic",
            discovery_step_seconds=step,minimum_event_duration_seconds=1.4,
            tolerance_seconds=1e-5)
        periods.append(result["access_periods"][0])
    for row in periods:
        assert abs(seconds(row["start"])-4.47) <= 1.1e-5
        assert abs(seconds(row["end"])-5.87) <= 1.1e-5
    full=search(lambda t: 1)
    assert full["access_periods"] == [interval(0,10)]
    assert full["unknown_intervals"] == []

def test_known_coverage_overrides_unknown_and_unknown_status_propagates():
    stats=compute_revisit_statistics([interval(0,100)],epoch(0),epoch(100),target_id="site",
        unknown_intervals=[interval(10,20)])
    assert stats["unknown_intervals"] == []
    unknown=compute_revisit_statistics([interval(0,100,status="unknown")],
        epoch(0),epoch(100),target_id="site")
    assert unknown["coverage_fraction_bounds"] == [0,1]
    with pytest.raises(ValueError,match="identity"):
        compute_revisit_statistics([],epoch(0),epoch(100),target_id="site",
            unknown_intervals=[interval(10,20,target_id="other")])


def test_access_records_compose_directly_with_statistics_and_coincidence():
    access = search(lambda t: None if seconds(t) > 5 else 1)
    rows = access["access_periods"] + access["unknown_intervals"]
    stats = compute_revisit_statistics(rows, epoch(0), epoch(10), target_id="site")
    assert stats["coverage_fraction_bounds"] == [0.5, 1]
    coincidence = find_coincident_observations(
        rows, [interval(0,10)], target_id="site", start=epoch(0), end=epoch(10))
    assert coincidence["overlaps"] == access["access_periods"]
    assert coincidence["unknown_intervals"] == access["unknown_intervals"]


def test_duration_filter_classifies_whole_possible_event_as_unknown():
    result = find_coincident_observations(
        [interval(0,4), interval(4,7,status="unknown")], [interval(0,10)],
        target_id="site", start=epoch(0), end=epoch(10), minimum_overlap_seconds=5)
    assert result["overlaps"] == []
    assert result["unknown_intervals"] == [interval(0,7,status="unknown")]


def test_exact_revisit_has_degenerate_bounds():
    rows=[interval(10,20),interval(45,50)]
    result=compute_revisit_statistics(rows,epoch(0),epoch(100),target_id="site")
    assert result["internal_gaps_seconds"] == [25]
    assert result["internal_gaps_seconds_bounds"] == [[25,25]]
    assert result["mean_revisit_seconds_bounds"] == [25,25]


def test_boundary_brackets_bound_revisit_of_documented_access_pipeline():
    # SYNTHETIC passes from 10 to 20 s and 50 to 60 s: the analytic gap is 30 s.
    def margin(t):
        s=seconds(t)
        return max(min(s-10,20-s),min(s-50,60-s))
    access=compute_access_periods(margin,epoch(0),epoch(100),target_id="site",
        constraint_definition="synthetic two-pass margin",discovery_step_seconds=2,
        minimum_event_duration_seconds=2,tolerance_seconds=1e-3)
    assert len(access["access_periods"]) == 2 and len(access["unknown_intervals"]) == 4
    stats=compute_revisit_statistics(access["access_periods"],epoch(0),epoch(100),target_id="site",
        unknown_intervals=access["unknown_intervals"],
        boundary_tolerance_seconds=access["boundary_tolerance_seconds"])
    assert stats["internal_gaps_seconds"] is None and stats["mean_revisit_seconds"] is None
    [[lower,upper]]=stats["internal_gaps_seconds_bounds"]
    assert lower <= 30 <= upper and upper-lower <= 2e-3
    assert stats["mean_revisit_seconds_bounds"] == [lower,upper]
    assert stats["boundary_tolerance_seconds"] == 1e-3


def test_revisit_bounds_against_hand_built_brackets():
    rows=[interval(10,20),interval(30,40),interval(70,80)]
    brackets=[interval(20,21,status="unknown"),interval(29,30,status="unknown"),
              interval(80,81,status="unknown")]
    stats=compute_revisit_statistics(rows,epoch(0),epoch(100),target_id="site",
        unknown_intervals=brackets,boundary_tolerance_seconds=1)
    # Gap 1 lies between 21 and 29 at the latest/earliest, 20 and 30 at most.
    assert stats["internal_gaps_seconds_bounds"] == [[8,10],[30,30]]
    assert stats["mean_revisit_seconds_bounds"] == [19,20]


@pytest.mark.parametrize("unknown, tolerance", [
    (None, None),                      # brackets present but no declared tolerance
    ((20,25), 1),                      # wider than the declared bracket tolerance
    ((24,24.5), 1),                    # detached: may hide an additional event
    ((20,21), 1),                      # touches both events: may join them
])
def test_ambiguous_unknowns_leave_revisit_unresolved(unknown, tolerance):
    rows=[interval(10,20),interval(21,30) if unknown == (20,21) else interval(40,50)]
    unknowns=[interval(20,20.5,status="unknown")] if unknown is None else [
        interval(*unknown,status="unknown")]
    stats=compute_revisit_statistics(rows,epoch(0),epoch(100),target_id="site",
        unknown_intervals=unknowns,boundary_tolerance_seconds=tolerance)
    assert stats["internal_gaps_seconds_bounds"] is None
    assert stats["mean_revisit_seconds_bounds"] is None
    assert stats["mean_revisit_seconds"] is None


@pytest.mark.parametrize("tolerance", [0, -1, float("nan"), float("inf"), True])
def test_boundary_tolerance_must_be_finite_positive(tolerance):
    with pytest.raises(ValueError,match="tolerance"):
        compute_revisit_statistics([],epoch(0),epoch(100),target_id="site",
            boundary_tolerance_seconds=tolerance)


def test_leap_second_window_explicitly_reports_civil_duration_convention():
    result = compute_revisit_statistics([], "2016-12-31T23:59:59Z",
        "2017-01-01T00:00:01Z", target_id="site")
    assert result["longest_gap_seconds_bounds"] == [2,2]
    assert result["elapsed_time_convention"] == "UTC_civil_86400_second_days_without_leap_seconds"


def test_access_helpers_import_without_numerical_extras():
    import os
    import subprocess
    import sys
    from pathlib import Path
    root=Path(__file__).resolve().parents[2]
    code=("import sys; sys.modules['numpy']=None; sys.modules['spiceypy']=None; "
          "from soma.analysis import (compute_access_periods, compute_revisit_statistics, "
          "find_coincident_observations); import soma.analysis as analysis; "
          "assert {'collect_orbit_track','collect_ground_track'} <= set(analysis.__all__)")
    env={**os.environ,"PYTHONPATH":str(root)}
    completed=subprocess.run([sys.executable,"-c",code],cwd=root,env=env,capture_output=True,text=True)
    assert completed.returncode == 0, completed.stderr
    import soma.analysis as analysis
    import soma.analysis.tracks as tracks
    assert analysis.collect_orbit_track is tracks.collect_orbit_track
    assert analysis.collect_ground_track is tracks.collect_ground_track
    with pytest.raises(AttributeError):
        analysis.not_a_public_function
