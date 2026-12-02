"""Research checks on acquired NASA LRO data; not a new SOMA public API."""
from argparse import ArgumentParser
from copy import deepcopy
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import sys

import numpy as np
from jplephem.spk import SPK

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from soma.geometry import SpiceGeometry
from soma.research.spacecraft import load_spacecraft

FRAME = "MOON_ME_DE421"
RADIUS_M = 1_737_400.0
OUTPUT = Path(__file__).with_name("real-spice-reference.json")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def native_records(segment):
    """Read the documented type-13 layout without CSPICE state evaluation."""
    if (segment.center, segment.target, segment.frame, segment.data_type) != (301, -85, 1, 13):
        raise ValueError("Reference requires Moon-origin J2000 LRO type-13 records")
    data = segment.daf.read_array(segment.start_i, segment.end_i)
    n, window = int(data[-1]), int(data[-2]) + 1
    if n != data[-1] or window - 1 != data[-2] or not 2 <= window <= n:
        raise ValueError("Invalid type-13 record dimensions")
    if len(data) != 7 * n + (n - 1) // 100 + 2:
        raise ValueError("Type-13 directory length disagrees with record count")
    states = np.array(data[:6 * n].reshape(n, 6), copy=True)
    epochs = np.array(data[6 * n:7 * n], copy=True)
    if not np.isfinite(states).all() or not np.isfinite(epochs).all() or not (np.diff(epochs) > 0).all():
        raise ValueError("Invalid native state values or epochs")
    return epochs, states, window


def hermite_reference(epochs, states, epoch):
    """Fit normalized value/derivative constraints by a linear solve.

    This differs from CSPICE's interpolation implementation. Input is the raw
    native km/km-s record window; the returned state uses those same units.
    """
    scale = float(epochs[-1] - epochs[0]) / 2
    u = (epochs - epoch) / scale
    powers = np.arange(2 * len(epochs))
    matrix = np.empty((len(powers), len(powers)))
    rhs = np.empty((len(powers), 3))
    for j, x in enumerate(u):
        matrix[2 * j] = x ** powers
        matrix[2 * j + 1, 0] = 0
        matrix[2 * j + 1, 1:] = powers[1:] * x ** (powers[1:] - 1)
        rhs[2 * j] = states[j, :3]
        rhs[2 * j + 1] = states[j, 3:] * scale
    coefficients = np.linalg.solve(matrix, rhs)
    return np.concatenate((coefficients[0], coefficients[1] / scale)), float(np.linalg.cond(matrix))


def angle_deg(a, b):
    return float(np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b)), np.dot(a, b))))


def compare_report(saved, current, location="report"):
    if isinstance(current, dict):
        if not isinstance(saved, dict) or saved.keys() != current.keys():
            raise ValueError(f"{location}: stored fields differ")
        for key in current:
            compare_report(saved[key], current[key], f"{location}.{key}")
    elif isinstance(current, list):
        if not isinstance(saved, list) or len(saved) != len(current):
            raise ValueError(f"{location}: stored list differs")
        for index, (old, new) in enumerate(zip(saved, current, strict=True)):
            compare_report(old, new, f"{location}[{index}]")
    elif isinstance(current, float) and not location.endswith("_tdb_s"):
        if (isinstance(saved, bool) or not isinstance(saved, (int, float))
                or not math.isclose(saved, current, rel_tol=1e-10, abs_tol=1e-8)):
            raise ValueError(f"{location}: stored numerical value differs")
    elif type(saved) is not type(current) or saved != current:
        raise ValueError(f"{location}: stored metadata or epoch differs")


