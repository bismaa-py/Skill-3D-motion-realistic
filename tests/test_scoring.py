import json
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (menyiapkan path ke scripts/)

from r3dlib import evidence as ev
from r3dlib import scoring as sc


class EvidenceCase(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)
        self.render = self.d / "render.png"
        self.render.write_bytes(b"isi render")

    def tearDown(self):
        self._t.cleanup()

    def put(self, name, kind, metrics, **extra):
        ev.write(self.d / f"{name}.json", tool="test", kind=kind, metrics=metrics, inputs=[self.render], **extra)

    def perfect(self):
        for i, held in enumerate([False, False, True]):
            self.put(f"cmp{i}", "comparison", {
                "silhouette_iou": 0.996, "boundary_p95_relative": 0.002, "delta_e_mean": 0.5, "ssim": 0.995,
                "texture_distance": 0.01, "luma_correlation": 0.999, "exposure_difference": 0.003,
                "camera_rms_relative": 0.0005}, context={"view": f"v{i}", "held_out": held, "lighting_matched": True})
        self.put("geo", "geometry", {"dimensions": [
            {"name": "tinggi", "status": "verified", "relative_error": 0.001}],
            "volume_relative_error": 0.002, "watertight": True})
        self.put("mot", "motion", {"trajectory_rms_relative": 0.001, "gravity_relative_error": 0.002})
        self.put("ins", "inspection", {"noise_sigma": 0.0005, "fireflies": 0, "clipped_fraction": 0.0, "flicker": 0.0})


class Scoring(EvidenceCase):
    def test_weights_follow_specification(self):
        self.assertEqual(list(sc.WEIGHTS.values()), [20, 15, 15, 20, 10, 15, 5])
        self.assertEqual(sum(sc.WEIGHTS.values()), 100)

    def test_nothing_measured_gives_no_score(self):
        r = sc.evaluate(self.d)
        self.assertIsNone(r["measured_score"])
        self.assertEqual(r["measured_weight"], 0)
        self.assertFalse(r["claim_99"]["allowed"])
        self.assertTrue(all(c["status"] == "unverified" for c in r["categories"].values()))

    def test_visual_estimate_is_never_counted_as_measurement(self):
        self.put("est", "estimate", {"materials_textures": {"score": 100, "reason": "tampak sangat mirip"}})
        r = sc.evaluate(self.d)
        self.assertEqual(r["categories"]["materials_textures"]["status"], "estimated")
        self.assertIsNone(r["measured_score"])

    def test_estimate_without_reason_is_rejected(self):
        self.put("est", "estimate", {"materials_textures": {"score": 100}})
        with self.assertRaisesRegex(ev.EvidenceError, "alasan"):
            sc.evaluate(self.d)

    def test_complete_evidence_allows_claim(self):
        self.perfect()
        r = sc.evaluate(self.d)
        self.assertEqual(r["measured_weight"], 100)
        self.assertGreaterEqual(r["measured_score"], 99)
        self.assertTrue(r["claim_99"]["allowed"], r["claim_99"]["reasons"])

    def test_claim_is_blocked_without_held_out_view(self):
        self.perfect()
        (self.d / "cmp2.json").unlink()
        r = sc.evaluate(self.d)
        self.assertFalse(r["claim_99"]["allowed"])
        self.assertTrue(any("held-out" in x for x in r["claim_99"]["reasons"]))

    def test_claim_is_blocked_when_dimensions_are_only_estimated(self):
        self.perfect()
        self.put("geo", "geometry", {"dimensions": [
            {"name": "tinggi", "status": "estimated", "relative_error": 0.0}], "volume_relative_error": 0.0,
            "watertight": True})
        r = sc.evaluate(self.d)
        self.assertEqual(r["categories"]["dimensions_proportions"]["status"], "estimated")
        self.assertFalse(r["claim_99"]["allowed"])

    def test_static_object_redistributes_motion_weight(self):
        self.perfect()
        (self.d / "mot.json").unlink()
        r = sc.evaluate(self.d, static=True)
        self.assertEqual(r["categories"]["motion_physics"]["status"], "not_applicable")
        self.assertEqual(r["measured_weight"], 100)

    def test_colour_is_not_scored_when_lighting_was_not_matched(self):
        self.put("cmp", "comparison", {"silhouette_iou": 0.9, "boundary_p95_relative": 0.02, "delta_e_mean": 1.0,
                                       "ssim": 0.9, "texture_distance": 0.1, "luma_correlation": 0.9,
                                       "exposure_difference": 0.02, "camera_rms_relative": 0.001},
                 context={"view": "depan", "held_out": False, "lighting_matched": False})
        c = sc.evaluate(self.d)["categories"]
        self.assertEqual(c["geometry_silhouette"]["status"], "measured")
        self.assertEqual(c["materials_textures"]["status"], "unverified")
        self.assertIn("cahaya", c["materials_textures"]["note"])  # sebabnya disebut, supaya tidak dikira belum pernah dibandingkan
        self.assertEqual(c["motion_physics"]["note"], "belum ada bukti")

    def test_large_dimension_error_scores_low(self):
        self.put("geo", "geometry", {"dimensions": [
            {"name": "tinggi", "status": "verified", "relative_error": 0.10}], "watertight": True})
        self.assertLessEqual(sc.evaluate(self.d)["categories"]["dimensions_proportions"]["score"], 60)

    def test_evidence_for_changed_file_is_stale(self):
        self.perfect()
        self.render.write_bytes(b"render baru")
        r = sc.evaluate(self.d)
        self.assertEqual(r["measured_weight"], 0)
        self.assertTrue(r["stale"])

    def test_broken_json_names_the_file(self):
        (self.d / "rusak.json").write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ev.EvidenceError, "rusak.json"):
            sc.evaluate(self.d)

    def test_foreign_json_is_ignored(self):
        (self.d / "lain.json").write_text(json.dumps({"a": 1}), encoding="utf-8")
        self.assertEqual(sc.evaluate(self.d)["measured_weight"], 0)


if __name__ == "__main__":
    unittest.main()
