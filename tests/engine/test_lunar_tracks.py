"""State derivatives and radial tracks have independent analytic references."""
import numpy as np
import pytest
from soma.geometry import StateHistory
from soma.analysis.tracks import collect_orbit_track, collect_ground_track


def history(frame="J2000", gap=10):
    return StateHistory(dict(origin="MOON", frame=frame, time_scale="TDB", position_unit="m", velocity_unit="m/s",
        interpolation="linear", max_gap_s=gap, coverage=dict(start_tdb_s=0, end_tdb_s=2), target="test",
        provenance_label="synthetic_polynomial"), [dict(epoch=t, position=[2e6+t**3, t*t, 0], velocity=[3*t*t, 2*t, 0]) for t in (0,2)])


def test_hermite_is_derivative_and_preserves_legacy():
    h = history()
    assert h.state(1)["position"] == [2000004, 2, 0]
    s = h.state6(1)
    np.testing.assert_allclose(s["position"], [2000001,1,0])
    np.testing.assert_allclose(s["velocity"], [3,2,0])
    derivative = (np.array(h.state6(1.001)["position"])-np.array(h.state6(.999)["position"]))/.002
    np.testing.assert_allclose(derivative, s["velocity"], atol=2e-6)
    assert "velocity" not in h.state(1)
    assert h.state6(2)["velocity"] == [12,4,0]


def test_track_rejects_unsorted_gaps_and_extrapolation():
    for epochs in ([1,0], [-1,0], [0,3]):
        with pytest.raises(ValueError): collect_orbit_track(history(), epochs)
    with pytest.raises(ValueError, match="gap"):
        collect_orbit_track(history(gap=1), [0,2])
    with pytest.raises(ValueError): collect_orbit_track(history(), [0,1], max_samples=1)


def test_reference_sphere_pole_and_dateline():
    m = dict(history("MOON_ME_DE421").metadata)
    m["coverage"] = dict(start_tdb_s=0, end_tdb_s=2)
    h = StateHistory(m,[dict(epoch=t, position=p, velocity=[0,0,0]) for t,p in
        [(0,[-2e6,1e3,0]), (1,[-2e6,-1e3,0]), (2,[0,0,2e6])]])
    g=collect_ground_track(h,[0,1,2],reference_radius_m=1737400,pole_meridian_deg=45)
    assert g["segments"] == [[0],[1],[2]]
    assert g["samples"][-1]["longitude_deg_east"] == 45
    assert g["samples"][-1]["latitude_deg"] == 90
    assert g["samples"][-1]["height_above_reference_sphere_m"] == 262600
    np.testing.assert_allclose(g["samples"][-1]["subpoint_position_m"], [0,0,1737400])


def test_real_lro_state6_tracks_and_full_transform():
    import json
    from pathlib import Path
    from soma.geometry import SpiceGeometry
    from soma.research.spacecraft import load_spacecraft
    root = Path(__file__).resolve().parents[2]
    data = root / "api/_data"
    source = json.loads((root / "data/research-lro.manifest.json").read_text())
    if not (data / source["path"]).is_file():
        pytest.skip("separately acquired NASA LRO SPK unavailable")
    manifest=json.loads((root / "data/de421-phase2.manifest.json").read_text())
    manifest["kernels"]=[k for k in manifest["kernels"] if k["role"] != "earth_orientation"]
    manifest["coverage"]={"start_utc":"2026-04-01T00:00:00Z", "end_utc":"2026-04-02T00:00:00Z"}
    epochs=["2026-04-01T12:00:00Z", "2026-04-01T12:01:00Z"]
    with SpiceGeometry(manifest,data) as geometry:
        with pytest.raises(ValueError,match="checksum-verified"):
            geometry.state6("-85",epochs[0])
        track=collect_ground_track(geometry,epochs,target="-85",reference_radius_m=1737400,
                                   source_manifest=source,data_root=data)
        inertial=geometry.state6("-85",epochs[0],frame="J2000")
        numeric = {**inertial, "epoch": geometry.spice.str2et(epochs[0]),
                   "epoch_format": "seconds_past_j2000_tdb", "time_scale": "TDB"}
        numeric_fixed = geometry.transform_state(numeric, "MOON_ME_DE421")
        fixed=geometry.transform_state(inertial,"MOON_ME_DE421")
        np.testing.assert_allclose(numeric_fixed["velocity"], fixed["velocity"], atol=1e-12)
        for bad_epoch in (float("nan"), float("inf"), True):
            with pytest.raises(ValueError):
                geometry.transform_state({**numeric, "epoch": bad_epoch}, "J2000")
        direct=track["orbit_track"]["states"][0]
        np.testing.assert_allclose(fixed["position"],direct["position"],atol=1e-8)
        np.testing.assert_allclose(fixed["velocity"],direct["velocity"],atol=1e-10)
        earth=geometry.transform_state(inertial,"J2000",to_origin="EARTH")
        expected=geometry.state6("-85",epochs[0],frame="J2000",origin="EARTH")
        np.testing.assert_allclose(earth["position"],expected["position"],atol=1e-6)
        np.testing.assert_allclose(earth["velocity"],expected["velocity"],atol=1e-8)
        bad={**inertial,"position":[1,2],"velocity":[1,2,3,4]}
        with pytest.raises(ValueError,match="separate"):
            geometry.transform_state(bad,"J2000")
        # Independent radial geometry, and a finite difference in rotating axes.
        p=np.array(direct["position"])
        point=track["samples"][0]
        assert point["height_above_reference_sphere_m"] == pytest.approx(np.linalg.norm(p)-1737400)
        before=geometry.state6("-85","2026-04-01T11:59:59.75Z")
        after=geometry.state6("-85","2026-04-01T12:00:00.25Z")
        numerical=(np.array(after["position"])-np.array(before["position"]))/0.5
        assert np.linalg.norm(numerical-np.array(direct["velocity"])) < .002


