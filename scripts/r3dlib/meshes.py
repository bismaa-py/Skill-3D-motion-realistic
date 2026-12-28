"""Membaca GLB/GLTF/OBJ/STL/PLY dan mengukur geometrinya. Satuan mengikuti file; glTF selalu meter."""
from __future__ import annotations

import base64
import json
import struct
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

import numpy as np


class MeshError(ValueError):
    """Mesh tidak bisa dibaca atau tidak bisa diukur."""


@dataclass
class Mesh:
    vertices: np.ndarray
    faces: np.ndarray
    uvs: np.ndarray | None = None              # (M, 3, 2), per sudut segitiga
    parts: list = field(default_factory=list)  # [(nama, wajah_awal, wajah_akhir)]
    up: int = 2
    sheets: np.ndarray | None = None           # (M,), nomor material; tiap material punya bidang UV sendiri

    def __post_init__(self):
        self.vertices = np.asarray(self.vertices, dtype=np.float64).reshape(-1, 3)
        self.faces = np.asarray(self.faces, dtype=np.int64).reshape(-1, 3)
        if not len(self.faces):
            raise MeshError("mesh tidak punya permukaan (0 segitiga)")
        if self.faces.min() < 0 or self.faces.max() >= len(self.vertices):
            raise MeshError("indeks permukaan menunjuk vertex yang tidak ada")
        if not np.isfinite(self.vertices).all():
            raise MeshError("ada koordinat vertex NaN atau tak hingga")

    @property
    def bounds(self):
        used = self.vertices[np.unique(self.faces)]
        return used.min(0), used.max(0)

    @property
    def dimensions(self):
        lo, hi = self.bounds
        return hi - lo

    @property
    def triangles(self):
        return self.vertices[self.faces]

    def part(self, name):
        for n, a, b in self.parts:
            if n == name:
                return Mesh(self.vertices, self.faces[a:b], None if self.uvs is None else self.uvs[a:b],
                            [(n, 0, b - a)], self.up, None if self.sheets is None else self.sheets[a:b])
        raise MeshError(f"bagian '{name}' tidak ada. Yang tersedia: {', '.join(p[0] for p in self.parts) or '-'}")


# ---------------------------------------------------------------- pembaca file

def load(path):
    path = Path(path)
    if not path.is_file():
        raise MeshError(f"{path.name}: file tidak ditemukan di {path.parent}")
    readers = {".obj": _obj, ".stl": _stl, ".ply": _ply, ".glb": _gltf, ".gltf": _gltf}
    reader = readers.get(path.suffix.lower())
    if reader is None:
        raise MeshError(f"format {path.suffix or '(tanpa ekstensi)'} belum didukung. "
                        f"Ekspor ke salah satu dari: {', '.join(readers)}")
    try:
        return reader(path)
    except MeshError as exc:
        raise MeshError(f"{path.name}: {exc}") from exc
    except (struct.error, ValueError, IndexError, KeyError, TypeError, OSError) as exc:
        raise MeshError(f"{path.name}: isi file rusak atau tidak lengkap ({type(exc).__name__}: {exc})") from exc


def z_up(mesh, up="auto"):
    """glTF dan OBJ memakai Y ke atas; semua pengukuran dan kamera di sini memakai Z ke atas, seperti Blender."""
    if (up == "auto" and mesh.up == 1) or up == "y":
        mesh.vertices = mesh.vertices[:, [0, 2, 1]] * [1, -1, 1]
        mesh.up = 2
    return mesh


def _obj(path):
    verts, tex, faces, fuv, parts = [], [], [], [], []
    name, start = path.stem, 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        t = line.split()
        if not t or t[0].startswith("#"):
            continue
        if t[0] == "v":
            verts.append([float(x) for x in t[1:4]])
        elif t[0] == "vt":
            tex.append([float(t[1]), float(t[2])])
        elif t[0] in ("o", "g"):
            if len(faces) > start:
                parts.append((name, start, len(faces)))
            name, start = " ".join(t[1:]) or path.stem, len(faces)
        elif t[0] == "f":
            corner = []
            for c in t[1:]:
                q = c.split("/")
                vi = int(q[0])
                ti = int(q[1]) if len(q) > 1 and q[1] else 0
                corner.append((vi - 1 if vi > 0 else len(verts) + vi, ti - 1 if ti > 0 else (len(tex) + ti if ti else -1)))
            for i in range(1, len(corner) - 1):
                tri = (corner[0], corner[i], corner[i + 1])
                faces.append([c[0] for c in tri])
                fuv.append([c[1] for c in tri])
    if len(faces) > start:
        parts.append((name, start, len(faces)))
    uvs = None
    if tex and faces and np.min(fuv) >= 0:
        uvs = np.asarray(tex)[np.asarray(fuv)]
    return Mesh(verts, faces, uvs, parts, up=1)


