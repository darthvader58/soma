# Real NASA data checks for the 0.1.1 design

This report supports the design audit; it does not announce a new public function or release. The calculations use the existing NASA LRO trajectory and matched DE421 kernels, with no fabricated orbit or instrument attitude.

## Source identity and scope

The [NASA PDS/NAIF label](https://naif.jpl.nasa.gov/pub/naif/pds/data/lro-l-spice-6-v1.0/lrosp_1000/data/spk/lrorg_2026074_2026166_v01.lbl), inspected November 25, 2026, identifies the file as a merged Regular Definitive LRO spacecraft trajectory, produced by NASA GSFC's Flight Dynamics Facility. It covers March 15 through June 15, 2026. Its creation time is September 3, 2026. This is an archived reconstructed trajectory, not a live spacecraft position feed or a relay service allocation.

The binary SHA-256 is `5e17414e03c794e9dc29e4f4fde64d1d2d9fd106d87f26404188888495de28b1`, as recorded in `data/research-lro.manifest.json`. The script verifies the complete file size, hash and actual SPK coverage before use. It also verifies the selected LSK, DE421 planetary ephemeris, lunar frame kernel and binary lunar orientation kernel against `data/de421-phase2.manifest.json`. It creates an effective manifest for the requested April interval; it does not rewrite the historical demonstration's manifest or pretend its November coverage includes April.

The calculation uses Moon origin, `MOON_ME_DE421` orientation, same-epoch geometric `NONE` states, meters and meters per TDB second. UTC labels come through the pinned leap-second kernel. The declared reference sphere has radius 1,737,400 m. That reference sphere is a shape assumption, not a sampled LOLA elevation surface.

## Independent and consistency checks

The script reads type-13 state and epoch arrays through jplephem's DAF reader. It interprets the native record layout using [NAIF's SPK specification](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/spk.html#Type%2013:%20Hermite%20Interpolation%20---%20Unequal%20Time%20Steps). Position and velocity in the native records are kilometers and kilometers per second; epochs are seconds past J2000 TDB. The selected segment stores six-state interpolation windows, corresponding to degree-11 Hermite polynomials.

At an interior epoch, the reference independently solves normalized polynomial value and derivative constraints. It does not call CSPICE to interpolate that reference. Five native knots and the interior reference are then compared with CSPICE. This checks separate reader/interpolation implementations against the same source data; it does not independently validate NASA's orbit determination.

The additional checks transform a complete state with `sxform`, compare it with a directly queried fixed-frame state, translate both position and velocity between Earth and Moon origins, and compare rotating-frame velocity with central differences at 1, 0.5 and 0.25 TDB seconds. Same-library frame and origin comparisons are consistency checks. The finite difference is a separate numerical derivative check. Neither establishes physical ephemeris uncertainty. The transformation rule is documented in [NAIF's state-transform reference](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/sxform_c.html).

| Check | Measured residual | Acceptance threshold |
| --- | ---: | ---: |
| Native LRO records versus CSPICE, maximum position | 8.714 micrometers | 0.01 m |
| Native LRO records versus CSPICE, maximum velocity | 5.740e-9 m/s | 1e-5 m/s |
| Independent interior Hermite position | 1.137e-10 m | 0.01 m |
| Independent interior Hermite velocity | 5.052e-12 m/s | 1e-5 m/s |
| Complete state-transform velocity, maximum | 2.785e-13 m/s | 1e-6 m/s |
| Origin-translation position, maximum | 3.486e-8 m | 0.01 m |
| Spherical subpoint coordinate round trip, maximum | 1.165e-9 m | 1e-6 m |
| Central-difference velocity at 0.25 s, maximum | 4.187e-5 m/s | 0.002 m/s for at least one tested step at every epoch |

Small residuals establish implementation agreement for these checks. They are not micrometer orbit-accuracy claims. The stored JSON includes each residual, numerical threshold, reader version, source manifest and limitation. `--check` recomputes every comparison and recursively checks the complete stored report, including interpolation, residuals, statuses and provenance. Metadata and TDB epochs must match exactly; other floating values allow relative `1e-10` or absolute `1e-8` in their recorded unit. These artifact-comparison tolerances are separate from the numerical acceptance thresholds above.

## Ground-track design example

The radial subpoint is `R * r / |r|`; its height is `|r| - R`. It is independent of any camera field of view. The source position is evaluated in the matched Moon-fixed frame before converting to planetocentric latitude and east-positive longitude.

| Epoch, UTC | Latitude, degrees | East longitude, degrees | Height above reference sphere, km |
| --- | ---: | ---: | ---: |
| 2026-04-01 00:00:00 | 10.445085 | -130.255005 | 108.813015 |
| 2026-04-01 06:00:00 | -17.557218 | -130.341190 | 117.810484 |
| 2026-04-01 12:00:00 | -45.278586 | -129.246491 | 119.673408 |
| 2026-04-01 18:00:00 | -72.569620 | -118.435825 | 113.608265 |
| 2026-04-02 00:00:00 | -76.328918 | 10.683563 | 101.272923 |

These five samples are numerical spot checks, not a resolved daily ground track or a coverage product. A track implementation needs finer sampling, explicit dateline segmentation and coverage-gap handling. Surface solar incidence, emission and phase angles are also calculated in the JSON against the sphere normal. They do not evaluate terrain shadow, physical facet slope or a real LRO instrument's pointing.

Across these epochs, rotating only inertial velocity with the position matrix would differ from the correct fixed-frame derivative by 1.154 to 4.833 m/s. This demonstrates the importance of the `dR/dt * r` term. It does not identify such a defect in SOMA's existing research endpoint, which already asks SPICE for the complete fixed-frame state. The missing library surface is a consistent public state/history/transform interface: `SpiceGeometry.state()` and `StateHistory.state()` currently return position records, while the research study has a separate six-dimensional record.

## Reproduce

Install the existing analysis and independent-verification dependencies in a source checkout. Acquire the exact sources listed by the existing manifests; do not substitute a different LRO file or frame kernel without changing the experiment and its provenance.

```bash
python -m pip install -e ".[analysis,verification]"
python soma/docs/research/v0.1.1/real_spice_reference.py --data-root api/_data --check
```

To generate a separate current-machine result, preserve the archived evidence:

```bash
python soma/docs/research/v0.1.1/real_spice_reference.py --data-root api/_data --output /tmp/soma-lro-reference.json
```

The JSON is `real-spice-reference.json` beside this report. The script has no network fetch, no rendering dependency and no product API side effect. Missing data, wrong source hashes or unsupported native segment semantics fail explicitly.

## Remaining evidence needed

A true instrument footprint needs time-matched instrument geometry and attitude, including appropriate IK, FK, CK and spacecraft-clock conversion. An LRO center-of-mass SPK alone cannot supply them. Terrain-aware footprints need numerical shape intersections, frame registration, count/quality masks and convergence checks. A new arbitrary SPK/OEM importer needs its own tested metadata, segment-priority, unit, epoch, gap and interpolation contracts. None of those features is established by this reference calculation.
