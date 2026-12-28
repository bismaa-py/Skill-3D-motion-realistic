"""Dokumen tidak boleh menyebut tautan, berkas, fungsi, atau opsi perintah yang tidak ada."""
import ast
import re
import subprocess
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = sorted([ROOT / "SKILL.md", *(ROOT / "references").glob("*.md"), *(ROOT / "examples").rglob("*.md"), *(ROOT / "templates").rglob("*.md")])
DOCS = [d for d in DOCS if "node_modules" not in d.parts]
BLENDER = ROOT / "templates" / "blender"
FENCE = re.compile(r"^```(\w*)\n(.*?)^```", re.S | re.M)


def text(path):
    return path.read_text(encoding="utf-8")


def slug(heading):
    """Aturan GitHub: huruf kecil, tanda baca dibuang, spasi menjadi tanda hubung."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def prose(path):
    return FENCE.sub("", text(path))


@lru_cache
def signatures(module):
    """Nama tingkat atas sebuah modul: fungsi menjadi himpunan nama argumennya, atau None bila menerima argumen bebas."""
    out = {}
    for n in ast.parse(text(BLENDER / f"{module}.py")).body:
        if isinstance(n, ast.FunctionDef):
            a = n.args
            out[n.name] = None if a.kwarg else {x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs)}
        elif isinstance(n, ast.ClassDef):
            out[n.name] = None
        elif isinstance(n, ast.Assign):
            out.update({x.id: None for t in n.targets for x in ast.walk(t) if isinstance(x, ast.Name)})
    return out


@lru_cache
def scripted():
    """Semua nama yang didefinisikan pustaka Python, contoh, dan JavaScript skill ini."""
    names = set(signatures("r3d_blender")) | set(signatures("material_recipes"))
    for f in (*(ROOT / "scripts").rglob("*.py"), *(ROOT / "examples").rglob("*.py")):
        names |= {n.name for n in ast.walk(ast.parse(text(f))) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for f in (ROOT / "templates").rglob("*.js*"):
        if "node_modules" not in f.parts and f.suffix in (".js", ".jsx"):
            names |= set(re.findall(r"(?:function|class|const|let)\s+(\w+)", text(f)))
            names |= set(re.findall(r"^\s+(?:async\s+)?(\w+)\([^)]*\)\s*\{", text(f), re.M))
    return names


@lru_cache
def help_text(script, command=None):
    args = [sys.executable, str(ROOT / "scripts" / script), *([command] if command else []), "--help"]
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return p.returncode, p.stdout


class Docs(unittest.TestCase):
    def every(self, find):
        """Menjalankan find(path) -> daftar masalah untuk semua dokumen, lalu melaporkan semuanya sekaligus."""
        wrong = [f"{d.relative_to(ROOT).as_posix()}: {w}" for d in DOCS for w in find(d)]
        self.assertEqual(wrong, [], "\n" + "\n".join(wrong))

    def test_every_link_and_anchor_resolves(self):
        def find(doc):
            for target in re.findall(r"\]\(([^)\s]+)\)", prose(doc)):
                if re.match(r"\w+:", target):
                    continue
                name, _, anchor = target.partition("#")
                path = (doc.parent / name).resolve() if name else doc
                if not path.exists():
                    yield f"tautan mati {target}"
                elif anchor and anchor not in {slug(h) for h in re.findall(r"^#+ (.+)$", FENCE.sub("", text(path)), re.M)}:
                    yield f"judul tidak ada {target}"
        self.every(find)

    def test_every_mentioned_file_exists(self):
        def find(doc):
            for code in re.findall(r"`([^`\n]+)`", prose(doc)):
                for path in re.findall(r"(?:SKILL/)?((?:templates|scripts|references|examples|tests|evals)/[\w./\-]*)", code):
                    if not (ROOT / path).exists():
                        yield f"berkas tidak ada {path}"
        self.every(find)

    def test_every_mentioned_function_exists(self):
        ordinary = {"print", "len", "range", "open", "dict", "clamp", "lerp", "mix", "render", "min", "max", "akar", "atan", "exp"}

        def find(doc):
            for name in re.findall(r"`(?:r3\.|recipes\.)?([a-zA-Z_]\w*)\((?:[^`]*)\)`", prose(doc)):
                if name not in scripted() | ordinary:
                    yield f"fungsi tidak ada {name}()"
        self.every(find)

    def test_python_examples_use_the_real_api(self):
        def find(doc):
            for language, code in FENCE.findall(text(doc)):
                if language != "python":
                    continue
                try:
                    tree = ast.parse(code)
                except SyntaxError as e:
                    yield f"contoh tidak bisa dibaca Python: {e}"
                    continue
                for n in ast.walk(tree):
                    if not (isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)):
                        continue
                    module = {"r3": "r3d_blender", "recipes": "material_recipes"}.get(n.value.id)
                    if module and n.attr not in signatures(module):
                        yield f"{n.value.id}.{n.attr} tidak ada"
                for n in ast.walk(tree):
                    f = n.func if isinstance(n, ast.Call) else None
                    module = {"r3": "r3d_blender", "recipes": "material_recipes"}.get(getattr(getattr(f, "value", None), "id", None))
                    allowed = signatures(module).get(f.attr) if module else None
                    for k in (n.keywords if allowed is not None else []):
                        if k.arg and k.arg not in allowed:
                            yield f"{n.func.attr}() tidak punya argumen {k.arg}"
        self.every(find)

    def test_every_command_option_exists(self):
        call = re.compile(r"(?:SKILL/scripts/)?([\w\-]+\.py)\"?((?: [^\n`]*)?)")

        def commands(doc):
            whole = text(doc).replace("\\\n", " ")
            blocks = [c for language, c in FENCE.findall(whole) if language in ("bash", "powershell", "")]
            lines = [line for b in blocks for line in b.splitlines()] + re.findall(r"`([^`\n]+)`", FENCE.sub("", whole))
            for line in lines:
                m = call.search(line)
                if m and (ROOT / "scripts" / m[1]).exists():
                    yield m[1], m[2].split(" -- ")[0].split(" | ")[0].split(" && ")[0]

        def find(doc):
            for script, rest in commands(doc):
                words = rest.split()
                known = help_text(script)[1]
                command = words[0] if words and re.fullmatch(r"[a-z][a-z\-]+", words[0]) and re.search(rf"[{{,]{words[0]}[,}}]", known) else None
                shown = help_text(script, command)[1] if command else known
                for option in re.findall(r"(?<!\S)(--[a-z][a-z0-9\-]*)", rest):
                    if not re.search(rf"{option}(?![\w\-])", shown):
                        yield f"{script} {command or ''} tidak punya opsi {option}"
        self.every(find)

    def test_skill_stays_short(self):
        self.assertLess(len(text(ROOT / "SKILL.md").splitlines()), 300)

    def test_no_placeholder_is_left(self):
        def find(doc):
            for bad in re.findall(r"\b(?:TODO|TBD|FIXME|lorem ipsum|coming soon)\b", text(doc), re.I):
                yield f"sisa {bad}"
        self.every(find)


if __name__ == "__main__":
    unittest.main()
