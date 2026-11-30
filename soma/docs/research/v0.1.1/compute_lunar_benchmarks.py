#!/usr/bin/env python3
"""Offline design calculations, not SOMA production APIs or mission results."""

import argparse
import json
import math
from pathlib import Path


PCK_URL = "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00011.tpc"
GM_URL = "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/gm_de440.tpc"
BODIES = {
    "moon_reference_sphere": {"radius_km": 1737.4, "gm_km3_s2": 4902.8001184575496},
    "earth_equatorial_comparison_sphere": {
        "radius_km": 6378.1366, "gm_km3_s2": 398600.43550702266,
    },
}


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def norm(a):
    return math.sqrt(dot(a, a))


def add(a, b):
    return [x + y for x, y in zip(a, b)]


def scale(a, factor):
    return [factor * x for x in a]


def cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def close(actual, expected, *, absolute=1e-10, relative=1e-12):
    if not math.isclose(actual, expected, abs_tol=absolute, rel_tol=relative):
        raise AssertionError(f"{actual} != {expected}")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def rotate(t, vector, omega=0.002):
    c, s = math.cos(omega*t), math.sin(omega*t)
    x, y, z = vector
    return [c*x+s*y, -s*x+c*y, z]


def transformed_state(t):
    target = [100+2*t, 20-3*t, 5+0.5*t]
    center = [10+0.4*t, 2+0.2*t, -1+0.1*t]
    relative = add(target, scale(center, -1))
    position = rotate(t, relative)
    velocity = add(rotate(t, [1.6, -3.2, 0.4]),
                   scale(cross([0, 0, 0.002], position), -1))
    return position, velocity


def frame_example():
    position, velocity = transformed_state(0)
    for actual, expected in zip(position+velocity, [90, 18, 6, 1.636, -3.38, 0.4]):
        close(actual, expected)
    residuals = []
    for dt in (0.1, 0.01):
        plus, _ = transformed_state(123+dt)
        minus, _ = transformed_state(123-dt)
        _, analytic = transformed_state(123)
        numerical = scale(add(plus, scale(minus, -1)), 1/(2*dt))
        residuals.append(norm(add(numerical, scale(analytic, -1))))
    require(residuals[1] < 1e-8 and residuals[0] > 30*residuals[1],
            "rotation derivative must agree with a converging position finite difference")
    return {"input_class": "synthetic_geometry_arithmetic", "epoch_elapsed_s": 0,
            "rotation_rate_rad_s": 0.002, "position_km": position,
            "velocity_km_s": velocity, "position_difference_steps_s": [0.1, 0.01],
            "position_difference_residuals_km_s": residuals,
            "velocity_error_if_rotation_derivative_omitted_km_s": math.hypot(0.036, 0.18)}


def subpoint(position, radius, pole_meridian_deg=0):
    distance = norm(position)
    if distance == 0:
        raise ValueError("zero position has no subpoint")
    horizontal = math.hypot(position[0], position[1])
    lat = math.degrees(math.atan2(position[2], horizontal))
    lon = ((math.degrees(math.atan2(position[1], position[0]))+180) % 360)-180
    if horizontal <= 1e-14*distance:
        lon = pole_meridian_deg
    return {"latitude_deg": lat, "longitude_deg_east": lon,
            "height_above_reference_sphere_km": distance-radius,
            "position_km": scale(position, radius/distance)}


