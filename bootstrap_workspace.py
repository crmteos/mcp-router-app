"""Seed persistent writable workspace from a read-only project mount once."""
import os
import shutil
from pathlib import Path

SOURCE = Path(os.environ.get("CODER_SOURCE", "/repo")).resolve()
TARGET = Path(os.environ.get("CODER_WORKSPACE", "/workspace")).resolve()
EXCLUDED = {".git", ".env", ".venv", "__pycache__", "node_modules", ".pytest_cache", "sandbox/runs", "memory"}


def ignored(directory, names):
    rel = Path(directory).resolve().relative_to(SOURCE)
    blocked = set()
    for name in names:
        child = (rel / name).as_posix().lower()
        if name.lower() in EXCLUDED or name.lower().startswith(".env") or any(child == x or child.startswith(x + "/") for x in EXCLUDED):
            blocked.add(name)
    return blocked


def main():
    if not SOURCE.is_dir() or not TARGET.is_dir():
        raise SystemExit("source/workspace mount is missing")
    if (TARGET / ".git").exists():
        return
    for item in SOURCE.iterdir():
        if item.name.lower() in EXCLUDED or item.name.lower().startswith(".env"):
            continue
        dst = TARGET / item.name
        if item.is_dir():
            shutil.copytree(item, dst, ignore=ignored, dirs_exist_ok=True)
        elif item.is_file():
            shutil.copy2(item, dst)
    from dulwich import porcelain
    repo = porcelain.init(str(TARGET))
    porcelain.add(repo, paths=[p.relative_to(TARGET).as_posix() for p in TARGET.rglob("*")
        if p.is_file() and ".git" not in p.parts])
    porcelain.commit(repo, message=b"Initialize isolated agent workspace baseline",
                     author=b"Routing Coder Bootstrap <routing-coder@localhost>")


if __name__ == "__main__":
    main()
