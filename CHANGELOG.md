# Changelog

## 0.1.2 - 2026-12-19

- Bound revisit gaps through the access search's boundary brackets. `compute_revisit_statistics` accepts `boundary_tolerance_seconds` and returns `internal_gaps_seconds_bounds` and `mean_revisit_seconds_bounds`.
- Import the access, revisit and coincidence functions without NumPy. Track functions load on first use.
- Accept any finite value that converts to a float from a state history's UTC-to-TDB converter.
- Keep the SPICE kernel pool consistent when a spacecraft SPK sits under a different data root, or when a track loads the same source twice. A second, different source for a loaded spacecraft now fails before it is loaded.

## 0.1.1

- Sample Moon-centered orbit tracks and radial ground tracks from a checked SPICE kernel set or a bounded state history.
- Transform positions and velocities together. Evaluate imported state histories with cubic Hermite interpolation.
- Generate equal-area lunar cells and Fibonacci target points.
- Find access intervals, quantify revisit and coverage gaps, and intersect same-target observations.
- Look up Python calls by module, parameters and returned fields in the function reference.

## 0.1.0 - 2026-11-25

First packaged release of `soma-lunar` (Python import `soma`).

- Standalone scenario validation with explicit units, times, frames, finite
  resources, versioned JSON schemas, and canonical scenario hashes.
- Matched DE421/SPICE geometry, numerical LOLA terrain access, terrain horizons,
  finite-range visibility, sampled solar-disk visibility, and electrical power
  calculations under declared assumptions.
- Bounded direct-to-Earth and single-lunar-relay delivery planning with
  contact capacity, causal forwarding, storage, terminal conflicts, propagation
  delay, and lander battery constraints.
- Independent schedule replay and auditable JSON, CSV, CZML, Markdown, and ZIP
  exports with scientific status separate from solver status.
- Command-line workflows and a local process-isolated planning service.
- A web workbench for reference-sphere geometry and bounded terrain-backed
  delivery, with Python-calculated states and downloadable run packages.
- Synthetic direct/relay examples and a recorded 16 MiB south-polar date
  comparison, with assumptions, provenance, and reproduction instructions.

Terrain-backed planning is limited to its declared region, dates, and sampling.
Rates, service, hardware, and synthetic relay trajectories are assumptions.
Earth-orbit routing and general constellation optimization are not implemented.
This release is a planning model, not an operational mission prediction.