def track_example(radius):
    examples = [subpoint(p, radius, 35) for p in
                ([radius+50, 0, 0], [0, radius+50, 0], [0, 0, radius+50],
                 [0, 0, -radius-50], [-radius-50, 0, 0])]
    expected = [(0, 0), (0, 90), (90, 35), (-90, 35), (0, -180)]
    for result, (lat, lon) in zip(examples, expected):
        close(result["latitude_deg"], lat)
        close(result["longitude_deg_east"], lon)
        close(norm(result["position_km"]), radius)
    delta = ((-179-179+180) % 360)-180
    close(delta, 2)
    seam_vectors = [[math.cos(math.radians(lon)), math.sin(math.radians(lon)), 0]
                    for lon in (179, -179)]
    angle = math.atan2(norm(cross(*seam_vectors)), dot(*seam_vectors))
    close(angle, math.radians(delta))
    close(math.atan2(norm(cross([1, 0, 0], [-1, 0, 0])), -1), math.pi)
    point, velocity = [radius+50, 80, 30], [0.2, 1.6, -0.1]
    unit = scale(point, 1/norm(point))
    sub_velocity = scale(add(velocity, scale(unit, -dot(unit, velocity))), radius/norm(point))
    velocity_residuals = []
    for dt in (0.1, 0.01):
        plus = subpoint(add(point, scale(velocity, dt)), radius)["position_km"]
        minus = subpoint(add(point, scale(velocity, -dt)), radius)["position_km"]
        estimate = scale(add(plus, scale(minus, -1)), 1/(2*dt))
        velocity_residuals.append(norm(add(estimate, scale(sub_velocity, -1))))
    require(velocity_residuals[1] < 1e-8, "radial projection derivative must match position differences")
    try:
        subpoint([0, 0, 0], radius)
    except ValueError:
        pass
    else:
        raise AssertionError("origin must be rejected")
    return {"cardinal_and_pole_cases": examples,
            "dateline_track_longitudes_deg_east": [179, -179],
            "dateline_short_arc_deg": delta,
            "dateline_short_arc_km": radius*math.radians(delta),
            "projected_surface_velocity_km_s": sub_velocity,
            "projected_velocity_fd_steps_s": [0.1, 0.01],
            "projected_velocity_fd_residuals_km_s": velocity_residuals,
            "pole_meridian_deg_east": 35, "origin_rejected": True}


def cell_area(radius, south_deg, north_deg, width_deg):
    return radius**2 * math.radians(width_deg) * (
        math.sin(math.radians(north_deg))-math.sin(math.radians(south_deg)))


def grid_example(radius):
    lat_edges = [-90, -45, 0, 45, 90]
    regular = [cell_area(radius, s, n, 45) for s, n in zip(lat_edges, lat_edges[1:])]
    equal_edges = [math.degrees(math.asin(-1+j/2)) for j in range(5)]
    equal = [cell_area(radius, s, n, 45) for s, n in zip(equal_edges, equal_edges[1:])]
    sphere_area = 4*math.pi*radius**2
    close(math.fsum(regular)*8, sphere_area, absolute=1e-7)
    for area in equal:
        close(area, sphere_area/32, absolute=1e-8)
    close(regular[1]/regular[0], 1+math.sqrt(2))
    dateline_width = (-170-170) % 360
    dateline_area = cell_area(radius, -10, 10, dateline_width)
    close(dateline_area, cell_area(radius, -10, 10, 10)*2, absolute=1e-8)
    # The cap is also 2*pi*R*height, independent of longitude cells.
    cap = cell_area(radius, 60, 90, 360)
    close(cap, 2*math.pi*radius*(radius-radius*math.sqrt(3)/2), absolute=1e-7)
    return {"sphere_area_km2": sphere_area, "regular_latitude_edges_deg": lat_edges,
            "regular_one_cell_per_band_area_km2": regular,
            "regular_equatorial_to_polar_cell_area_ratio": regular[1]/regular[0],
            "equal_area_latitude_edges_deg": equal_edges,
            "equal_area_grid_shape": [4, 8], "equal_cell_area_km2": equal[0],
            "north_cap_60_to_90_area_km2": cap,
            "dateline_region_bounds_deg": [170, -10, -170, 10],
            "dateline_region_width_deg": dateline_width,
            "dateline_region_area_km2": dateline_area,
            "dateline_split_longitude_intervals_deg": [[170, 180], [-180, -170]]}