def _stl(path):
    raw = path.read_bytes()
    if len(raw) < 84:
        raise MeshError("STL terpotong")
    n = struct.unpack_from("<I", raw, 80)[0]
    if len(raw) == 84 + 50 * n:
        rec = np.frombuffer(raw, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84)
        pts = rec["v"].astype(np.float64).reshape(-1, 3)
    elif raw.lstrip()[:5].lower() == b"solid":
        pts = np.array([[float(x) for x in ln.split()[1:4]] for ln in raw.decode("ascii", "replace").splitlines()
                        if ln.strip().startswith("vertex")])
        if not len(pts) or len(pts) % 3:
            raise MeshError("STL ASCII terpotong")
    else:
        raise MeshError(f"STL terpotong: header menyebut {n} segitiga, ukuran file tidak cocok")
    v, inv = np.unique(pts, axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    return Mesh(v, f, None, [(path.stem, 0, len(f))])


_PLY = {"char": "i1", "int8": "i1", "uchar": "u1", "uint8": "u1", "short": "i2", "int16": "i2", "ushort": "u2",
        "uint16": "u2", "int": "i4", "int32": "i4", "uint": "u4", "uint32": "u4", "float": "f4", "float32": "f4",
        "double": "f8", "float64": "f8"}


def _ply(path):
    raw = path.read_bytes()
    end = raw.find(b"end_header")
    if not raw.startswith(b"ply") or end < 0:
        raise MeshError("bukan PLY yang valid")
    body = raw.index(b"\n", end) + 1
    fmt, elements = None, []
    for line in raw[:end].decode("ascii", "replace").splitlines():
        t = line.split()
        if t[:1] == ["format"]:
            fmt = t[1]
        elif t[:1] == ["element"]:
            elements.append([t[1], int(t[2]), []])
        elif t[:1] == ["property"]:
            elements[-1][2].append(t[1:])
    verts, faces = None, []
    if fmt == "ascii":
        rows = iter(raw[body:].decode("ascii", "replace").splitlines())
        for name, count, props in elements:
            data = [next(rows).split() for _ in range(count)]
            if name == "vertex":
                cols = [i for i, p in enumerate(props) if p[-1] in ("x", "y", "z")]
                verts = np.array([[float(r[i]) for i in cols] for r in data])
            elif name == "face":
                for r in data:
                    k = int(r[0])
                    idx = [int(x) for x in r[1:k + 1]]
                    faces += [[idx[0], idx[i], idx[i + 1]] for i in range(1, k - 1)]
    else:
        e = "<" if fmt == "binary_little_endian" else ">"
        pos = body
        for name, count, props in elements:
            if any(p[0] == "list" for p in props):
                for _ in range(count):
                    for p in props:
                        if p[0] == "list":
                            c = np.dtype(e + _PLY[p[1]])
                            k = int(np.frombuffer(raw, c, 1, pos)[0])
                            pos += c.itemsize
                            d = np.dtype(e + _PLY[p[2]])
                            idx = np.frombuffer(raw, d, k, pos).astype(int).tolist()
                            pos += d.itemsize * k
                            if name == "face" and p[3] in ("vertex_indices", "vertex_index"):
                                faces += [[idx[0], idx[i], idx[i + 1]] for i in range(1, k - 1)]
                        else:
                            pos += np.dtype(_PLY[p[0]]).itemsize
            else:
                dt = np.dtype([(p[1], e + _PLY[p[0]]) for p in props])
                rec = np.frombuffer(raw, dt, count, pos)
                pos += dt.itemsize * count
                if name == "vertex":
                    verts = np.stack([rec[c].astype(np.float64) for c in "xyz"], axis=1)
    if verts is None:
        raise MeshError("PLY tanpa elemen vertex")
    return Mesh(verts, faces, None, [(path.stem, 0, len(faces))])


_COMP = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def container(path):
    """(JSON, daftar buffer) sebuah GLB atau glTF."""
    raw = path.read_bytes()
    blob = None
    if raw[:4] == b"glTF":
        total = struct.unpack_from("<I", raw, 8)[0]
        if total > len(raw):
            raise MeshError("GLB terpotong")
        pos, js = 12, None
        while pos + 8 <= total:
            size, kind = struct.unpack_from("<I4s", raw, pos)
            chunk = raw[pos + 8:pos + 8 + size]
            if kind == b"JSON":
                js = json.loads(chunk)
            elif kind == b"BIN\0":
                blob = chunk
            pos += 8 + size
    else:
        js = json.loads(raw)
    if js is None:
        raise MeshError("GLB tanpa bagian JSON")
    buffers = []
    for b in js.get("buffers", []):
        uri = b.get("uri")
        if uri is None:
            buffers.append(blob)
        elif uri.startswith("data:"):
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            buffers.append((path.parent / unquote(uri)).read_bytes())
    return js, buffers


def _gltf(path):
    js, buffers = container(path)
    blocked = {"KHR_draco_mesh_compression": "Draco", "EXT_meshopt_compression": "Meshopt",
               "KHR_meshopt_compression": "Meshopt"}
    for ext, label_ in blocked.items():
        if ext in js.get("extensionsUsed", []):
            raise MeshError(f"mesh dikompresi {label_}. Ukur versi tanpa kompresi, lalu kompres setelah lulus validasi")

    def read(i):
        a = js["accessors"][i]
        width, dt = _WIDTH[a["type"]], np.dtype(_COMP[a["componentType"]])
        if "bufferView" not in a:
            out = np.zeros((a["count"], width))
        else:
            bv = js["bufferViews"][a["bufferView"]]
            off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
            stride = bv.get("byteStride") or dt.itemsize * width
            need = off + stride * (a["count"] - 1) + dt.itemsize * width
            if need > len(buffers[bv["buffer"]]):
                raise MeshError("data buffer glTF lebih pendek dari yang dijanjikan")
            out = np.ndarray((a["count"], width), dt, buffers[bv["buffer"]], off, (stride, dt.itemsize)).astype(np.float64)
        if a.get("normalized"):
            out = np.maximum(out / np.iinfo(dt).max, -1.0)
        return out

    def matrix(n):
        if "matrix" in n:
            return np.array(n["matrix"], dtype=np.float64).reshape(4, 4).T
        x, y, z, w = n.get("rotation", [0, 0, 0, 1])
        r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m = np.eye(4)
        m[:3, :3] = r * np.array(n.get("scale", [1, 1, 1]))
        m[:3, 3] = n.get("translation", [0, 0, 0])
        return m

    verts, faces, uvs, sheets, parts, base, count = [], [], [], [], [], 0, 0
    has_uv = True
    nodes = js.get("nodes", [])
    scene = js.get("scenes", [{"nodes": list(range(len(nodes)))}])[js.get("scene", 0)]
    stack = [(i, np.eye(4)) for i in reversed(scene.get("nodes", []))]
    while stack:
        i, parent = stack.pop()
        n = nodes[i]
        m = parent @ matrix(n)
        stack += [(c, m) for c in reversed(n.get("children", []))]
        if "mesh" not in n:
            continue
        begin = count
        for prim in js["meshes"][n["mesh"]]["primitives"]:
            if prim.get("mode", 4) != 4:
                continue
            p = read(prim["attributes"]["POSITION"])
            f = (read(prim["indices"]) if "indices" in prim else np.arange(len(p))).astype(np.int64).reshape(-1, 3)
            if np.linalg.det(m[:3, :3]) < 0:
                f = f[:, ::-1]
            verts.append(p @ m[:3, :3].T + m[:3, 3])
            faces.append(f + base)
            sheets.append(np.full(len(f), prim.get("material", -1)))
            if "TEXCOORD_0" in prim["attributes"]:
                uvs.append(read(prim["attributes"]["TEXCOORD_0"])[f])
            else:
                has_uv = False
            base += len(p)
            count += len(f)
        if count > begin:
            parts.append((n.get("name") or js["meshes"][n["mesh"]].get("name") or f"node{i}", begin, count))
    if not faces:
        raise MeshError("glTF tidak berisi mesh segitiga")
    return Mesh(np.vstack(verts), np.vstack(faces), np.vstack(uvs) if has_uv and uvs else None, parts, up=1,
                sheets=np.concatenate(sheets))


# ---------------------------------------------------------------- ukuran dasar

def weld(mesh, tolerance=1e-6):
    """Menyatukan vertex yang berimpit (UV/normal split memecah vertex). Toleransi relatif ke diagonal."""
    diag = float(np.linalg.norm(mesh.dimensions)) or 1.0
    key = np.round(mesh.vertices / (diag * tolerance)).astype(np.int64)
    _, index, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return mesh.vertices[index], inv.reshape(-1)[mesh.faces]


def volume(mesh):
    """Volume bertanda (teorema divergensi). Hanya bermakna bila mesh tertutup."""
    t = mesh.triangles - mesh.vertices[mesh.faces[0, 0]]
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6.0)


