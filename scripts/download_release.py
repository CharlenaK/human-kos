#!/usr/bin/env python3
"""
Download & SHA-256 verify Human KOS release databases from GitHub Releases.

Zero external dependencies (Python 3.9+ stdlib only).
Uses `gh` CLI automatically when available, or falls back to HTTPS download
(supports both public repos and private repos via GitHub REST API + token).

Directory layout created under `--out-dir` (default: `./data`):
    <out-dir>/
    ├── human_kos_core.sqlite
    └── human_kos_ext/
        ├── aat.sqlite
        ├── cn_rel.sqlite
        └── ...

Examples:
    # Download the core atlas only (~238 MB)
    python scripts/download_release.py --core-only

    # Download core + selected extension packs into <out-dir>/human_kos_ext/
    python scripts/download_release.py --packs aat dila cn_rel

    # Download only extension packs (when core is already present)
    python scripts/download_release.py --ext-only --packs unesco cn_rel

    # Download everything (core + all 10 extension packs)
    python scripts/download_release.py --all

    # Verify existing directory layout and SHA-256 hashes without downloading
    python scripts/download_release.py --out-dir ./data --all --verify-only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Sequence

DEFAULT_REPO = "CharlenaK/human-kos"
DEFAULT_TAG = "v1.0.0"

ALL_EXT_PACKS = [
    "aat",
    "cn_rel",
    "compendium",
    "dila",
    "edam",
    "glottolog",
    "iscedf",
    "lcsh",
    "periodo",
    "unesco",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sha256sums(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            digest = parts[0].lower()
            fname = Path(parts[-1].lstrip("*")).name
            if fname.endswith(".sqlite"):
                out[fname] = digest
    return out


def load_expected_hashes(repo_root: Path, manifest_path: Path | None = None) -> dict[str, str]:
    if manifest_path is not None:
        if not manifest_path.exists():
            raise FileNotFoundError(f"Checksum file not found: {manifest_path}")
        if manifest_path.suffix.lower() == ".json":
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            return {
                Path(item["path"]).name: item["sha256"].lower()
                for item in data.get("files", [])
                if item.get("path", "").endswith(".sqlite") and item.get("sha256")
            }
        return parse_sha256sums(manifest_path)

    default_manifest = repo_root / "docs" / "MANIFEST.json"
    if default_manifest.exists():
        data = json.loads(default_manifest.read_text(encoding="utf-8"))
        out: dict[str, str] = {}
        for item in data.get("files", []):
            p = item.get("path", "")
            if p.endswith(".sqlite") and item.get("sha256"):
                out[Path(p).name] = item["sha256"].lower()
        return out

    default_sums = repo_root / "docs" / "SHA256SUMS.txt"
    if default_sums.exists():
        return parse_sha256sums(default_sums)

    return {}


def resolve_targets(
    out_dir: Path,
    *,
    all_packs: bool = False,
    core_only: bool = False,
    ext_only: bool = False,
    packs: Sequence[str] = (),
) -> list[tuple[str, Path]]:
    if core_only and ext_only:
        raise ValueError("--core-only and --ext-only cannot be used together")
    if core_only and (all_packs or packs):
        raise ValueError("--core-only cannot be combined with --all or --packs")

    ext_dir = out_dir / "human_kos_ext"
    targets: list[tuple[str, Path]] = []

    if not ext_only:
        targets.append(("human_kos_core.sqlite", out_dir / "human_kos_core.sqlite"))

    if all_packs:
        selected: Sequence[str] = ALL_EXT_PACKS
    elif core_only:
        selected = ()
    elif packs:
        # Preserve user order while deduplicating.
        selected = list(dict.fromkeys(packs))
    elif ext_only:
        selected = ALL_EXT_PACKS
    else:
        selected = ()

    for pack in selected:
        fname = f"{pack}.sqlite"
        targets.append((fname, ext_dir / fname))

    return targets


def find_gh() -> str | None:
    gh = shutil.which("gh")
    if gh:
        return gh
    win_default = Path(r"C:\Program Files\GitHub CLI\gh.exe")
    if win_default.exists():
        return str(win_default)
    return None


def download_via_gh(gh: str, repo: str, tag: str, asset_name: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        gh,
        "release",
        "download",
        tag,
        "--repo",
        repo,
        "--pattern",
        asset_name,
        "--dir",
        str(dest.parent),
        "--clobber",
    ]
    subprocess.run(cmd, check=True)


def _fetch_release_asset_api_url(repo: str, tag: str, asset_name: str, token: str) -> str | None:
    api_url = f"https://api.github.com/repos/{repo}/releases/tags/{tag}"
    headers = {
        "User-Agent": "human-kos-downloader/1.1",
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
    }
    req = urllib.request.Request(api_url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        release = json.loads(resp.read().decode("utf-8"))
    for asset in release.get("assets", []):
        if asset.get("name") == asset_name:
            return asset.get("url")
    return None


def _stream_url_to_file(url: str, headers: dict[str, str], dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part_path = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=180) as resp, part_path.open("wb") as out:
            shutil.copyfileobj(resp, out, length=1024 * 1024)
        os.replace(part_path, dest)
    except Exception:
        if part_path.exists():
            part_path.unlink(missing_ok=True)
        raise


def download_via_https(repo: str, tag: str, asset_name: str, dest: Path) -> None:
    direct_url = f"https://github.com/{repo}/releases/download/{tag}/{asset_name}"
    headers = {"User-Agent": "human-kos-downloader/1.1"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    try:
        _stream_url_to_file(direct_url, headers, dest)
        return
    except urllib.error.HTTPError as exc:
        if not token or exc.code not in (401, 403, 404):
            raise

    # Authenticated fallback via GitHub REST API (supports private repos).
    asset_api_url = _fetch_release_asset_api_url(repo, tag, asset_name, token)
    if not asset_api_url:
        raise FileNotFoundError(
            f"Asset '{asset_name}' not found in release {repo}@{tag} via GitHub API"
        )
    api_headers = {
        "User-Agent": "human-kos-downloader/1.1",
        "Accept": "application/octet-stream",
        "Authorization": f"Bearer {token}",
    }
    _stream_url_to_file(asset_api_url, api_headers, dest)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Download & verify Human KOS SQLite releases.")
    parser.add_argument("--repo", default=DEFAULT_REPO, help=f"GitHub owner/repo (default: {DEFAULT_REPO})")
    parser.add_argument("--tag", default=DEFAULT_TAG, help=f"Release tag (default: {DEFAULT_TAG})")
    parser.add_argument("--out-dir", default="data", help="Output directory (default: ./data)")
    parser.add_argument("--core-only", action="store_true", help="Download only human_kos_core.sqlite")
    parser.add_argument(
        "--ext-only",
        action="store_true",
        help="Download/verify only extension packs under <out-dir>/human_kos_ext/ (skip core)",
    )
    parser.add_argument("--all", action="store_true", help="Download core + all 10 extension packs")
    parser.add_argument(
        "--packs",
        nargs="*",
        choices=ALL_EXT_PACKS,
        default=[],
        help="Specific extension packs to place under <out-dir>/human_kos_ext/",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Optional path to MANIFEST.json or SHA256SUMS.txt (defaults to repo docs/)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Do not download; verify that requested files exist in the expected layout and match SHA-256",
    )
    parser.add_argument("--skip-verify", action="store_true", help="Skip SHA-256 integrity verification")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    out_dir = Path(args.out_dir)

    try:
        targets = resolve_targets(
            out_dir,
            all_packs=args.all,
            core_only=args.core_only,
            ext_only=args.ext_only,
            packs=args.packs,
        )
    except ValueError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2

    try:
        expected_hashes = load_expected_hashes(repo_root, args.manifest)
    except FileNotFoundError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2

    if args.verify_only:
        print(f"Verify dir : {out_dir.resolve()}")
        print(f"Files      : {len(targets)}")
        failed = 0
        for asset_name, dest in targets:
            if not dest.is_file():
                print(f"[MISS] {asset_name} expected at {dest}", file=sys.stderr)
                failed += 1
                continue
            if args.skip_verify:
                print(f"[ OK ] {asset_name} present at {dest} (checksum skipped)")
                continue
            expected = expected_hashes.get(asset_name)
            if not expected:
                print(
                    f"[FAIL] No expected SHA-256 entry for {asset_name} (pass --manifest or --skip-verify)",
                    file=sys.stderr,
                )
                failed += 1
                continue
            actual = sha256_file(dest)
            if actual != expected:
                print(
                    f"[FAIL] SHA-256 mismatch for {asset_name}: expected {expected}, got {actual}",
                    file=sys.stderr,
                )
                failed += 1
                continue
            print(f"[ OK ] {asset_name} SHA-256 verified ({dest})")
        if failed:
            print(f"\nVerification failed: {failed} file(s) missing or invalid.", file=sys.stderr)
            return 1
        print("\nAll requested Human KOS databases passed layout & SHA-256 verification.")
        return 0

    gh = find_gh()
    print(f"Repository : {args.repo} ({args.tag})")
    print(f"Transport  : {'GitHub CLI (gh)' if gh else 'Direct HTTPS'}")
    print(f"Output dir : {out_dir.resolve()}")
    print(f"Files      : {len(targets)}")

    for asset_name, dest in targets:
        expected = expected_hashes.get(asset_name)
        if dest.exists() and expected and not args.skip_verify:
            if sha256_file(dest) == expected:
                print(f"[SKIP] {asset_name} (already present & SHA-256 verified)")
                continue

        print(f"[GET ] {asset_name} -> {dest}")
        if gh:
            download_via_gh(gh, args.repo, args.tag, asset_name, dest)
        else:
            download_via_https(args.repo, args.tag, asset_name, dest)

        if not args.skip_verify:
            if expected:
                actual = sha256_file(dest)
                if actual != expected:
                    print(
                        f"[FAIL] SHA-256 mismatch for {asset_name}: expected {expected}, got {actual}",
                        file=sys.stderr,
                    )
                    return 1
                print(f"[ OK ] {asset_name} SHA-256 verified")
            else:
                print(f"[WARN] No expected SHA-256 found for {asset_name}; skipped checksum")

    print("\nAll requested Human KOS databases are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
