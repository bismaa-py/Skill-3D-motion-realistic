"""Format bukti pengukuran. Tiap bukti mencatat sidik jari file yang diukur, jadi hasil lama tidak bisa
dipakai untuk render atau mesh yang sudah berubah."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = "r3d-evidence/1"
KINDS = ("comparison", "geometry", "motion", "inspection", "web", "estimate")


class EvidenceError(ValueError):
    """Bukti rusak atau tidak lengkap."""


def fingerprint(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write(path, tool, kind, metrics, inputs, context=None, notes=None):
    if kind not in KINDS:
        raise EvidenceError(f"jenis bukti tidak dikenal: {kind}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    files = [{"path": str(Path(p).resolve()), "sha256": fingerprint(p)} for p in inputs]
    doc = {"schema": SCHEMA, "tool": tool, "kind": kind, "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "inputs": files, "context": context or {}, "metrics": metrics, "notes": notes or []}
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


@dataclass
class Evidence:
    path: Path
    kind: str
    metrics: dict
    context: dict = field(default_factory=dict)
    stale: str = ""


def load_all(folder):
    """Membaca semua bukti di folder. JSON lain diabaikan; JSON rusak dilaporkan."""
    folder = Path(folder)
    if not folder.is_dir():
        raise EvidenceError(f"folder bukti tidak ditemukan: {folder}")
    out = []
    for p in sorted(folder.glob("*.json")):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise EvidenceError(f"{p.name}: JSON rusak ({exc})") from exc
        if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
            continue
        if doc.get("kind") not in KINDS or not isinstance(doc.get("metrics"), dict):
            raise EvidenceError(f"{p.name}: isi bukti tidak lengkap (kind atau metrics)")
        stale = ""
        for f in doc.get("inputs", []):
            src = Path(f["path"])
            if not src.is_file():
                stale = f"{src.name} sudah tidak ada"
            elif fingerprint(src) != f["sha256"]:
                stale = f"{src.name} berubah setelah diukur"
        out.append(Evidence(p, doc["kind"], doc["metrics"], doc.get("context", {}), stale))
    return out