def triangle_areas(mesh):
    t = mesh.triangles
    return 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)


def area(mesh):
    return float(triangle_areas(mesh).sum())


def topology(mesh):
    """Topologi per objek. Dua benda yang bersinggungan, misalnya kaca dan cairan, tidak dianggap satu permukaan."""
    if len(mesh.parts) < 2:
        return {**_topology(mesh), "problem_parts": []}
    each = {name: _topology(mesh.part(name)) for name, _, _ in mesh.parts}
    total = {k: sum(t[k] for t in each.values()) for k, v in next(iter(each.values())).items() if type(v) is int}
    return {**total, "watertight": all(t["watertight"] for t in each.values()), "inverted": any(t["inverted"] for t in each.values()),
            "problem_parts": [n for n, t in each.items() if not t["watertight"] or t["inverted"]]}


def _topology(mesh):
    v, f = weld(mesh)
    degenerate = (f[:, 0] == f[:, 1]) | (f[:, 1] == f[:, 2]) | (f[:, 2] == f[:, 0])
    span = np.linalg.norm(v[f].max(1) - v[f].min(1), axis=1)
    n = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    degenerate |= n <= 1e-12 * np.maximum(span, 1e-30) ** 2
    good = f[~degenerate]
    if not len(good):
        raise MeshError("semua segitiga degenerate (luas nol)")
    dup = len(good) - len(np.unique(np.sort(good, axis=1), axis=0))
    e = np.concatenate([good[:, [0, 1]], good[:, [1, 2]], good[:, [2, 0]]])
    lo, hi = e.min(1), e.max(1)
    key = lo * len(v) + hi
    direction = np.where(e[:, 0] < e[:, 1], 1, -1)
    uniq, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    balance = np.bincount(inv, weights=direction)
    boundary_, nonman = int((cnt == 1).sum()), int((cnt > 2).sum())
    inconsistent = int(((cnt == 2) & (balance != 0)).sum())
    # komponen: penyebaran label minimum antar segitiga yang berbagi vertex
    lab = np.arange(len(v))
    while True:
        m = lab[good].min(1)
        new = lab.copy()
        np.minimum.at(new, good.reshape(-1), np.repeat(m, 3))
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    watertight = boundary_ == 0 and nonman == 0 and inconsistent == 0
    return {"vertices": int(len(v)), "faces": int(len(mesh.faces)), "boundary_edges": boundary_,
            "non_manifold_edges": nonman, "inconsistent_edges": inconsistent, "degenerate_faces": int(degenerate.sum()),
            "duplicate_faces": int(dup), "components": int(len(np.unique(lab[good]))), "watertight": bool(watertight),
            "inverted": bool(volume(mesh) < 0)}


