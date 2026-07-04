#!/usr/bin/env python3
"""
auth-unify build script
One-click: frontend build -> Docker image -> tar distribution package

Usage:
    python scripts/build.py              # Full build (frontend + Docker image + tar)
    python scripts/build.py --frontend   # Frontend only
    python scripts/build.py --docker     # Docker build + export tar only
    python scripts/build.py --clean      # Clean build artifacts
    python scripts/build.py --tag v1.0   # Specify image tag (default: latest)
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Force UTF-8 on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# -- Project root (parent of scripts/) -------------------------------
ROOT = Path(__file__).resolve().parent.parent

CLIENT_DIR = ROOT / "client"
SERVER_DIR = ROOT / "server"
BUILD_DIR = ROOT / "build"
DIST_DIR = CLIENT_DIR / "dist"

IMAGE_NAME = "auth-unify"
DEFAULT_TAG = "latest"

# ASCII-safe symbols
OK = "[OK]"
FAIL = "[FAIL]"
ARROW = "->"
BAR = "-" * 50
DBL = "=" * 50


# -- Helpers ---------------------------------------------------------

def run(cmd: list[str], cwd: Path | None = None, desc: str = "") -> None:
    label = f"  [{desc}]" if desc else ""
    print(f"  {ARROW} {' '.join(cmd)}{label}")
    # Windows needs shell=True to resolve npm/node etc.
    use_shell = sys.platform == "win32"
    result = subprocess.run(cmd, cwd=cwd, shell=use_shell)
    if result.returncode != 0:
        print(f"\n{FAIL} Command failed (exit={result.returncode}): {' '.join(cmd)}")
        sys.exit(result.returncode)


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def check_prerequisite(name: str, install_hint: str) -> None:
    if shutil.which(name) is None:
        print(f"{FAIL} Missing dependency: {name}")
        print(f"     Install: {install_hint}")
        sys.exit(1)


# -- Build steps ----------------------------------------------------

def clean() -> None:
    print(BAR)
    print("  Clean build artifacts")
    print(BAR)

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
        print(f"  {OK} Deleted {DIST_DIR.relative_to(ROOT)}")

    for tar_file in BUILD_DIR.glob("*.tar"):
        tar_file.unlink()
        print(f"  {OK} Deleted {tar_file.relative_to(ROOT)}")

    print()


def build_frontend() -> None:
    print(DBL)
    print("  [1/3] Build Frontend (Vite + React)")
    print(DBL)

    check_prerequisite("node", "https://nodejs.org")
    check_prerequisite("npm", "bundled with Node.js")

    if not (CLIENT_DIR / "node_modules").exists():
        print("  {ARROW} Installing frontend dependencies (npm ci)...")
        run(["npm", "ci", "--no-audit", "--no-fund"], cwd=CLIENT_DIR, desc="npm ci")
    else:
        print(f"  {OK} node_modules exists, skip install")

    print(f"  {ARROW} Building production bundle (vite build)...")
    run(["npm", "run", "build"], cwd=CLIENT_DIR, desc="vite build")

    if DIST_DIR.exists():
        dist_files = list(DIST_DIR.rglob("*"))
        print(f"  {OK} Frontend build done ({len(dist_files)} files)")
    else:
        print(f"  {FAIL} Frontend build failed: dist/ not found")
        sys.exit(1)
    print()


def build_docker(tag: str) -> None:
    print(DBL)
    print("  [2/3] Build Docker Image")
    print(DBL)

    check_prerequisite("docker", "https://docs.docker.com/get-docker/")

    full_tag = f"{IMAGE_NAME}:{tag}"

    run(
        ["docker", "build", "-t", full_tag, "."],
        cwd=ROOT,
        desc="docker build",
    )

    print(f"  {OK} Image built: {full_tag}")
    print()


def export_tar(tag: str) -> None:
    print(DBL)
    print("  [3/3] Export Distribution Package (docker save)")
    print(DBL)

    ensure_dir(BUILD_DIR)

    full_tag = f"{IMAGE_NAME}:{tag}"
    tar_name = f"{IMAGE_NAME}-docker.tar"
    tar_path = BUILD_DIR / tar_name

    run(
        ["docker", "save", "-o", str(tar_path), full_tag],
        desc="docker save",
    )

    size_mb = tar_path.stat().st_size / (1024 * 1024)
    print(f"  {OK} Image exported: {tar_path.relative_to(ROOT)} ({size_mb:.1f} MB)")

    _copy_deploy_files()
    print()


def _copy_deploy_files() -> None:
    ensure_dir(BUILD_DIR)

    files_to_copy = {
        ROOT / "server" / ".env.example": BUILD_DIR / ".env.example",
    }

    for src, dst in files_to_copy.items():
        if src.exists() and src.resolve() != dst.resolve():
            shutil.copy2(src, dst)
            print(f"  {OK} Copied {src.name} -> {dst.relative_to(ROOT)}")


# -- Entry point ----------------------------------------------------

def main() -> None:
    # Ensure we're running from project root
    os.chdir(ROOT)

    parser = argparse.ArgumentParser(
        description="auth-unify one-click build script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/build.py                  # Full build
  python scripts/build.py --tag v1.2.0    # Specify version tag
  python scripts/build.py --frontend      # Frontend only
  python scripts/build.py --docker        # Docker image only
  python scripts/build.py --clean         # Clean artifacts
        """,
    )
    parser.add_argument(
        "--tag", type=str, default=DEFAULT_TAG,
        help=f"Image tag (default: {DEFAULT_TAG})",
    )
    parser.add_argument(
        "--frontend", action="store_true",
        help="Build frontend only",
    )
    parser.add_argument(
        "--docker", action="store_true",
        help="Build Docker image and export tar only",
    )
    parser.add_argument(
        "--clean", action="store_true",
        help="Clean build artifacts",
    )

    args = parser.parse_args()

    print()
    print("=" * 54)
    print("  auth-unify Build Script".center(54))
    print("=" * 54)
    print()

    # Clean only
    if args.clean:
        clean()
        return

    # Frontend only
    if args.frontend:
        clean()
        build_frontend()
        print(BAR)
        print(f"  {OK} Frontend build complete")
        print(BAR)
        return

    # Docker only (skip local frontend build)
    if args.docker:
        build_docker(args.tag)
        export_tar(args.tag)
        print(BAR)
        print(f"  {OK} Docker build complete")
        print(BAR)
        return

    # -- Full build pipeline ----------------------------------------
    clean()
    build_frontend()
    build_docker(args.tag)
    export_tar(args.tag)

    # -- Summary ----------------------------------------------------
    tar_path = BUILD_DIR / f"{IMAGE_NAME}-docker.tar"
    size_str = ""
    if tar_path.exists():
        size_mb = tar_path.stat().st_size / (1024 * 1024)
        size_str = f"({size_mb:.1f} MB)"

    print("=" * 54)
    print(f"  {OK} BUILD COMPLETE!")
    print("=" * 54)
    print(f"  Image:    {IMAGE_NAME}:{args.tag}")
    print(f"  Package:  build/{IMAGE_NAME}-docker.tar {size_str}")
    print("  " + "-" * 46)
    print("  Deploy commands:")
    print(f"    docker load -i build/{IMAGE_NAME}-docker.tar")
    print(f"    cd build && docker compose up -d")
    print("=" * 54)
    print()


if __name__ == "__main__":
    main()
