"""Bounded same-epoch lunar tracks; no terrain or instrument footprints."""
from copy import deepcopy
from itertools import islice
import math
import numpy as np

from soma.geometry import SpiceGeometry, StateHistory
from soma.geometry.spice import PLANETARY_TARGETS
from soma.geometry.surface import finite


def collect_orbit_track(provider, epochs, *, target=None, frame=None, max_samples=10000,
                        source_manifest=None, data_root=None):
    """Collect six-dimensional states at explicitly selected epochs.

    Parameters
    ----------
    provider : SpiceGeometry or StateHistory
        Active matched-kernel context or a bounded documented state history.
    epochs : iterable of str or float
        Strictly increasing epochs in the provider's declared time system.
        No epochs are synthesized, rounded or extrapolated.
    target : str, optional
        Required for SPICE; histories use their declared target.
    frame : str, optional
        J2000 or MOON_ME_DE421. Histories require their native axes; SPICE
        defaults to Moon-fixed axes. Velocities differentiate these axes.
    max_samples : int, optional
        Positive request bound, at most 10000.
    source_manifest : dict, optional
        Pinned reconstructed LRO source for hash and complete coverage preflight.
        Required for a spacecraft SPICE track; planetary bodies use the matched
        provider's already verified ephemeris.
    data_root : path-like, optional
        Local kernel root required with source_manifest; never downloads data.

    Returns
    -------
    dict
        Versioned orbit track with exact exported epochs, states, sampling and
        source provenance. A missing source interval fails the entire request.

    Raises
    ------
    ValueError
        Unsupported provider, target, axes, unsorted epochs, gaps or sample bound.
    RuntimeError
        SPICE context is inactive or accessed from another thread.

    Examples
    --------
    >>> metadata = dict(origin="MOON", frame="MOON_ME_DE421", time_scale="TDB",
    ...     position_unit="m", velocity_unit="m/s", interpolation="linear",
    ...     max_gap_s=10, coverage=dict(start_tdb_s=0, end_tdb_s=10),
    ...     target="synthetic", provenance_label="synthetic_fixed_point")
    >>> samples = [dict(epoch=t, position=[1800000, 0, 0], velocity=[0, 0, 0])
    ...            for t in (0, 10)]
    >>> history = StateHistory(metadata, samples)
    >>> track = collect_orbit_track(history, [0.0, 10.0])
    >>> [s["epoch"] for s in track["states"]]
    [0.0, 10.0]
    """
    if isinstance(max_samples, bool) or not isinstance(max_samples, int) or not 1 <= max_samples <= 10000:
        raise ValueError("max_samples must be an integer from 1 through 10000")
    times = list(islice(iter(epochs), max_samples + 1))
    if not times or len(times) > max_samples:
        raise ValueError("track request is empty or exceeds max_samples")
    if not isinstance(provider, (SpiceGeometry, StateHistory)):
        raise ValueError("track requires SpiceGeometry or StateHistory")
    numeric = [provider._epoch(t) for t in times]
    if any(b <= a for a, b in zip(numeric, numeric[1:])):
        raise ValueError("track epochs must increase strictly")
    source = None
    if isinstance(provider, SpiceGeometry):
        frame = "MOON_ME_DE421" if frame is None else frame
        if target is None:
            raise ValueError("SPICE track requires an explicit target")
        if source_manifest is not None:
            if data_root is None or str(source_manifest["naif_id"]) != str(target):
                raise ValueError("spacecraft manifest target and data_root must match")
            from soma.research.spacecraft import load_spacecraft
            source = load_spacecraft(provider, source_manifest, data_root,
                                     start_utc=times[0], end_utc=times[-1])
        elif str(target).upper() not in PLANETARY_TARGETS:
            raise ValueError("spacecraft tracks require a pinned source_manifest")
        states = []
        for t in times:
            state = provider.state6(target, t, frame=frame)
            if states:
                state["provenance"] = states[0]["provenance"]
            states.append(state)
    else:
        frame = provider.metadata["frame"] if frame is None else frame
        if frame != provider.metadata["frame"] or target not in (None, provider.metadata["target"]):
            raise ValueError("history tracks require native axes and target")
        if source_manifest is not None:
            raise ValueError("state histories carry their own source metadata")
        if any(b-a > provider.metadata["max_gap_s"] and a < numeric[-1] and b > numeric[0]
               for a, b in zip(provider.epochs, provider.epochs[1:])):
            raise ValueError("track interval crosses a declared history gap")
        states = [provider.state6(t) for t in times]
    return {"product": "orbit_track", "version": "0.1.1", "origin": "MOON", "frame": frame,
            "states": states, "sampling": "explicit_epochs_no_resampling", "source": deepcopy(source),
            "geometry_model": "same_epoch_geometric_NONE"}


