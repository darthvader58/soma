# SOMA 0.1.1 lunar API research and release proposal

Status: design and computed evidence. Research began November 25, 2026; the integrating agent completed the recorded verification on November 30. The published library remains `soma-lunar==0.1.0`. Proposed names below are not installed functions, deployed endpoints or a claim of TATC parity.

This work answers two questions: which TATC capabilities can become useful, physically defined lunar analysis, and which additional lunar research workflows merit future SOMA milestones? The first implementation should extend a consistent scientific core. A long list of wrappers or HTTP routes would not establish that core.

## Read the evidence

| Document or artifact | Purpose |
| --- | --- |
| [TATC API audit](tatc-api-audit.md) | Fixed-revision API inventory, missing families, exclusions and source evidence. |
| [Per-symbol CSV](tatc-api-audit.csv) and [source manifest](tatc-source-manifest.json) | Reproducible source identities, declared exports, definitions, aliases and adaptation classifications. |
| [Lunar physics specification](lunar-physics.md) | Equations, units, edge cases, analytic checks and data requirements. |
| [Analytic benchmark results](lunar-benchmarks.json) | Offline numerical calculations with explicit synthetic inputs. |
| [Real NASA data validation](real-data-validation.md) and [results](real-spice-reference.json) | Actual LRO state records, independent interpolation, complete state transforms and subpoint spot checks. |
| [Future lunar research milestones](lunar-research-milestones.md) | Researcher-oriented capabilities beyond the audited TATC surface, with dependencies and acceptance gates. |

The TATC comparison uses stable **3.7.0**, commit `69e5a04bce26e5bd31d9c286f884e0bbbc3373db`, alongside the original plan's `b459b9a02b53cb8d7a171a81fa995df0856dff53`, earlier observed main `4316e90b7375ad8c135d1254be1fb5816b3eda78` and the final comparison snapshot `0ddf1bf7dc6709a43bc0da153055c0d2a8fa6bba`. Moving documentation and main branches can change; these fixed commits define the audit. The SOMA implementation baseline is tag `v0.1.0`, commit `8418d027e30ce1b670a33d828e4fcecc1f18873f`.

The inventory contains upstream signatures and brief source descriptions with pinned attribution. The original [TATC BSD 3-Clause notice](TATC-LICENSE.txt) is retained unmodified. No TATC implementation was added to SOMA's production package.

The stable audit identifies 175 distinct function implementations re-exported by declared package APIs. The broader four-revision CSV includes models, methods, types and aliases separately. Eighty-two canonical contracts received individual comparison; remaining symbols carry explicitly unreviewed family assessments. This is a complete inventory under its stated extraction policy, not proof that every symbol has a reviewed lunar replacement.

## What is already present

SOMA 0.1.0 already has strict scenario contracts; Moon-fixed surface geometry; matched-kernel Sun, Earth and configured LRO states; numerical DEM readers; count-aware horizons and finite-range visibility; sampled solar-disk terrain/Earth masking; fixed-panel and battery calculations; a reusable RF budget; finite-volume direct/one-relay scheduling; independent replay; and audited exports. Library functions, configured provider integration, HTTP exposure and visualization are distinct surfaces.

The global geometry endpoint does not run terrain visibility, illumination, power or delivery calculations. Those capabilities exist elsewhere in the library or the bounded physical delivery provider. The physical provider still has limited region/date coverage and assumed net rates. Its existence is not arbitrary-network, arbitrary-radio or global terrain support. See the existing [capability matrix](../../../../docs/science/capability-matrix.mdx) for current implementation boundaries.

The current research study already returns six-dimensional SPICE states correctly. However, the public `SpiceGeometry.state()` and `StateHistory.state()` return position-only records. The first gap is a consistent public state interface, not a replacement for a defective research endpoint.

## Candidate 0.1.1 implementation scope

The following are proposed interfaces. They must remain outside the installed API reference until implemented and verified. Exact signatures and schemas need review before implementation.

