"""Copy approved routing inputs into the agent's isolated writable workspace."""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = Path(__import__("os").environ.get("CODER_WORKSPACE", str(ROOT / "workspace"))).resolve()
ALLOWED = ("config", "routers", "callbacks", "tests")


def seed():
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    copied = []
    for name in ALLOWED:
        src = ROOT / name
        if not src.exists():
            continue
        dst = WORKSPACE / name
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".env*", ".git", "__pycache__", ".venv", "node_modules"))
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        copied.append(name)
    return copied


if __name__ == "__main__":
    print("Seeded approved routing inputs:", ", ".join(seed()) or "none found")
