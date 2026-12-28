"""Alat bantu test: membuat mesh, gambar, dan kamera sintetis yang jawabannya diketahui."""
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))


def disk(h, w, cx, cy, r):
    yy, xx = np.mgrid[0:h, 0:w]
    return (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r


def ellipse(h, w, cx, cy, a, b):
    yy, xx = np.mgrid[0:h, 0:w]
    return ((xx - cx) / a) ** 2 + ((yy - cy) / b) ** 2 <= 1.0


def save_png(path, array):
    arr = np.clip(np.asarray(array, dtype=np.float64) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(arr).save(path)
    return Path(path)


def box(sx=1.0, sy=1.0, sz=1.0):
    """Kotak berpusat di origin, normal mengarah keluar."""
    x, y, z = sx / 2, sy / 2, sz / 2
    v = np.array([[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z],
                  [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]], dtype=np.float64)
    f = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7],
                  [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                  [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]], dtype=np.int64)
    return v, f


def sphere(radius=1.0, rings=48, segments=96):
    """Bola UV tertutup, normal keluar."""
    verts = [[0, 0, radius]]
    for i in range(1, rings):
        th = np.pi * i / rings
        for j in range(segments):
            ph = 2 * np.pi * j / segments
            verts.append([radius * np.sin(th) * np.cos(ph), radius * np.sin(th) * np.sin(ph), radius * np.cos(th)])
    verts.append([0, 0, -radius])
    faces = []
    last = len(verts) - 1
    for j in range(segments):
        faces.append([0, 1 + j, 1 + (j + 1) % segments])
    for i in range(rings - 2):
        a, b = 1 + i * segments, 1 + (i + 1) * segments
        for j in range(segments):
            k = (j + 1) % segments
            faces.append([a + j, b + j, b + k])
            faces.append([a + j, b + k, a + k])
    a = 1 + (rings - 2) * segments
    for j in range(segments):
        faces.append([a + j, last, a + (j + 1) % segments])
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int64)


def write_obj(path, v, f, uv=None):
    lines = [f"v {a:.9f} {b:.9f} {c:.9f}" for a, b, c in v]
    if uv is not None:
        lines += [f"vt {a:.9f} {b:.9f}" for a, b in uv]
        lines += ["f " + " ".join(f"{i + 1}/{i + 1}" for i in tri) for tri in f]
    else:
        lines += ["f " + " ".join(str(i + 1) for i in tri) for tri in f]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return Path(path)


def write_stl_binary(path, v, f):
    with open(path, "wb") as fh:
        fh.write(b"\0" * 80 + struct.pack("<I", len(f)))
        for tri in f:
            p = v[tri]
            n = np.cross(p[1] - p[0], p[2] - p[0])
            n = n / (np.linalg.norm(n) or 1.0)
            fh.write(struct.pack("<12fH", *n, *p[0], *p[1], *p[2], 0))
    return Path(path)


def write_ply_ascii(path, v, f):
    head = ["ply", "format ascii 1.0", f"element vertex {len(v)}", "property float x", "property float y",
            "property float z", f"element face {len(f)}", "property list uchar int vertex_indices", "end_header"]
    body = [f"{a:.9f} {b:.9f} {c:.9f}" for a, b, c in v] + [f"3 {a} {b} {c}" for a, b, c in f]
    Path(path).write_text("\n".join(head + body) + "\n", encoding="ascii")
    return Path(path)


def write_glb(path, v, f, scale=None, uv=None, extensions=None, color=None, copies=None):
    """copies: nomor material tiap salinan jaring, misalnya [0, 1] untuk dua salinan bertumpuk dengan material berbeda."""
    blobs, views, accessors = b"", [], []

    def add(data, target, comp, kind, count, extra=None):
        nonlocal blobs
        while len(blobs) % 4:
            blobs += b"\0"
        views.append({"buffer": 0, "byteOffset": len(blobs), "byteLength": len(data), "target": target})
        blobs += data
        accessors.append({"bufferView": len(views) - 1, "componentType": comp, "count": count, "type": kind, **(extra or {})})
        return len(accessors) - 1

    pos = v.astype("<f4")
    attrs = {"POSITION": add(pos.tobytes(), 34962, 5126, "VEC3", len(v),
                             {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()})}
    if uv is not None:
        attrs["TEXCOORD_0"] = add(uv.astype("<f4").tobytes(), 34962, 5126, "VEC2", len(uv))
    idx = add(f.astype("<u4").reshape(-1).tobytes(), 34963, 5125, "SCALAR", f.size)
    prim = {"attributes": attrs, "indices": idx}
    if extensions:
        prim["extensions"] = {name: {} for name in extensions}
    node = {"mesh": 0, "name": "objek"}
    if scale:
        node["scale"] = [scale] * 3
    gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [node],
            "meshes": [{"name": "objek", "primitives": [prim]}], "accessors": accessors, "bufferViews": views,
            "buffers": [{"byteLength": len(blobs)}]}
    if color:
        gltf["materials"] = [{"name": "cat", "pbrMetallicRoughness": {"baseColorFactor": list(color), "metallicFactor": 0, "roughnessFactor": 0.6}}]
        prim["material"] = 0
    if copies:
        gltf["meshes"][0]["primitives"] = [{**prim, "material": i} for i in copies]
        gltf["materials"] = [{"name": f"bahan{i}"} for i in range(max(copies) + 1)]
    if extensions:
        gltf["extensionsUsed"] = gltf["extensionsRequired"] = list(extensions)
    js = json.dumps(gltf).encode()
    js += b" " * (-len(js) % 4)
    blobs += b"\0" * (-len(blobs) % 4)
    total = 12 + 8 + len(js) + 8 + len(blobs)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, total))
        fh.write(struct.pack("<I4s", len(js), b"JSON") + js)
        fh.write(struct.pack("<I4s", len(blobs), b"BIN\0") + blobs)
    return Path(path)


def write_pdf(path, pages):
    """PDF kecil tanpa pustaka. pages: (lebar, tinggi, perintah gambar) tiap halaman; titik nolnya di kiri bawah."""
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    parts = ["<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Count {len(pages)} /Kids [{kids}] >>"]
    for i, (w, h, draw) in enumerate(pages):
        parts += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {h}] /Contents {4 + 2 * i} 0 R /Resources << >> >>",
                  f"<< /Length {len(draw)} >>\nstream\n{draw}\nendstream"]
    out, at = b"%PDF-1.4\n", []
    for n, body in enumerate(parts, 1):
        at.append(len(out))
        out += f"{n} 0 obj\n{body}\nendobj\n".encode()
    table = f"xref\n0 {len(parts) + 1}\n0000000000 65535 f \n" + "".join(f"{a:010d} 00000 n \n" for a in at)
    Path(path).write_bytes(out + f"{table}trailer\n<< /Size {len(parts) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF\n".encode())
    return Path(path)


def run_cli(script, *args, cwd=None, timeout=120):
    """Menjalankan script skill sebagai proses terpisah, persis seperti pemakaian nyata."""
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], cwd=cwd, timeout=timeout,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