def section(mesh, axis, at):
    """Irisan bidang tegak lurus sumbu: lebar pada dua sumbu lain, keliling, dan luas."""
    t = mesh.triangles
    d = t[:, :, axis] - at
    d = np.where(np.abs(d) < 1e-12, 1e-12, d)
    side = d > 0
    hit = side.any(1) & ~side.all(1)
    if not hit.any():
        lo, hi = mesh.bounds
        raise MeshError(f"bidang irisan {at:g} di luar mesh (rentang {lo[axis]:g} sampai {hi[axis]:g})")
    t, d, side = t[hit], d[hit], side[hit]
    lone = np.where(side.sum(1) == 1, np.argmax(side, 1), np.argmin(side, 1))
    r = np.arange(len(t))
    pts = []
    for k in (1, 2):
        o = (lone + k) % 3
        u = d[r, lone] / (d[r, lone] - d[r, o])
        pts.append(t[r, lone] + u[:, None] * (t[r, o] - t[r, lone]))
    a, b = pts
    flip = ~side[r, lone]
    a, b = np.where(flip[:, None], b, a), np.where(flip[:, None], a, b)
    other = [i for i in range(3) if i != axis]
    a, b = a[:, other], b[:, other]
    both = np.vstack([a, b])
    return {"axis": axis, "at": float(at), "axes": other, "extent": (both.max(0) - both.min(0)).tolist(),
            "area": abs(float((a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]).sum() / 2)),
            "perimeter": float(np.linalg.norm(a - b, axis=1).sum())}