| Priority | Proposed Python entry point | Researcher task and physical contract | Release evidence required |
| --- | --- | --- | --- |
| 1 | `SpiceGeometry.state6(...)` | Return position and velocity with explicit target, origin, orientation frame, epoch, derivative time scale, units and source coverage. | Real NASA native-state/interpolation comparisons, wrong units/frame/origin rejection, complete coverage and no extrapolation. |
| 1 | `SpiceGeometry.transform_state(...)` | Transform an entire six-component state; translate origin separately from rotating orientation. | `v_out = R v_in + dR/dt r_in`, independent rotating-trajectory derivative check, explicit origin translation and noninertial cases. |
| 1 | `StateHistory.state6(...)` | Return states with an explicit interpolation policy consistent with the derivative of the interpolated position. | Native-knot exactness, interior derivative checks, gap rejection and overshoot/error characterization. Existing linear position output must not silently acquire an inconsistent velocity. |
| 2 | `soma.analysis.collect_orbit_track(...)` | Sample a configured or explicitly supplied supported ephemeris in selected lunar axes. | Hash/coverage preflight, separate inertial/fixed velocities, bounded requests, timestamps preserved in export. |
| 2 | `soma.analysis.collect_ground_track(...)` | Return radial subsatellite coordinates and height above a declared reference sphere. | Real LRO checks, pole meridian, dateline segmentation, gaps and distinction from terrain height and instrument footprint. |
| 2 | `soma.generation.generate_surface_grid(...)` | Produce bounded lunar target cells with actual spherical areas and quality metadata. | Area sum, equal-area checks, pole/dateline cases and explicit clipping semantics. Cell area is not a count of targets. |
| 2 | `soma.generation.generate_points_fibonacci_lattice(...)` | Generate approximately uniform target samples on the declared sphere. | Deterministic indexing, area-weight convention, distribution/convergence tests and no claim that finite Voronoi cells are exactly equal area. |
| 3 | `soma.analysis.compute_access_periods(...)` | Search for geometric target-access intervals using supplied trajectories and explicit body/terrain/FOV constraints. | Event discovery plus refinement, endpoint/censoring/unknown conventions, grazing and short-event cases. A sign change finder alone can miss a complete short pass. |
| 3 | `soma.analysis.compute_revisit_statistics(...)` | Measure observation duration, observation-free gaps and revisit under a named definition. | Interval union before counting; start-to-start versus end-to-start distinctions; boundary censoring and unknown-data bounds. Never convert no observation into a zero revisit interval. |
| 3 | `soma.analysis.find_coincident_observations(...)` | Find time overlaps for the same target under a specified tolerance and observation definition. | Exact overlap examples, source/arrival timeline consistency where relevant, overlap de-duplication and unknowns. |

The ordering is dependency driven. Six-dimensional state and provenance must precede track, footprint or event products. Grids and tracks can be implemented independently once those contracts are fixed; interval statistics can be developed against explicit analytic intervals while event construction is validated separately.

Simple circular and rectangular **reference-sphere** footprints are the next observation milestone. Their equations and analytic tests are included here, but a real LRO instrument footprint is not an unconditional 0.1.1 promise. It requires matched attitude and instrument data, a declared pointing model, limb clipping and validation. If a synthetic nadir sensor is used to verify geometry, that identity must accompany every result. General area/feature coverage, full instrument catalogs, statistical sufficiency and constellation design follow separate gates.

## Physics decisions that prevent incorrect ports

1. Use `MOON_ME_DE421` with the existing terrain realization. A frame name such as `FIXED`, a Moon texture or a substituted radius does not transform Earth-oriented code.
2. Keep Moon inertial dynamics, Moon-fixed derivatives, observer-relative vectors and Earth-fixed station coordinates distinct. A frame transformation alone never translates an origin.
3. Use a reference sphere only for products that explicitly name it. Terrain-aware visibility requires the numerical DEM, count/quality masks and a finite target segment. Missing terrain is unknown.
4. Keep geometry and time definitions explicit. Same-epoch geometric, apparent optical, source-transmit and receiver-arrival epochs serve different calculations. They are not interchangeable flags.
5. Keep an instrument observation separate from an available radio contact and a complete delivered dataset. An observation time or the next visible downlink does not establish last-byte delivery.
6. Preserve scientific and solver status. New region, sampling or statistics APIs must propagate unresolved intervals and source gaps instead of turning them into zero or clear access.
7. Measure numerical convergence separately from source accuracy. Small SPICE/interpolator residuals do not establish centimeter terrain accuracy or a flight-quality orbit.

## Computed evidence

The offline benchmark uses explicit NASA reference constants and synthetic inputs. For a 50 km lunar altitude and a nadir sensor with a 60-degree full field of view, independent ray and spherical-triangle calculations give a **58.017354 km surface-arc swath**. This is an analytic geometry example, not an LRO instrument specification. The same angular geometry must be recomputed for each body and altitude; a terrestrial footprint copied with changed labels is not sufficient.

A four-latitude-band, eight-longitude-cell example closes to the declared lunar sphere's area, **37,932,328.099380 km²**. Equal-angular latitude bands do not have equal area: in the benchmark an equatorial cell is 2.414214 times a polar-band cell. Area-weighted coverage must account for this. Exact equal-area bands use equal spacing in sine latitude, with separate requirements for arbitrary polygon clipping.