def collect_ground_track(provider, epochs, *, reference_radius_m, pole_meridian_deg=0.0,
                         target=None, max_samples=10000, source_manifest=None, data_root=None):
    """Project lunar states radially onto an explicitly declared sphere.

    Parameters
    ----------
    provider : SpiceGeometry or StateHistory
        Source accepted by collect_orbit_track. Histories must be Moon-fixed.
    epochs : iterable of str or float
        Strictly increasing source epochs, bounded and preserved in output.
    reference_radius_m : float
        Positive sphere radius in meters. Heights are not terrain elevations.
    pole_meridian_deg : float, optional
        Longitude assigned when horizontal radius is numerically zero.
    target : str, optional
        Explicit SPICE target or the history's own target.
    max_samples : int, optional
        Request limit of 1 through 10000 samples.
    source_manifest : dict, optional
        Pinned spacecraft manifest required for spacecraft SPICE requests.
    data_root : path-like, optional
        Local root for source-manifest verification.

    Returns
    -------
    dict
        Radial planetocentric latitude, east longitude in [-180,180), height
        above the sphere and Cartesian subpoint. Segments contain sample indices
        split at longitude jumps over 180 degrees; no crossing epoch is invented.

    Raises
    ------
    ValueError
        Invalid sphere, meridian, zero-radius state or invalid track request.

    Examples
    --------
    >>> metadata = dict(origin="MOON", frame="MOON_ME_DE421", time_scale="TDB",
    ...     position_unit="m", velocity_unit="m/s", interpolation="linear",
    ...     max_gap_s=10, coverage=dict(start_tdb_s=0, end_tdb_s=10),
    ...     target="synthetic", provenance_label="synthetic_fixed_point")
    >>> history = StateHistory(metadata, [dict(epoch=t, position=[1800000, 0, 0],
    ...     velocity=[0, 0, 0]) for t in (0, 10)])
    >>> ground = collect_ground_track(history, [0., 10.], reference_radius_m=1737400.)
    >>> ground["samples"][0]["height_above_reference_sphere_m"]
    62600.0
    """
    finite(reference_radius_m, pole_meridian_deg)
    if reference_radius_m <= 0 or not -180 <= pole_meridian_deg < 180:
        raise ValueError("ground track requires a finite positive sphere and pole meridian")
    track = collect_orbit_track(provider, epochs, target=target, frame="MOON_ME_DE421",
                               max_samples=max_samples, source_manifest=source_manifest, data_root=data_root)
    samples, segments = [], [[]]
    for i, state in enumerate(track["states"]):
        p = np.asarray(state["position"])
        r = float(np.linalg.norm(p))
        if r == 0:
            raise ValueError("radial subpoint undefined at lunar center")
        horizontal = float(np.hypot(p[0], p[1]))
        pole = horizontal <= r * 1e-14
        lon = pole_meridian_deg if pole else math.degrees(math.atan2(p[1], p[0]))
        lon = (lon + 180) % 360 - 180
        if samples and abs(lon-samples[-1]["longitude_deg_east"]) > 180:
            segments.append([])
        segments[-1].append(i)
        samples.append({"epoch": state["epoch"], "epoch_format": state["epoch_format"], "time_scale": state["time_scale"],
                        "latitude_deg": math.degrees(math.atan2(p[2], horizontal)), "longitude_deg_east": lon,
                        "height_above_reference_sphere_m": r-reference_radius_m,
                        "subpoint_position_m": (p/r*reference_radius_m).tolist(),
                        "pole_meridian_applied": pole})
    return {"product": "radial_ground_track", "version": "0.1.1", "frame": track["frame"], "origin": "MOON",
            "reference_radius_m": reference_radius_m, "pole_meridian_deg": pole_meridian_deg,
            "samples": samples, "segments": segments, "orbit_track": track,
            "limitations": ["reference_sphere_not_terrain", "radial_subpoint_not_instrument_footprint",
                            "dateline_segments_split_without_interpolated_crossing"]}
