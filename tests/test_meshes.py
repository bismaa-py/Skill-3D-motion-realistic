import tempfile
import unittest
from pathlib import Path

import numpy as np
from helpers import box, sphere, write_glb, write_obj, write_ply_ascii, write_stl_binary

from r3dlib import meshes as ms


class TempDirCase(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()


class LoadingFormats(TempDirCase):
    def test_every_format_gives_same_box(self):
        v, f = box(1, 2, 3)
        files = [write_obj(self.d / "a.obj", v, f), write_stl_binary(self.d / "a.stl", v, f),
                 write_ply_ascii(self.d / "a.ply", v, f), write_glb(self.d / "a.glb", v, f)]
        for p in files:
            with self.subTest(p.suffix):
                m = ms.load(p)
                np.testing.assert_allclose(m.dimensions, [1, 2, 3], atol=1e-5)
                self.assertAlmostEqual(ms.volume(m), 6.0, places=4)
                self.assertAlmostEqual(ms.area(m), 22.0, places=4)
                self.assertTrue(ms.topology(m)["watertight"])

    def test_glb_applies_node_transform(self):
        v, f = box(1000, 2000, 3000)
        m = ms.load(write_glb(self.d / "mm.glb", v, f, scale=0.001))
        np.testing.assert_allclose(m.dimensions, [1, 2, 3], atol=1e-5)

    def test_compressed_glb_is_refused_with_advice(self):
        v, f = box()
        p = write_glb(self.d / "c.glb", v, f, extensions=["KHR_draco_mesh_compression"])
        with self.assertRaisesRegex(ms.MeshError, "Draco"):
            ms.load(p)

    def test_truncated_stl_is_refused(self):
        v, f = box()
        p = write_stl_binary(self.d / "x.stl", v, f)
        p.write_bytes(p.read_bytes()[:200])
        with self.assertRaises(ms.MeshError):
            ms.load(p)

    def test_unknown_format_is_refused(self):
        p = self.d / "x.fbx"
        p.write_bytes(b"abc")
        with self.assertRaisesRegex(ms.MeshError, "fbx"):
            ms.load(p)


class Topology(unittest.TestCase):
    def test_missing_quad_leaves_four_boundary_edges(self):
        v, f = box()
        t = ms.topology(ms.Mesh(v, f[2:]))
        self.assertEqual(t["boundary_edges"], 4)
        self.assertFalse(t["watertight"])

    def test_flipped_triangle_is_detected(self):
        v, f = box()
        f = f.copy()
        f[3] = f[3][::-1]
        self.assertEqual(ms.topology(ms.Mesh(v, f))["inconsistent_edges"], 3)

    def test_inside_out_mesh_is_detected(self):
        v, f = box()
        self.assertTrue(ms.topology(ms.Mesh(v, f[:, ::-1]))["inverted"])

    def test_counts_separate_parts_and_degenerate_faces(self):
        v, f = box()
        v2 = np.vstack([v, v + [5, 0, 0]])
        f2 = np.vstack([f, f + 8, [[0, 0, 1]]])
        t = ms.topology(ms.Mesh(v2, f2))
        self.assertEqual(t["components"], 2)
        self.assertEqual(t["degenerate_faces"], 1)


class Measurement(unittest.TestCase):
    def test_sphere_volume_and_mid_section(self):
        v, f = sphere(0.0365, 96, 192)
        m = ms.Mesh(v, f)
        self.assertAlmostEqual(ms.volume(m) / (4 / 3 * np.pi * 0.0365 ** 3), 1.0, delta=0.005)
        s = ms.section(m, axis=2, at=0.0)
        self.assertAlmostEqual(s["extent"][0], 0.073, delta=0.0001)
        self.assertAlmostEqual(s["area"], np.pi * 0.0365 ** 2, delta=np.pi * 0.0365 ** 2 * 0.002)

    def test_section_outside_mesh_is_an_error(self):
        v, f = box()
        with self.assertRaises(ms.MeshError):
            ms.section(ms.Mesh(v, f), axis=2, at=9.0)

    def test_surface_distance_between_concentric_spheres(self):
        a = ms.Mesh(*sphere(1.0, 48, 96))
        b = ms.Mesh(*sphere(1.02, 48, 96))
        d = ms.surface_distance(a, b, samples=4000, seed=0)
        self.assertAlmostEqual(d["mean"], 0.02, delta=0.002)
        self.assertLess(ms.surface_distance(a, a, samples=4000, seed=0)["mean"], 0.002)

    def test_icp_removes_small_rigid_offset(self):
        v, f = box(1.0, 1.6, 0.7)
        ang = np.radians(6)
        r = np.array([[np.cos(ang), -np.sin(ang), 0], [np.sin(ang), np.cos(ang), 0], [0, 0, 1]])
        moved = ms.Mesh(v @ r.T + [0.03, -0.02, 0.01], f)
        d = ms.surface_distance(moved, ms.Mesh(v, f), samples=4000, seed=0, align="icp")
        self.assertLess(d["mean"], 0.006)


def grid(n=8, size=1.0, uv_scale=1.0):
    xs = np.linspace(0, size, n + 1)
    v = np.array([[x, y, 0] for y in xs for x in xs])
    f = []
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            f += [[a, a + 1, a + n + 2], [a, a + n + 2, a + n + 1]]
    return v, np.array(f), v[:, :2] / size * uv_scale


class Unwrapping(unittest.TestCase):
    def test_uniform_grid_has_no_stretch_or_overlap(self):
        v, f, uv = grid()
        r = ms.uv_report(ms.Mesh(v, f, uvs=uv[f]))
        self.assertAlmostEqual(r["stretch_mean"], 1.0, places=4)
        self.assertLess(r["density_variation"], 1e-6)
        self.assertLess(r["overlap_fraction"], 0.02)

    def test_non_uniform_scale_is_reported_as_stretch(self):
        v, f, uv = grid()
        r = ms.uv_report(ms.Mesh(v, f, uvs=(uv * [1.0, 0.25])[f]))
        self.assertAlmostEqual(r["stretch_mean"], 4.0, places=3)

    def test_mixed_density_is_reported(self):
        v, f, uv = grid()
        c = uv[f].copy()
        c[: len(f) // 2] *= 0.5
        self.assertGreater(ms.uv_report(ms.Mesh(v, f, uvs=c))["density_variation"], 0.2)

    def test_stacked_islands_are_reported_as_overlap(self):
        v, f, uv = grid()
        m = ms.Mesh(np.vstack([v, v + [0, 0, 1]]), np.vstack([f, f + len(v)]), uvs=np.vstack([uv[f], uv[f]]))
        self.assertGreater(ms.uv_report(m)["overlap_fraction"], 0.9)

    def test_each_material_has_its_own_uv_sheet(self):
        """Dua bagian dengan tekstur berbeda boleh memakai bidang UV yang sama, dan kerapatannya tidak saling dibandingkan."""
        v, f, uv = grid()
        with tempfile.TemporaryDirectory() as t:
            split = ms.load(write_glb(Path(t) / "a.glb", v, f, uv=uv, copies=[0, 1]))
            shared = ms.load(write_glb(Path(t) / "b.glb", v, f, uv=uv, copies=[0, 0]))
        self.assertLess(ms.uv_report(split)["overlap_fraction"], 0.02)
        self.assertGreater(ms.uv_report(shared)["overlap_fraction"], 0.9)
        twice = lambda sheets: ms.Mesh(np.vstack([v, v]), np.vstack([f, f + len(v)]), uvs=np.vstack([uv[f], uv[f] * 0.25]), sheets=sheets)
        self.assertLess(ms.uv_report(twice(np.repeat([0, 1], len(f))))["density_variation"], 1e-6)
        self.assertGreater(ms.uv_report(twice(None))["density_variation"], 0.2)

    def test_mesh_without_uv_returns_none(self):
        self.assertIsNone(ms.uv_report(ms.Mesh(*box())))


if __name__ == "__main__":
    unittest.main()