def ray_sphere(position, direction, radius):
    if norm(position) <= radius or norm(direction) == 0:
        raise ValueError("benchmark ray requires external origin and nonzero direction")
    direction = scale(direction, 1/norm(direction))
    b = dot(position, direction)
    c = dot(position, position)-radius**2
    discriminant = b*b-c
    tolerance = 1e-13*dot(position, position)
    if discriminant < -tolerance:
        return {"classification": "no_intersection", "slant_range_km": None}
    if b >= 0:
        return {"classification": "intersection_behind_ray", "slant_range_km": None}
    tangent = abs(discriminant) <= tolerance
    root = 0.0 if tangent else math.sqrt(discriminant)
    distance = c/(-b+root)
    point = add(position, scale(direction, distance))
    return {"classification": "numerical_tangent" if tangent else "surface_intersection",
            "slant_range_km": distance, "position_km": point}


def footprint_example(radius):
    altitude = 50.0
    r = radius+altitude
    theta = math.radians(30)
    horizon = math.asin(radius/r)
    analytic_psi = math.asin(r/radius*math.sin(theta))-theta
    ray = ray_sphere([r, 0, 0], [-math.cos(theta), math.sin(theta), 0], radius)
    # Independent planar-triangle solution versus quadratic ray intersection.
    point = ray["position_km"]
    measured_psi = math.atan2(point[1], point[0])
    close(measured_psi, analytic_psi)
    close(norm(point), radius)
    # A requested surface arc determines the look angle without inverse asin.
    inverse = math.atan2(radius*math.sin(measured_psi), r-radius*math.cos(measured_psi))
    close(inverse, theta)
    tangent = ray_sphere([r, 0, 0], [-math.cos(horizon), math.sin(horizon), 0], radius)
    close(tangent["slant_range_km"], math.sqrt(r*r-radius*radius), absolute=1e-7)
    require(tangent["classification"] == "numerical_tangent", "horizon must be tangent")
    miss = ray_sphere([r, 0, 0], [-math.cos(horizon+1e-5), math.sin(horizon+1e-5), 0], radius)
    away = ray_sphere([r, 0, 0], [1, 0, 0], radius)
    require(miss["classification"] == "no_intersection", "past-horizon ray must miss")
    require(away["classification"] == "intersection_behind_ray", "outward ray must miss")
    close(ray_sphere([r, 0, 0], [-1, 0, 0], radius)["slant_range_km"], 50)
    cases = []
    for beta, alpha in [(20, 5), (math.degrees(horizon)-2, 5), (math.degrees(horizon)+6, 5)]:
        status = ("all_rays_intersect" if beta+alpha < math.degrees(horizon) else
                  "all_rays_miss" if beta-alpha > math.degrees(horizon) else "limb_clipped")
        b, a = math.radians(beta), math.radians(alpha)
        boresight, transverse = [-math.cos(b), math.sin(b), 0], [math.sin(b), math.cos(b), 0]
        hits = 0
        for index in range(72):
            azimuth = index*2*math.pi/72
            edge = add(scale(boresight, math.cos(a)), scale(
                add(scale(transverse, math.cos(azimuth)), [0, 0, math.sin(azimuth)]), math.sin(a)))
            hit = ray_sphere([r, 0, 0], edge, radius)
            hits += hit["slant_range_km"] is not None
        require((status == "all_rays_intersect" and hits == 72)
                or (status == "all_rays_miss" and hits == 0)
                or (status == "limb_clipped" and 0 < hits < 72),
                "cone angular criterion must agree with boundary ray intersections")
        cases.append({"off_nadir_deg": beta, "cone_half_angle_deg": alpha, "status": status,
                      "boundary_rays_tested": 72, "intersecting_boundary_rays": hits})
    return {"altitude_km": altitude, "full_nadir_fov_deg": 60,
            "look_half_angle_deg": 30, "central_half_angle_deg": math.degrees(measured_psi),
            "full_surface_arc_swath_km": 2*radius*measured_psi,
            "ray_solution": ray, "horizon_look_angle_deg": math.degrees(horizon),
            "tangent_discriminant_tolerance_km2": 1e-13*r*r,
            "horizon_central_angle_deg": math.degrees(math.acos(radius/r)),
            "tangent_case": tangent, "beyond_horizon_case": miss,
            "outward_case": away, "off_nadir_cone_cases": cases}


