# Changelog

All notable changes to **Human KOS** (`human-kos`, L1 read-only Knowledge Atlas) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html):
- **Patch (`0.0.x`)**: fixes and documentation updates.
- **Minor (`0.x.0`)**: new capabilities or additive vocabulary/extension updates without breaking the L1 SQLite schema.
- **Major (`x.0.0`)**: breaking changes to the L1 SQLite schema or distribution contract.

Release procedures and pre/post-release verification gates are defined in [`docs/RELEASE_CHECKLIST.md`](./docs/RELEASE_CHECKLIST.md).

## [Unreleased]

### Added
- **`IMPR-01`**: Added GitHub Actions CI workflow (`.github/workflows/ci.yml`) running L1 schema smoke probes, `download_release.py` unit tests, `MANIFEST.json`/`SHA256SUMS.txt` parity, SVG XML checks, and tracked `.sqlite` guards.
- **`IMPR-04`**: Enhanced `scripts/download_release.py` with `--ext-only`, `--verify-only`, `--manifest` (`MANIFEST.json` / `SHA256SUMS.txt`), atomic `.part` writes, and GitHub REST API asset fallback, plus stdlib unit tests (`kos_build/probes/test_download_release.py`).
- **`IMPR-02`**: Added repository [`CHANGELOG.md`](./CHANGELOG.md) and [`docs/RELEASE_CHECKLIST.md`](./docs/RELEASE_CHECKLIST.md) aligned with the project's semantic versioning and release verification gates.
- Added beginner-friendly deployment documentation, links to the companion reference app (`human-kos-example`), and [`CONTRIBUTING.md`](./CONTRIBUTING.md) (`588db4c`).

### Changed
- **`IMPR-08`**: Extended the README roadmap (both languages) with a post-`v1.0.0` "Maintenance & Evolution" phase that maps shipped work to this `CHANGELOG` and planned work to its `FEAT` / `IMPR` item IDs, without linking to files outside this repository.
- **`IMPR-11`**: Updated [`LICENSE/NOTICE.md`](./LICENSE/NOTICE.md) §3 to explicitly name the excluded `local_only` sources for human readers (`b9cf31e`, PR #1).

### Fixed
- Escaped bare ampersands in the 2D map SVG asset so it parses as well-formed XML (`098cde7`).

## [1.0.0] - 2026-11-22

Tag `v1.0.0` → `1a82e7d`.

### Added
- Initial release of **Human KOS v1.0.0**:
  - Core Atlas (`human_kos_core.sqlite`, permissive open data only, 84,552 nodes, 5 orthogonal dimensions).
  - 10 isolated optional extension packs (`human_kos_ext/*.sqlite`, preserving `CC BY-SA` license boundaries).
  - Offline build & verification pipeline (`kos_build/`), schema/query docs (`docs/SCHEMA.md`, `docs/QUERIES.md`, `docs/ACCEPTANCE.md`, `docs/BUILD.md`), provenance manifests (`docs/MANIFEST.json`, `docs/PROVENANCE_SUMMARY.json`, `docs/SHA256SUMS.txt`), and `scripts/download_release.py`.