# ---------------------------------------------------------------- jarak antar permukaan

def sample_surface(mesh, n, seed=0):
    rng = np.random.default_rng(seed)
    w = triangle_areas(mesh)
    t = mesh.triangles[rng.choice(len(w), n, p=w / w.sum())]
    r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
    return (1 - r1)[:, None] * t[:, 0] + (r1 * (1 - r2))[:, None] * t[:, 1] + (r1 * r2)[:, None] * t[:, 2]


class SurfaceIndex:
    """Titik terdekat yang eksak pada mesh. Segitiga dikelompokkan menurut letaknya; kelompok yang pasti lebih
    jauh dari jawaban sementara dilewati."""

    def __init__(self, mesh, size=32):
        t = mesh.triangles[triangle_areas(mesh) > 0]
        c = t.mean(1)
        lo = c.min(0)
        q = ((c - lo) / max(float((c.max(0) - lo).max()), 1e-30) * 1023).astype(np.int64)
        code = np.zeros(len(q), dtype=np.int64)
        for bit in range(10):  # urutan Morton: segitiga berdekatan jadi bersebelahan
            for axis in range(3):
                code |= ((q[:, axis] >> bit) & 1) << (3 * bit + axis)
        t = t[np.argsort(code, kind="stable")]
        pad = -len(t) % size
        self.groups = np.concatenate([t, np.repeat(t[-1:], pad, axis=0)]).reshape(-1, size, 3, 3)
        flat = self.groups.reshape(len(self.groups), -1, 3)
        self.centre = (flat.min(1) + flat.max(1)) / 2
        self.radius = np.linalg.norm(flat - self.centre[:, None], axis=2).max(1)

    def query(self, points, chunk=1000):
        dist, near = np.empty(len(points)), np.empty((len(points), 3))
        for i in range(0, len(points), chunk):
            dist[i:i + chunk], near[i:i + chunk] = self._chunk(points[i:i + chunk])
        return dist, near

    def _chunk(self, q):
        c = self.centre
        d = np.sqrt(np.maximum((q ** 2).sum(1)[:, None] + (c ** 2).sum(1)[None] - 2 * q @ c.T, 0)) - self.radius
        best, near = np.full(len(q), np.inf), np.zeros_like(q)
        done, width = 0, min(12, len(c))
        while done < len(c):
            order = np.argpartition(d, width - 1, axis=1)[:, :width] if width < len(c) else np.tile(np.arange(len(c)), (len(q), 1))
            order = np.take_along_axis(order, np.argsort(np.take_along_axis(d, order, 1), axis=1), 1)
            for k in range(done, width):
                g = order[:, k]
                active = np.nonzero(d[np.arange(len(q)), g] < best)[0]
                if not len(active):
                    return best, near
                n = self.groups.shape[1]
                dd, pp = _point_triangle(np.repeat(q[active], n, axis=0), self.groups[g[active]].reshape(-1, 3, 3))
                dd = dd.reshape(-1, n)
                j = dd.argmin(1)
                r = np.arange(len(active))
                better = dd[r, j] < best[active]
                best[active[better]] = dd[r, j][better]
                near[active[better]] = pp.reshape(-1, n, 3)[r, j][better]
            done, width = width, min(width * 4, len(c))
        return best, near