def rk4_orbit(radius, gm, period, steps):
    state = [radius, 0, 0, 0, math.sqrt(gm/radius), 0]
    initial = state[:]
    dt = period/steps

    def derivative(s):
        return s[3:]+scale(s[:3], -gm/norm(s[:3])**3)

    for _ in range(steps):
        k1 = derivative(state)
        k2 = derivative(add(state, scale(k1, dt/2)))
        k3 = derivative(add(state, scale(k2, dt/2)))
        k4 = derivative(add(state, scale(k3, dt)))
        state = [x+dt*(a+2*b+2*c+d)/6 for x, a, b, c, d in zip(state, k1, k2, k3, k4)]
    return norm(add(state[:3], scale(initial[:3], -1)))


def orbit_example(radius, gm):
    semimajor = radius+50
    period = 2*math.pi*math.sqrt(semimajor**3/gm)
    errors = [rk4_orbit(semimajor, gm, period, steps) for steps in (1024, 2048)]
    require(errors[1] < 1e-6 and errors[0] > 8*errors[1], "central-force integration must converge")
    return {"input_class": "synthetic_two_body_arithmetic", "altitude_km": 50,
            "semimajor_axis_km": semimajor, "period_s": period,
            "circular_speed_km_s": math.sqrt(gm/semimajor),
            "independent_method": "RK4 integration of r_ddot=-GM*r/|r|^3",
            "rk4_steps": [1024, 2048], "position_closure_residuals_km": errors}


def union(intervals, start=0, end=100):
    merged = []
    for a, b in sorted(intervals):
        if b < a:
            raise ValueError("reversed interval")
        a, b = max(start, a), min(end, b)
        if a >= b:
            continue
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def gaps(intervals, start=0, end=100):
    result = []
    last = start
    for a, b in union(intervals, start, end):
        if a > last:
            result.append([last, a])
        last = b
    if last < end:
        result.append([last, end])
    return result


def longest_gap(intervals):
    return max((b-a for a, b in gaps(intervals)), default=0)


def interval_example():
    raw = [[10, 20], [15, 30], [30, 35], [60, 70], [62, 65], [25, 25]]
    known = union(raw)
    require(known == [[10, 35], [60, 70]], "overlap, containment and touching merge")
    duration = sum(b-a for a, b in known)
    # Integer half-open unit cells provide a separate exhaustive counting oracle.
    cells = {t for a, b in raw for t in range(a, b)}
    close(duration, len(cells))
    require(duration == 35, "hand count: 25+10 seconds")
    unknown = [[40, 55], [80, 90]]
    upper = union(known+unknown)
    close(sum(b-a for a, b in upper), 60)
    require(longest_gap(upper) == 10 and longest_gap(known) == 30, "unknown longest-gap bounds")
    # All 2^25 assignments of individual seconds are unnecessary: extremal
    # assignments suffice because adding coverage cannot enlarge a gap.
    require(longest_gap([]) == 100 and longest_gap([[0, 100]]) == 0, "empty/full coverage")
    require(union([[-10, 5], [95, 120]]) == [[0, 5], [95, 100]], "window clipping")
    return {"window_elapsed_s": [0, 100], "interval_convention": "half_open",
            "raw_covered_intervals_s": raw, "covered_union_s": known,
            "known_covered_duration_s": duration,
            "known_case_internal_end_to_start_revisits_s": [25],
            "known_case_mean_internal_revisit_s": 25,
            "known_case_boundary_gaps_s": {"left": 10, "right": 30},
            "boundary_gaps_are_censored": True,
            "unknown_intervals_s": unknown, "covered_fraction_bounds": [0.35, 0.6],
            "longest_uncovered_gap_within_window_bounds_s": [10, 30],
            "internal_gap_35_to_60_has_unknown_coverage": True,
            "no_events_fully_known": {"longest_gap_within_window_s": 100, "mean_revisit_s": None},
            "all_unknown": {"covered_fraction_bounds": [0, 1], "longest_gap_within_window_bounds_s": [0, 100]}}


