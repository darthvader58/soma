# Future lunar research milestones beyond the audited TATC interfaces

Prepared 25 November 2026. This is a proposed research roadmap, not implemented v0.1.1 functionality or published validation of SOMA. The baseline is SOMA v0.1.0, commit `8418d027e30ce1b670a33d828e4fcecc1f18873f`. TATC comparisons use official v3.7.0, `69e5a04bce26e5bd31d9c286f884e0bbbc3373db`, and official main, `4316e90b7375ad8c135d1254be1fb5816b3eda78`. The original plan's older TATC pin is historical context, not the basis for new absence claims.

The useful distinction is a missing *lunar workflow*, not a missing mathematical idea. DOP, attitude, instrument fields of view, solar angles, space-to-space visibility, terrain masks, and downlink latency already have TATC implementations. Final review also inspected snapshot `0ddf1bf7dc6709a43bc0da153055c0d2a8fa6bba`, whose newer RF/data-flow capabilities are acknowledged below. None of the proposals claims scientific novelty across the wider research community. The recommendation is to retain SOMA as a companion package and make each additional claim pass its own evidence gate.

## Release decision

This table concerns the additional lunar research track. The separate [release proposal](README.md) defines the TATC-derived public API candidates for 0.1.1; it does not promise all ten research milestones in that release. The present task documents designs and evidence before production implementation.

For the v0.1.1 design, retain the reproducible TATC comparison and real archived lunar-state/ground-track evidence. Include the specifications and benchmark designs for R01 and R02 below. Keep a new solver, global DEM acquisition, lunar navigation receiver, gravity propagator, thermal model and operational service integration outside that release's prerequisites. Implementation of any roadmap item requires a separate scoped change. Publishing these design documents does not implement the proposed capabilities or change production scientific contracts.

| Rank / ID | Research capability and decision | Usefulness / implementation feasibility | Proposed gate |
| --- | --- | --- | --- |
| 1 / R01 | Height and long-shadow sensitivity: does raising the array or antenna change deliverability? | High / high for a bounded existing DEM region | v0.1.1 benchmark specification; implementation later |
| 2 / R02 | Earth disk versus named-station access: which part of apparent Earth visibility is useful? | High / high within existing station/kernel coverage | v0.1.1 benchmark specification; implementation later |
| 3 / R03 | Matched-frame DEM ensembles: does terrain uncertainty change the selected plan? | High / medium; source clones and compute budget required | Later research release, after R01 |
| 4 / R04 | Transmission-epoch geometry and terminal avoidance: do tight contacts survive endpoint motion and Sun constraints? | High / medium; schema review required for variable delay | Later communications release |
| 5 / R05 | Archived attitude and instrument geometry: could the actual spacecraft point at the target? | High / medium; CK/SCLK/IK coverage can be restrictive | Later observation/pointing release |
| 6 / R06 | Eclipse and shadow event refinement, including declared relay power: does a short power deficit invalidate a transfer? | High / medium for lander refinement; lower for real relay power | Later energy release, after R01/R04 |
| 7 / R07 | GRAIL-informed propagation and validity limits: when does a synthetic conic cease to support a conclusion? | High / low for validated new dynamics | Future dynamics research; two separate gates |
| 8 / R08 | Explicit provider services and reservations: what remains usable after declared network commitments? | Medium-high / medium with operator input; low without it | Later network study; no live booking in baseline |
| 9 / R09 | Lunar PNT observability: are ranging geometry and clock assumptions sufficient? | Medium for delivery, high for a separate PNT study / medium mathematically, low operationally | Separate opt-in research track |
| 10 / R10 | Structural shadowing and thermal/electrical coupling: can a design bridge a long night within a validated temperature model? | High for hardware studies / low without hardware data | Future thermal research, outside current planner claims |

Ranks are engineering judgments about SOMA's delivery question, not numerical mission scores. R09 and R10 need explicit scope approval before implementation because the baseline plan excludes a navigation service and thermal survival claims. GRAIL/NRHO work is also a distinct dynamics project. Lunar surface diffraction, regolith scattering, and multipath remain a further electromagnetic research project; free-space Friis and DEM clearance alone cannot validate it.

## What is already present

SOMA already has `build_horizon`, height-dependent cache keys, `finite_segment_visibility`, `solar_disk_visibility`, `fixed_panel_power`, `integrate_battery`, a finite-resource optimizer, and independent schedule replay. `solar_disk_visibility` combines terrain and a spherical Earth on the *same solar rays*. `prepare_physical_analysis` uses that illumination in the delivery energy input. Existing battery behavior covers reserve, charge/discharge efficiency, power limits, and curtailment. These are not new roadmap features. The global `analyze_study` route is separately a reference-sphere geometry study and explicitly does not evaluate these physical quantities. See [capability inventory](../capability-inventory.md), [illumination implementation](../../../illumination/__init__.py), [physical provider](../../../physical.py), and [research study implementation](../../../research/geometry.py).

Existing delivery geometry is sampled and same-epoch; its constant contact delay separately shifts receiver service and byte arrival. `soma/physical.py:_light_time_comparison` already recomputes a representative station future state with Moon-origin translation. That check is not an interval-wide error bound or a variable-delay contact model. `assess_contact` rejects nonideal pointing as unsupported. Relay power currently has an explicit assumption label instead of an invented battery.

