"""Contoh kode di panduan dijalankan sungguhan di Blender, bukan hanya diperiksa ejaannya."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import SKILL
from test_docs import DOCS, FENCE, text

from r3dlib import environment

BLENDER = environment.find("blender")


@unittest.skipUnless(BLENDER, "Blender tidak terpasang")
class GuideExamples(unittest.TestCase):
    def test_every_python_sample_runs(self):
        samples = []
        for doc in DOCS:
            whole = text(doc)
            for m in FENCE.finditer(whole):
                if m[1] == "python":
                    samples.append((f"{doc.name}:{whole[:m.start()].count(chr(10)) + 1}", m[2]))
        self.assertGreater(len(samples), 10)
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "contoh.json").write_text(json.dumps(samples), encoding="utf-8")
            p = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "3", "--python", str(SKILL / "tests" / "blender_probe_docs.py"), "--", t],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=165)
            result = Path(t) / "hasil.json"
            self.assertTrue(result.is_file(), p.stdout[-2000:] + p.stderr[-2000:])
            failed = json.loads(result.read_text(encoding="utf-8"))
        self.assertEqual(failed, {}, "\n\n".join(f"{k}\n{v}" for k, v in failed.items()))