def event_example():
    def margin(t):
        return 1-(t-5)**2

    def bisect(a, b):
        while b-a > 1e-9:
            middle = (a+b)/2
            if (margin(a) > 0) == (margin(middle) > 0):
                a = middle
            else:
                b = middle
        return (a+b)/2

    coarse = [margin(t) > 0 for t in (0, 10)]
    fine = [t for t in range(11) if margin(t) > 0]
    roots = [bisect(3, 5), bisect(5, 7)]
    require(coarse == [False, False] and fine == [5], "short event missed at coarse step")
    close(roots[0], 4, absolute=1e-9)
    close(roots[1], 6, absolute=1e-9)
    return {"synthetic_margin": "1-(t-5)^2", "analytic_positive_interval_s": [4, 6],
            "coarse_sample_times_s": [0, 10], "coarse_sample_above_threshold": coarse,
            "fine_positive_sample_times_s": fine, "refined_event_bounds_s": roots,
            "root_bracket_tolerance_s": 1e-9,
            "tangency_margin": "-(t-5)^2 has a zero, but no positive-duration access"}


def latency_example():
    delay, payload_rate, volume = 2.0, 1000000, 1000000
    receiver_service = [11, 21]
    geometric_window = [0, 20]
    transmit = [max(geometric_window[0], receiver_service[0]-delay),
                min(geometric_window[1], receiver_service[1]-delay)]
    tx_end = transmit[0]+volume*8/payload_rate
    arrival_end = tx_end+delay
    require(transmit == [9, 19] and tx_end == 17 and arrival_end == 19, "hand-checkable timing")
    require(transmit[0]+delay < 18 < arrival_end, "first-bit arrival does not satisfy final-byte deadline")
    return {"input_class": "synthetic_assumed_rate_timing_arithmetic",
            "data_ready_elapsed_s": 0, "geometric_source_window_s": geometric_window,
            "receiver_service_elapsed_s": receiver_service, "assumed_one_way_delay_s": delay,
            "eligible_source_window_s": transmit, "net_payload_rate_bps": payload_rate,
            "payload_bytes": volume, "source_transmit_interval_s": [transmit[0], tx_end],
            "receiver_occupancy_interval_s": [transmit[0]+delay, arrival_end],
            "first_bit_arrival_elapsed_s": transmit[0]+delay,
            "final_byte_available_elapsed_s": arrival_end, "data_delivery_latency_s": arrival_end,
            "deadline_elapsed_s": 18, "deadline_met": False,
            "geometry_and_rate_do_not_assess_energy_or_link_margin": True}