Frozen contracts matter: scenario frame is `MOON_ME_DE421`; the panel kind is `fixed`; contact delay is `constant_assumed` or synthetic-disabled; allocation timestamps use source transmission, receiver occupancy, and byte availability. Proposed new APIs below are design sketches, not importable names. New dynamics, pointing, PNT, provider metadata, or time-varying delay must use a separately reviewed/versioned contract, not ad hoc extra fields in v0.1.0 JSON. Developer B reviews schema changes.

## Audited TATC evidence and limits of absence claims

Paths are relative to each official TATC checkout. Line references below are from v3.7.0; use the named function in main because line numbers can move. Full API coverage belongs to the accompanying TATC audit, not this bounded roadmap search.

| Evidence ID | Positive evidence inspected | What was not found in these paths/searches |
| --- | --- | --- |
| T1 | `src/tatc/preprocess/terrain.py:293` `compute_terrain_mask`, `:683` slope/aspect, `:773` incidence; Earth search radius at `:398`; `utils/radar.py:261` uses effective Earth radius at `:302` | Matched LOLA/ME-DE421 clone workflow or lunar long-shadow-to-delivery study |
| T2 | `analysis/sampling.py:139-150` appends `is_sunlit(de421)` and Sun geometry from Earth plus topocentric position; `utils/projection.py:1680`-area Earth-limb functions exist | Lunar terrain-resolved Sun/Earth disk and named Earth-station comparison workflow |
| T3 | `analysis/space_sampling.py:34-120` checks finite segments against WGS84; `:122` transforms GCRS to ITRS; `analysis/latency_sampling.py:47,150` supplies downlinks and latencies | Lunar source-transmit/receiver-arrival finite-volume energy schedule or variable-delay lunar contact integration |
| T4 | `schemas/attitude.py:53,250,413,655` defines attitude, target, glint, and schedules; target paths use WGS84 at `:321,375-378`; `schemas/instrument/pointed.py:34` is present | Mission lunar CK/SCLK/IK-driven pointing/antenna-service workflow in the inspected Python source |
| T5 | `analysis/dop_sampling.py:38` `compute_dop` already supports GDOP/PDOP/HDOP/VDOP/TDOP and per-system clock bias; `:104`-area uses `wgs84.latlon`, `:151`-area solves the normal matrix; output is EPSG:4326 | Lunar terrain-occluded ranging/service/clock-coverage adapter; generic DOP itself is present |
| T6 | `schemas/orbit/gp.py:841,915` exposes geocentric/GCRS and Earth geographic states; `utils/projection.py:27` imports SpiceyPy `edlimb, recgeo` | GRAIL lunar force model, lunar CK coverage, lunar thermal/electrical model, or LunaNet service contract in bounded source searches |
| T7, final snapshot `0ddf1bf` | `analysis/data_flow.py:57,680,866` supplies generation, FIFO source storage/overflow, volume-aware completion latency and scheduling; `:246-308` shares antennas and feeder caps. `analysis/link_sampling.py:186,310` samples geometry/rates. `schemas/communication.py` and `utils/link_budget.py` define RF modes/terminals and FSPL/C/N0/Eb/N0 rates. | The four-file review found no electrical battery integration, receiver-arrival variable-light-time mapping, explicit terminal avoidance, revisioned operator reservations/expiry, or ranging measurement/clock adapter. This is a bounded finding, not an assertion that all TATC networking is absent. |

Reproduce the bounded searches against both pins:

```sh
rg -n -i 'lunanet|grail|mascon|nrho|MOON_ME|MOON_PA|regolith|thermal|battery|store.and.forward|ckgp|sclk|gimbal|avoidance' /private/tmp/soma-tatc-audit-stable/src/tatc /private/tmp/soma-tatc-audit-main/src/tatc --glob '*.py'
rg -n 'compute_dop|wgs84|system_index|H_inv' /private/tmp/soma-tatc-audit-stable/src/tatc/analysis/dop_sampling.py
rg -n 'class |wgs84|solar' /private/tmp/soma-tatc-audit-stable/src/tatc/schemas/attitude.py
rg -n 'compute_terrain_mask|EARTH_MEAN_RADIUS' /private/tmp/soma-tatc-audit-stable/src/tatc/preprocess/terrain.py
rg -n 'sat_sunlit|de421|earth|sun' /private/tmp/soma-tatc-audit-stable/src/tatc/analysis/sampling.py
```

