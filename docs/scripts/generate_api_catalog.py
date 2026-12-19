"""Build the public signature catalog from source without importing optional extras."""

import argparse
import ast
import json
import re
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs/reference/api-catalog.mdx"
MODULES = {
    "soma": ("plan_delivery",),
    "soma.engine": ("plan_run",),
    "soma.geometry": None,
    "soma.analysis": None,
    "soma.analysis.access": ("compute_access_periods", "compute_revisit_statistics", "find_coincident_observations"),
    "soma.analysis.tracks": ("collect_orbit_track", "collect_ground_track"),
    "soma.generation": None,
    "soma.time": None,
    "soma.time.spice": ("utc_to_et",),
    "soma.terrain": None,
    "soma.illumination": None,
    "soma.power": None,
    "soma.links": None,
    "soma.schedule": None,
    "soma.validation": (
        "ScenarioValidationError", "load_json", "validate_document", "validate_documents",
        "validate_scenario", "load_scenario", "scenario_sha256", "data_volume_bytes",
        "schema_registry", "resource_directory",
    ),
    "soma.exports": (
        "json_bytes", "summary", "display_payload", "explanation", "create_run_package",
    ),
    "soma.exports.display": ("display_data", "renderer_registration"),
    "soma.research": None,
    "soma.research.catalog": ("site_catalog", "resolve_site"),
}


def module_path(module):
    path = ROOT.joinpath(*module.split("."))
    return path / "__init__.py" if path.is_dir() else path.with_suffix(".py")


def top_level(tree):
    """Yield module statements, including typing-only imports of lazy exports."""
    for node in tree.body:
        if isinstance(node, ast.If) and ast.unparse(node.test) == "TYPE_CHECKING":
            yield from node.body
        else:
            yield node