The separate real-data experiment uses NASA's reconstructed LRO SPK on April 1, 2026. It verifies native records and an interior degree-11 Hermite interpolation through an independent reader/calculation, checks complete state transforms and numerical velocity derivatives, and computes reference-sphere subpoints. The [report](real-data-validation.md) gives measured errors, tolerances, provenance and remaining limitations. These checks validate the design's numerical mechanisms, not a future implementation that has not yet been written.

## NASA data dependencies

| Capability | Required official source | Important constraint |
| --- | --- | --- |
| Spacecraft states/tracks | [NASA PDS LRO SPICE archive](https://naif.jpl.nasa.gov/pub/naif/pds/data/lro-l-spice-6-v1.0/lrosp_1000/) and matched [NAIF kernels](https://naif.jpl.nasa.gov/naif/data_generic.html) | Actual complete source coverage, target/center/frame identifiers, kernel priority and hashes. The checked LRO SPK covers March 15 to June 15, 2026. |
| Terrain intersections and local surface geometry | [PGDA South Pole LOLA mosaic](https://pgda.gsfc.nasa.gov/products/81), associated slope and count products, and declared far-field inputs | Five-meter pixels, DE421 mean-Earth realization, interpolated elevation versus measured returns. The product's existence does not mean all global terrain is acquired or validated. |
| Actual sensor footprints | Matched IK, FK, CK and SCLK from the mission's SPICE archive, plus its instrument documentation | State history alone supplies neither boresight nor attitude. Coverage, clock correlation, FOV and alignment must be checked together. |
| Regional lighting/shadow studies | [NASA PGDA polar illumination](https://pgda.gsfc.nasa.gov/products/69) and [high-resolution sites](https://pgda.gsfc.nasa.gov/products/78) | Match dates, reference height, terrain, frame and disk definition; long-term aggregate maps do not validate a specific short interval. |
| Future higher-fidelity lunar dynamics | Published GRAIL gravity products with their own frames, normalization, degree/order and documentation | Additional Earth/Sun perturbations and dynamics validation are needed. A short two-body orbit is not a frozen or libration-point mission design. |

Data are acquired independently of Cesium rendering. Use official metadata and checksum-pinned files; record access/redistribution terms and actual local coverage. Do not redistribute large kernels, terrain or operationally restricted data merely because an analysis references them.

## Python API versus HTTP operations

TATC's audited API is primarily a Python library surface. Each Python helper need not become a REST endpoint. SOMA should add small task-oriented operations only after the underlying library outputs and workloads are stable.

Candidate HTTP tasks are track analysis, access/revisit analysis and later observation-footprint analysis. Those names describe proposed tasks, not registered URLs. Each needs a versioned request/result schema, bounded epoch/target/ray counts, exact data identities, cancellation/error semantics and immutable returned evidence. Runtime profiling must justify budgets before publication. New tasks should not overload the current geometry study's `analysis_type="geometry"` contract or silently add unsupported result fields.

Keep existing `/api/research/analyze`, delivery endpoints and local `/plans` behavior compatible. The Vercel application remains the hosted runtime. Long analyses can remain local Python workflows; this design does not introduce durable serverless jobs or move the project to another host.

## Release and verification gates

Before a 0.1.1 tag, decide the exact proposed subset and freeze its new contracts. The existing `state.schema.json` forbids extra fields, so adding velocity there without a versioned migration would break the current contract. Preserve old methods and their output, and review any new six-dimensional record/schema explicitly. The reference-sphere study and delivery model retain their current scientific scopes.

Every included feature needs a hand-computable case, edge/failure cases, a real-data example where applicable, an independent algorithm or reader comparison, a sampling/convergence report and documented limits. Verify all new schemas, installed-wheel resources, exports, existing 0.1.0 replay cases and documentation examples. Numerical tests need tolerances tied to units and to their actual purpose. No feature should inherit an accuracy claim from the fact it calls SPICE.

Do not implement Earth SGP4/TLE, terrestrial refraction, Earth solar-synchronous design equations or Earth-calibrated cost models as lunar functionality. Lunar exosphere/occultation research, high-degree dynamics, thermal survival and PNT need separate scientific specifications and data. Their potential value belongs in the [future milestone report](lunar-research-milestones.md), not in a premature release claim.

## Reproduce this research

The offline arithmetic needs only Python's standard library:

```bash
python soma/docs/research/v0.1.1/compute_lunar_benchmarks.py --check
```

The real-data experiment uses the existing analysis/verification extras and separately acquired pinned files:

```bash
python soma/docs/research/v0.1.1/real_spice_reference.py --data-root api/_data --check
```

The TATC inventory script documents its exact source revisions and invocation in [the audit](tatc-api-audit.md). It reads source without importing TATC or installing its Earth-oriented scientific stack. Neither benchmark registers a production function, changes a scenario outcome or upgrades the published version.