The first expression returned no matches in those two historical Python trees. A separate search for `spice` does return footprint/projection uses. The observation that `buffer` matched geometric polygon buffers concerns those older pins only: final snapshot T7 has actual finite source-data storage regardless of that term search. Source absence is bounded to identified pins, source paths and reviewed interfaces; it is not evidence that all dependencies, branches or external tools lack a capability. See the [official stable source](https://github.com/code-lab-org/tatc/tree/69e5a04bce26e5bd31d9c286f884e0bbbc3373db/src/tatc), [earlier main](https://github.com/code-lab-org/tatc/tree/4316e90b7375ad8c135d1254be1fb5816b3eda78/src/tatc) and [final comparison snapshot](https://github.com/code-lab-org/tatc/tree/0ddf1bf7dc6709a43bc0da153055c0d2a8fa6bba/src/tatc).

T7's data-flow model is a greedy time-grid simulation. Relay communication explicitly forwards immediately rather than storing data. Missing source-storage or radio/rate inputs can permit unlimited or maximum-rate assumptions; those defaults cannot be imported into SOMA's strict resource contract. Its information-bit rates are not automatically overhead-adjusted payload goodput. RF watts and sunlight-gated data generation do not establish an electrical battery model. Accordingly R04 concerns photon/arrival epochs and avoidance beyond sampled range/rate geometry; R06 concerns electrical energy and event refinement; R08 concerns service provenance, reservation snapshots and expiry beyond antenna/rate sharing.

## Source and dataset register for the proposals

These primary pages were read through Aside on 25 November 2026. They establish data definitions and method constraints; none validates the proposed combined SOMA workflow. No large data, credentials, station reservations, or restricted document copies were acquired for this report. Product-level metadata and terms must be pinned before implementation. A NASA URL is not a substitute for recording the applicable notice and required attribution.

| ID | Primary source / dataset | Coverage, frame, uncertainty, and reuse constraints |
| --- | --- | --- |
| S1 | [NASA PGDA south-pole mosaic](https://pgda.gsfc.nasa.gov/products/81) | 87-90 degrees south; 5 m pixels, pixel-center registration, polar stereographic meters, DE421 mean-Earth. Elevation fill and blended counts are present. Mosaic-to-field residual is not a universal pixel uncertainty. Cite Barker et al.; preserve source metadata/usage notices. |
| S2 | [NASA PGDA high-resolution sites](https://pgda.gsfc.nasa.gov/products/78) | Selected south-pole sites, not global. 5 m DE421 mean-Earth grids with count, RMS height/slope uncertainty, and 100 clones. Track adjustment uncertainty differs from surface interpolation error. Preserve clone identity and Barker citation; confirm each selected site's files/README. |
| S3 | [NASA PGDA polar illumination](https://pgda.gsfc.nasa.gov/products/69) | Polar products at 60/120/240 m scales; 1737.4 km reference sphere. Long-term averages span an 18.6-year cycle with hourly sampling. Earth visibility means any visible disk portion. COG overview averages are unsuitable substitutes for full-resolution quantitative pixels. Cite Mazarico et al.; retain label scale/offset and notices. |
| S4 | [NAIF DE440 lunar frame kernel](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/fk/satellites/moon_de440_250416.tf) | Defines `MOON_ME_DE440_ME421` and `MOON_PA_DE440`, with a required matching orientation PCK. Close DE421 alignment is not identity. Frame kernels do not supply a complete DEM error model. Preserve kernel comments and NAIF notices; check actual binary coverage. |
| S5 | [NAIF aberration required reading](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/abcorr.html) | Distinguishes reception/transmission and converged light time, including noninertial-frame epoch handling. It does not supply RF constraints or full relativistic correction. Use named kernel coverage and explicit epoch conventions; retain software notices if adapting code. |
| S6 | [NAIF CK required reading](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/ck.html) | Spacecraft/instrument attitude, C-matrix direction, SCLK and CK coverage requirements. Actual spacecraft CK/FK/IK/SCLK/SPK intervals and gaps must be intersected. A pointing record alone is not an uncertainty distribution or confirmation that an instrument was operating. |
| S7 | [PDS GRAIL archive](https://pds-geosciences.wustl.edu/missions/grail/default.htm), [archive README](https://pds-geosciences.wustl.edu/grail/grail-l-lgrs-5-rdr-v1/grail_1001/aareadme.txt), [GL1800F_ME v1.1 label](https://pds-geosciences.wustl.edu/grail/grail-l-lgrs-5-rdr-v1/grail_1001/shadr/jggrx_1800f_me_sha.xml) | Global lunar harmonic model; example label states degree/order 1800, fully normalized coefficients, 1738.0 km expansion radius, DE440 ME axes, 2012 tracking interval, coefficient uncertainties, and tide/regularization conventions. Expansion radius is not terrain datum. Do not use Bouguer residual coefficients as total acceleration. Pin label, coefficient file, errata, citations and terms together. |
| S8 | [JPL three-body periodic-orbit catalog documentation](https://ssd-api.jpl.nasa.gov/doc/periodic_orbits.html) | Idealized system-barycentric synodic initial states and normalized length/time units, not dated operational ephemerides. Catalog family/stability index is not a stationkeeping guarantee. Pin a response/version and its unit conversion for a future experiment; verify reuse terms and published method before implementation. |
| S9 | [NASA LunaNet specification page](https://www.nasa.gov/directorates/somd/space-communications-navigation-program/lunanet-interoperability-specification/) | Identifies LNIS v5 and an Augmented Forward Signal document. This is a framework for interoperable communications/PNT, not a provider inventory, rate map, current service calendar, or authorization. Any adapter must pin the actual document revision and separately obtain provider data/terms. |
| S10 | [DSN telecommunications handbook](https://deepspace.jpl.nasa.gov/dsndocs/810-005/) | Modular engineering reference with versioned ground properties/link interfaces. Exact applicable module, station, band, noise and avoidance behavior need separate review. Published geography/performance is not booked service. Preserve JPL notices and citations; hardware data cannot be inferred from this landing page. |
| S11 | [PDS Diviner holdings](https://pds-geosciences.wustl.edu/missions/lro/diviner.htm) | RDR/EDR and gridded/cumulative products have different acquisition spans; displayed RDR holdings extend July 2009-June 2026. Footprint, map frame, local-time coverage, radiometric quality and retrieval uncertainty must come from each selected product label/SIS. Surface brightness temperature is not lander battery temperature. Preserve PDS product IDs/citations/notices. |

For R05, an actual lunar mission kernel set must be selected from its official archive before implementation; this report does not assert that SOMA's current LRO SPK manifest already includes CK, IK, or SCLK. For R10, no validated lander material/thermal hardware dataset has been identified. Those are explicit dependencies, not missing values to fill with defaults.

## R01. Height, long-shadow, and energy sensitivity

**Research decision.** Quantify whether a specific array-height or antenna-height change buys enough energy/contact capacity to change the same delivery task. Report longest modeled shadow, energy deficit, contact differences and final-byte arrival; do not rank sites by annual sunlight alone. This is lunar-polar in application and general to other airless bodies. It is an extension of existing SOMA horizons and power, not a new shadow algorithm. TATC evidence: T1/T2.

**Mathematical core (proposed study).** For fixed-frame observer `r_o(h)` and terrain sample `r_j`, compute `d_j=r_j-r_o`; horizon angle `H(a,h)=max atan2(d_j·up, sqrt((d_j·east)^2+(d_j·north)^2))` in radians. Reuse the existing disk visibility `f(t,h)` and power model. Required deficit over a continuous dark interval is `E_def=integral max(0,P_load-P_gen)/eta_dis dt / 3600` in Wh for watts and seconds. Re-optimize the unchanged task; compare `Delta E_min` in Wh and `Delta t_delivery` in seconds. Finite-spacecraft contacts still require segment tests.

**Data/dependencies.** S1/S2 for a small region and S3 for contextual long-term comparison only. Use matched DE421 kernels, independent panel/antenna heights in meters, existing far-field treatment and provenance. Start with two heights per component, one published site, and a bounded date interval within prepared coverage. No new global DEM or 18.6-year runtime is necessary for the first experiment. A height sweep must create distinct horizon-cache identities.

**Proposed API.** `study_height_sensitivity(scenario, panel_heights_m, antenna_heights_m, sampling) -> HeightStudy`, returning native run hashes plus delta metrics. This name is not implemented.

**Acceptance/reference.** Synthetic sphere and ridge cases must reproduce independent Cartesian ray intersections; a ridge case must improve panel sunlight when panel height alone increases while antenna geometry remains unchanged. Rerun at half the azimuth/time step and increased terrain extent, reporting residuals. For a published-site comparison, match product, frame, period and height before comparing a published illumination metric; coarse S3 annual maps are not an exact oracle for a different scenario.

**Failure modes/gate.** Interpolated or missing terrain; insufficient far extent; center-ray panel projection near edge-on incidence; missed short shadows; calling a finite mission interval a PSR classification; changing initial battery, volume or deadline during comparison. v0.1.1 may specify and archive the benchmark; implementation waits for a separate bounded change.

## R02. Earth disk, libration, and named-station access

**Research decision.** Explain why Earth is partly visible while no configured station supports delivery. Quantify time lost to the lunar skyline, station rotation/elevation, terminal compatibility and service independently. The Earth-from-Moon geometry is lunar-specific; the distinction between target-body visibility and endpoint access is general. Actual station contact calculation already exists in SOMA. New work is the paired disk/station diagnostic and repeatable comparison. TATC evidence: T2/T3; TATC Earth-limb projection is already present.

**Mathematical core (proposed diagnostic).** At the same declared antenna position compute Earth-disk visible fraction `f_E` by a spherical/ellipsoidal disk mask and station ray `u_k=(r_k-r_o)/rho_k`. Record `I_disk=1[f_E>0]`, `I_geom,k`, and `I_service,k` separately. Mismatch duration is `integral I_disk*(1-max_k I_geom,k) dt` in seconds; usable capacity is `integral R_payload,k(t) I_usable,k(t) dt` in bits. These are model diagnostics, not probabilities. Do not identify visible disk fraction with capacity.

**Data/dependencies.** S3 supplies the any-disk caveat, not a dated station oracle. Use existing DE421 Moon/Earth ephemerides, Earth orientation PCK with coverage, explicit ITRF93/WGS84 station coordinates, local elevation masks and declared calendars. S10 supplies station-reference context; no DSN allocation is inferred. Preserve station-coordinate provenance and Earth orientation quality separately from lunar DEM errors.

**Proposed API.** `compare_earth_disk_and_stations(scenario, epochs_utc) -> EarthAccessStudy`, with disk convention, station-specific reasons and unknown flags.

**Acceptance/reference.** A synthetic skyline must leave an Earth limb visible while hiding every selected station. Rotating a station to Earth's far side must remove its access without changing the Earth-center ray. Compare independent barycentric Cartesian station transforms and named endpoint directions at matched epochs; compare only contextual disk averages to S3. Refine transitions to a declared event tolerance before quoting durations.

**Failure modes/gate.** Assuming any visible disk includes Canberra/Madrid/Goldstone; using Earth center in a station link; missing ITRF coverage; silently using the Moon sphere for station coordinates; calling geographic diversity service access. v0.1.1 benchmark specification only; broad date/terrain support remains separate.

## R03. DEM-clone and frame-registration sensitivity

**Research decision.** Determine which horizon/contact/energy conclusions change across documented terrain realizations and a separately specified frame perturbation. This is a lunar dataset adaptation with general uncertainty-propagation mathematics. Existing deterministic terrain-margin sensitivities do not equal an ensemble model. TATC evidence: T1/T6.

**Mathematical core (proposed adaptation).** For each published clone `z^(k)(x,y)` evaluate the complete pipeline, preserving the spatial correlation represented by the clone. Report `[min_k Q_k,max_k Q_k]`, per-clone outputs and optionally descriptive quantiles for shadow duration, Wh reserve and delivery time. For a documented rotation `R`, `r_new=R r_old`; a small rotation vector gives `delta r approximately delta_theta cross r` in meters for radians and meters. Keep frame perturbations and terrain clones as separate axes. An ensemble success fraction is not a calibrated mission-success probability.

**Data/dependencies.** S2's selected-site clones and error grids; S4 for a documented alternative realization if a DE440 experiment is undertaken. Do not manufacture independent Gaussian pixel noise from RMS grids or apply a site RMS globally. Clone bounds must contain the needed near field; retain nominal/coarse far terrain and disclose it. Pin hashes, clone IDs, correlation methodology, projection, datum and frame. Use existing deterministic sensitivity/replay as the foundation.

**Proposed API.** `study_terrain_ensemble(scenario, terrain_realizations, frame_cases, budget) -> SensitivityStudy`.

**Acceptance/reference.** Reproduce one site's published clone-based method with identical domain/height/period before claiming agreement. Independent ray tracing on a small clone window checks the horizon step; all schedules pass existing replay. Zero perturbation reproduces nominal output; missing clone coverage produces unknown. Reorder clones and confirm invariant descriptive results. Report computational cost and convergence with subset size; do not invent an accuracy percentage.

**Failure modes/gate.** Mistaking geolocation precision for surface accuracy; treating the 87S mosaic as if it supplied S2's covariance; losing spatial correlation; assuming mean-Earth aliases are identical; mixing terrain and frame errors into an unjustified probability. Later research release after R01 and data/compute review.

## R04. Retarded endpoint geometry and terminal avoidance

**Research decision.** Test whether a near-boundary lunar contact remains clear and pointable when the receiver moves during light travel and a terminal has explicit Sun/body exclusion angles. The physics is general; the Moon/Earth range, moving origin and lunar terrain make the application specific. Delay, receiver occupancy and representative light-time comparison already exist. TATC evidence: T3/T6.

**Mathematical core (proposed extension).** In a single barycentric inertial frame solve `tau=|r_rx(t_tx+tau)-r_tx(t_tx)|/c` in seconds with `c` in m/s. Form the transmitted ray to the future receiver and evaluate the occulting bodies and Moon-fixed terrain at explicitly defined photon epochs. For boresight/target vectors, `theta_sun=acos(clip(u_target·u_sun,-1,1))`; require the declared exclusion angle in radians/degrees and declared acquisition/steering bounds. Receiver occupancy is the image of the transmit interval under `t_rx(t_tx)`; its mapping must be monotone. Define avoidance target (Sun center or limb), endpoint and epoch; an Earth ground station requires Earth-pointing, so a universal Earth-exclusion rule would be wrong.

**Data/dependencies.** S5 correction conventions; matched ephemerides and Earth orientation; S10 only as an entry to the specific applicable terminal/noise module. Avoidance thresholds come from the actual terminal or an explicit synthetic profile, not an invented universal lunar number. Variable-delay native contacts require reviewed changes to the frozen constant-delay contract; an evidence-only discrepancy study can remain outside it.

**Proposed API.** `study_transmission_geometry(scenario, terminal_constraints, event_tolerance_s) -> ContactGeometryStudy`.

**Acceptance/reference.** Analytic constant-velocity endpoints give an independent light-time solution. A receiver service edge must be applied at arrival, not transmission. Compare matched cases to NAIF transmission corrections using correctly translated surface/station observers; shared ephemerides verify implementation rather than ephemeris truth. An exact exclusion-angle crossing and a moving receiver near a terrain limb must change the usable interval as expected. Existing constant-delay results remain labeled approximations.

**Failure modes/gate.** Mixing origins at different times; using a reception correction for transmission; applying stellar aberration blindly to a physical RF path; rotating position without the corresponding epoch/origin; treating one comparison as a uniform bound; declaring a Sun-noise/avoidance angle from no hardware data. Later communications release; R02 supplies endpoint cases.

## R05. Archived lunar attitude and instrument constraints

**Research decision.** Distinguish a spacecraft being above the horizon from its real instrument/antenna being able and authorized to observe or communicate. First support an archived observation geometry study, not a claim that LRO can relay arbitrary data. Lunar mission data are specific; rotations, FOV and slew physics are general. TATC attitude schedules and pointed instruments already exist. The missing workflow is a lunar archive/coverage/frame adapter. TATC evidence: T4/T6.

**Mathematical core (proposed adapter).** Apply the mission-defined C-matrix to `u_inertial` to obtain `u_instrument=C(t)u_inertial`. For a conical demonstrator, require `b·u_instrument >= cos(alpha)`; real polygonal FOVs need their documented boundary planes. Angular velocity is in rad/s; a hypothetical slew constraint `Delta theta <= omega_max*Delta t` needs declared settle/acquisition time and electrical overhead. A geometric FOV test does not establish instrument activation, exposure quality or RF service.

**Data/dependencies.** S6 and an explicitly selected official lunar SPK/CK/FK/IK/SCLK archive. Intersect actual coverage at requested tolerance; retain reconstructed/predicted source quality, attitude gaps, time-system mapping and instrument mounting. Terrain intersections use matching DEM/frame and instrument ray origin. Mission operations logs and uncertainty data are separate inputs; if absent, label them unknown. Do not infer CK availability from an SPK file.

**Proposed API.** `analyze_archived_observations(request, mission_kernel_manifest, instrument_id) -> ObservationGeometryStudy`.

**Acceptance/reference.** Orthogonal rotations preserve vector norms; known 90-degree rotations produce hand-computable FOV cases; gaps never extrapolate attitude. Cross-check selected rays against an independently configured NAIF instrument/FOV calculation and an identified observation product's timestamp/footprint where available. CK versus the same CK through another wrapper is only a regression, not independent pointing truth. Only after that gate consider modeled terminal pointing in delivery.

**Failure modes/gate.** Transposed C-matrix; scalar-first/scalar-last quaternion confusion; clock partition/gap tolerance misuse; confusing instrument frame with spacecraft bus; claiming a historical footprint implies future service. Later release after selecting real archive coverage and terms; versioned contracts required for public exposure.

## R06. Eclipse/shadow event refinement and relay power

**Research decision.** Quantify whether a short loss of solar generation, including an Earth eclipse, changes a chosen transfer and whether an explicitly modeled relay can remain available. The existing spherical same-ray eclipse mask and lander energy coupling remain the baseline. New work is temporal event convergence, panel-disk incidence refinement, and optional relay battery/load integration when actual inputs exist. Eclipses and energy physics are general; the surface Moon/Earth occultation geometry is specific. TATC evidence: T2/T3/T6.

**Mathematical core (proposed refinement).** Use `f=integral_disk M_terrain(u) M_Earth(u) dA / integral_disk dA`; do not multiply independently averaged fractions. For edge-on panels integrate `max(0,n·u)` over the visible disk rather than multiplying a center-ray cosine. Bound or refine `integral P_gen dt` near every event, retaining watt-second to Wh conversion. A relay adds its own `E_j` state, base/receive/transmit loads, finite charge/discharge limits and reserve to both scheduling and replay. An external provider's declared eclipse outage calendar remains a service assumption, not a modeled relay battery.

**Data/dependencies.** Existing matched ephemerides/terrain; S5 for epoch conventions; S10 for hardware-specific electrical versus RF inputs only when actually provided. Exact eclipse effects from atmospheric transmission, refracted light or a nonspherical Earth are excluded until separate data/method review. Public eclipse timing alone does not determine irradiance at a lunar panel. Relay hardware, array attitude and service behavior are currently missing inputs.

**Proposed API.** `refine_energy_events(scenario, power_error_wh, event_tolerance_s, node_power_profiles=None) -> EnergyEventStudy`.

**Acceptance/reference.** Analytic overlapping disks with no terrain test total/partial/no eclipse; a combined terrain/eclipse case checks union masking. Time-step halving and solar-ray refinement must meet declared Wh/event tolerances. Insert a synthetic short eclipse between coarse samples and demonstrate the refined model catches the deficit. Construct a deliberately binding synthetic relay case where reducing initial stored energy, increasing the minimum reserve or increasing base load changes the selected schedule or makes it infeasible; replay independently integrates every waiting and receiver-arrival interval. Lowering a minimum reserve relaxes a constraint and need not change a schedule. Compare event geometry with a separately configured NAIF occultation search, keeping spherical/limb definitions aligned.

**Failure modes/gate.** Relabeling existing eclipse code as new; missing a whole event between samples; claiming sample minimum is a continuous lower bound; treating relay power as free; claiming atmospheric eclipse photometry from an opaque sphere. Later energy release after R01/R04; schema/solver extensions are separate work.

## R07. GRAIL-informed propagation, frozen-orbit and NRHO validity

**Research decision.** Establish an honest useful duration for a synthetic lunar orbit and quantify contact-time differences from a higher-fidelity model. Separate (A) low lunar noncentral gravity from (B) Earth-Moon libration/NRHO model handling. A spherical harmonic propagator does not by itself validate an NRHO or a frozen orbit. Gravity/third-body equations are general; lunar coefficients, orientation and mascon structure are specific. SOMA already consumes archived states and has a clearly synthetic two-body preset. TATC evidence: T6.

**Mathematical core (proposed dynamics).** With fully normalized coefficients and a matching body-fixed frame,

`U=mu/r * [1 + sum_(l=2..L)(R_g/r)^l sum_(m=0..l) Pbar_lm(sin(phi)) (Cbar_lm cos(m lambda)+Sbar_lm sin(m lambda))]` in m²/s².

Use `a_grav=grad U` under this positive-potential convention, transform acceleration to the inertial frame, and add third-body acceleration `mu_j[(r_j-r)/|r_j-r|^3-r_j/|r_j|^3]` in m/s². SRP, tides and maneuvers are separately declared forces, not implicit. For a rotating Earth-Moon CR3BP experiment, use its nondimensional equations and documented scale; do not interpret synodic catalog coordinates as dated J2000 meters. A frozen-orbit claim needs bounded element evolution under its named perturbation/stationkeeping model.

**Data/dependencies.** S7 supplies real lunar coefficients and uncertainty metadata; S4 supplies explicit frame relationships. S8 supplies idealized three-body candidate states only. Its scale conversion is not an operational mission ephemeris. Pin `mu`, expansion radius, normalization, degree/order, tide convention, initial state, orientation and force tolerances; read current archive errata. The 1738 km harmonic expansion radius must never replace the 1737.4 km DEM sphere. No high-degree coefficient files are bundled by this report.

**Proposed APIs.** Gate A: `propagate_lunar_gravity(initial_state, force_manifest, epochs) -> StateSeries`; gate B: `import_three_body_reference(catalog_record, epoch_mapping, model_manifest) -> IdealizedTrajectory`. Neither exists. Prefer a documented mission SPK for a real spacecraft over creating a weak propagator.

**Acceptance/reference.** Central-only force reproduces an analytic Kepler orbit; acceleration finite-difference checks verify the potential gradient and normalization; force degree/order/time-tolerance sweeps quantify numerical convergence. Compare matched force/initial-condition cases to a separately configured trusted dynamics implementation, then compare short arcs to reconstructed mission SPK while accounting for maneuvers/OD errors and missing forces. SPK disagreement is not automatically integrator error. Gate B must reproduce nondimensional orbit closure and Jacobi conservation before any dated full-ephemeris comparison. Contact-boundary differences, not only state RMS, must be reported.

**Failure modes/gate.** Using residual/Bouguer gravity as total field; wrong ME/PA rotation; unnormalized coefficients with normalized Legendre functions; overfitting a model to one SPK arc; importing catalog stability as operational stationkeeping; using a Moon-centered ellipse as an NRHO. Both gates are later dynamics research, outside v0.1.1 and baseline mission claims.

## R08. Provider-declared service, reservations, and disruption cases

**Research decision.** Compare a route using explicitly supplied service commitments with one using hypothetical service. Surface geometry is only one eligibility gate. This is general networking with lunar interoperability metadata; it is not uniquely lunar and not a flight protocol stack. SOMA already models finite storage, calendars, compatibility, source/receiver conflicts and arrival timing. New work is provider-profile provenance, revision/expiry, committed capacity and replayable service disruptions. TATC evidence: T3/T6.

**Mathematical core (proposed adapter).** `R_available(t)=max(0,R_declared(t)-R_committed(t))` in net payload bit/s only if both rates share a definition. Eligible times are the intersection of endpoint service, geometry, terminal and arrival-mapped intervals. Capacity is `C=integral R_available(t)dt` bits. A deterministic disruption case sets service/capacity to a declared time series and reruns the same data task; no outage probability is invented. Distinguish a rate reservation from a byte-volume reservation to prevent double subtraction.

**Data/dependencies.** S9 supplies terminology/interfaces, not service truth. Need operator-provided profile revision, supported bands/modes, terminals, finite buffers, availability/expiry, sharing rules and authorized use. Synthetic alternatives remain labeled. Pin a specific LNIS document and build a requirement trace only if interoperability work is later authorized; do not call the planner LunaNet compliant. No credentials or operator API are needed for a first offline signed/hashed-calendar experiment.

**Proposed API.** `assess_declared_service(scenario, provider_profiles, reservation_snapshot) -> ServiceEligibilityStudy`.

**Acceptance/reference.** The existing hand-checkable relay case loses capacity under one synthetic reservation and recovers when it is removed. A receiver outage at arrival must reject a transmit allocation even if the sender calendar is open. Unknown/expired provider input must not become continuous service. Independent replay uses the exact snapshot hash, and a requirement-to-field trace identifies which LNIS concerns are modeled, out of scope, or unverified.

**Failure modes/gate.** Treating an interoperability specification as a live network; assuming public Queqiao access; claiming unbooked DSN time; stale calendars; double-counted reservations; protocol overhead subtracted twice. Later offline network-study release after contract review; live booking is a separate explicitly authorized product.

## R09. Lunar ranging observability and DOP

**Research decision.** Study whether a declared set of actual or synthetic lunar-ranging sources provides solvable geometry under Moon/terrain occlusion and stated clocks. This is a separate PNT research question; DOP is dimensionless geometry, not achieved navigation accuracy. General linear estimation already exists in TATC. The lunar extension is a body-aware state/occlusion/measurement/clock adapter, not a new DOP formula. TATC evidence: T5.

**Mathematical core (proposed adapter).** Pseudorange `rho_i=|r_i(t_tx)-r_u(t_rx)|+c(delta t_u-delta t_i)+b_i+epsilon_i` in meters. State the transmit/receive relation and any measurement corrections. For one receiver clock expressed as a range bias, rows of the linearized matrix are `[u_ix,u_iy,u_iz,1]` up to a consistent sign. Unit-weight geometry gives `Q=(H^T H)^-1` and `PDOP=sqrt(Q_xx+Q_yy+Q_zz)` dimensionless. With measured range variance use `Cov=(H^T W H)^-1`, whose position block is in m², and name it covariance rather than dimensionless DOP. Additional uncalibrated system clocks add columns and unknowns. Singular values/rank, not source count alone, determine observability.

**Data/dependencies.** S9 establishes the PNT context; actual signal-in-space, source clock/calibration/error models, receiver sensitivity and ephemerides must be separately obtained. Current SOMA relay visibility is not ranging eligibility. Existing lunar frame/segment tests provide geometry; terrain, lunar body occultation and service gates apply before forming `H`. Earth GNSS catalog visibility alone does not prove a weak-signal lunar receiver can acquire it. No hardware performance dataset has been selected here.

**Proposed API.** `analyze_lunar_ranging_geometry(request, sources, clock_model, measurement_model) -> ObservabilityStudy`.

**Acceptance/reference.** Hand-derived symmetric line-of-sight sets verify the matrix result; coplanar/duplicate directions must flag rank deficiency even with four or more sources. Add a second clock family and verify the extra unknown. Transform a nonsingular geometry rigidly and verify PDOP invariance. Compare a body-independent matrix example against TATC's mathematical result; independently check lunar occultation separately. Only claim metric error after calibrating a justified measurement covariance against a primary reference dataset.

**Failure modes/gate.** Calling DOP meters or success probability; using a pseudoinverse to hide unobservable directions; ignoring clocks/light time; inserting a synthetic relay as a navigation beacon; replacing terrain clearance with elevation alone. Separate opt-in PNT track after dynamics/state and service metadata; not v0.1.1 baseline scope.

## R10. Structural shadowing and thermal/electrical coupling

**Research decision.** Test a specific lander/panel/battery design under a declared temperature model, including long darkness, heater demand and structures blocking sunlight. The physics is general to airless bodies; lunar regolith environment and the long illumination cycle set the application. SOMA explicitly reports temperature and self-shadowing as unmodeled. Adding a generic derating number would not close this gap. TATC evidence: T1/T2/T6.

**Mathematical core (proposed hierarchy).** First ray-trace a supplied lander mesh to get time-dependent exposed panel area in m². Then, for a declared lumped thermal network, `C_i dT_i/dt = Q_solar,i + Q_IR,i + Q_internal,i + sum_j G_ij(T_j-T_i) - epsilon_i sigma A_i(T_i^4-T_space^4)` in watts; `C_i` is J/K, `G_ij` W/K, `T` kelvin. A regolith boundary may require the 1D heat equation with depth-dependent properties, not one measured brightness temperature. Electrical generation uses the supplied `eta(T)` and battery capacity/power/heater model uses supplied temperature curves. Energy feasibility alone never proves survival.

**Data/dependencies.** S11 is a source of surface radiometry/derived environment constraints, not vehicle temperature. Need mesh scale/frames, material optical properties, thermal capacitances/conductances, view factors, subsurface properties, initial/boundary temperatures, heater controller and qualified battery/array curves, each with provenance/uncertainty. Those vehicle data are not currently available. Product label/SIS review must precede a Diviner comparison. Use source links/hashes and honor hardware-data licenses; do not copy another mission's thermal hardware.

**Proposed APIs.** `panel_structural_shadow(mesh, panel_geometry, sun_rays) -> ExposedAreaSeries`, followed in a separate gate by `study_thermal_electrical(scenario, vehicle_model, environment) -> ThermalStudy`. Neither is implemented; the latter needs a separately reviewed solver/replay contract.

**Acceptance/reference.** Begin with analytic box/cylinder shadow cases and resolution convergence. A single isolated gray node under constant heat must reproduce `T_eq=(Q/(epsilon sigma A)+T_space^4)^(1/4)` and conserve energy under time-step refinement. Compare a selected regolith model to Diviner at matched terrain footprint, season/local time and retrieval definition, then validate vehicle nodes against hardware thermal-vacuum/reference-model data. A surface-temperature match is insufficient vehicle validation. Only then test whether heater/battery coupling changes the communications schedule.

**Failure modes/gate.** Using a rendered Cesium shadow as a numerical input; missing small structures near panels; fitting a single derating to all temperatures; interpreting thermal radiometry as internal battery temperature; omitting terrain IR/view factors; claiming flight thermal survival. Future thermal research, explicitly outside v0.1.1 and current planner guarantees.

## Common reproducibility and completion rules

Every later experiment must archive exact source IDs/URLs/checksums, applicable notices, software revisions, units, time/frame/origin conventions, actual coverage and gaps, algorithm settings, hardware/service assumptions and the unchanged data task. Dates beyond available kernels fail; missing data stays unknown. Separate numerical convergence from source accuracy and independent reference agreement. Where two computations share JPL ephemerides or the same CK/DEM, state what implementation choice was independently checked and what upstream data was shared.

All delivery extensions must preserve unique-byte conservation, causal store-and-forward, finite storage, both-end terminal occupancy, source/arrival timing, energy through waiting periods, deadline and solver-status distinctions. Existing replay remains a required gate, extended independently when the modeled physics changes. A geometry-only study cannot inherit a delivery-feasibility label. Proposed combined workflows and thresholds above are SOMA engineering adaptations, not published end-to-end validation.

This roadmap was checked for source-path existence, baseline capability consistency, explicit units and release separation. JSON parsing, the ten unique ranks/IDs, source/dependency references, local Markdown link targets, code fences and whitespace passed. All 139 stable and 141 main Python file hashes matched the accompanying `tatc-source-manifest.json`; the bounded absence search returned zero matches in each revision. These snapshot directories do not contain Git metadata, so their identity was checked against the source manifest rather than inferred from `git rev-parse`.

Acceptance checks listed under each milestone are future work and have not been run by this documentation task. The companion JSON is a navigation/priority index, not a new scenario or result schema.
