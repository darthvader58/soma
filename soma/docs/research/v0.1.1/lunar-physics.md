# Lunar analysis design and worked calculations for 0.1.1

This is a design and calculation record, prepared on 25 November 2026. It does
not add production science functions, change the released version, or claim a
validated new mission-analysis capability. The baseline is SOMA `v0.1.0`,
commit `8418d027e30ce1b670a33d828e4fcecc1f18873f`. The calculations below are
**synthetic geometry arithmetic**, unless a source is explicitly identified as
an official dataset. A reproducible arithmetic check can justify an algorithmic
design; it cannot establish a real spacecraft's coverage, pointing, service, or
delivery performance.

The controlling project requirements are [foundation](../../../../plan/01-Lunar-TATC-and-Analysis-Foundation.md),
[communications](../../../../plan/03-Communications-Relays-and-Scheduling.md),
[illumination](../../../../plan/04-Sunlight-Power-and-Site-Comparison.md),
[delivery](../../../../plan/05-Python-Library-and-Application-Delivery.md), and
[source register](../../../../plan/06-Research-and-Source-Register.md).
The frozen scenario, contact, allocation, result, and
study contracts remain unchanged.

## What is worth adapting from TATC

The inspected upstream main revision is
`4316e90b7375ad8c135d1254be1fb5816b3eda78`; the stable comparison tag is
`v3.7.0`, `69e5a04bce26e5bd31d9c286f884e0bbbc3373db`.
This document's source-level observations refer to main. The companion capability
inventory is responsible for the release-by-release audit. Main's
[`generation/points.py`](https://github.com/code-lab-org/tatc/blob/4316e90b7375ad8c135d1254be1fb5816b3eda78/src/tatc/generation/points.py),
[`analysis/coverage_metrics.py`](https://github.com/code-lab-org/tatc/blob/4316e90b7375ad8c135d1254be1fb5816b3eda78/src/tatc/analysis/coverage_metrics.py),
[`utils/observation.py`](https://github.com/code-lab-org/tatc/blob/4316e90b7375ad8c135d1254be1fb5816b3eda78/src/tatc/utils/observation.py), and
[`analysis/latency_sampling.py`](https://github.com/code-lab-org/tatc/blob/4316e90b7375ad8c135d1254be1fb5816b3eda78/src/tatc/analysis/latency_sampling.py)
offer useful problem decompositions: target generation, footprint geometry,
access aggregation, and downlink/latency analysis. Their Earth-specific geometry
must be replaced through explicit body/surface/state inputs. Global replacement
of Earth constants would corrupt Earth-station and upstream Earth behavior.

The useful next design units are:

| Candidate | Required scientific distinction | Evidence in this record |
| --- | --- | --- |
| Complete state transforms | Origin translation, axes rotation, velocity derivative | Explicit equations and independent position finite differences |
| Reference-sphere subpoints/tracks | Radial intercept versus terrain or ellipsoid intercept | Cardinal, pole, seam, and zero-vector cases for two radii |
| Static body grids/regions | Angular spacing versus surface-area weighting | Global area closure, polar cap, seam-split rectangle |
| Sensor reference-sphere footprints | FOV, pointing, limb clipping, nearest forward intercept | Quadratic ray versus triangle solution and boundary-ray checks |
| Swath/angle helpers | Surface arc versus chord, full versus half angles | Forward geometry and separate inverse triangle relation |
| Coverage/revisit statistics | Union, internal gaps, censored ends, unknown intervals | Exact half-open interval example and independent integer-cell oracle |
| Station access and delivery metrics | Geometric access, usable contact, final-byte arrival | Two-endpoint station geometry and delayed receiver-service example |

These are candidates for bounded library design after review. They are not a
promise that all belong in one patch or that a general constellation optimizer
is now in scope. Existing SOMA sampled SPICE research states and terrain-backed
delivery calculations remain separate from these proposed reusable analyses.

## Constants and reproducibility

The offline runner is [compute_lunar_benchmarks.py](compute_lunar_benchmarks.py).
Its generated reference is [lunar-benchmarks.json](lunar-benchmarks.json).
It requires only the Python standard library, makes no network calls, loads no
kernels, and calls no production SOMA or TATC functions.

```sh
python3 soma/docs/research/v0.1.1/compute_lunar_benchmarks.py --check
python3 soma/docs/research/v0.1.1/compute_lunar_benchmarks.py --output /private/tmp/lunar-benchmarks.json
```

`--check` reruns the internal independent-method checks and compares the saved
JSON recursively. Strings, classifications, integers, and array shapes must
match; floating comparisons allow absolute `1e-9` in the recorded unit or
relative `1e-12`. Algorithm-specific tolerances below are additional gates.
All elapsed times are SI seconds with no absolute UTC epoch. Length is km,
velocity km/s, area km², GM km³/s², and angles degrees unless labeled radians.
Conversion to the package's meter-based records must be explicit: length and
velocity multiply by 1000; GM multiplies by `10^9`.

| Quantity | Value | Primary provenance and use |
| --- | ---: | --- |
| Lunar reference-sphere radius | 1737.4 km | `BODY301_RADII`, [NAIF pck00011.tpc](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00011.tpc); all three axes equal |
| Earth comparison-sphere radius | 6378.1366 km | First `BODY399_RADII` axis in the same PCK; deliberately use a sphere to compare arithmetic |
| Lunar GM | 4902.8001184575496 km³/s² | `BODY301_GM`, [NAIF gm_de440.tpc](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/gm_de440.tpc) |
| Earth GM | 398600.43550702266 km³/s² | `BODY399_GM`, same GM kernel |

The Earth comparison sphere is **not WGS84** and is not a model for actual
station geodetic coordinates. The GM file explicitly identifies DE440 values
for Earth and Moon. These GMs are used only in synthetic two-body arithmetic;
no DE440 orientation is mixed into DE421 terrain or LRO states. A production
force model must choose a mutually documented gravity, origin, orientation,
ephemeris, and reference-radius convention. Stated constant digits reproduce a
source; they do not imply that every computed result has that physical accuracy.

## 1. Full six-dimensional state and origin transformation

Let `A` be common axes, `O` the input origin, `C` the desired origin, and `B`
the output axes. Use geometric states at the **same epoch and time scale**:

```text
q_A = r_(T/O)^A - r_(C/O)^A
w_A = v_(T/O)^A - v_(C/O)^A
r_(T/C)^B = R_(B<-A)(t) q_A
v_(T/C)^B = R_(B<-A)(t) w_A + dR_(B<-A)/dt q_A

X_(B<-A) = [ R     0 ]
           [ Rdot  R ]
```

This is an affine state conversion: subtract the center's full state, then
apply the 6×6 orientation matrix. A 6×6 orientation transformation alone does
not translate Earth-centered coordinates to Moon-centered coordinates.
For a frame rotating with angular velocity `omega_B` relative to inertial
`A`, `Rdot q_A = -omega_B × r_B`.
[NAIF's state-transform reference](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/sxform_c.html)
and [SpiceyPy frame documentation](https://spiceypy.readthedocs.io/en/main/frames.html)
distinguish state transformations from 3×3 position rotations. Metadata must
retain target, origin, axes realization, epoch, time scale, position unit,
velocity unit, and correction convention.

The worked synthetic state deliberately rotates at `0.002 rad/s`, **not a lunar
rotation rate**. At `t=0`, after origin subtraction, `q=[90,18,6] km` and
`w=[1.6,-3.2,0.4] km/s`. Rotation is identity at this instant but its derivative
is nonzero. The correct output velocity is `[1.636,-3.38,0.4] km/s`; rotating
velocity alone misses `0.1835647025 km/s`. At `t=123 s`, central differences of
the independently evaluated transformed position agree with the velocity to
`7.30e-8 km/s` for a `0.1 s` half-step and `7.23e-10 km/s` for `0.01 s`.
The finer residual must be below `1e-8 km/s` and improve by a factor above 30.
This checks the derivative and translation signs; it does not validate actual
Moon orientation kernels.

For spacecraft trajectories, use same-epoch `NONE` geometric states for this
conversion. Apparent reception directions involve an emission epoch; transmit
aiming involves a future receiver epoch. Those are different quantities.
NAIF distinguishes `NONE`, reception `LT/CN` with optional `+S`, and
transmission `XLT/XCN` with optional `+S` in its
[aberration reference](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/abcorr.html).
Do not label a light-time-corrected apparent vector as a same-epoch orbital
trajectory. Noninertial apparent transformations also require their documented
frame epoch and light-time derivative; the simple same-epoch equation is not
a substitute for that treatment.

## 2. Subsatellite point and Moon-fixed ground track

For a nonzero Moon-fixed Cartesian position `r`, define `u=r/|r|`. On a
reference sphere:

```text
r_sub = R u
latitude = atan2(z, hypot(x,y))
longitude = wrap_[-pi,pi)(atan2(y,x))
height_above_reference_sphere = |r|-R
v_sub = (R/|r|) (I-u u^T) v_fixed
```

The last equation is the derivative of the radial subpoint; use rotating-frame
velocity. Inertial speed or `R/r` times inertial speed is insufficient for a
Moon-fixed ground speed. A track should carry sampled epoch, geographic
position, reference surface, and provenance, with no extrapolation outside
valid ephemeris coverage. It needs a documented interpolation and seam-splitting
policy. A jump from `179°` to `-179°` has a short central arc of `2°`, not
`358°`; its lunar reference-sphere length is `60.6467 km`.

At a geographic pole, longitude is not determined by the Cartesian position.
Retain a declared reference meridian for a canonical coordinate and local
east/north basis. The benchmark uses `35°E` at both poles, checks all cardinal
axes including the `-180°` seam, and rejects a zero vector. A reference-sphere
radial intercept is not a topographic surface intercept, a closest point on an
ellipsoid, or an actual instrument boresight intercept. The sphere normal `u`
is not the normal of a DEM facet. Slope magnitude alone also does not determine
the facet normal: its aspect and coordinate basis are required.

The runner also compares the analytic projected velocity with finite differences
of independently projected linear Cartesian positions at `0.1 s` and `0.01 s`
half-steps for both bodies; the finer residual must be below `1e-8 km/s`.
For arbitrary point separation, use `atan2(|u1 cross u2|, u1.u2)` rather than
subtracting geographic longitudes. The seam case is checked with Cartesian
unit vectors, and an antipodal pair returns `pi` without an `acos` domain error.

## 3. Static grids, area weights, and region boundaries

A body-fixed grid requires no orbit propagation. For a sphere, the area element
is `dA=R² cos(phi) dphi dlambda`. A latitude-longitude cell with meridian
boundaries and constant-latitude boundaries has exact area:

```text
A_cell = R² (lambda_e-lambda_w) (sin(phi_n)-sin(phi_s))
```

This formula defines small-circle latitude edges, not a polygon with every edge
interpreted as a great-circle arc. A regular angular grid is not equal-area.
For four `45°` latitude bands and eight `45°` longitude columns, the cell area
next to the equator is `1+sqrt(2)=2.4142135624` times that of a polar-band cell.
Unweighted averages over these cells overrepresent polar surface area.

Set `z_j=sin(phi_j)=-1+2j/N_lat` and uniform longitude intervals to obtain
equal-area cells. For `N_lat=4, N_lon=8`, latitude edges are
`[-90,-30,0,30,90]°`; each cell has `4 pi R²/32` area. Representative sample
latitudes can use the midpoint in `sin(phi)`, but those samples are quadrature
points, not measured terrain elevations or guaranteed polygon centroids.
Fibonacci point sets are another possible sampling scheme; assigning equal
quadrature weights to them does not prove every corresponding Voronoi cell has
exactly equal area.

The 32 lunar cells sum to `37,932,328.09938046 km²`, and each equal-area cell
has `1,185,385.25310564 km²`. The Earth comparison sphere sums to
`511,207,829.27578634 km²`; it is intentionally different from an Earth
ellipsoid. Global closure is checked against `4 pi R²`, while the north cap
from `60°` to `90°` is separately checked using `2 pi R h`.

An eastward region from `170°E` to `170°W`, with latitudes `-10°` to `10°`,
has longitude width `20°`. Split it at the seam into `[170,180]` and
`[-180,-170]` for planar export. Lunar area is `365,937.75828453 km²`.
`min/max` of wrapped longitude cannot describe this region correctly. Equal
west/east longitudes are ambiguous between empty and full longitude coverage;
a future region contract must make that choice explicit rather than infer it
from modulo arithmetic. Polar caps require explicit pole containment. Arbitrary
polygon holes, large/complementary regions, great-circle versus constant-latitude
edges, clipping, and exact intersection weights require separately reviewed
spherical geometry; the runner covers rectangles and caps only.

Area-weighted coverage over a region is `sum(A_i f_i)/sum(A_i)`, using actual
intersection area for boundary cells. Missing terrain or missing event coverage
must not contribute a measured zero. Report lower/upper area-weighted bounds
from known coverage and unknown area/time support, and name the denominator.

## 4. Sensor footprints from ray-sphere intersection

Given external spacecraft position `p`, unit ray direction `d`, and sphere
radius `R`, solve for a **forward** intercept:

```text
|p+s d|²=R²
b=p.d, c=p.p-R², D=b²-c
s_near=-b-sqrt(D)
s_far =-b+sqrt(D)
```

Require a nonnegative discriminant and the nearest nonnegative root. A line
intersection behind the spacecraft is not a ray intersection. For an external
observer looking inward, the benchmark computes the stable near root as
`c/(-b+sqrt(D))` to avoid subtracting nearly equal numbers at low altitude.
Its numerical tangent band is `|D| <= 1e-13 |p|²` in km². Within that band it
sets `sqrt(D)=0` and labels the intercept `numerical_tangent`. This is a stated
floating-point classification convention, **not a terrain clearance or
instrument-accuracy allowance**. The exact horizon cannot support a claimed
usable communications channel. Unknown terrain remains unknown.

For a circular cone pointed at nadir, altitude `h`, orbital radius `r=R+h`, and
half FOV `theta`, all edge rays hit only up to the limb:

```text
theta_horizon = asin(R/r)
psi_horizon = acos(R/r)
psi = asin((r/R) sin(theta))-theta       [near intercept branch]
swath_surface_arc = 2 R psi
theta = atan2(R sin(psi), r-R cos(psi))  [inverse triangle relation]
```

`psi` is the central half-angle at the body center; `theta` is the look
half-angle at the spacecraft. Swath here is the full cross-track surface arc,
not its chord, cone diameter in space, or slant range. Flat-plane
`2 h tan(theta)` is a limited small-footprint approximation. The exact relations
must reject unsupported branches or explicitly return a limb-clipped footprint;
silently clamping an inverse sine can turn a missing intercept into a result.

At `h=50 km` and full nadir FOV `60°`, the independent ray and planar-triangle
methods give:

| Comparison surface | Central half-angle | Full surface swath | Edge slant range | Limb look half-angle |
| --- | ---: | ---: | ---: | ---: |
| Lunar reference sphere | 0.9566448415° | 58.0173535197 km | 58.0146579112 km | 76.4159464116° |
| Earth comparison sphere | 0.2596618961° | 57.8108564706 km | 57.8106585783 km | 82.8490787994° |

Checks include a nadir range of exactly `50 km`, analytic tangent distance
`sqrt(r²-R²)`, a ray `1e-5 rad` beyond the limb with no intercept, and an
outward ray whose line intersections are behind the observer. Ray-derived
central angle must agree with the independent triangle result to `1e-10 rad`
absolute or `1e-12` relative; tangent slant distance uses `1e-7 km` absolute.

For an off-nadir circular cone with boresight offset `beta` and half-angle
`alpha`, `beta+alpha < theta_horizon` guarantees all cone rays hit;
`beta-alpha > theta_horizon` means the cone misses the body, for the external
spherical geometry considered here. Intermediate cases are limb-clipped.
For each body, the runner checks inward, partial-limb, and wholly missing cones
against 72 independently formed boundary rays. These samples support the
analytic criteria; they are not a general polygon approximation convergence
study. When the entire apparent disk fits inside the FOV, boundary rays can all
miss while the FOV interior sees the disk. A production footprint algorithm
must account for the FOV interior and limb arcs as well as edge intercepts.

A polygon footprint for an actual sensor additionally requires a boresight,
shape and boundary definition, instrument and spacecraft axes, exposure time,
attitude, and possibly slew/gimbal history. Nadir pointing is a synthetic policy
unless operational attitude establishes it. Rolling exposure, pushbroom lines,
terrain occlusion, self-occlusion, resolution, incidence/emission quality limits,
and surface illumination are separate gates. A sphere footprint is not a usable
image, communication contact, terrain viewshed, or calibrated ground resolution.

## 5. Synthetic two-body orbit quantities

For a massless test particle in a central point-mass field, semimajor axis `a`
and gravitational parameter `mu` give:

```text
n=sqrt(mu/a³)             [rad/s]
T=2 pi sqrt(a³/mu)        [s]
v_circular=sqrt(mu/a)     [km/s]
r_ddot=-mu r/|r|³
```

At synthetic circular altitude `50 km`, the lunar values above give
`T=6780.94785656 s` and `v=1.65619403889 km/s`. The Earth comparison gives
`T=5129.07003932 s` and `v=7.87456071530 km/s`. The Earth case at this altitude
deliberately omits atmosphere and is only an arithmetic comparison.

As an independent numerical cross-check, the runner integrates Cartesian
central-force acceleration with RK4 for one analytic period. At 1024 and 2048
steps, lunar position closure errors are `3.776e-7 km` and `2.316e-8 km`;
Earth comparison errors are `1.358e-6 km` and `8.313e-8 km`. The finer result
must close within `1e-6 km` and improve by a factor above eight. This tests
the implementation of the two-body equations; it does not validate those
equations as a lunar mission force model or certify an orbit's stability.

Moon gravity is not adequately represented for general long-term prediction
by copying Earth's J2-only secular rates. A future propagated lunar state
provider needs a declared gravity model/degree/order, coefficient normalization,
reference radius, GM and frame, third-body Earth/Sun forces, applicable radiation
pressure and maneuver inputs, numerical tolerances, and validation against a
reconstructed trajectory for its intended arc. GRAIL supplies official gravity
products; its availability does not select or validate a SOMA force model.
Earth SSO, repeat-ground-track recipes, TLE/SGP4, and Earth rotation formulas
must not be relabeled as lunar. A two-body ellipse is not an operational frozen
orbit or an Earth-Moon libration orbit.

## 6. Interval unions, revisit, longest gaps, and unknowns

Define a bounded window `[t0,t1)` and per-target coverage intervals. First clip
to the window, discard zero-duration events, then union overlaps, containment,
and touching boundaries. Preserve contributor/provenance records separately.
Coverage duration is the measure of the union, not the sum of all observations.

For known disjoint union intervals `[a_i,b_i)`, an internal end-to-start revisit
is `a_(i+1)-b_i`. This must be named explicitly: start-to-start intervals and
midpoint spacing are different statistics. There is no internal revisit for
zero or one union interval, so its mean is null. The boundary gaps
`a_1-t0` and `t1-b_last` are censored by the study window; their full duration
outside the window is unknown. Report them separately. Longest uncovered gap
**within the window** includes these truncated boundary gaps. It is not a
guaranteed mission-long maximum or a periodic-repeat statistic.

The runner's `[0,100) s` example has raw intervals
`[10,20),[15,30),[30,35),[60,70),[62,65)` and an empty `[25,25)`.
Their union is `[10,35),[60,70)`: total coverage `35 s`, one internal revisit
`25 s`, left boundary gap `10 s`, and right boundary gap `30 s`. A separate
set of occupied integer-second cells verifies union duration without reusing
the union algorithm. Additional checks cover clipping at both ends, no events,
and full-window coverage.

Let `C` be known covered times and `U` times whose coverage is unknown. Known
noncoverage lies outside `C union U`; `U` is not a known event interval.
With `L=t1-t0`:

```text
covered_fraction_lower = measure(C)/L
covered_fraction_upper = measure(C union U)/L
longest_gap_lower = maximum_component_duration(window minus (C union U))
longest_gap_upper = maximum_component_duration(window minus C)
```

Adding coverage cannot enlarge a gap, so the two extremal assignments of all
unknown times provide valid bounds. If `U=[40,55) union [80,90)`, this example
has fraction bounds `[0.35,0.60]` and within-window longest-gap bounds
`[10,30] s`. The nominal gap `[35,60)` contains unknown times and cannot be
reported as a measured `25 s` revisit. Unknown intervals can change event
count and which events are consecutive; a single mean-revisit bound generally
needs a more explicit event model. In an all-unknown window, fraction is
`[0,1]`, longest within-window gap is `[0,L]`, and mean revisit stays unknown.

Sampled signs alone do not establish exact event intervals. The synthetic
margin `g(t)=1-(t-5)²` is positive from `4` to `6 s`; samples at `0` and
`10 s` are both negative and miss the entire event. One-second sampling finds
the event and bracketed refinement recovers the analytic roots within `1e-9 s`.
The grazing function `-(t-5)²` touches zero but creates no positive-duration
access. Root tolerance only controls an already discovered boundary; it does
not bound missed events. Production event searches need step-refinement
evidence and an explicit minimum event duration or justified regularity/rate
bounds. Convergence of two sample grids is evidence, not proof that no still
shorter event exists. Discontinuous service intervals and data gaps require
explicit segmentation rather than smooth-root assumptions.

## 7. Specific Earth-station access versus delivery latency

For a station with Earth-fixed geodetic coordinates, first use its declared
Earth ellipsoid to form its location and local normal. Convert the full station
state into common geometry with Earth orientation and Earth-to-Moon translation.
At each endpoint, elevation follows from its local basis and endpoint-to-endpoint
direction. Check lunar terrain/body clearance and Earth station elevation,
Earth/Moon occultation where relevant, and endpoint times. A view of part of
Earth's disk does not identify which ground station is visible.

The runner constructs a synthetic Earth center `384400 km` away at lunar local
elevation `-0.5°`. The Earth comparison sphere has angular radius about `0.951°`,
so part of its disk is above the horizontal. A station on the center-facing
surface is below the lunar horizontal; a station in the upper front quadrant
passes both endpoints' zero-degree spherical horizon tests; a far-side station
fails. These positions are schematic, have no date, and do not model real
stations or service. Actual ground links require the actual station coordinates
and the configured elevation mask. The
[NASA polar product](https://pgda.gsfc.nasa.gov/products/69) explicitly warns
that its any-part-of-disk Earth-visibility definition can be optimistic for
station-specific communications.

Native contacts retain source-transmit time. For constant one-way delay `tau`,
receiver service `[a,b)` maps to eligible source times `[a-tau,b-tau)`, then
intersects the geometric source window. For time-varying delay, solve
`t_arr=t_tx+tau(t_tx)` with a documented correction model; verify monotonicity
and map both boundaries, endpoint occupancy, and energy in the correct timeline.
Capacity is the integral of net payload bits/s over **source transmit time**.
Do not apply a receiver-time interval length to a source-time rate without
the appropriate transformation.

In the synthetic example, geometric source access is `[0,20) s`, receiver
service `[11,21) s`, and assumed delay `2 s`. Eligible source transmission is
`[9,19) s`. A `1,000,000 byte` payload at assumed net `1,000,000 bit/s`
transmits during `[9,17) s` and occupies the receiver during `[11,19) s`.
First-bit arrival at `11 s` meets an `18 s` deadline, but final-byte availability
at `19 s` fails. Data-ready-to-final-byte latency is `19 s`, including waiting,
radiation duration, and propagation. An access start or midpoint statistic is
not this finite-volume delivery latency. Store-and-forward also adds causal
buffer availability, finite capacity, processing delay, service, conflicts,
and energy. Geometry does not close a link; an assumed-rate calculation stays
an assumed-rate calculation. These conventions follow the controlling
[communications plan](../../../../plan/03-Communications-Relays-and-Scheduling.md)
and [CCSDS contact-plan concepts](https://ccsds.org/Pubs/734x3b1.pdf), without
claiming SABR compliance.

## Official data required before a production capability claim

| Proposed calculation | Official source already usable or to acquire | Required checks and present limitation |
| --- | --- | --- |
| Real spacecraft state and subpoint | NASA GSFC reconstructed LRO [SPK](https://naif.jpl.nasa.gov/pub/naif/pds/data/lro-l-spice-6-v1.0/lrosp_1000/data/spk/lrorg_2026074_2026166_v01.bsp), [product label](https://naif.jpl.nasa.gov/pub/naif/pds/data/lro-l-spice-6-v1.0/lrosp_1000/data/spk/lrorg_2026074_2026166_v01.lbl); existing `data/research-lro.manifest.json` | Verify target `-85`, center, axes, actual coverage/segment gaps, reconstruction provenance, file hash; archived trajectory does not provide relay service |
| Moon-fixed geometry over LOLA | Existing DE421 planetary SPK, `moon_080317.tf`, matching lunar binary PCK and LSK; [NAIF lunar frame notes](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/fk/satellites/aareadme.txt) | Frame realization and actual coverage must match DEM; do not silently replace `MOON_ME_DE421` with `IAU_MOON` or a generic alias |
| Measured terrain support | NASA PGDA [south-pole LOLA mosaic](https://pgda.gsfc.nasa.gov/products/81), elevation, count and slope products | Preserve 5 m pixel scale, DE421 mean-Earth frame, polar projection and pixel registration, interpolated fill, count mask, bounds, parent and extract hashes; a slope map alone is not a three-component normal |
| Actual instrument footprint | Matching LRO instrument IK/FK, spacecraft/instrument CK, SCLK and SPK from the [NASA NAIF/PDS LRO archive](https://naif.jpl.nasa.gov/pub/naif/pds/data/lro-l-spice-6-v1.0/lrosp_1000/) | CK/clock coverage, aberration and exposure conventions, boresight/FOV definition, attitude interpolation and gaps; this record has not downloaded, decoded, or cross-validated a complete instrument set |
| Perturbed long-term propagation | [NASA PDS GRAIL mission gravity products](https://pds-geosciences.wustl.edu/missions/grail/default.htm) | Select exact model and labels, normalization, degree/order, GM/radius, tide and frame conventions, uncertainty and arc validation; no GRAIL propagation implemented here |
| Real Earth-station access | Documented geodetic station location, Earth orientation kernel valid on the requested dates, station mask and operator service profile | Correct terrestrial ellipsoid and Earth-to-Moon state; NASA geographic locations supply no antenna reservation or hardware compatibility |
| OEM/state-history interchange | [CCSDS Orbit Data Messages](https://ccsds.org/Pubs/502x0b3e1.pdf) and actual operator ephemeris | Validate center, frame realization, time system, units, coverage, sample ordering, interpolation algorithm/degree, gaps and maneuvers; current documented JSON history is not an OEM parser |

The official LRO SPK is already identified locally with SHA-256
`5e17414e03c794e9dc29e4f4fde64d1d2d9fd106d87f26404188888495de28b1` in the
existing manifest. This record does not reclassify LRO as a public relay or
infer a footprint from orbit alone. Actual SPICE reference calculations belong
in the separate dataset-backed evidence alongside this synthetic record:
[real_spice_reference.py](real_spice_reference.py) and
[real-spice-reference.json](real-spice-reference.json). That check uses the
official LRO binary, raw native type-13 records, a separately solved Hermite
interpolation window, and matched DE421 kernels. Direct SPICE transformation
comparisons are regressions using the same toolkit; raw-record/interpolation
comparisons supply a distinct implementation path. Agreement checks the parser
and calculation paths, not independent physical ephemeris accuracy. That record
also demonstrates actual rotating-frame velocity differences and radial
subpoints; it does not validate operational instrument footprints.

The existing research implementation already obtains full six-component SPICE
states internally. This proposal does not assert that it omits the rotation
derivative. `SpiceGeometry.state`'s public position-only record and frozen state
schema must remain compatible: any future public six-dimensional record needs
an explicitly versioned design and a new or deliberately extended method,
rather than silently adding fields to the existing closed schema.

For illumination and power, preserve the existing distinction between apparent
Sun direction, visible solar disk fraction, terrain/eclipsing masks, actual
panel normal, projected area, conversion/derating and battery response. As a
small geometric counterexample, a Sun at `10°` elevation gives horizontal
projection `sin(10°)=0.173648`; a normal tilted `20°` toward that Sun gives
`sin(30°)=0.5`. Neither follows from illuminated fraction alone, and neither
normal is a measured facet in this example. Terrain and Earth occultation masks
must be combined on the same disk, and separate panel/antenna heights remain
physical inputs. No temperature, reflected light, thermal survival, or success
probability is inferred.

## What the evidence validates, and what remains open

The runner validates arithmetic under declared synthetic assumptions through
different formulations: state-velocity versus position finite differences;
quadratic ray roots versus triangle geometry; central-force integration versus
analytic period; cell integration versus whole-sphere/cap identities; interval
union versus exhaustive occupied-cell counting. Fixed expected cardinal states,
manual contact timing and analytic event roots anchor the edge cases. Saved
JSON agreement is a regression check in addition to those cross-checks, not
independent validation by itself.

The runner does **not** independently validate SPICE kernels, ephemeris accuracy,
real terrain horizons, operational pointing, lunar perturbation dynamics,
actual instrument footprints, real station access, RF margin, a resource-feasible
schedule, arbitrary spherical polygons, or a global no-missed-event guarantee.
Those require the official data and matching numerical comparisons above.
The available NASA data narrow those gaps; they do not justify filling missing
attitude, calibration, service, or uncertainty information with favorable values.

Equations and constants have primary-source links; synthetic numerical examples
are labeled and the standard-library runner executes offline with a passing
`--check`. The real-data experiment is documented separately. These research
artifacts do not register production APIs, change scientific schemas or upgrade
the published library version.
