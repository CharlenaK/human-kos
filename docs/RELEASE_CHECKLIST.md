# Release Checklist (`human-kos`)

This checklist defines the required gates before and after cutting a GitHub Release for **Human KOS** (L1 read-only Knowledge Atlas).

## 1. Semantic Versioning Rules

- **Patch (`vX.Y.Z+1`)**: Bug fixes, SVG/asset fixes, and documentation or attribution updates.
- **Minor (`vX.Y+1.0`)**: Additive vocabulary/extension packs, new query/build helpers, or non-breaking enhancements.
- **Major (`vX+1.0.0`)**: Breaking changes to the L1 SQLite schema (`docs/SCHEMA.md`) or distribution contract.

## 2. Pre-Release Gates

- [ ] **`CHANGELOG.md` complete**: Move items from `[Unreleased]` under the new version heading with release date (`YYYY-MM-DD`) and verify every closed `BUG` / `FEAT` / `IMPR` item for this repository is listed.
- [ ] **L1 boundary & license isolation**:
  - [ ] No `.sqlite` binaries are tracked or committed in Git history (`.sqlite` assets MUST be distributed exclusively as GitHub Release assets).
  - [ ] No `local_only` or non-redistributable sources appear in release packages.
  - [ ] `CC BY-SA` sources remain strictly isolated in `human_kos_ext/*.sqlite` with attribution in [`LICENSE/NOTICE.md`](../LICENSE/NOTICE.md).
- [ ] **Offline build & acceptance checks** (when `kos_build/` or L1 assets changed):
  ```bash
  python kos_build/run_all.py --step schema-smoke
  python kos_build/run_all.py --step probe-a1-a9
  ```
  - [ ] All acceptance checks (A1–A9) pass.
- [ ] **Hygiene & boundary scan**:
  - [ ] `loopx check --scan-path "release_repo/"` reports `0 errors` and `0 warnings` (or manual audit confirms zero local absolute paths, credentials, personal data, or `.sqlite` binaries).
  - [ ] If L1 data assets were **not** intended to change, verify the SHA-256 hashes of all 14 release assets remain identical to [`docs/SHA256SUMS.txt`](./SHA256SUMS.txt).

## 3. Tagging & Publishing

- [ ] Create an annotated tag on `main`:
  ```bash
  git tag -a vX.Y.Z -m "Human KOS vX.Y.Z — <summary>"
  git push origin vX.Y.Z
  ```
- [ ] Create the GitHub Release from the tag, attach any updated `.sqlite` / `SHA256SUMS.txt` release assets, and paste the corresponding `CHANGELOG.md` section into the Release notes.

## 4. Post-Release Verification

- [ ] Verify every published Release asset's `size_bytes` and SHA-256 against [`docs/MANIFEST.json`](./MANIFEST.json) and [`docs/SHA256SUMS.txt`](./SHA256SUMS.txt).
- [ ] Backfill the tagged commit hash (7-char short SHA) into `CHANGELOG.md` and the maintenance backlog baseline table.