def _point_triangle(p, t):
    """Jarak dan titik terdekat pada segitiga (berpasangan)."""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    dot = lambda x, y: np.einsum("ij,ij->i", x, y)
    n = np.cross(ab, ac)
    nn = np.maximum(dot(n, n), 1e-300)
    v, w = dot(np.cross(ap, ac), n) / nn, dot(np.cross(ab, ap), n) / nn
    inside = (v >= 0) & (w >= 0) & (v + w <= 1)
    near = a + v[:, None] * ab + w[:, None] * ac
    best = np.where(inside, np.linalg.norm(p - near, axis=1), np.inf)
    for s, e in ((a, b), (b, c), (c, a)):
        d = e - s
        u = np.clip(dot(p - s, d) / np.maximum(dot(d, d), 1e-300), 0, 1)
        q = s + u[:, None] * d
        r = np.linalg.norm(p - q, axis=1)
        better = r < best
        best, near = np.where(better, r, best), np.where(better[:, None], q, near)
    return best, near


def _rigid(p, q):
    cp, cq = p.mean(0), q.mean(0)
    u, _, vt = np.linalg.svd((p - cp).T @ (q - cq))
    d = np.sign(np.linalg.det(vt.T @ u.T))
    r = vt.T @ np.diag([1, 1, d]) @ u.T
    return r, cq - r @ cp


def surface_distance(mesh, reference, samples=12000, seed=0, align="none"):
    """Jarak permukaan dua arah. align: none | center | icp (rigid, skala tidak pernah diubah)."""
    a = Mesh(mesh.vertices.copy(), mesh.faces)
    if align not in ("none", "center", "icp"):
        raise MeshError(f"align tidak dikenal: {align}")
    if align != "none":
        lo, hi = a.bounds
        rlo, rhi = reference.bounds
        a.vertices += (rlo + rhi) / 2 - (lo + hi) / 2
    target = SurfaceIndex(reference)
    if align == "icp":
        p, last = sample_surface(a, 1500, seed), np.inf
        for _ in range(60):
            d, q = target.query(p)
            keep = d <= np.percentile(d, 90)
            r, t = _rigid(p[keep], q[keep])
            p, a.vertices = p @ r.T + t, a.vertices @ r.T + t
            if abs(last - d.mean()) < 1e-5 * max(last, 1e-12):
                break
            last = d.mean()
    d = np.concatenate([target.query(sample_surface(a, samples, seed + 1))[0],
                        SurfaceIndex(a).query(sample_surface(reference, samples, seed + 2))[0]])
    diag = float(np.linalg.norm(reference.dimensions)) or 1.0
    return {"mean": float(d.mean()), "rms": float(np.sqrt((d ** 2).mean())), "p95": float(np.percentile(d, 95)),
            "max": float(d.max()), "mean_relative": float(d.mean() / diag), "p95_relative": float(np.percentile(d, 95) / diag),
            "samples": int(samples), "align": align}


# ---------------------------------------------------------------- UV

