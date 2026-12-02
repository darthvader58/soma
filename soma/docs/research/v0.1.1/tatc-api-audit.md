# TATC API breadth audit for SOMA 0.1.1 planning

SOMA has a lunar geometry and resource-constrained delivery engine. It does not
yet provide TATC's general observation, instrument, target-generation, coverage,
statistical-analysis or tradespace interfaces. Adding aliases would not close
those gaps. This audit identifies products that could be implemented with lunar
physics, the existing primitives that can support them, and the additional data
or research each would need. It implements no new scientific capability.

Audit started 25 November 2026. The official main reference was checked again on
26 November; artifacts were completed and checked on 30 November. These are fixed
source snapshots, not a claim that a moving main branch remains unchanged.

## Source identity and scope

| Label in CSV/manifest | Revision | Interpretation |
| --- | --- | --- |
| `plan` | `b459b9a02b53cb8d7a171a81fa995df0856dff53` | Original scientific-plan audit |
| `stable` | `69e5a04bce26e5bd31d9c286f884e0bbbc3373db` | Official `v3.7.0` tag, verified by tag dereference and remote ref |
| `main` | `4316e90b7375ad8c135d1254be1fb5816b3eda78` | Earlier observed main snapshot |
| `current_main` | `0ddf1bf7dc6709a43bc0da153055c0d2a8fa6bba` | Official main ref captured on 26 November; frozen here |

