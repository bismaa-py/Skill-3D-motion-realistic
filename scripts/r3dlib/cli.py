"""Perilaku bersama semua script: keluaran UTF-8 dan galat satu baris, bukan traceback."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .camera import CameraError
from .evidence import EvidenceError
from .imaging import ImageError
from .meshes import MeshError
from .motion import MotionError


class UsageError(ValueError):
    """Argumen atau keadaan proyek tidak memungkinkan perintah dijalankan."""


def run(main):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    try:
        code = main()
    except (UsageError, ImageError, MeshError, CameraError, MotionError, EvidenceError, OSError) as exc:
        print(f"Galat: {exc}", file=sys.stderr)
        code = 2
    except KeyboardInterrupt:
        code = 130
    sys.exit(code or 0)


def save_json(path, data):
    """Menulis hasil sebagai JSON. Foldernya dibuat bila belum ada, karena proyek baru selalu mulai kosong."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def table(rows, header):
    rows = [[str(c) for c in r] for r in rows]
    width = [max(len(r[i]) for r in rows + [header]) for i in range(len(header))]
    line = lambda r: "  ".join(c.ljust(w) for c, w in zip(r, width)).rstrip()
    return "\n".join([line(header), line(["-" * w for w in width]), *map(line, rows)])
