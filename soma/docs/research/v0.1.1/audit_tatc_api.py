#!/usr/bin/env python3
"""Read fixed Git objects and SOMA source without importing either package.

Writes only the requested CSV and manifest, or compares their bytes with --check.
The adaptation assessments below are a reviewed module/symbol crosswalk, not an
inference that a similarly named SOMA operation is scientifically equivalent.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess

REVISIONS = {
    "plan": "b459b9a02b53cb8d7a171a81fa995df0856dff53",
    "stable": "69e5a04bce26e5bd31d9c286f884e0bbbc3373db",
    "main": "4316e90b7375ad8c135d1254be1fb5816b3eda78",
    "current_main": "0ddf1bf7dc6709a43bc0da153055c0d2a8fa6bba",
}
UPSTREAM = "https://github.com/code-lab-org/tatc"
SCHEMAS = ("study", "study-result", "scenario", "result", "contact", "allocation", "state", "common")

# category, lunar applicability, priority, actual SOMA evidence, adaptation boundary
ASSESSMENTS = {
    "data_flow": ("partial", "adaptable_with_resource_semantics", "P2", "soma/engine.py:plan_run;soma/schedule/optimizer.py:solve_schedule;soma/schedule/replay.py:replay_schedule", "Current-main TATC models coarse FIFO generation/storage/downlink flow and limited antennas, including bent-pipe relays. SOMA has finite-file deadline/energy scheduling and replay under different contracts. Review light time, loss, storage defaults, relay behavior and objective individually; no implementation parity asserted."),
    "rf": ("partial", "body_independent_core_with_endpoint_models", "P2", "soma/links/budget.py:link_budget;soma/links/contacts.py:assess_contact", "Current-main TATC has radio modes, link budgets/rates and atmospheric loss. SOMA has an explicit reusable RF budget but provider integration remains bounded. Lunar vacuum must not inherit atmospheric loss; Earth-station atmospheric terms require a separately justified endpoint model. No assumed fallback may become a closed-link claim."),
    "field_quality": ("missing", "new_field_and_instrument_models", "P3", "", "Current-main OSSE sampling/quality/noise products need lunar field meaning, geometry and calibrated instrument error assumptions. Earth atmospheric heights, field weights or independent Gaussian errors are not lunar mission defaults."),
    "science_exports": ("missing", "adaptable_with_metadata_contract", "P3", "soma/exports/__init__.py:create_run_package", "SOMA native run ZIP/CSV/CZML is not CF-netCDF/IODA. A lunar exporter must preserve origin/frame/datum/time/units/unknowns and explicitly reject unsupported atmospheric vertical-coordinate assumptions."),
    "access": ("partial", "adaptable_with_lunar_geometry", "P1", "soma/links/contacts.py:evaluate_geometry;soma/physical.py:prepare_physical_analysis", "Finite-range lunar visibility exists; general instrument-target access collection and event-refined coverage API do not. Replace Earth/Skyfield/WGS84 inputs and preserve unknown terrain."),
    "tracks": ("partial", "adaptable_with_lunar_geometry", "P1", "soma/research/geometry.py:analyze_study;soma/geometry/spice.py:SpiceGeometry.state", "Time-tagged Moon-fixed states exist; general orbit/subspacecraft-track GeoDataFrame and instrument pixel products do not. Declare frame, surface, velocity and sampling; no Earth solar-hour substitution."),
    "coverage": ("missing", "adaptable_after_access_contract", "P1", "", "Need explicit observation records, target weights, interval semantics and lunar surface area; schedule allocations and Sun/Earth direction samples are not observation coverage."),
    "statistics": ("missing", "adaptable_after_access_contract", "P1", "", "Revisit and sufficiency need observation events and a stated sampling/statistical model. Do not turn a sampled plot or assumed uncertainty into success probability."),
    "latency": ("partial", "adaptable_with_resource_semantics", "P1", "soma/engine.py:plan_run;soma/schedule/optimizer.py:solve_schedule;soma/schedule/replay.py:replay_schedule", "SOMA schedules finite bytes with receive timing, storage, energy and replay. TATC observation/downlink latency is a different product; requires validated observation availability and explicit relay/contact resource mapping."),
    "dop": ("missing", "new_data_and_research", "defer", "", "Requires navigation observables, clock/measurement errors and calibrated source states. DOP is a geometric conditioning metric, not positioning accuracy or a supported SOMA navigation service."),
    "occultation": ("missing", "new_data_and_research", "defer", "", "Limb/tangent geometry can be rewritten for a lunar body; terrestrial atmospheric radio-occultation interpretation and sounding performance do not transfer to an airless Moon."),
    "radar": ("missing", "earth_specific_unsuitable_as_is", "defer", "", "Earth weather/surface radar beam and effective-Earth-radius products are not lunar communications. A lunar radar science model would need its own scattering/instrument/terrain specification."),
    "airborne": ("out_of_scope", "earth_specific_unsuitable_as_is", "defer", "", "Aircraft, terrestrial flight plans and HyPlan/IWG1 interfaces do not describe a stationary lunar lander or an airless lunar flight vehicle."),
    "generation": ("missing", "adaptable_with_lunar_surface", "P1", "soma/geometry/surface.py:surface_position", "A bounded lunar target-grid API is feasible. Replace Earth distance/area/CRS assumptions; define pole/seam behavior, coverage clipping and weights. Existing point conversion is not target generation."),
    "instruments": ("missing", "new_data_and_geometry", "P2", "", "Need instrument/attitude/boresight/frame/time models and lunar ray-surface intersection. Antenna terminals and a panel normal are not instrument FOVs. LRO SPK alone supplies neither attitude nor footprint."),
    "attitude": ("missing", "new_data_and_geometry", "P2", "", "Need attitude conventions, spacecraft/body/instrument frames, kernel or declared synthetic attitude, validity intervals and pointing limits. No real mission pointing from position alone."),
    "orbits": ("partial", "replace_earth_dynamics", "P2", "soma/geometry/trajectories.py:StateHistory;soma/geometry/trajectories.py:SyntheticTwoBodyLunarPreset;soma/research/spacecraft.py:load_spacecraft", "Explicit lunar state histories and bounded synthetic conics exist. GP/TLE/SGP4/GCRS/WGS84 orbit conversions are Earth-specific; no generic OEM importer or high-fidelity lunar design model is established."),
    "earth_orbits": ("out_of_scope", "earth_specific_unsuitable_as_is", "defer", "soma/geometry/trajectories.py:SyntheticTwoBodyLunarPreset", "Earth SSO/geosynchronous/Molniya/Tundra/repeat-track prescriptions depend on terrestrial rotation, gravity or SGP4. A lunar analogue requires a new dynamics problem, not renamed constants."),
    "constellations": ("missing", "new_dynamics_and_scope_decision", "defer", "soma/geometry/trajectories.py:SyntheticTwoBodyLunarPreset", "Geometric layouts may seed labeled synthetic tests; they do not establish stable lunar/NRHO/libration orbits or operator service. General constellation optimization is outside the baseline plan."),
    "surface": ("partial", "adaptable_with_lunar_surface", "P1", "soma/geometry/surface.py:SurfacePoint;soma/geometry/spice.py:SpiceGeometry.station_state", "Moon-fixed points and actual Earth station transforms exist. TATC surface/platform schemas use terrestrial conventions; preserve Moon versus ITRF origins, elevation datum and separate hardware heights."),
    "terrain": ("partial", "lunar_equivalent_core_different_contract", "P1", "soma/terrain/horizons.py:build_horizon;soma/terrain/horizons.py:finite_segment_visibility;soma/terrain/dem.py:RasterDEM", "Lunar numerical DEM/horizon/finite-range operations exist. No Copernicus substitution, atmospheric refraction, Earth geodesic/radius or minus-90 missing-data sentinel; slope/aspect products require explicit lunar numerical definition."),
    "raster": ("partial", "adaptable_with_lunar_surface", "P2", "soma/terrain/dem.py:RasterDEM;soma/terrain/dem.py:GeographicRasterDEM", "Aligned lunar elevation/count grids exist; generic raster weights and arbitrary terrain preprocessing need CRS/frame/mask/resampling provenance. No inference that an EPSG:4326 raster is lunar."),
    "catalog": ("partial", "new_mission_data", "P2", "soma/research/catalog.py:site_catalog;soma/research/spacecraft.py:spacecraft_manifest", "SOMA has published site and configured spacecraft catalogs. TATC instrument/system catalogs and validation grades are Earth mission products; lunar payload, attitude, terminal and service records require primary data and separate validation."),
    "infrastructure": ("infrastructure", "body_independent_pattern", "P3", "soma/validation.py:scenario_sha256;soma/research/validation.py:study_sha256", "Reusable configuration/cache/hash/table/formatting pattern; no new lunar analysis algorithm. Preserve complete scientific cache keys and provenance rather than promise callable parity."),
    "trade": ("partial", "adaptable_after_validated_metrics", "P2", "soma/verification/sensitivity.py:run_sensitivities", "Controlled delivery sensitivity exists; no general design-space/replicate/Pareto/search API. Any future batch wrapper must hold task/hardware rules fixed and retain unknowns; objective choice is explicit."),
    "risk_cost": ("missing", "new_data_and_research", "defer", "", "Software distributions/cost/failure/deployment abstractions are reusable, but lunar calibrated costs, reliability and correlated uncertainties are absent. No mission-success probability or universal failure/cost defaults."),
    "math_geometry": ("partial", "adaptable_with_explicit_body", "P1", "soma/geometry/surface.py:surface_position;soma/geometry/surface.py:segment_intersects_sphere;soma/geometry/surface.py:local_basis", "Some Cartesian/reference-sphere primitives exist. Ellipsoid/geodesic/projection helpers need explicit body parameters, pole/seam tests and lunar units; Earth defaults cannot be retained."),
    "orbit_math": ("partial", "adaptable_with_explicit_body", "P2", "soma/geometry/trajectories.py:SyntheticTwoBodyLunarPreset", "Body-independent angular/vector identities can be exposed after domain/singularity checks. Earth mu/radius/J2/rotation defaults require a new explicit-body contract; truncated anomaly series are not a high-fidelity propagator."),
    "atmosphere": ("out_of_scope", "earth_specific_unsuitable_as_is", "defer", "", "Terrestrial pressure/altitude and EGM2008 geoid products do not model lunar terrain, exosphere, datum or communications."),
    "architecture": ("partial", "adaptable_with_resource_semantics", "P2", "soma/engine.py:plan_run;soma/links/contacts.py:assess_contact;soma/schedule/replay.py:replay_schedule", "SOMA has strict delivery profiles, finite storage and contact/service/energy semantics. New upstream architecture/resource classes must be compared field by field; generic Earth observation architecture is not SOMA's frozen scenario contract."),
}

MODULE_FAMILIES = {
    "analysis.data_flow": "data_flow", "analysis.link_sampling": "rf", "schemas.communication": "rf", "utils.link_budget": "rf",
    "analysis.field_sampling": "field_quality", "analysis.observation_quality": "field_quality",
    "preprocess.features": "field_quality", "export.cf": "science_exports", "export.ioda": "science_exports",
    "analysis.airborne_track": "airborne", "analysis.coincidence": "coverage",
    "analysis.coverage_metrics": "coverage", "analysis.dop_sampling": "dop",
    "analysis.feature_sampling": "coverage", "analysis.footprints": "instruments",
    "analysis.ground_track": "tracks", "analysis.latency_sampling": "latency",
    "analysis.limb_sampling": "occultation", "analysis.orbit_track": "tracks",
    "analysis.point_sampling": "access", "analysis.radar_track": "radar",
    "analysis.region_sampling": "coverage", "analysis.ro_sampling": "occultation",
    "analysis.sample_sizes": "instruments", "analysis.space_sampling": "coverage",
    "analysis.sufficiency": "statistics", "analysis.surface_track": "tracks",
    "analysis.architecture": "architecture", "analysis.sampling": "infrastructure",
    "analysis.check": "infrastructure", "preprocess.airborne": "airborne",
    "preprocess.terrain": "terrain", "preprocess.raster": "raster",
    "schemas.architecture": "architecture", "schemas.resources": "architecture",
    "schemas.attitude": "attitude", "utils.atmosphere": "atmosphere",
    "utils.geoid": "atmosphere", "utils.radar": "radar",
    "utils.orbital": "orbit_math", "utils.geometry": "math_geometry",
    "utils.ellipsoid": "math_geometry", "utils.projection": "instruments",
    "utils.observation": "instruments", "utils.glint": "instruments",
    "utils.surface": "generation", "utils.propagation": "orbits",
}
for _module in ("geosynchronous", "molniya", "tundra", "sun_synchronous", "repeat_ground_track", "base_molniya_tundra", "two_line_elements", "gp_elements"):
    MODULE_FAMILIES["schemas.orbit." + _module] = "earth_orbits"
for _module in ("cost", "failures", "deployment", "expectations", "mission", "plans", "events", "histories"):
    MODULE_FAMILIES["tradespace." + _module] = "risk_cost"
for _module in ("hashing", "fingerprint", "cache", "store", "tables", "values", "walks", "memory", "references", "plotting", "alerts"):
    MODULE_FAMILIES["tradespace." + _module] = "infrastructure"
MODULE_FAMILIES["tradespace.constellations"] = "constellations"

DATA_REQUIREMENTS = {
    "data_flow": "No NASA data for synthetic FIFO/resource tests. Real lunar flow requires matched trajectories/contact geometry plus measured/published or explicitly assumed rates, finite storage, actual relay behavior, service/antennas, light time, data availability and hardware power; SPK does not supply these resources.",
    "rf": "No NASA data for analytic free-space/Friis or supplied antenna/noise arithmetic. Real RF closure requires carrier/mode/coding/noise/gains/losses/margins plus endpoint geometry and pointing/service data. NASA DSN design references can guide terms but do not grant service or calibrate arbitrary hardware.",
    "field_quality": "No NASA data required for analytic interpolation/noise software tests. A real lunar observable requires a matching NASA/PDS field with physical units/frame/coverage, validated observation footprints, detector calibration and a justified error/correlation model; LOLA supplies elevation, not universal observable/noise truth.",
    "science_exports": "No NASA download for serialization tests. Requires validated lunar observation fields and explicit planetary frame/origin/datum/time/unit/quality metadata; target consumer contract must support lunar geometry and any chosen vertical coordinate.",
    "access": "Matched lunar SPK/FK/PCK/LSK; target coordinates; optional LOLA elevation/count grids. Instrument access additionally needs declared attitude/FOV or matching CK/IK/SCLK/FK. No service/contact inference.",
    "tracks": "Existing hash-pinned LRO reconstructed SPK plus matched lunar frame/orientation/LSK suffice for geometric tracks within actual coverage. No CK needed for an explicitly defined radial subsatellite point; instrument tracks need CK/IK/SCLK.",
    "coverage": "No new NASA download for arithmetic on validated supplied observation intervals. Generating physical observations first requires SPK, attitude/FOV and target/terrain records; define area/weights and masks.",
    "statistics": "No new NASA data for deterministic event-duration/revisit statistics. Field-error or uncertainty metrics additionally require a justified field covariance/sampling/error model, not an assumed lunar probability distribution.",
    "latency": "Existing SOMA contact/scenario data suffice for delivery. Observation latency needs observation data-ready records; real link/service studies need operator terminal, rate, service, storage and power profiles absent from SPK.",
    "dop": "Positions can come from declared SPKs, but lunar navigation service signals, measurement error/clock/availability models need separately sourced provider data. Pure design-matrix conditioning can be tested analytically without NASA downloads.",
    "occultation": "Matched spacecraft/body states and lunar shape support analytic occultation/tangent geometry. Atmospheric sounding would need a new exosphere/instrument research model; Earth pressure/temperature profiles cannot supply it.",
    "radar": "No atmospheric NASA dataset makes Earth weather-radar physics lunar. A new lunar radar study requires instrument mode/antenna/range model, target surface properties and suitable LOLA topography.",
    "airborne": "No applicable lunar dataset for terrestrial flight-plan imports; a separate airless flight vehicle dynamics/sensor contract would be required.",
    "generation": "Reference-sphere angular/equal-area grids need no NASA data; declared radius/frame/domain suffice. Terrain-backed targets require bounded LOLA elevation/count masks and source hashes; do not imply measured height outside coverage.",
    "instruments": "NASA/PDS mission SPK plus time-overlapping CK, IK, SCLK, FK and LSK as required by the instrument/frame chain; shape/PCK or bounded LOLA grids; detector/FOV/distortion/calibration and mode metadata. SPK alone is insufficient.",
    "attitude": "For real mission pointing: matching NASA/PDS CK, SCLK, FK, IK where applicable and LSK with overlapping validity. A labeled synthetic attitude model needs no NASA attitude download but cannot claim real spacecraft observations.",
    "orbits": "Existing LRO SPK supports read-only recorded-state analysis. General mission import needs documented center/frame/time/units and coverage. Higher-fidelity lunar propagation needs a selected GRAIL gravity model, normalization/degree/order, frame, force model and validation, plus relevant planetary states.",
    "earth_orbits": "No NASA data converts SGP4/TLE/terrestrial SSO/geostationary prescriptions into lunar dynamics. Lunar orbit design would need a new force/dynamics model (potentially GRAIL plus third bodies), numerical validation and scope approval.",
    "constellations": "No new data for labeled geometric layouts on synthetic conics. Real lunar constellation analysis needs validated individual SPKs or a justified propagation model, GRAIL/third-body inputs where relevant, and hardware/service/coverage inputs.",
    "surface": "Declared Moon radius/frame sufficient for reference-sphere points. Terrain height uses LOLA datum/count masks. Real Earth stations additionally require ITRF realization/orientation and published station coordinates; NASA station location is not antenna access.",
    "terrain": "NASA PGDA product 81 LOLA elevation and aligned count grid, declared DE421 mean-Earth frame, pixel window/bounds/hashes, and documented near/far coverage; product 78 may supply regional high-resolution sites. Unsupported cells remain unknown.",
    "raster": "Use actual lunar product CRS/datum/frame/units, masks and aligned pixel transforms (e.g. PGDA LOLA). Weights need a justified user-supplied field; Earth Copernicus DEM tiles are inapplicable.",
    "catalog": "NASA/PDS mission payload/spacecraft records and time-covered SPK/CK/IK/SCLK/FK sources for each real configuration; primary instrument calibration/mode and operator terminal/service metadata. Existing SOMA site/LRO manifests are narrower catalogs.",
    "infrastructure": "No NASA data needed for hashing/cache/configuration/table/format operations. All scientific cache keys must include source/kernel/DEM/profile versions and numerical settings.",
    "trade": "No NASA data for Pareto, batching or descriptive summaries over supplied validated metrics. Every physical candidate still needs complete states/terrain/hardware inputs; uncertainty analyses require justified joint distributions.",
    "risk_cost": "Need mission-specific public cost/operations/failure/repair/deployment evidence and a justified joint uncertainty model. NASA SPKs/LOLA/GRAIL do not supply those priors.",
    "math_geometry": "No NASA download for analytic reference-sphere or explicit ellipsoid identities. Measured terrain intersection additionally needs matched LOLA/shape data and frame kernels; numerical tests must cover poles, seams, degenerate rays and units.",
    "orbit_math": "No NASA download for angular/vector identities with supplied state vectors and explicit body parameters. Dynamical predictions need documented lunar GM/gravity/force model and independent verification; no Earth-default constants.",
    "atmosphere": "Earth standard atmosphere and EGM2008 geoid datasets are unsuitable for lunar pressure or elevation datum. Keep lunar topography tied to its declared reference radius/frame.",
    "architecture": "A schema/aggregation wrapper needs no NASA data. Physical candidates require matching trajectory/attitude/terrain plus explicit hardware/service/energy/storage profiles. Main-only upstream resource records are not calibrated lunar profiles.",
}

# These individual callables were compared with the SOMA source contracts.
# All other rows retain family candidates without asserting semantic overlap.
REVIEWED = {}
for module, names in {
    "analysis.coincidence": "find_coincident_observations find_coincident_ground_track",
    "analysis.coverage_metrics": "aggregate_observations reduce_observations grid_observations count_observations",
    "analysis.dop_sampling": "compute_dop",
    "analysis.feature_sampling": "collect_feature_observations",
    "analysis.footprints": "collect_footprints dissolve_footprints collect_footprint_observations",
    "analysis.ground_track": "collect_ground_track compute_ground_track collect_ground_pixels",
    "analysis.limb_sampling": "collect_limb_observations",
    "analysis.point_sampling": "compute_access_periods collect_observations collect_multi_observations",
    "analysis.region_sampling": "compute_region_access_periods collect_region_observations collect_multi_region_observations",
    "analysis.ro_sampling": "collect_ro_observations",
    "analysis.sample_sizes": "compute_sample_sizes",
    "analysis.space_sampling": "collect_space_observations",
    "analysis.sufficiency": "sampling_error_variance estimate_sampling_error compute_revisit_statistics compute_local_time_coverage sample_field compare_sampled_means",
    "analysis.surface_track": "collect_surface_track compute_surface_track collect_platform_track compute_platform_track",
    "generation.cells": "generate_cells_uniform_spacing generate_cells_uniform_angular_spacing",
    "generation.points": "generate_points_fibonacci_lattice generate_points_uniform_spacing generate_points_uniform_angular_distance generate_points_random",
}.items():
    for name in names.split():
        REVIEWED["tatc." + module + "." + name] = ("missing_public_product", "", "No reviewed SOMA public operation produces this TATC observation/target/footprint/statistics product. Family primitives are listed separately and are not a compatible substitute.")
for name in ("collect_downlinks", "compute_latencies", "reduce_latencies", "grid_latencies"):
    REVIEWED["tatc.analysis.latency_sampling." + name] = ("different_product_partial_primitives", "soma/engine.py:plan_run;soma/schedule/replay.py:replay_schedule", "Finite-volume delivery scheduling exists, but this observation-to-downlink latency table/statistic API does not; no drop-in equivalence.")
REVIEWED["tatc.analysis.orbit_track.collect_orbit_track"] = ("different_product_partial_primitives", "soma/research/geometry.py:analyze_study", "The frozen geometry study returns real LRO 6D state samples; a generic lunar collect_orbit_track table API with requested coordinate/output choices is absent.")
for name in ("compute_terrain_mask", "compute_terrain_mask_for_platform", "compute_terrain_mask_for_station"):
    REVIEWED["tatc.preprocess.terrain." + name] = ("different_product_partial_primitives", "soma/terrain/horizons.py:build_horizon", "SOMA builds body-consistent lunar horizon profiles with explicit unknowns and distinct heights; TATC mask schema/signature/terrestrial semantics are not interchangeable.")
REVIEWED["tatc.preprocess.terrain.sample_dem_elevation"] = ("different_product_partial_primitives", "soma/terrain/dem.py:RasterDEM.sample", "Aligned lunar DEM sampling exists through DEM objects with quality evidence; this general TATC path-based elevation sampling signature does not.")
REVIEWED["tatc.preprocess.terrain.get_copernicus_dem_tile_urls"] = ("earth_specific_unsuitable", "", "Copernicus Earth tile lookup is not a lunar DEM source; use bounded LOLA manifests.")
for name in ("compute_terrain_slope_aspect", "add_local_incidence_angles"):
    REVIEWED["tatc.preprocess.terrain." + name] = ("missing_public_product", "", "No reviewed reusable SOMA lunar slope/aspect or observation-incidence table operation exists.")
for module, names in {
    "schemas.instrument.simple": "Instrument", "schemas.instrument.pointed": "PointedInstrument",
    "schemas.instrument.conical": "ConicalInstrument", "schemas.instrument.in_situ": "InSituInstrument",
    "schemas.attitude": "Attitude TargetAttitude GlintAttitude AttitudeSegment AttitudeSchedule",
    "tradespace.space": "Design DesignSpace", "tradespace.study": "Study",
    "tradespace.observations": "ObservationStudy Observations Targets",
    "tradespace.pareto": "pareto_front pareto_ranks hypervolume hypervolume_progress",
    "tradespace.statistics": "Statistic Mean StandardDeviation Minimum Maximum Quantile Probability",
    "tradespace.summary": "summarize pareto_probability",
    "tradespace.optimization": "optimize_optuna optimize_pymoo",
}.items():
    for name in names.split():
        REVIEWED["tatc." + module + "." + name] = ("missing_public_product", "", "No reviewed SOMA public model/operation provides this contract. An antenna/panel profile, bounded sensitivity runner or result summary is not this instrument/attitude/general tradespace abstraction.")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git_sources(repo, rev):
    """Read tracked object bytes, including files absent from the checkout HEAD."""
    lines = git(repo, "ls-tree", "-r", rev, "src/tatc", "README.md", "pyproject.toml", "LICENSE").decode().splitlines()
    selected = []
    for line in lines:
        metadata, path = line.split("\t", 1)
        mode, kind, oid = metadata.split()
        if kind == "blob" and (path.endswith(".py") or path in ("README.md", "pyproject.toml", "LICENSE")):
            selected.append((path, oid))
    proc = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch"],
                          input=("\n".join(oid for _, oid in selected) + "\n").encode(),
                          stdout=subprocess.PIPE, check=True)
    stream = io.BytesIO(proc.stdout)
    result = {}
    for path, oid in selected:
        header = stream.readline().decode().split()
        if len(header) != 3 or header[0] != oid or header[1] != "blob":
            raise ValueError(f"unavailable blob: {rev}:{path}")
        data = stream.read(int(header[2]))
        assert stream.read(1) == b"\n"
        result[path] = data
    return result


def module_name(path):
    parts = list(Path(path).with_suffix("").parts[1:])
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def imports_of(tree, module, is_package):
    imports = {}
    for node in tree.body:
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level:
            package = module.split(".") if is_package else module.split(".")[:-1]
            base = package[:len(package) - node.level + 1]
            if node.module:
                base += node.module.split(".")
            source = ".".join(base)
        else:
            source = node.module or ""
        for alias in node.names:
            imports[alias.asname or alias.name] = source + "." + alias.name
    return imports


def literal_exports(tree):
    env = {}
    def evaluate(node):
        if isinstance(node, ast.Name):
            return env[node.id]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("sorted", "list"):
            value = evaluate(node.args[0])
            return sorted(value) if node.func.id == "sorted" else list(value)
        return ast.literal_eval(node)
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    try:
                        env[target.id] = evaluate(node.value)
                    except (ValueError, TypeError, KeyError, AttributeError):
                        pass
    return env.get("__all__"), env.get("_MODULES", {})


def signature(node):
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        result = "(" + ast.unparse(node.args) + ")"
        return result + (" -> " + ast.unparse(node.returns) if node.returns else "")
    if isinstance(node, ast.ClassDef):
        return "class(" + ", ".join(ast.unparse(base) for base in node.bases) + ")"
    return ast.unparse(node.value)


def inventory(sources):
    rows, packages, exports_by_module = {}, {}, {}
    for path, data in sorted(sources.items()):
        if not path.endswith(".py"):
            continue
        rel = Path(path).relative_to("src/tatc")
        if any(part.startswith("_") and part != "__init__.py" for part in rel.parts):
            continue
        module = module_name(path)
        tree = ast.parse(data.decode(), filename=path)
        exports, lazy = literal_exports(tree)
        exports_by_module[module] = exports
        if Path(path).name == "__init__.py":
            packages[module] = (path, tree, imports_of(tree, module, True), exports, lazy)
        def record(node, parent=""):
            if node.name.startswith("_"):
                return
            name = module + "." + parent + node.name
            decorators = [ast.unparse(d) for d in getattr(node, "decorator_list", [])]
            kind = "class" if isinstance(node, ast.ClassDef) else "method" if parent else "function"
            if kind == "class" and any(ast.unparse(b).split(".")[-1] in ("Enum", "IntEnum", "StrEnum") for b in node.bases):
                kind = "enum"
            if kind == "method" and any(d.split("(")[0].split(".")[-1] in ("validator", "root_validator", "field_validator", "model_validator") for d in decorators):
                kind = "validator"
            if kind == "method" and any(d in ("property", "cached_property") for d in decorators):
                kind = "property"
            row = {"symbol": name, "kind": kind, "path": path, "line": node.lineno,
                   "end_line": node.end_lineno, "signature": signature(node),
                   "definition_sha256": digest(ast.dump(node, include_attributes=False).encode()),
                   "summary": (ast.get_docstring(node) or "").strip().split("\n")[0],
                   "canonical_symbol": name, "module": module,
                   "visibility": "declared_export" if exports and node.name in exports else "module_public_convention",
                   "overload_declarations": 0}
            # Overload declarations share one callable identity; keep the last
            # implementation and count preceding declarations separately.
            if name in rows:
                row["overload_declarations"] = rows[name]["overload_declarations"] + 1
            rows[name] = row
            if isinstance(node, ast.ClassDef):
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        record(child, parent + node.name + ".")
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                record(node)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if not isinstance(target, ast.Name) or target.id.startswith("_"):
                        continue
                    # Explicitly exported values and named typing/union aliases
                    # are recorded. Ordinary constants/data fields are excluded.
                    value = ast.unparse(node.value) if node.value else ""
                    is_type = target.id.startswith("All") or (isinstance(node.value, ast.BinOp) and isinstance(node.value.op, ast.BitOr)) or (isinstance(node.value, ast.Subscript) and value.split("[")[0].split(".")[-1] in ("Union", "Annotated", "Literal", "Callable", "TypeAlias", "Generator"))
                    if not is_type and not (exports and target.id in exports):
                        continue
                    name = module + "." + target.id
                    rows[name] = {"symbol": name, "kind": "type_alias" if is_type else "value_export",
                        "path": path, "line": node.lineno, "end_line": node.end_lineno,
                        "signature": value, "definition_sha256": digest(ast.dump(node, include_attributes=False).encode()),
                        "summary": "", "canonical_symbol": name, "module": module,
                        "visibility": "declared_export" if exports and target.id in exports else "module_public_convention", "overload_declarations": 0}
    # Only package-level deliberate reexports, not imported third-party names
    # inside every implementation module, contribute alias rows.
    for module, (path, tree, imports, exports, lazy) in packages.items():
        names = exports if exports is not None else sorted(n for n in imports if not n.startswith("_"))
        for name in names:
            symbol = module + "." + name
            if symbol in rows:
                continue
            target = imports.get(name)
            if name in lazy:
                target = module + "." + lazy[name] + "." + name
            if not target:
                raise ValueError(f"unresolved declared export {symbol}")
            import_node = next((n for n in tree.body if isinstance(n, ast.ImportFrom) and any((a.asname or a.name) == name for a in n.names)), None)
            line = import_node.lineno if import_node else next(n.lineno for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "_MODULES" for t in n.targets))
            rows[symbol] = {"symbol": symbol, "kind": "reexport", "path": path, "line": line,
                "end_line": line, "signature": target, "definition_sha256": digest(target.encode()),
                "summary": "", "canonical_symbol": target, "module": module,
                "visibility": "declared_export" if exports is not None else "package_import_convention", "overload_declarations": 0}
    for row in rows.values():
        seen = set()
        target = row["canonical_symbol"]
        while target in rows and rows[target]["canonical_symbol"] != target:
            if target in seen:
                raise ValueError(f"cyclic alias {row['symbol']}")
            seen.add(target)
            target = rows[target]["canonical_symbol"]
        row["canonical_symbol"] = target
        if row["kind"] == "reexport":
            if target in packages or any(r["module"] == target for r in rows.values()) or target in ("tatc.resources", "tatc.constants"):
                row["kind"] = "module_export"
            elif target not in rows and target.rsplit(".", 1)[-1].isupper():
                row["kind"] = "value_export"
            elif target not in rows:
                raise ValueError(f"unresolved alias {row['symbol']} -> {target}")
    return rows


def family_for(row):
    module = row["canonical_symbol"].removeprefix("tatc.").rsplit(".", 1)[0]
    # Methods append their owner; identify the implementation module directly.
    if row["kind"] not in ("reexport", "module_export", "value_export"):
        module = row["module"].removeprefix("tatc.")
    for known in sorted(MODULE_FAMILIES, key=len, reverse=True):
        if module == known or module.startswith(known + "."):
            return MODULE_FAMILIES[known]
    for prefix, family in (("generation", "generation"), ("catalog", "catalog"),
                           ("schemas.air", "airborne"), ("schemas.instrument", "instruments"),
                           ("schemas.orbit", "orbits"), ("schemas.space", "constellations"),
                           ("schemas.surface", "surface"), ("tradespace", "trade"),
                           ("utils", "infrastructure"), ("config", "infrastructure"),
                           ("schemas", "architecture"), ("constants", "infrastructure"),
                           ("resources", "infrastructure"), ("preprocess", "infrastructure"),
                           ("analysis", "infrastructure")):
        if module == prefix or module.startswith(prefix + "."):
            return family
    return "infrastructure"


def soma_sources(root):
    selected = {}
    for path in sorted((root / "soma").rglob("*.py")):
        if "docs" not in path.relative_to(root / "soma").parts:
            selected[str(path.relative_to(root))] = path.read_bytes()
    for name in SCHEMAS:
        path = root / "schemas" / (name + ".schema.json")
        selected[str(path.relative_to(root))] = path.read_bytes()
    return selected


def counts(rows):
    kinds = Counter(r["kind"] for r in rows.values())
    canonical = {r["canonical_symbol"] for r in rows.values() if r["visibility"] == "declared_export" and r["kind"] not in ("module_export", "value_export", "method", "property", "validator")}
    return {"rows": len(rows), "kinds": dict(sorted(kinds.items())),
            "unique_declared_package_export_targets": len(canonical),
            "declared_export_target_kinds": dict(sorted(Counter(rows[s]["kind"] if s in rows else "external_value" for s in canonical).items())),
            "families": dict(sorted(Counter(family_for(r) for r in rows.values()).items())),
            "overload_declarations_collapsed": sum(r["overload_declarations"] for r in rows.values()),
            "definition_rows": sum(v for k, v in kinds.items() if k not in ("reexport", "module_export", "value_export"))}


def run(args):
    root = args.soma_root.resolve()
    all_sources = {label: git_sources(args.tatc_repo, revision) for label, revision in REVISIONS.items()}
    inventories = {label: inventory(source) for label, source in all_sources.items()}
    soma = soma_sources(root)
    soma_symbols = {}
    for path, data in soma.items():
        if not path.endswith(".py"):
            continue
        tree = ast.parse(data.decode())
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                soma_symbols[path + ":" + n.name] = n.lineno
                if isinstance(n, ast.ClassDef):
                    for child in n.body:
                        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            soma_symbols[path + ":" + n.name + "." + child.name] = child.lineno
    rows = []
    for symbol in sorted(set().union(*(set(inv) for inv in inventories.values()))):
        selected_label = next(label for label in ("stable", "current_main", "main", "plan") if symbol in inventories[label])
        source = inventories[selected_label][symbol]
        family = family_for(source)
        category, applicability, priority, evidence, blocker = ASSESSMENTS[family]
        family_status = category
        family_evidence = evidence
        category = "unreviewed_family_candidate"
        evidence = ""
        semantic_review = "unreviewed_symbol_family_candidate_only"
        review_note = "Module-family assessment only; no symbol-level equivalence asserted."
        canonical = source["canonical_symbol"]
        if canonical in REVIEWED:
            category, evidence, review_note = REVIEWED[canonical]
            semantic_review = "reviewed_contract_no_drop_in_equivalence"
        kind = source["kind"]
        if kind in ("reexport", "module_export", "value_export", "type_alias", "enum", "validator"):
            category = {"reexport": "alias_not_new_capability", "module_export": "namespace_not_capability", "value_export": "value_not_capability", "type_alias": "type_not_capability", "enum": "type_not_capability", "validator": "validation_not_capability"}[kind]
        evidence_locations = []
        for item in evidence.split(";") if evidence else []:
            if item not in soma_symbols:
                raise ValueError(f"SOMA crosswalk symbol disappeared: {item}")
            path, name = item.split(":", 1)
            evidence_locations.append(f"{path}:{soma_symbols[item]}:{name}")
        row = {"symbol": symbol, "kind": kind, "canonical_symbol": source["canonical_symbol"],
               "family": family, "gap_category": category, "lunar_applicability": applicability,
               "semantic_review": semantic_review, "symbol_review_note": review_note,
               "family_status": family_status, "family_candidate_evidence": family_evidence,
               "priority": priority, "soma_counterpart_evidence": ";".join(evidence_locations),
               "adaptation_boundary": blocker, "data_or_analytic_prerequisites": DATA_REQUIREMENTS[family], "definition_summary": source["summary"],
               "selected_revision": selected_label, "source_url": f"{UPSTREAM}/blob/{REVISIONS[selected_label]}/{source['path']}#L{source['line']}",
               "source_path": source["path"], "source_line": source["line"], "visibility": source["visibility"],
               "signature": source["signature"], "overload_declarations_collapsed": source["overload_declarations"]}
        for label, inv in inventories.items():
            present = symbol in inv
            row[label + "_present"] = str(present).lower()
            row[label + "_definition_sha256"] = inv[symbol]["definition_sha256"] if present else ""
            row[label + "_signature"] = inv[symbol]["signature"] if present else ""
        rows.append(row)
    csv_out = io.StringIO(newline="")
    writer = csv.DictWriter(csv_out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    csv_data = csv_out.getvalue().encode()
    manifest = {
        "audit_format": "soma-tatc-source-audit-1", "audit_started": "2026-11-25", "main_snapshot_verified": "2026-11-26", "artifact_completed": "2026-11-30",
        "repository": UPSTREAM, "license": "BSD-3-Clause; exact stable notice retained in TATC-LICENSE.txt; no upstream algorithm copied",
        "stable_tag": "v3.7.0", "stable_tag_dereferenced_commit": git(args.tatc_repo, "rev-parse", "v3.7.0^{}").decode().strip(),
        "counting_policy": "AST public definitions/methods/properties/validators; explicit package reexports, lazy _MODULES, named typing aliases; overloads collapsed; no inherited/generated/dunder/private definitions, fields, third-party imports or ordinary constants",
        "python_api_only": True, "http_parity_claimed": False,
        "csv_sha256": digest(csv_data), "union_rows": len(rows),
        "license_notice_sha256": digest((Path(__file__).parent / "TATC-LICENSE.txt").read_bytes()),
        "reviewed_canonical_symbols": len(REVIEWED),
        "revisions": {}, "soma_source_files": {},
        "limitations": ["Static source inventory is not runtime import/behavior validation.", "Public-by-convention module definitions can be implementation helpers; package exports are separately marked.", "Family crosswalk describes actual partial primitives, not signature/drop-in or scientific equivalence.", "Full upstream resources/tests/docs are not inventoried; source tree identity pins them but numerical/catalog performance was not rerun.", "SOMA missing counterparts are a repository source audit, not proof about all private code or future deployments."]}
    for label, rev in REVISIONS.items():
        sources = all_sources[label]
        manifest["revisions"][label] = {"commit": rev, "tree": git(args.tatc_repo, "rev-parse", rev + "^{tree}").decode().strip(),
            "url": UPSTREAM + "/tree/" + rev, "counts": counts(inventories[label]),
            "files": {path: {"sha256": digest(data), "bytes": len(data)} for path, data in sorted(sources.items())}}
    stable, original, main = (inventories[name] for name in ("stable", "plan", "main"))
    manifest["comparison"] = {}
    for label, before, after in (("plan_to_stable", original, stable), ("stable_to_main", stable, main), ("stable_to_current_main", stable, inventories["current_main"])):
        manifest["comparison"][label] = {
            "added_symbols": sorted(set(after) - set(before)), "removed_symbols": sorted(set(before) - set(after)),
            "changed_ast_symbols": sorted(s for s in set(before) & set(after) if before[s]["definition_sha256"] != after[s]["definition_sha256"]),
            "changed_signatures": sorted(s for s in set(before) & set(after) if before[s]["signature"] != after[s]["signature"])}
    manifest["soma_source_files"] = {path: {"sha256": digest(data), "bytes": len(data)} for path, data in sorted(soma.items())}
    manifest_data = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    target = args.output_dir.resolve()
    if not args.check:
        target.mkdir(parents=True, exist_ok=True)
    for name, data in (("tatc-api-audit.csv", csv_data), ("tatc-source-manifest.json", manifest_data)):
        path = target / name
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f"audit drift: {path}")
        else:
            path.write_bytes(data)
    print(json.dumps({"union_rows": len(rows), "counts": {k: counts(v) for k, v in inventories.items()}, "csv_sha256": digest(csv_data), "checked": args.check}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tatc-repo", type=Path, required=True)
    parser.add_argument("--soma-root", type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--check", action="store_true")
    run(parser.parse_args())