def definition(module, name):
    path = module_path(module)
    tree = ast.parse(path.read_text())
    for node in top_level(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
            return path, node
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if (alias.asname or alias.name) == name:
                    if node.level:
                        package = module.split(".") if path.name == "__init__.py" else module.split(".")[:-1]
                        target = ".".join(package[:len(package) - node.level + 1])
                        if node.module:
                            target += "." + node.module
                    else:
                        target = node.module
                    return definition(target, alias.name)
    raise ValueError(f"Missing public definition: {module}.{name}")


def signature(node, name=None, method=False):
    args = ast.unparse(node.args)
    if method:
        args = args.removeprefix("self, ").removeprefix("cls, ")
        if args in ("self", "cls"):
            args = ""
    result = f"{name or node.name}({args})"
    if node.returns:
        result += " -> " + ast.unparse(node.returns)
    return result


def class_lines(node):
    constructor = next((n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"), None)
    if constructor:
        lines = [signature(constructor, node.name, method=True)]
    elif any((isinstance(d, ast.Name) and d.id == "dataclass") or
             (isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.func.id == "dataclass")
             for d in node.decorator_list):
        fields = []
        for field in node.body:
            if isinstance(field, ast.AnnAssign):
                value = f"{field.target.id}: {ast.unparse(field.annotation)}"
                if field.value is not None:
                    value += " = " + ast.unparse(field.value)
                fields.append(value)
        lines = [node.name + "(" + ", ".join(fields) + ")"]
    else:
        lines = ["class " + node.name + ("(" + ", ".join(ast.unparse(base) for base in node.bases) + ")" if node.bases else "")]
    for child in node.body:
        if isinstance(child, ast.FunctionDef) and not child.name.startswith("_"):
            lines.append(signature(child, f"{node.name}.{child.name}", method=True))
    return lines


# Documentation types describe accepted values; signatures remain verbatim source.
GUIDES = {
    "soma": "python-api", "soma.engine": "python-api",
    "soma.geometry": "geometry-time", "soma.time": "geometry-time",
    "soma.time.spice": "geometry-time", "soma.terrain": "terrain",
    "soma.illumination": "illumination-power", "soma.power": "illumination-power",
    "soma.links": "communications", "soma.schedule": "scheduling",
    "soma.validation": "validation-exports", "soma.exports": "validation-exports",
    "soma.exports.display": "validation-exports", "soma.research": "research-api",
    "soma.research.catalog": "research-api", "soma.analysis": "access", "soma.analysis.access": "access",
    "soma.analysis.tracks": "tracks", "soma.generation": "generation",
}

PARAMETERS = {
    "latitude_deg": ("float", "Planetocentric latitude, degrees in [-90, 90]."),
    "longitude_deg_east": ("float", "East-positive longitude, degrees in [-180, 180)."),
    "radius_m": ("float", "Positive reference/body radius, meters."),
    "reference_radius_m": ("float", "Reference sphere radius, meters; terrain requires 1737400."),
    "elevation_m": ("float", "Radial height above the declared reference sphere, meters."),
    "height_m": ("float", "Nonnegative observer height above the local surface, meters."),
    "antenna_height_m": ("float", "Antenna height above terrain, meters; independent of panel height."),
    "panel_height_m": ("float", "Panel height above terrain, meters; independent of antenna height."),
    "pole_reference_meridian_deg_east": ("float", "East-positive reference meridian in degrees defining the basis at a geographic pole."),
    "frame": ("str", "Explicit coordinate axes; lunar terrain uses MOON_ME_DE421."),
    "elevation_datum": ("str", "Supported datum is height_above_reference_sphere."),
    "position_m": ("Sequence[float]", "Finite Cartesian three-vector, meters, in the stated frame/origin."),
    "vector_fixed_m": ("Sequence[float]", "Nonzero finite target-minus-observer three-vector, fixed-frame meters."),
    "basis": ("numpy.ndarray", "3 by 3 orthonormal basis with east, north, up rows."),
    "source_m": ("Sequence[float]", "Source Cartesian three-vector, meters."),
    "target_m": ("Sequence[float]", "Finite target Cartesian three-vector, meters; no ray beyond this endpoint."),
    "center_m": ("Sequence[float]", "Occulting sphere center in the common Cartesian frame, meters."),
    "clearance_m": ("float", "Nonnegative clearance margin, meters."),
    "endpoint_tolerance_m": ("float", "Nonnegative endpoint exclusion tolerance, meters."),
    "manifest": ("dict", "Pinned matched kernel manifest with roles, hashes, frame realization and UTC coverage."),
    "data_root": ("str | Path | None", "Directory of already prepared local scientific files; no implicit download."),
    "target": ("str", "Explicit target name/identifier; synthetic presets retain synthetic provenance."),
    "utc": ("str", "Timezone-qualified civil UTC epoch, normalized through soma.time."),
    "origin": ("str", "Position origin; the geometry interfaces require MOON."),
    "aberration": ("str", "Supported same-epoch geometric correction is NONE."),
    "surface": ("SurfacePoint", "Validated lunar observer with explicit frame, datum and equipment heights."),
    "station": ("dict", "Station id, WGS84 geodetic latitude/longitude in degrees, height in meters, ITRF93 frame and input_class."),
    "from_frame": ("str", "Source axes, J2000 or MOON_ME_DE421; does not change origin."),
    "to_frame": ("str", "Destination axes, J2000 or MOON_ME_DE421; does not change origin."),
    "lander": ("dict", "Complete lander record from the validated native scenario."),
    "epoch": ("str | float", "Qualified UTC string or TDB seconds past J2000 according to history metadata."),
    "metadata": ("dict", "Explicit source frame, datum, units, coverage/interpolation and hashes; see the module guide."),
    "samples": ("Sequence[dict] | int", "Trajectory state records, or the explicitly named quadrature sample count in solar_disk_visibility."),
    "utc_to_et": ("Callable[[str], float] | None", "Active kernel-backed conversion from qualified UTC to TDB seconds past J2000."),
    "epoch_utc": ("str", "Qualified UTC epoch of the initial synthetic orbital elements."),
    "coverage": ("dict", "Explicit start/end UTC or TDB epochs matching the declared time scale."),
    "gm_m3_s2": ("float", "Positive caller-declared lunar gravitational parameter, cubic meters per square second."),
    "semimajor_axis_m": ("float", "Positive synthetic conic semimajor axis, meters; periapsis must exceed the reference radius."),
    "eccentricity": ("float", "Elliptical eccentricity, 0 <= e < 1."),
    "inclination_deg": ("float", "Inclination to Moon-centered J2000 axes, degrees in [0, 180]."),
    "ascending_node_deg": ("float", "Longitude of ascending node in J2000 axes, degrees."),
    "argument_periapsis_deg": ("float", "Argument of periapsis, degrees."),
    "mean_anomaly_deg": ("float", "Mean anomaly at epoch_utc, degrees."),
    "elevation_path": ("str | Path", "Aligned single-band elevation raster already decoded to meters."),
    "count_path": ("str | Path", "Aligned count raster; nonpositive/missing contributors retain unknown terrain."),
    "elevation_function": ("Callable[[float, float], float | None]", "Synthetic function of latitude/east longitude in degrees returning elevation meters or None."),
    "identifier": ("str", "Explicit source/site identifier; synthetic DEM identifiers identify software-test surfaces."),
    "sources": ("DEM", "Ordered sources with identical frame, radius and datum; fall through only outside coverage."),
    "dem": ("DEM", "Numerical terrain accessor with declared lunar frame/radius/datum and complete source hashes."),
    "site": ("HorizonSite", "Observer surface record including the selected antenna or panel height, meters."),
    "sampling": ("HorizonSampling", "Explicit angular/radial steps, nested extents and convergence tolerance."),
    "cache": ("HorizonCache | None", "Optional run-local cache of immutable horizon records."),
    "key": ("str", "Complete source/site/height/frame/sampling/algorithm horizon identity."),
    "profile": ("dict | HorizonProfile", "Explicit RF, battery or horizon record for this operation; fields and units are listed in the module guide."),
    "observer_m": ("Sequence[float]", "Observer Cartesian position in the DEM's Moon-centered axes, meters."),
    "step_m": ("float", "Positive finite segment terrain sampling step, meters."),
    "body_radius_m": ("float", "Conservative solid-body radius, meters; not automatically the reference sphere where elevations are negative."),
    "max_samples": ("int", "Upper bound on terrain or solar-disk samples; budget exhaustion remains explicit."),
    "sun_vector_enu_m": ("Sequence[float]", "Observer-to-Sun-center vector in local east/north/up meters."),
    "earth_vector_enu_m": ("Sequence[float]", "Same-observer-to-Earth-center vector in local east/north/up meters."),
    "horizon": ("dict", "Panel-height horizon dictionary with bands and explicit extent convergence; unknown bands remain unknown."),
    "sun_radius_m": ("float", "Positive spherical solar radius, meters."),
    "earth_radius_m": ("float", "Positive spherical Earth occulting radius, meters."),
    "horizon_margin_deg": ("float", "Nonnegative skyline margin, degrees."),
    "tolerance": ("float", "Disk-fraction refinement stopping tolerance, dimensionless in (0, 1)."),
    "panel_profile": ("dict", "Fixed panel kind, unit ENU normal, area_m2, efficiency, lumped_derating and irradiance_at_1au_w_m2."),
    "visible_fraction": ("float | None", "Known direct solar-disk fraction in [0, 1], or None for unknown illumination."),
    "bins": ("Iterable[dict]", "Contiguous constant-power UTC bins with generation_w and incremental_load_w; split every power change."),
    "base_load_w": ("float", "Positive continuous electrical base demand, watts, including waiting periods."),
    "mode": ("dict", "Binary RF mode: gross_channel_bps, code_rate, payload_fraction, threshold definition and required/margin dB."),
    "candidate": ("dict", "Source-transmit opportunity plus interval-wide geometry evidence, service/pointing provenance and declared rate method."),
    "sender_profile": ("dict", "Explicit sending node terminals, bands/modes, duplex, electrical draw, acquisition/teardown and service windows."),
    "receiver_profile": ("dict", "Explicit receiving node terminals and service; checked at arrival epochs after propagation delay."),
    "guard_s": ("float", "Nonnegative geometric edge guard, seconds; applied once."),
    "link_budget": ("dict | None", "Optional profile/mode pair with justified range bound and interval coverage for calculated-rate contacts."),
    "sender_state": ("dict", "Source position record with explicit Moon origin, frame, epoch, time scale and meter units."),
    "receiver_state": ("dict", "Target position record sharing sender origin, axes, epoch, time scale and meter units."),
    "occulting_spheres": ("Sequence[dict]", "Common-frame body centers and radii in meters."),
    "occulting_ellipsoids": ("Sequence[dict]", "Common-frame ellipsoidal body centers, radii and rotation definitions."),
    "station_normal": ("Sequence[float] | None", "Earth ellipsoid unit surface normal transformed into the common frame."),
    "minimum_elevation_deg": ("float | None", "Station horizon cutoff in degrees; requires station_normal."),
    "scenario": ("dict", "Complete native scenario with explicit units, finite resources, network, timing and assumptions."),
    "analysis_inputs": ("dict | None", "Versioned contacts/generation inputs tied to the exact scenario hash; omission uses the declared provider."),
    "options": ("dict | None", "Scheduler chunk_bytes, bin_s and time_limit_s; other keys fail."),
    "progress": ("Callable | None", "Optional callback receiving preparation/study progress; see the relevant high-level guide."),
    "cancel_event": ("Event | None", "Optional cancellation signal supporting is_set()."),
    "kwargs": ("Any", "Keyword arguments forwarded to plan_run: analysis_inputs, options, progress and cancel_event."),
    "contacts": ("Sequence[dict]", "Validated usable contacts with source-transmit windows, net bit rates and delay models."),
    "allocations": ("Sequence[dict]", "Chunk/contact allocations with source transmit, receiver occupancy and byte-availability epochs."),
    "generation_bins": ("Sequence[dict]", "Explicit contiguous generation-power bins, UTC boundaries and watts."),
    "chunk_bytes": ("int", "Positive whole-chunk size, bytes; at most 32 chunks are modeled."),
    "bin_s": ("float", "Positive scheduling grid step, seconds; event alignment adds boundaries."),
    "time_limit_s": ("float", "Nonnegative solver wall-time budget, seconds; no incumbent means unresolved."),
    "require_complete": ("bool", "Require unique delivery of the complete requested file; False validates only a partial trace."),
    "path": ("str | Path", "Local UTF-8 JSON source path; file errors propagate."),
    "document": ("Any", "JSON-compatible input checked against the chosen bundled contract."),
    "documents": ("Iterable[Any]", "Documents checked against one fresh bundled schema snapshot."),
    "schema_name": ("str", "Bundled schema name, optionally with .schema.json suffix; unknown names fail."),
    "volume": ("dict", "Positive integer value and explicit unit byte or MiB; 1 MiB = 1048576 bytes."),
    "name": ("str", "Bundled shared-resource directory name, such as fixtures or schemas."),
    "value": ("Any", "Value serialized to JSON, or the explicitly annotated UTC string/datetime in soma.time."),
    "run": ("dict", "Full detached plan_run record containing scenario, result, analysis_inputs, validation and details."),
    "display": ("dict | None", "Optional previously generated display_data record preserving exact scientific epochs and registration."),
    "request": ("dict", "Complete versioned geometry-study request with sites, explicit lunar frame/radius, UTC interval/step and source refs."),
}

PARAMETERS.update({
    "quality_flags": ("tuple[str, ...]", "Source/interpolation/missing-data quality labels retained with the numerical result."),
    "count": ("float | None", "DEM contributing measurement count, or None when unavailable; not an elevation."),
    "source_id": ("str", "Dataset identity responsible for this terrain sample."),
    "azimuth_deg": ("float", "Horizon band azimuth in degrees, north through east."),
    "elevation_deg": ("float | None", "Known skyline elevation in degrees, or None if terrain is unresolved."),
    "sampled_lower_bound_deg": ("float | None", "Maximum known sampled terrain angle, degrees; unknown samples can still conceal a higher skyline."),
    "unknown_samples": ("int", "Number of unresolved terrain samples along this azimuth."),
    "cache_key": ("str", "SHA256 covering source files, observer, height, frame, sampling and algorithm."),
    "bands": ("tuple[HorizonBand, ...]", "Per-azimuth sampled skyline and retained unknown flags."),
    "converged": ("bool", "Whether the declared extent/sample refinement criterion was met; not an absolute error guarantee."),
    "maximum_change_deg": ("float | None", "Largest skyline change between nested extents, degrees, or None if unknown."),
    "algorithm_version": ("str", "Versioned Cartesian horizon algorithm identity used by the cache."),
    "classification_scope": ("str", "Declared distant-target horizon scope; not a finite-spacecraft visibility test."),
    "azimuth_step_deg": ("float", "Positive azimuth spacing dividing 360 degrees, at most 180 degrees."),
    "near_step_m": ("float", "Positive near-field radial sample spacing, meters."),
    "far_step_m": ("float", "Positive far-field radial sample spacing, meters."),
    "near_extent_m": ("float", "Near/far radial sampling transition, meters."),
    "extents_m": ("tuple[float, ...]", "At least two strictly increasing search extents, meters, shorter than a lunar half circumference."),
    "convergence_tolerance_deg": ("float", "Nonnegative allowed skyline change between nested extents, degrees."),
    "required_max_extent_m": ("float", "Declared required far-terrain extent, meters; final extent must reach it."),
    "status": ("str", "Finite-segment classification: clear, blocked or unknown."),
    "reason": ("str", "Machine-readable reason for the finite-segment decision."),
    "minimum_sampled_clearance_m": ("float | None", "Minimum sampled spacecraft-segment clearance above terrain, meters, or None."),
    "tested_range_m": ("float", "Finite observer-to-target range actually tested, meters."),
    "sample_count": ("int", "Number of terrain samples evaluated on the finite segment."),
})

CLASS_RESULTS = {
    "SurfacePoint": "Validated planetocentric surface coordinates, reference sphere and separate antenna/panel heights in MOON_ME_DE421.",
    "SpiceGeometry": "Context-managed matched-kernel geometry provider; entering verifies files, hashes and binary coverage and serializes SPICE pool ownership.",
    "StateHistory": "Bounded documented history with explicit origin, frame, time scale and linear state interpolation; no extrapolation.",
    "SyntheticTwoBodyLunarPreset": "Explicitly synthetic J2000 lunar ellipse with bounded coverage, caller-declared GM and an active UTC-to-TDB converter.",
    "RasterDEM": "Owned aligned polar elevation/count raster handles with strict lunar CRS, source hashes and missing-count semantics.",
    "GeographicRasterDEM": "Owned aligned cylindrical elevation/count raster handles with longitude wrapping and no invented pole rows.",
    "CompositeDEM": "Ordered compatible terrain sources; falls through only outside coverage and retains unknown holes in a detailed source.",
    "SyntheticDEM": "Caller-defined synthetic terrain sampler with versioned synthetic identity; no measured lunar-data claim.",
    "TerrainSample": "Immutable terrain elevation/count/provenance record; None elevation preserves missing-data uncertainty.",
    "HorizonSite": "Validated lunar observer record for one selected equipment height above the reference-sphere elevation.",
    "HorizonSampling": "Validated bounded angular/radial sampling and nested-extent convergence configuration.",
    "HorizonBand": "Immutable skyline record at one azimuth, including known lower bound and unresolved sample count.",
    "HorizonCache": "Empty run-local cache keyed by full deterministic horizon input identity; conflicting values cannot overwrite an existing result.",
    "HorizonProfile": "Immutable site/sampling/band result with convergence evidence, algorithm identity and distant-target classification scope.",
    "SegmentVisibility": "Immutable finite-segment clear/blocked/unknown decision with reason, clearance, range and sampling quality.",
    "ScenarioValidationError": "ValueError subclass identifying a native contract or supported validation-domain violation.",
    "StudyValidationError": "ValueError subclass identifying an invalid geometry-study request or unsupported provider domain.",
    "StudyCancelled": "RuntimeError subclass signaling interrupted geometry-study preparation/evaluation.",
}

FAILURES = {
    "soma": "ScenarioValidationError rejects invalid scenarios. ValueError rejects unsupported planner options. InterruptedError signals cancellation. Supported unresolved calculations return status unknown.",
    "soma.engine": "ScenarioValidationError rejects invalid scenarios. ValueError rejects unsupported planner options. InterruptedError signals cancellation. Supported unresolved calculations return status unknown.",
    "soma.geometry": "Invalid coordinates, unsupported frames/units/coverage and incompatible histories raise ValueError. SPICE ownership violations raise RuntimeError; native file/toolkit errors propagate. Source gaps are never extrapolated.",
    "soma.time": "ValueError rejects malformed, naive, leap-second or unknown-offset civil times. Input precision is at most microseconds.",
    "soma.time.spice": "Strict civil-time validation can raise ValueError. SPICE conversion requires an active pinned leap-second kernel; toolkit errors propagate.",
    "soma.terrain": "ValueError rejects mismatched lunar references, sampling limits and inconsistent cache identities. Raster/file errors propagate. Missing samples produce None or unknown visibility rather than clear terrain.",
    "soma.illumination": "ValueError rejects invalid vectors, body radii, sample limits and horizon structure. Unknown terrain or unconverged sampling returns status unknown and visible_fraction None.",
    "soma.power": "ValueError rejects invalid electrical profiles, unsupported trackers and noncontiguous bins. Unknown generation propagates unknown energy; violated battery traces remain counterfactual and list violations.",
    "soma.links": "ValueError rejects malformed geometric/RF conventions. assess_contact returns structured rejected/unknown decisions with no fabricated contacts. Single-epoch geometry remains separate from interval-wide evidence.",
    "soma.schedule": "Invalid native inputs can raise validation errors. Optimizer resource/time budgets return unresolved; replay returns passed False plus structured constraint errors. A feasible candidate still requires high-level replay before release.",
    "soma.validation": "ScenarioValidationError rejects invalid JSON/schema/mission semantics; unknown schema names raise ValueError. OSError propagates for file reads, and missing installed resources raise RuntimeError.",
    "soma.exports": "Malformed run dictionaries can raise KeyError/TypeError. Package creation validates native result structure and scenario identity, raising validation errors; JSON serialization rejects nonfinite values. Export does not independently replay a schedule.",
    "soma.exports.display": "Malformed run dictionaries can raise KeyError/TypeError. Missing stored quantities remain unknown. Registration status is carried in the display record and does not establish communications feasibility.",
    "soma.research": "StudyValidationError rejects invalid study/model input. StudyCancelled signals cancellation. Missing prepared sources, hash mismatch and uncovered epochs fail explicitly; no source is downloaded implicitly.",
    "soma.research.catalog": "Missing resource files raise file/resource errors; unsupported catalog references or unknown site identifiers raise ValueError. Context-marker elevation remains an assumed reference-sphere value.",
}

RETURNS = {
    "plan_delivery": ("dict", "Native scientific result: status, solver_status, model_fidelity, contacts, allocations, energy/buffer/storage histories and provenance."),
    "plan_run": ("dict", "Detached scenario, result, analysis_inputs, validation and details; feasibility is released only after independent replay."),
    "surface_position": ("numpy.ndarray", "Cartesian three-vector in meters, in the supplied spherical body's fixed axes."),
    "local_basis": ("numpy.ndarray", "3 by 3 matrix with east, north and up rows; the declared reference meridian defines pole orientation."),
    "vector_direction": ("dict", "azimuth_deg (north through east), elevation_deg, range_m and unit_vector_fixed."),
    "segment_intersects_sphere": ("bool", "Whether the interior finite segment intersects the declared sphere; interior tangency blocks."),
    "SurfacePoint.position_m": ("numpy.ndarray", "Moon-fixed Cartesian three-vector, meters, at elevation_m plus the explicitly requested observer height."),
    "SurfacePoint.local_basis": ("numpy.ndarray", "East/north/up basis of this site's declared lunar frame."),
    "SurfacePoint.from_lander": ("SurfacePoint", "Validated surface point constructed from the complete scenario lander record."),
    "SurfacePoint.from_cartesian": ("SurfacePoint", "Inverse spherical coordinates; longitude at an exact pole uses the declared reference meridian."),
    "SpiceGeometry.state": ("dict", "Position-only state record in meters with origin, frame, normalized UTC epoch/time scale and provenance; no velocity."),
    "SpiceGeometry.direction": ("dict", "Local target azimuth/elevation in degrees, range in meters, observer height and frame."),
    "SpiceGeometry.station_state": ("dict", "Moon-centered station position in meters: transformed WGS84/ITRF93 offset plus Earth's position."),
    "SpiceGeometry.transform_position": ("numpy.ndarray", "Rotated position vector, meters. No origin translation or velocity transformation is performed."),
    "StateHistory.state": ("dict", "Interpolated position record in meters, with explicit epoch/frame/origin and interpolation provenance; no extrapolation or output velocity."),
    "SyntheticTwoBodyLunarPreset.state": ("dict", "J2000/Moon position in meters labeled synthetic_two_body_lunar_preset, without relay-service claims."),
    "parse_utc": ("datetime", "Timezone-aware datetime normalized to UTC; leap-second labels and unknown offsets are rejected."),
    "format_utc": ("str", "Qualified UTC ISO string ending in Z, preserving nonzero microseconds."),
    "utc_to_et": ("float", "TDB seconds past J2000 using the active leap-second kernel."),
    "sample": ("TerrainSample", "Elevation meters or None, quality flags, optional count and source identity; missing terrain remains unknown."),
    "close": ("None", "Closes the owned raster handles."),
    "build_horizon": ("HorizonProfile", "Per-azimuth known/unknown elevation bands, nested-extent convergence, sampling/site and complete cache identity."),
    "horizon_cache_key": ("str", "SHA256 identity covering source hashes, observer/height/frame, sampling and algorithm version."),
    "HorizonProfile.to_dict": ("dict", "Recursive dataclass serialization retaining None for unknown elevations and convergence evidence."),
    "HorizonCache.get": ("HorizonProfile | None", "Exact cached immutable profile, or None if this complete identity has not been stored."),
    "HorizonCache.put": ("None", "Stores the immutable profile; conflicting values under one cache identity raise ValueError."),
    "finite_segment_visibility": ("SegmentVisibility", "clear, blocked or unknown with reason, minimum sampled clearance meters, tested range meters, count and quality flags."),
    "solar_disk_visibility": ("dict", "visible_fraction (0..1 or None), unknown-terrain bounds, status, same-ray mask counts and disk refinement history; bounds are not DEM/quadrature error certificates."),
    "fixed_panel_power": ("dict", "generated_power_w (or None), projected_area_m2, irradiance_w_m2, inverse-square range and declared efficiency/derating assumptions."),
    "integrate_battery": ("dict", "status, energy samples/intervals in Wh, bus-side charge/discharge watts, curtailed energy and violations; unknown generation propagates unknown stored energy."),
    "evaluate_geometry": ("dict", "Single-same-epoch clear/blocked/unknown geometry, reasons and quality flags; no interval or RF-service claim."),
    "link_budget": ("dict", "Free-space loss dB, received power dBW, C/N0 dB-Hz, Eb/N0/margin dB and gross/pre-FEC/payload bit rates."),
    "assess_contact": ("dict", "Detached opportunity, zero or more contacts, occupancy, decision/reasons and model_fidelity; always inspect decision even on normal return."),
    "solve_schedule": ("dict", "Candidate scheduling record with scientific/solver status, selected allocations and resource histories; unresolved budgets are distinct from proven discretized infeasibility."),
    "replay_schedule": ("dict", "passed, structured errors, independently recomputed resource histories, delivered_bytes and final arrival; does not repair allocations."),
    "resource_directory": ("Path", "Existing checkout or wheel-installed shared-resource directory."),
    "load_json": ("Any", "Strict parsed JSON; duplicate keys, nonfinite numbers and values outside the interoperable JSON numeric domain fail."),
    "validate_document": ("None", "Successful structural validation; does not evaluate physical feasibility."),
    "validate_documents": ("None", "Successful batch structural validation using one schema snapshot."),
    "validate_scenario": ("dict", "Detached validated native scenario after schema and cross-field checks."),
    "load_scenario": ("dict", "Strictly loaded and validated detached native scenario."),
    "scenario_sha256": ("str", "64-character SHA256 of RFC 8785 canonical input JSON; does not validate or normalize a scenario."),
    "data_volume_bytes": ("int", "Exact positive byte count after explicit byte/MiB conversion."),
    "schema_registry": ("tuple[dict, referencing.Registry]", "Bundled schema mapping and local-only reference registry; unresolved URIs cannot fetch from the network."),
    "json_bytes": ("bytes", "Sorted, indented UTF-8 JSON plus final newline; this encoding differs from canonical hashing."),
    "summary": ("dict", "Statuses, fidelity, assumptions/warnings and replay-backed delivery/resource metrics; absent metrics remain None."),
    "display_data": ("dict", "Stored states/environment, exact run intervals and versioned renderer-registration records."),
    "display_payload": ("list[dict]", "CZML packets preserving stored epochs and registration status; no new scientific interpolation."),
    "renderer_registration": ("dict", "Current versioned renderer frame-registration data."),
    "explanation": ("bytes", "UTF-8 Markdown explanation generated from structured outcomes, allocations, waits, assumptions and warnings."),
    "create_run_package": ("bytes", "ZIP containing scenario/result, contacts/schedule/energy/buffer CSVs, display artifacts, explanation and checksummed manifest; validates identity but does not replay."),
    "validate_study": ("dict", "Detached schema/semantically validated study with normalized UTC epochs; checks request budgets but never downloads sources."),
    "study_sha256": ("str", "SHA256 of validated, UTC-normalized study JSON."),
    "analyze_study": ("dict", "Native geometry-study result with source provenance, site Sun/Earth center samples and requested configured spacecraft states; no terrain, power or schedule claim."),
    "runtime_capabilities": ("dict", "Configured source identifiers, local availability, actual supported coverage and bounded study capabilities."),
    "site_catalog": ("dict", "Published/curated site catalog with source provenance and input-class labels."),
    "resolve_site": ("dict", "Detached catalog site record matching the explicit identifier; unknown identifiers fail."),
}


def public_names(module, names):
    if names is not None:
        return names
    tree = ast.parse(module_path(module).read_text())
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets))


def anchor(name):
    return name.lower().replace(".", "-").replace("_", "-")


def page_name(module):
    return "module-" + module.replace(".", "-")


def parameters(node):
    if isinstance(node, ast.ClassDef):
        constructor = next((n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"), None)
        if constructor:
            return parameters(constructor)
        return [(n.target.id, ast.unparse(n.annotation), ast.unparse(n.value) if n.value else None)
                for n in node.body if isinstance(n, ast.AnnAssign)]
    positional = node.args.posonlyargs + node.args.args
    defaults = [None] * (len(positional)-len(node.args.defaults)) + node.args.defaults
    entries = [(a.arg, ast.unparse(a.annotation) if a.annotation else None,
                ast.unparse(d) if d is not None else None) for a,d in zip(positional, defaults)]
    entries += [(a.arg, ast.unparse(a.annotation) if a.annotation else None,
                 ast.unparse(d) if d is not None else None) for a,d in zip(node.args.kwonlyargs,node.args.kw_defaults)]
    for a in (node.args.vararg, node.args.kwarg):
        if a:
            entries.append((a.arg, ast.unparse(a.annotation) if a.annotation else None, "{}" if a is node.args.kwarg else "()"))
    return [e for e in entries if e[0] not in ("self", "cls")]


def source_errors(node):
    found = []
    for child in ast.walk(node):
        if isinstance(child, ast.Raise) and isinstance(child.exc, ast.Call):
            name = ast.unparse(child.exc.func)
            if child.exc.args and isinstance(child.exc.args[0], ast.Constant) and isinstance(child.exc.args[0].value,str):
                item = (name, child.exc.args[0].value)
                if item not in found:
                    found.append(item)
    return found


def numpy_fields(doc, section):
    """Read named NumPy-style fields, including grouped parameter names."""
    if not doc:
        return {}
    match = re.search(r"^" + section + r"\n-+\n(.*?)(?=^\w[^\n]*\n-+\n|\Z)", doc, re.M | re.S)
    if not match:
        return {}
    fields = {}
    current = None
    for line in match.group(1).splitlines():
        if line and not line.startswith(" "):
            names, sep, typ = line.partition(" : ")
            current = names
            fields[current] = [typ if sep else names, []]
        elif current and line.strip():
            fields[current][1].append(line.strip())
    return {name.strip(): (typ, " ".join(description))
            for names,(typ,description) in fields.items() for name in names.split(",")}


def symbol_lines(module, name, path, node, *, heading=2):
    key = name
    short = name.rsplit(".",1)[-1]
    guide = GUIDES[module]
    doc = ast.get_docstring(node)
    ret = RETURNS.get(key, RETURNS.get(short))
    if isinstance(node, ast.ClassDef):
        ret = (name, CLASS_RESULTS[name])
    # New APIs carry NumPy-style source documentation written with implementation.
    summary = (doc.split("\n\n")[0].replace("\n", " ") if doc else
               ret[1] if ret else "")
    if not summary:
        raise ValueError(f"Missing behavioral documentation for {module}.{name}")
    lines = [f'<a id="{anchor(name)}"></a>', "", "#"*heading + f" `{name}`", "", summary, "", "```python"]
    lines += class_lines(node)[:1] if isinstance(node, ast.ClassDef) else [signature(node, name, method="." in name)]
    lines += ["```", "", f"[Source](https://github.com/darthvader58/soma/blob/main/{path.relative_to(ROOT).as_posix()}#L{node.lineno}) · [Model, examples and dictionary fields](/reference/{guide})", ""]
    params = parameters(node)
    source_params = numpy_fields(doc, "Parameters")
    if params:
        lines += ["**Parameters**", "", "| Name | Accepted type | Meaning / unit | Default |", "| --- | --- | --- | --- |"]
        for param, annotation, default in params:
            entry = source_params.get(param) or PARAMETERS.get(param)
            if entry:
                typ, description = entry
            else:
                raise ValueError(f"Missing parameter documentation: {module}.{name}({param})")
            typ = annotation or typ
            lines += [f"| `{param}` | `{typ.replace('|', '&#124;')}` | {escape(description, quote=False).replace('|','&#124;')} | {('`'+default.replace('|','&#124;')+'`') if default is not None else 'Required'} |"]
        lines += [""]
    else:
        lines += ["**Parameters:** none.", ""]
    source_returns = numpy_fields(doc, "Returns")
    if source_returns:
        lines += ["**Returns**", ""]
        for typ, description in source_returns.values():
            lines += [f"`{typ}` – {description}", ""]
    elif ret:
        lines += ["**Returns**", "", f"`{ret[0]}` – {ret[1]}", ""]
    elif node.returns:
        lines += ["**Returns**", "", f"`{ast.unparse(node.returns)}`. See the source contract below for returned fields and units.", ""]
    examples = re.search(r"^Examples\n-+\n(.*?)(?=^\w[^\n]*\n-+\n|\Z)", doc or "", re.M | re.S)
    if examples:
        lines += ["**Examples**", "", "```pycon", examples.group(1).strip(), "```", ""]
    source_raises = numpy_fields(doc, "Raises")
    if source_raises:
        lines += ["**Raises**", ""]
        lines += [f"- `{typ}`: {description}" for typ, description in source_raises.values()]
        lines += [""]
    errors = [] if source_raises or isinstance(node, ast.ClassDef) else source_errors(node)
    if errors:
        lines += ["**Raises**", ""]
        lines += [f"- `{exc}`: {escape(message, quote=False)}" for exc,message in errors]
        lines += [""]
    return lines


def render_module(module, names):
    guide = GUIDES[module]
    lines = ["---", f"title: {module}", f"description: Public functions, classes and methods in {module}.", "---", "",
             f"Import these symbols from `{module}`. See [worked examples](/reference/{guide}) for nested dictionary fields, units and scientific limits.", "",
             "## Symbols", "", "| Symbol | Kind |", "| --- | --- |"]
    definitions=[]
    for name in names:
        path,node=definition(module,name)
        definitions.append((name,path,node))
        lines += [f"| [`{name}`](#{anchor(name)}) | {'Class' if isinstance(node,ast.ClassDef) else 'Function'} |"]
    lines += [""]
    for name,path,node in definitions:
        lines += symbol_lines(module,name,path,node)
        if isinstance(node,ast.ClassDef):
            for child in node.body:
                if isinstance(child,ast.FunctionDef) and not child.name.startswith("_"):
                    lines += symbol_lines(module,f"{name}.{child.name}",path,child,heading=3)
    return "\n".join(lines)


def render():
    lines = ["---", "title: Python module index", "description: Linked public functions, classes and methods, checked against the source.", "---", "",
             "Find the module, then open a symbol for its exact signature, accepted parameter types, returned values, units and failure behavior. Worked examples and scientific limits remain linked beside each entry.", "",
             "The organization follows the module and function reference pattern in [TAT-C's API reference](https://tatc.readthedocs.io/en/latest/api_reference/index.html). SOMA's coordinate conventions, terrain, contacts and delivery model are its own. This structure does not imply TAT-C feature parity.", "",
             "Regenerate with `python docs/scripts/generate_api_catalog.py`; use `--check` to detect source/reference drift. Internal acquisition, renderer and HTTP implementation helpers are outside this public Python contract.", ""]
    for module,names in MODULES.items():
        names=public_names(module,names)
        lines += [f"## `{module}`", "", f"[Module reference](/reference/{page_name(module)}) · [Model and examples](/reference/{GUIDES[module]})", ""]
        for name in names:
            path,node=definition(module,name)
            lines += [f"- [`{name}`](/reference/{page_name(module)}#{anchor(name)})"]
            if isinstance(node,ast.ClassDef):
                for child in node.body:
                    if isinstance(child,ast.FunctionDef) and not child.name.startswith("_"):
                        fullname=f"{name}.{child.name}"
                        lines += [f"- [`{fullname}`](/reference/{page_name(module)}#{anchor(fullname)})"]
        lines += [""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = render()
    generated = {OUTPUT: rendered}
    for module, names in MODULES.items():
        generated[OUTPUT.parent / (page_name(module) + ".mdx")] = render_module(module, public_names(module, names))
    if args.check:
        stale = [str(path.relative_to(ROOT)) for path, content in generated.items()
                 if not path.exists() or path.read_text() != content]
        if stale:
            raise SystemExit("Public API reference is stale: " + ", ".join(stale))
        print("Public API catalog matches source.")
    else:
        for path, content in generated.items():
            path.write_text(content)
        print(f"Wrote {len(generated)} public API reference pages.")


if __name__ == "__main__":
    main()