LRO_EPOCHS = ["2026-04-01T12:00:00Z", "2026-04-01T12:01:00Z"]


def lro_inputs():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    data = root / "api/_data"
    source = json.loads((root / "data/research-lro.manifest.json").read_text())
    if not (data / source["path"]).is_file():
        pytest.skip("separately acquired NASA LRO SPK unavailable")
    manifest = json.loads((root / "data/de421-phase2.manifest.json").read_text())
    manifest["kernels"] = [k for k in manifest["kernels"] if k["role"] != "earth_orientation"]
    manifest["coverage"] = {"start_utc": "2026-04-01T00:00:00Z", "end_utc": "2026-04-02T00:00:00Z"}
    return data, source, manifest


def test_spacecraft_root_may_differ_from_planetary_kernel_root(tmp_path):
    import shutil
    from soma.geometry import SpiceGeometry
    data, source, manifest = lro_inputs()
    shutil.copy(data / source["path"], tmp_path / source["path"])
    with SpiceGeometry(manifest, data) as geometry:
        track = collect_orbit_track(geometry, LRO_EPOCHS, target="-85",
                                    source_manifest=source, data_root=tmp_path)
        assert [s["epoch"] for s in track["states"]] == LRO_EPOCHS
        assert geometry.state6("SUN", LRO_EPOCHS[0])["target"] == "SUN"
        assert str(tmp_path) not in repr(track)  # provenance keeps the manifest's relative path


def test_second_source_for_a_loaded_spacecraft_is_rejected_before_loading(tmp_path):
    import shutil
    from soma.geometry import SpiceGeometry
    from soma.research.spacecraft import load_spacecraft
    data, source, manifest = lro_inputs()
    (tmp_path / "copy").mkdir()
    shutil.copy(data / source["path"], tmp_path / "copy" / source["path"])
    other = {**source, "path": "copy/" + source["path"]}
    with SpiceGeometry(manifest, data) as geometry:
        load_spacecraft(geometry, source, data, *LRO_EPOCHS)
        load_spacecraft(geometry, source, data, *LRO_EPOCHS)  # identical source is idempotent
        assert geometry.spice.ktotal("ALL") == len(manifest["kernels"]) + 1
        with pytest.raises(ValueError, match="already loaded"):
            load_spacecraft(geometry, other, tmp_path, *LRO_EPOCHS)
        assert geometry.spice.ktotal("ALL") == len(manifest["kernels"]) + 1
        assert geometry.state6("-85", LRO_EPOCHS[0])["provenance"]["spacecraft_source"]["manifest"] == source
        geometry.state6("SUN", LRO_EPOCHS[0])


def test_history_nonfinite_and_bounded_generator():
    for epoch in (float("nan"),float("inf"), True):
        with pytest.raises(ValueError): history().state6(epoch)
    with pytest.raises(ValueError,match="max_samples"):
        collect_orbit_track(history(), iter(range(1000000000)), max_samples=2)
    for radius in (True, float("nan"), 0, -1):
        with pytest.raises(ValueError):
            collect_ground_track(history("MOON_ME_DE421"), [0,2], reference_radius_m=radius)


def test_docstring_examples():
    import doctest
    import soma.geometry.trajectories as trajectories
    import soma.analysis.tracks as tracks
    assert doctest.testmod(trajectories).failed == 0
    assert doctest.testmod(tracks).failed == 0


def utc_history(converter):
    metadata = dict(origin="MOON", frame="J2000", time_scale="UTC", position_unit="m",
                    velocity_unit="m/s", interpolation="linear", max_gap_s=100, target="test",
                    provenance_label="synthetic_fixed_point",
                    coverage=dict(start_utc="2026-01-01T00:00:00Z", end_utc="2026-01-01T00:00:10Z"))
    samples = [dict(epoch=e, position=[2e6, 0, 0], velocity=[0, 0, 0])
               for e in ("2026-01-01T00:00:00Z", "2026-01-01T00:00:10Z")]
    return StateHistory(metadata, samples, utc_to_et=converter)


def test_utc_converter_may_return_any_finite_float_convertible_value():
    from soma.time import parse_utc
    base = parse_utc("2026-01-01T00:00:00Z")
    h = utc_history(lambda s: np.asarray((parse_utc(s) - base).total_seconds()))
    assert h.epochs == (0.0, 10.0)
    assert h.state6("2026-01-01T00:00:05Z")["position"] == [2e6, 0, 0]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, np.bool_(True), "not a number", None])
def test_utc_converter_nonfinite_or_nonnumeric_values_fail(bad):
    with pytest.raises(ValueError):
        utc_history(lambda s: bad)