def station_geometry_example():
    # Synthetic Earth-center range and local lunar horizontal; no real date/site.
    distance, radius = 384400.0, BODIES["earth_equatorial_comparison_sphere"]["radius_km"]
    center_elevation = math.radians(-0.5)
    center = [distance*math.cos(center_elevation), 0, distance*math.sin(center_elevation)]
    stations = []
    for name, normal in [("center_facing", scale(center, -1/distance)),
                         ("upper_front_quadrant", [-math.sqrt(0.5), 0, math.sqrt(0.5)]),
                         ("far_side", scale(center, 1/distance))]:
        location = add(center, scale(normal, radius))
        lunar_elevation = math.degrees(math.atan2(location[2], math.hypot(location[0], location[1])))
        station_sine = dot(normal, scale(location, -1/norm(location)))
        station_elevation = math.degrees(math.asin(max(-1, min(1, station_sine))))
        stations.append({"synthetic_station": name, "lunar_local_elevation_deg": lunar_elevation,
                         "earth_station_elevation_to_lunar_observer_deg": station_elevation,
                         "passes_both_zero_degree_horizons": lunar_elevation > 0 and station_elevation > 0})
    require([x["passes_both_zero_degree_horizons"] for x in stations] == [False, True, False],
            "a visible part of Earth is not access to every station")
    disk_visible = center_elevation + math.asin(radius/distance) > 0
    require(disk_visible, "Earth's disk extends above the local horizontal")
    return {"input_class": "synthetic_reference_sphere_geometry", "earth_center_range_km": distance,
            "earth_center_elevation_deg": -0.5,
            "earth_angular_radius_deg": math.degrees(math.asin(radius/distance)),
            "some_earth_disk_above_lunar_horizontal": disk_visible, "stations": stations,
            "terrain_service_refraction_and_radio_not_evaluated": True}


def build():
    bodies = {}
    for name, constants in BODIES.items():
        radius, gm = constants["radius_km"], constants["gm_km3_s2"]
        bodies[name] = {"constants": constants, "subpoint_and_track": track_example(radius),
                        "static_grid": grid_example(radius), "sensor_footprint": footprint_example(radius),
                        "synthetic_circular_orbit": orbit_example(radius, gm)}
    return {"artifact_kind": "offline_design_benchmarks", "artifact_revision": 1,
            "input_class": "synthetic_geometry_arithmetic_not_a_mission_result",
            "production_soma_functions_called": False, "third_party_dependencies": [],
            "constant_sources": {"radii": PCK_URL, "gm": GM_URL,
                                 "gm_realization": "DE440; synthetic arithmetic only"},
            "units": {"length": "km", "area": "km2", "velocity": "km/s",
                      "time": "elapsed SI seconds; no absolute UTC epoch", "angles": "degrees unless named rad"},
            "frame_origin_example": frame_example(), "bodies": bodies,
            "interval_statistics": interval_example(), "event_discovery": event_example(),
            "earth_station_geometry": station_geometry_example(),
            "station_access_and_delivery": latency_example()}


def compare_saved(actual, expected, location="root"):
    if isinstance(actual, dict):
        require(isinstance(expected, dict) and actual.keys() == expected.keys(), f"{location}: keys differ")
        for key in actual:
            compare_saved(actual[key], expected[key], f"{location}.{key}")
    elif isinstance(actual, list):
        require(isinstance(expected, list) and len(actual) == len(expected), f"{location}: lengths differ")
        for i, (a, b) in enumerate(zip(actual, expected)):
            compare_saved(a, b, f"{location}[{i}]")
    elif isinstance(actual, float):
        require(isinstance(expected, (int, float)) and not isinstance(expected, bool), f"{location}: type differs")
        close(actual, expected, absolute=1e-9, relative=1e-12)
    else:
        require(actual == expected, f"{location}: {actual!r} != {expected!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="recompute and compare with committed JSON")
    parser.add_argument("--output", type=Path, help="write a JSON snapshot (otherwise print to stdout)")
    args = parser.parse_args()
    if args.check and args.output:
        parser.error("--check and --output are mutually exclusive")
    result = build()
    if args.check:
        saved = Path(__file__).with_name("lunar-benchmarks.json")
        compare_saved(result, json.loads(saved.read_text()))
        print("PASS: independent analytic/numerical design checks and saved JSON agree")
    else:
        rendered = json.dumps(result, indent=2, allow_nan=False)+"\n"
        if args.output:
            args.output.write_text(rendered)
        else:
            print(rendered, end="")


if __name__ == "__main__":
    main()