def _uv_hits(uv, raster):
    """Berapa segitiga yang menutupi tiap piksel satu bidang UV, dihitung di pusat piksel.

    Uji sisinya membuat segitiga bertetangga tidak dianggap tumpang tindih.
    """
    lo, hi = uv.reshape(-1, 2).min(0), uv.reshape(-1, 2).max(0)
    grid = (uv - lo) / np.maximum(hi - lo, 1e-12) * raster
    x0, y0 = np.maximum(np.floor(grid.min(1)), 0).astype(np.int64).T
    x1, y1 = np.minimum(np.ceil(grid.max(1)), raster).astype(np.int64).T
    wide, tall = np.maximum(x1 - x0, 0), np.maximum(y1 - y0, 0)
    count = wide * tall
    hits = np.zeros(raster * raster, dtype=np.int64)
    ends = np.cumsum(count)
    start = 0
    while start < len(grid):  # pasangan segitiga-piksel diproses per potongan agar memori terjaga
        stop = max(start + 1, int(np.searchsorted(ends, (ends[start - 1] if start else 0) + 2_000_000)))
        n = count[start:stop]
        tri = np.repeat(np.arange(start, stop), n)
        offset = np.arange(len(tri)) - np.repeat(np.cumsum(n) - n, n)
        ix, iy = x0[tri] + offset % np.maximum(wide[tri], 1), y0[tri] + offset // np.maximum(wide[tri], 1)
        g = grid[tri]
        s = np.stack([(g[:, (i + 1) % 3, 0] - g[:, i, 0]) * (iy + 0.5 - g[:, i, 1])
                      - (g[:, (i + 1) % 3, 1] - g[:, i, 1]) * (ix + 0.5 - g[:, i, 0]) for i in range(3)])
        inside = (s > 1e-9).all(0) | (s < -1e-9).all(0)
        hits += np.bincount(iy[inside] * raster + ix[inside], minlength=raster * raster)
        start = stop
    return hits


def uv_report(mesh, raster=512):
    """Regangan, kerapatan texel, dan tumpang tindih UV. None bila mesh tidak punya UV.

    Kerapatan dan tumpang tindih dinilai per material: dua material punya teksturnya sendiri, jadi UV-nya boleh berimpit.
    """
    if mesh.uvs is None:
        return None
    t, uv = mesh.triangles, mesh.uvs
    _, sheet = np.unique(np.zeros(len(t), int) if mesh.sheets is None else mesh.sheets, return_inverse=True)
    e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    u1, u2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    a3 = 0.5 * np.linalg.norm(np.cross(e1, e2), axis=1)
    a2 = 0.5 * (u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0])
    ok = (a3 > 1e-14 * max(a3.max(), 1e-30)) & (np.abs(a2) > 1e-14)
    if not ok.any():
        raise MeshError("UV ada tetapi luasnya nol: unwrap belum dilakukan")
    # Jacobian UV -> 3D per segitiga; rasio nilai singularnya adalah regangan.
    det = 2 * a2[ok]
    du = (e1[ok] * u2[ok][:, 1:2] - e2[ok] * u1[ok][:, 1:2]) / det[:, None]
    dv = (e2[ok] * u1[ok][:, 0:1] - e1[ok] * u2[ok][:, 0:1]) / det[:, None]
    p, q, r = (du * du).sum(1), (du * dv).sum(1), (dv * dv).sum(1)
    root = np.sqrt(np.maximum((p - r) ** 2 + 4 * q * q, 0))
    smax, smin = np.sqrt((p + r + root) / 2), np.sqrt(np.maximum((p + r - root) / 2, 1e-300))
    w = a3[ok] / a3[ok].sum()
    ratio = smax / smin
    density = np.sqrt(np.abs(a2[ok]) / a3[ok])
    mean = float((w * density).sum())
    area = np.bincount(sheet[ok], w)
    own = (np.bincount(sheet[ok], w * density) / np.maximum(area, 1e-300))[sheet[ok]]  # kerapatan rata-rata material masing-masing
    order = np.argsort(ratio)
    p95 = float(ratio[order][min(np.searchsorted(np.cumsum(w[order]), 0.95), len(w) - 1)])
    used = double = 0
    for k in range(sheet.max() + 1):
        hits = _uv_hits(uv[sheet == k], raster)
        used += int((hits > 0).sum())
        double += int((hits > 1).sum())
    return {"stretch_mean": float((w * ratio).sum()), "stretch_p95": p95,
            "density_variation": float(np.sqrt((w * (density / own - 1) ** 2).sum())),
            "overlap_fraction": double / used if used else 0.0,
            "coverage": used / raster ** 2 / (int(sheet.max()) + 1),
            "uv_min": uv.reshape(-1, 2).min(0).tolist(), "uv_max": uv.reshape(-1, 2).max(0).tolist(),
            "zero_area_faces": int((~ok).sum()), "texels_per_unit_at_1k": 1024 * mean}
