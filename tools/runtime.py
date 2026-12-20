"""Build only the listed application files, never local data or test accounts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def image_files():
    names = (ROOT / "infrastructure/image-files.txt").read_text(encoding="utf8").splitlines()
    if not names or len(names) != len(set(names)):
        raise ValueError("Invalid Docker file list")
    for name in names:
        path = ROOT / name
        if not path.is_file() or path.resolve() != path or not path.is_relative_to(ROOT):
            raise ValueError(name)
    return names
