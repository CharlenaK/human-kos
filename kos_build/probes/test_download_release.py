"""Unit tests for scripts/download_release.py (IMPR-04).

Zero external dependencies (Python stdlib unittest only) so it runs cleanly in
lightweight CI and offline environments.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "download_release.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("download_release", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


dl = _load_module()


class TestDownloadRelease(unittest.TestCase):
    def test_resolve_targets_layouts(self) -> None:
        out = Path("/tmp/kos_data")

        core_only = dl.resolve_targets(out, core_only=True)
        self.assertEqual(core_only, [("human_kos_core.sqlite", out / "human_kos_core.sqlite")])

        with_packs = dl.resolve_targets(out, packs=["unesco", "cn_rel", "unesco"])
        self.assertEqual(
            with_packs,
            [
                ("human_kos_core.sqlite", out / "human_kos_core.sqlite"),
                ("unesco.sqlite", out / "human_kos_ext" / "unesco.sqlite"),
                ("cn_rel.sqlite", out / "human_kos_ext" / "cn_rel.sqlite"),
            ],
        )

        ext_only_selected = dl.resolve_targets(out, ext_only=True, packs=["aat"])
        self.assertEqual(
            ext_only_selected,
            [("aat.sqlite", out / "human_kos_ext" / "aat.sqlite")],
        )

        ext_only_all = dl.resolve_targets(out, ext_only=True)
        self.assertEqual(len(ext_only_all), len(dl.ALL_EXT_PACKS))
        self.assertTrue(all(p.parent == out / "human_kos_ext" for _, p in ext_only_all))

        all_targets = dl.resolve_targets(out, all_packs=True)
        self.assertEqual(len(all_targets), 1 + len(dl.ALL_EXT_PACKS))
        self.assertEqual(all_targets[0][1], out / "human_kos_core.sqlite")

    def test_resolve_targets_rejects_conflicting_flags(self) -> None:
        out = Path("/tmp/kos_data")
        with self.assertRaises(ValueError):
            dl.resolve_targets(out, core_only=True, ext_only=True)
        with self.assertRaises(ValueError):
            dl.resolve_targets(out, core_only=True, packs=["unesco"])
        with self.assertRaises(ValueError):
            dl.resolve_targets(out, core_only=True, all_packs=True)

    def test_manifest_and_sha256sums_match_repo_docs(self) -> None:
        from_manifest = dl.load_expected_hashes(REPO_ROOT, REPO_ROOT / "docs" / "MANIFEST.json")
        from_sums = dl.load_expected_hashes(REPO_ROOT, REPO_ROOT / "docs" / "SHA256SUMS.txt")
        self.assertEqual(from_manifest, from_sums)
        expected_names = {"human_kos_core.sqlite"} | {f"{p}.sqlite" for p in dl.ALL_EXT_PACKS}
        self.assertEqual(set(from_manifest.keys()), expected_names)

    def test_verify_only_layout_and_hash_checks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kos_dl_verify_") as td:
            root = Path(td)
            core = root / "human_kos_core.sqlite"
            ext = root / "human_kos_ext" / "unesco.sqlite"
            ext.parent.mkdir(parents=True, exist_ok=True)
            core.write_bytes(b"core-payload")
            ext.write_bytes(b"unesco-payload")

            manifest = root / "MANIFEST.json"
            manifest.write_text(
                json.dumps(
                    {
                        "files": [
                            {
                                "path": "human_kos_core.sqlite",
                                "sha256": hashlib.sha256(b"core-payload").hexdigest(),
                            },
                            {
                                "path": "human_kos_ext/unesco.sqlite",
                                "sha256": hashlib.sha256(b"unesco-payload").hexdigest(),
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )

            # Valid layout + valid hashes -> 0
            rc = dl.main(["--out-dir", str(root), "--packs", "unesco", "--manifest", str(manifest), "--verify-only"])
            self.assertEqual(rc, 0)

            # Corrupt file -> 1
            ext.write_bytes(b"tampered")
            rc_bad = dl.main(["--out-dir", str(root), "--packs", "unesco", "--manifest", str(manifest), "--verify-only"])
            self.assertEqual(rc_bad, 1)

            # Missing file -> 1
            ext.unlink()
            rc_miss = dl.main(["--out-dir", str(root), "--packs", "unesco", "--manifest", str(manifest), "--verify-only"])
            self.assertEqual(rc_miss, 1)

    def test_download_places_packs_in_ext_dir_and_skips_verified(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kos_dl_run_") as td:
            root = Path(td)
            payloads = {
                "human_kos_core.sqlite": b"core-bytes",
                "unesco.sqlite": b"unesco-bytes",
            }
            sums = root / "SHA256SUMS.txt"
            sums.write_text(
                "\n".join(
                    f"{hashlib.sha256(data).hexdigest()}  {name}"
                    for name, data in payloads.items()
                )
                + "\n",
                encoding="utf-8",
            )

            calls: list[tuple[str, Path]] = []

            def fake_https(repo: str, tag: str, asset_name: str, dest: Path) -> None:
                calls.append((asset_name, dest))
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(payloads[asset_name])

            with mock.patch.object(dl, "find_gh", return_value=None), mock.patch.object(
                dl, "download_via_https", side_effect=fake_https
            ):
                rc1 = dl.main(["--out-dir", str(root), "--packs", "unesco", "--manifest", str(sums)])
                self.assertEqual(rc1, 0)
                self.assertEqual(
                    calls,
                    [
                        ("human_kos_core.sqlite", root / "human_kos_core.sqlite"),
                        ("unesco.sqlite", root / "human_kos_ext" / "unesco.sqlite"),
                    ],
                )

                # Second run should skip both because hashes already match
                calls.clear()
                rc2 = dl.main(["--out-dir", str(root), "--packs", "unesco", "--manifest", str(sums)])
                self.assertEqual(rc2, 0)
                self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