def compute(data_root):
    manifest_path = ROOT / "data/de421-phase2.manifest.json"
    source_path = ROOT / "data/research-lro.manifest.json"
    manifest = json.loads(manifest_path.read_text())
    source = json.loads(source_path.read_text())
    effective = deepcopy(manifest)
    effective["kernels"] = [k for k in effective["kernels"] if k["role"] != "earth_orientation"]
    effective.pop("earth_orientation_quality", None)
    effective["coverage"] = {"start_utc": "2026-03-31T23:59:58Z", "end_utc": "2026-04-02T00:00:02Z"}
    records = []
    with SpiceGeometry(effective, data_root) as geometry:
        loaded = load_spacecraft(geometry, source, data_root, **effective["coverage"])
        spice = geometry.spice
        middle = spice.str2et("2026-04-01T12:00:00Z")
        with SPK.open(str(data_root / source["path"])) as reader:
            segments = [s for s in reader.segments if s.start_second < middle < s.end_second]
            if len(segments) != 1:
                raise ValueError("Expected one native LRO segment for the selected reference day")
            epochs, states, window = native_records(segments[0])
            for i in np.linspace(0, len(epochs) - 1, 5, dtype=int):
                et = float(epochs[i])
                inertial = np.array(spice.spkezr("-85", et, "J2000", "NONE", "MOON")[0]) * 1000
                fixed = np.array(spice.spkezr("-85", et, FRAME, "NONE", "MOON")[0]) * 1000
                transform = spice.sxform("J2000", FRAME, et)
                transformed = transform @ inertial
                raw_residual = states[i] * 1000 - inertial
                derivatives = []
                for step in (1.0, 0.5, 0.25):
                    before = np.array(spice.spkezr("-85", et - step, FRAME, "NONE", "MOON")[0][:3]) * 1000
                    after = np.array(spice.spkezr("-85", et + step, FRAME, "NONE", "MOON")[0][:3]) * 1000
                    derivatives.append({"step_tdb_s": step,
                        "velocity_residual_m_s": float(np.linalg.norm((after - before) / (2 * step) - fixed[3:]))})
                radial = float(np.linalg.norm(fixed[:3]))
                normal = fixed[:3] / radial
                subpoint = RADIUS_M * normal
                lat = float(np.degrees(np.arctan2(normal[2], np.hypot(normal[0], normal[1]))))
                lon = float((np.degrees(np.arctan2(normal[1], normal[0])) + 180) % 360 - 180)
                phi, lam = np.radians([lat, lon])
                reconstructed = RADIUS_M * np.array([np.cos(phi) * np.cos(lam), np.cos(phi) * np.sin(lam), np.sin(phi)])
                sun = np.array(spice.spkezr("SUN", et, FRAME, "NONE", "MOON")[0][:3]) * 1000
                earth = np.array(spice.spkezr("EARTH", et, FRAME, "NONE", "MOON")[0][:3]) * 1000
                lunar_from_earth = np.array(spice.spkezr("-85", et, "J2000", "NONE", "EARTH")[0]) * 1000
                earth_from_moon = np.array(spice.spkezr("EARTH", et, "J2000", "NONE", "MOON")[0]) * 1000
                origin_residual = lunar_from_earth + earth_from_moon - inertial
                record = {
                    "epoch_utc": spice.et2utc(et, "ISOC", 6) + "Z", "epoch_tdb_s": et,
                    "native_record_index": int(i), "position_m": fixed[:3].tolist(), "velocity_m_s": fixed[3:].tolist(),
                    "subpoint_latitude_deg": lat, "subpoint_longitude_deg_east": lon,
                    "height_above_reference_sphere_m": radial - RADIUS_M,
                    "surface_solar_incidence_deg": angle_deg(normal, sun - subpoint),
                    "surface_emission_deg": angle_deg(normal, fixed[:3] - subpoint),
                    "surface_phase_deg": angle_deg(sun - subpoint, fixed[:3] - subpoint),
                    "spacecraft_to_earth_center_range_m": float(np.linalg.norm(earth - fixed[:3])),
                    "native_record_position_residual_m": float(np.linalg.norm(raw_residual[:3])),
                    "native_record_velocity_residual_m_s": float(np.linalg.norm(raw_residual[3:])),
                    "state_transform_position_residual_m": float(np.linalg.norm(transformed[:3] - fixed[:3])),
                    "state_transform_velocity_residual_m_s": float(np.linalg.norm(transformed[3:] - fixed[3:])),
                    "omitted_rotation_derivative_error_m_s": float(np.linalg.norm(transform[:3, :3] @ inertial[3:] - fixed[3:])),
                    "origin_translation_position_residual_m": float(np.linalg.norm(origin_residual[:3])),
                    "origin_translation_velocity_residual_m_s": float(np.linalg.norm(origin_residual[3:])),
                    "subpoint_roundtrip_residual_m": float(np.linalg.norm(reconstructed - subpoint)),
                    "finite_difference": derivatives,
                }
                record["passed"] = (record["native_record_position_residual_m"] < .01
                    and record["native_record_velocity_residual_m_s"] < 1e-5
                    and record["state_transform_position_residual_m"] < .001
                    and record["state_transform_velocity_residual_m_s"] < 1e-6
                    and record["origin_translation_position_residual_m"] < .01
                    and record["origin_translation_velocity_residual_m_s"] < 1e-5
                    and record["subpoint_roundtrip_residual_m"] < 1e-6
                    and min(d["velocity_residual_m_s"] for d in derivatives) < .002)
                records.append(record)
            left = len(epochs) // 2
            target_et = float((epochs[left] + epochs[left + 1]) / 2)
            first = left - (window // 2 - 1)
            estimate, condition = hermite_reference(epochs[first:first + window], states[first:first + window], target_et)
            actual = np.array(spice.spkezr("-85", target_et, "J2000", "NONE", "MOON")[0])
            difference = (estimate - actual) * 1000
            interpolation = {"epoch_utc": spice.et2utc(target_et, "ISOC", 6) + "Z",
                "window_size": window, "polynomial_degree": 2 * window - 1,
                "normalized_linear_system_condition": condition,
                "position_residual_m": float(np.linalg.norm(difference[:3])),
                "velocity_residual_m_s": float(np.linalg.norm(difference[3:])),
                "position_tolerance_m": .01, "velocity_tolerance_m_s": 1e-5}
            interpolation["passed"] = interpolation["position_residual_m"] < .01 and interpolation["velocity_residual_m_s"] < 1e-5
    return {"artifact_type": "lunar_api_design_real_data_reference", "artifact_version": "1.0.0",
        "status": "passed" if all(r["passed"] for r in records) and interpolation["passed"] else "failed",
        "released_soma_baseline": "0.1.0", "target": "-85", "origin": "MOON", "frame": FRAME,
        "aberration": "NONE", "derivative_time_scale": "TDB", "reference_radius_m": RADIUS_M,
        "data_class": "published_NASA_reconstructed_LRO_ephemeris",
        "effective_kernel_manifest": effective, "spacecraft_source": source,
        "actual_spacecraft_coverage": loaded["actual_coverage"],
        "input_manifest_sha256": {"data/de421-phase2.manifest.json": digest(manifest_path),
            "data/research-lro.manifest.json": digest(source_path)},
        "reader_versions": {name: version(name) for name in ("spiceypy", "numpy", "jplephem")},
        "records": records, "independent_hermite_interpolation": interpolation,
        "limitations": [
            "The independent reference reads the same NASA ephemeris; it does not independently validate orbit determination or physical trajectory uncertainty.",
            "Raw type-13 records use an independent DAF reader; the interior Hermite reference uses a normalized polynomial solve rather than CSPICE interpolation.",
            "State-transform and origin checks use CSPICE on both sides and are consistency checks; finite differences independently check the rotating velocity derivative numerically.",
            "Subpoints and incidence/emission/phase angles use a declared sphere, not LOLA elevations, a surface-facet normal, instrument attitude or a measured footprint.",
            "Same-epoch NONE geometry is not an apparent optical observation or a transmission-light-time event solution.",
            "Numerical comparison tolerances are software checks, not ephemeris accuracy bounds or a mission prediction.",
        ],
        "references": [source["source_url"], source["label_url"],
            "https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/spk.html#Type%2013:%20Hermite%20Interpolation%20---%20Unequal%20Time%20Steps",
            "https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/sxform_c.html",
            "https://pgda.gsfc.nasa.gov/products/81"]}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=ROOT / "api/_data")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true", help="Recompute and require every numerical comparison to pass")
    args = parser.parse_args()
    report = compute(args.data_root.resolve())
    if report["status"] != "passed":
        raise SystemExit(json.dumps(report, indent=2))
    if args.check:
        saved = json.loads(args.output.read_text())
        compare_report(saved, report)
        print("Native NASA LRO records, independent Hermite interpolation, six-dimensional transforms and finite differences pass.")
    else:
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        print(f"Wrote {args.output}: {len(report['records'])} real LRO epochs; all comparisons passed.")


if __name__ == "__main__":
    main()
