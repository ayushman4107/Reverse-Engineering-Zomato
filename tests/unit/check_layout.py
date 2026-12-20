"""Check build inputs and internal documentation links without starting Docker."""
from pathlib import Path
from urllib.parse import unquote
import ast
import re

from tools.runtime import ROOT, image_files


def check():
    inputs = set(image_files())
    expected = {
        path.relative_to(ROOT).as_posix()
        for folder in ("apps", "backend", "database")
        for path in (ROOT / folder).rglob("*")
        if path.is_file() and path.suffix in {".py", ".html", ".css", ".js", ".png", ".json", ".md", ".sql"}
    }
    assert inputs == expected, sorted(inputs ^ expected)
    assert not any(re.match(r"phase\d+/", name) for name in inputs)
    for name in inputs:
        if not name.endswith(".py"):
            continue
        tree = ast.parse((ROOT / name).read_text(encoding="utf-8-sig"), filename=name)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("backend."):
                module = node.module.replace(".", "/")
                assert module + ".py" in inputs or module + "/__init__.py" in inputs, (name, module)
    links = 0
    for guide in ROOT.rglob("*.md"):
        if any(part in {".git", "node_modules", ".venv", "tools02"} for part in guide.parts):
            continue
        for url in re.findall(r"\]\(([^)]+)\)", guide.read_text(encoding="utf-8-sig")):
            if ":" in url:
                continue
            target = (guide.parent / unquote(url.split("#")[0])).resolve()
            assert target.is_relative_to(ROOT) and target.exists(), (guide, url)
            links += 1
    print(f"{len(inputs)} image inputs and {links} local documentation links checked")


if __name__ == "__main__":
    check()