The official [stable Python source](https://github.com/code-lab-org/tatc/tree/69e5a04bce26e5bd31d9c286f884e0bbbc3373db/src/tatc)
and [frozen main Python source](https://github.com/code-lab-org/tatc/tree/0ddf1bf7dc6709a43bc0da153055c0d2a8fa6bba/src/tatc)
are the implementation evidence. The script reads Git objects without checkout,
importing TATC, changing its HEAD, or installing its dependencies. Each CSV row
links a fixed source path and line. The manifest records per-file SHA-256, byte
length, commit/tree IDs, revision comparisons, and SOMA source/schema hashes.

This is a Python API audit. Searching the inspected source, README and package
metadata found HTTP references for reading remote raster data, not evidence of a
TATC REST service. A Python function, a serializer, or a docs page is not an HTTP
endpoint. No REST parity is asserted. SOMA's existing service adapters and Python
operations remain separate exposure contracts.

The exact upstream BSD-3-Clause notice accompanies this audit in
[TATC-LICENSE.txt](TATC-LICENSE.txt), including its copyright, conditions and
disclaimer. The CSV contains signatures and brief source descriptions; no TATC
implementation was copied into the product.

## Counting policy

The useful stable headline is **175 distinct top-level function implementations
re-exported by declared package APIs**, plus models and types. This is a count of
Python interfaces, not algorithms, lunar readiness, compatibility, or scientific
validation. The broader AST ledger exists so omissions can be reviewed.

At stable v3.7.0 the ledger has **1,214 rows**: 233 module-level functions,
156 classes, 14 enums, 390 declared public methods, 62 properties, 10 public
validator methods, 22 named type aliases, 314 re-export aliases, 8 module
exports and 5 exported values. The 314 aliases are not additional implementations.
There are 19 overload declarations collapsed into their callable identities.
The original-plan ledger has 605 rows; earlier-main has 1,288; frozen current
main has 1,389. The union contains 1,439 symbols. Frozen current main has 206
distinct declared package-exported function implementations; these include
later data-flow/RF and OSSE products. The manifest is
the authoritative machine-readable count for all four snapshots and their exact
additions, removals, signature changes and AST changes. An AST change can be a
docstring change; it does not establish an algorithm change.

The extraction policy is explicit:

- Include top-level non-underscore functions/classes in public modules and their
  explicitly declared non-underscore methods/properties/validators. A public
  spelling can still be an implementation helper. `visibility` distinguishes
  declared exports from the weaker module-public convention.
- Include deliberate package imports selected by `__all__`, or conventional
  public imports when `__all__` is absent. Resolve chains to one canonical
  symbol. Recognize the lazy `_MODULES` exports in preprocessing and export.
- Include named typing/union aliases. Record exported values and module names
  separately. Collapse overload stubs to the last definition; retain the
  declaration count and all revisions' signatures/AST hashes.
- Exclude private modules/definitions, underscore and dunder methods, inherited
  or generated methods, dataclass/Pydantic constructors generated at runtime,
  fields, enum members, ordinary constants, nested local functions, test/docs
  definitions and incidental third-party imports. Inherited public methods are
  available at runtime but do not become repeated implementation rows here.

The older SOMA docs signature catalog selected documented entry points. Its
definition count cannot be compared directly with this broader TATC AST ledger.
Neither count measures scientific breadth.

## Reading the symbol crosswalk

[tatc-api-audit.csv](tatc-api-audit.csv) is the union of the four source surfaces.
`*_present`, `*_signature` and `*_definition_sha256` preserve revision membership.
Rows prefer stable source evidence, then frozen current main, then earlier main,
then the plan pin. Presence in main does not mean inclusion in stable.

`family_status`, `family_candidate_evidence`, `lunar_applicability` and
`adaptation_boundary` are module-family assessments. They do not imply that each
method has an implemented SOMA counterpart. `semantic_review` explicitly marks
unreviewed symbols as family candidates. Individually reviewed symbols have a
separate `gap_category`, `symbol_review_note` and, only where justified,
`soma_counterpart_evidence`. No reviewed row claims a drop-in equivalent.
Aliases, validators, types, values and namespaces have their own categories.
The per-row `data_or_analytic_prerequisites` names needed data or explicitly says
that analytic/software tests need no NASA download. Priorities are proposed
research order, not authorization to broaden the frozen product contracts.

## Concrete missing callable products

| Family | Actual TATC callable examples | SOMA status and lunar prerequisite |
| --- | --- | --- |
| Target generation | `generate_points_fibonacci_lattice`, `generate_points_random`, `generate_points_uniform_spacing`, `generate_points_uniform_angular_distance`, `generate_cells_uniform_spacing`, `generate_cells_uniform_angular_spacing` | Missing target/grid product. Reference-sphere grids need explicit radius/frame, domain, pole/seam and weighting tests, with no NASA download. Terrain-backed points require bounded LOLA height/count data. `surface_position` converts a supplied point; it does not generate a target set. |
| Point, region and feature access | `compute_access_periods`, `collect_observations`, `collect_multi_observations`, `compute_region_access_periods`, `collect_region_observations`, `collect_feature_observations`, `collect_space_observations` | Missing general observation product. Existing single-epoch link geometry and bounded physical delivery contacts are different products. Require lunar states, target geometry, event semantics and instrument FOV/attitude where claimed. Preserve unknowns and finite-range terrain checks. |
| Tracks | `collect_orbit_track`, `collect_ground_track`, `compute_ground_track`, `collect_ground_pixels`, `collect_surface_track`, `collect_platform_track` | Partial primitives only. The frozen study already returns real LRO 6D samples. General lunar track/table/subsatellite products need explicit coordinate and output contracts; instrument pixel tracks additionally need pointing/FOV. |
| Instrument geometry | `collect_footprints`, `dissolve_footprints`, `collect_footprint_observations`, `compute_sample_sizes`; `Instrument`, `PointedInstrument`, `ConicalInstrument`, `AttitudeSchedule`, `TargetAttitude` | Missing. Real mission footprints need matching SPK, CK, IK, SCLK, FK/LSK and body shape/terrain plus sensor metadata. A spacecraft SPK, antenna profile or panel normal does not supply an instrument attitude/FOV. |
| Coverage and temporal statistics | `aggregate_observations`, `reduce_observations`, `grid_observations`, `count_observations`, `find_coincident_observations`, `compute_revisit_statistics`, `compute_local_time_coverage`, `estimate_sampling_error` | Missing reusable observation statistics. Deterministic interval/count arithmetic needs no new data once observations are validated. Local lunar solar geometry cannot inherit an Earth timestamp-plus-longitude clock. Statistical sufficiency needs its own error/field model. |
| Latency | `collect_downlinks`, `compute_latencies`, `reduce_latencies`, `grid_latencies` | Different product from SOMA's finite-volume, deadline/energy/storage constrained delivery. Add observation availability records before an observation-to-delivery API; retain source transmit, receive occupancy and final-byte arrival semantics. Real service/terminal data remain separate from trajectory. |
| Terrain preprocessing | `compute_terrain_mask`, `sample_dem_elevation`, `compute_terrain_slope_aspect`, `add_local_incidence_angles` | Lunar horizon and DEM primitives exist with a different contract; general slope/aspect/incidence products are missing. Use matched numerical LOLA elevation/count grids and frame, bounded near/far coverage and hashes. Earth Copernicus lookup and permissive missing-terrain sentinels are unsuitable. |
| Batch/design-space analysis | `DesignSpace`, `Study`, `ObservationStudy`, `summarize`, `pareto_front`, `pareto_ranks`, `hypervolume`, `sensitivity`, `optimize_optuna`, `optimize_pymoo` | A bounded controlled-delivery sensitivity runner exists; general reusable tradespace APIs do not. Pareto/batching arithmetic needs no NASA data, but physical metrics need validated lunar inputs and fixed comparison rules. Unknown/infeasible distinctions must survive aggregation. |
| Mission catalogs | `get_entry`, `get_system`, `build_payload`, `InstrumentEntry.build`, `SatelliteSystem.build` | SOMA's published-site and configured-LRO catalogs are narrower. Need primary lunar payload/mode/calibration/frame/coverage data; TATC Earth validation grades and operational network entries cannot be transplanted. |
| DOP, limb and radio occultation | `compute_dop`, `collect_limb_observations`, `collect_ro_observations` | New scientific scope. Analytic lunar tangent/conditioning geometry can be tested, but navigation accuracy requires observables/clock/error models and atmospheric sounding interpretations do not transfer to an airless Moon. Defer. |
| Dynamics and constellations | GP/TLE orbit methods, `WalkerConstellation.generate_members`, `build_constellation`, SSO/geosynchronous/Molniya/Tundra presets | Lunar state histories and bounded synthetic two-body presets exist. TLE/SGP4 and terrestrial rotation/J2 prescriptions are unsuitable as lunar dynamics. Higher-fidelity design would require a selected GRAIL gravity product, force model, frame/normalization/degree/order and independent validation; GRAIL alone is not a propagator or operational relay trajectory. Defer general optimization. |
| Cost, failure, probability and deployment | `CostModel`, `FailureModel`, `Weibull`, `DeploymentSchedule`, `Probability`, `pareto_probability` | Generic software abstractions are reusable; validated lunar parameters and joint uncertainty assumptions are missing. SPK/LOLA/GRAIL provide no cost/reliability prior. Do not report mission-success probability from arbitrary distributions. |
| Frozen-current-main OSSE and exports | `sample_field`/field/profile sampling, `compute_observation_quality`, `simulate_observation_errors`, feature extraction, `to_cf_netcdf`, `to_ioda` | Later than stable. Need lunar observable/field metadata, matched sampling geometry, instrument calibration and defensible noise/correlation assumptions. CF/IODA output must preserve planetary frame/datum/time/units and reject unsupported atmospheric vertical semantics. Existing native ZIP/CSV/CZML is a different export product. |
| Frozen-current-main data flow and RF | `compute_generation`, `analyze_data_flow`, `compute_data_flow`, `sample_link_geometry`, `compute_link_rates`, `compute_link_rate`, `compute_mode_rate`, `compute_shannon_rate` | Later than stable. TATC does model coarse FIFO data generation/storage/downlink flow, limited antennas, bent-pipe relays and radio budgets. Its schema explicitly permits unlimited spacecraft storage when omitted and fallback maximum rates when RF inputs are incomplete. These semantics do not meet SOMA's strict finite-resource/assumption contract automatically. Free-space arithmetic is reusable in principle; lunar vacuum must not inherit terrestrial atmospheric loss. Actual service, receiver timing, storage, energy and objectives require separate review. |

The stable-to-earlier-main comparison also adds architecture/resource products,
including `evaluate_architecture`, `ArchitectureEvaluation`,
`InstrumentPerformance`, `InstrumentResources` and `SpacecraftResources`.
Those are Earth mission-analysis additions, not proof of lunar contacts, battery
feasibility or service. Frozen current main additionally contains data flow,
communications/RF, OSSE/field and scientific-export families above. The full revision-specific symbol list is
in the CSV and manifest rather than being implied by these examples.

## Data and physical boundaries

Existing NASA data can support further work within their actual coverage. The
repository's [LRO manifest](../../../../data/research-lro.manifest.json) pins a
reconstructed Moon-origin/J2000 SPK, actual coverage and checksum. It supports
trajectory geometry; it does not supply attitude, instruments, relay service or
antenna allocation. The [LOLA window manifest](../../../../data/lola-hosted-v2.manifest.json)
records a five-meter elevation/count window, transform, bounds, hashes and
DE421 mean-Earth frame. The window alone provides no far-field coverage.

Primary data entry points are [NASA PGDA LOLA mosaic](https://pgda.gsfc.nasa.gov/products/81),
[high-resolution sites](https://pgda.gsfc.nasa.gov/products/78),
[NASA/NAIF LRO archive](https://naif.jpl.nasa.gov/pub/naif/pds/data/lro-l-spice-6-v1.0/lrosp_1000/),
and [NASA PDS GRAIL holdings](https://pds-geosciences.wustl.edu/missions/grail/default.htm).
The GRAIL page was inspected through Aside and identifies gravity products and
SPICE archives. Proposing selected GRAIL gravity plus third-body/force inputs for
a new propagator is an engineering prerequisite, not validation of that future
propagator. The project plan remains the method/scope authority.

Do not globally change TATC Earth constants. Preserve matched lunar realization,
origin, axes, epoch/time scale and units. Keep panel and antenna heights separate.
Do not turn an Earth geoid, refraction factor or raster CRS into lunar physics.
Preserve unknown terrain and use segment-limited blocking for finite targets.
Visibility, instrument access, usable RF contact and resource-feasible delivery
are different outputs and must remain separately labeled.

SOMA's study path already emits 6D LRO states. `SpiceGeometry.state` and
`StateHistory.state` expose position records, so the narrow API gap is a uniform
public 6D state/history interface. The frozen state/scenario/result schemas may
not be silently extended with velocity or new science records; use a separately
versioned public contract and the required review if that work is chosen.

## Proposed first additions

Start with a small standalone library surface whose examples can run against the
existing pinned LRO/LOLA data and analytic fixtures:

1. A public 6D trajectory/state sampler with explicit origin/frame/time/units,
   no extrapolation and actual coverage checks; retain the frozen JSON contract.
2. Reference-sphere lunar target grids and a well-defined subsatellite track,
   including geographic-pole, longitude seam and unsupported coverage tests.
3. Threshold/event interval and deterministic duration/revisit summaries for
   declared geometric samples, with missed-event/resolution caveats and no claim
   that visibility is a usable RF contact.
4. Observation records and region/footprint geometry only after the instrument,
   attitude and shape/terrain contracts and real data have been validated.

These are proposed products, not shipped 0.1.1 functions. Instrument/cost/risk,
navigation, atmospheric-sounding and general constellation design are not
prerequisites for exposing the useful lunar geometry already present.

## Reproduce and inspect

Use an official TATC clone containing the four pinned commits and their selected
Python blobs; a normal complete clone works. A partial clone may fetch missing
objects on the first run. The audit does not change checkout HEAD. After source
availability, this command uses Python's standard library and no imports from
either scientific package:

```sh
python3 soma/docs/research/v0.1.1/audit_tatc_api.py --tatc-repo /path/to/tatc --soma-root .
python3 soma/docs/research/v0.1.1/audit_tatc_api.py --tatc-repo /path/to/tatc --soma-root . --check
```

The first command writes the CSV and manifest beside the script; `--output-dir`
can redirect those outputs. `--check` performs a byte-for-byte comparison and
fails if any pinned inventory, assessment or hashed SOMA source/schema changed.
It does not run TATC numerical algorithms, validate catalog performance, inspect
all upstream test/data files, or establish lunar scientific equivalence.
The source tree IDs pin the broader repository, while per-file SHA-256 covers
only the explicitly inventoried Python/source metadata and SOMA inputs.

Final verification reproduced the fixed revisions and artifact bytes from an
official no-checkout clone. The research does not add a production analysis
function, alter a scientific schema/fixture or upgrade the published package.
