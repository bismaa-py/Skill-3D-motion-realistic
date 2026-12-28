"""Penjalan test sendiri: nama yang diminta tidak boleh ada yang terlewat diam-diam."""
import subprocess
import sys
import unittest
from pathlib import Path

import run

HERE = Path(__file__).resolve().parent


def call(*names):
    return subprocess.run([sys.executable, str(HERE / "run.py"), *names], capture_output=True, text=True, encoding="utf-8", timeout=120)


class RunAll(unittest.TestCase):
    def test_every_requested_name_is_run(self):
        r = call("test_imaging.Loading", "test_motion.Bounces")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("test_imaging.Loading", r.stdout)
        self.assertIn("test_motion.Bounces", r.stdout)

    def test_unknown_name_is_an_error_even_beside_a_known_one(self):
        r = call("test_imaging.Loading", "salah_ketik")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("salah_ketik", r.stdout)

    def test_a_class_that_takes_too_long_is_reported_as_failed(self):
        _, _, code, _, said = run.run("test_imaging.Loading", limit=0.05)
        self.assertNotEqual(code, 0)
        self.assertIn("0.05 dtk", said)


if __name__ == "__main__":
    unittest.main()
