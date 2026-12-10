# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-10

### Added
- `--tz` to compute run times in any IANA time zone.
- `--format json` for scripts and dashboards.
- `cronnext[tz]` extra that installs time zone data on Windows.

### Fixed
- Run times that fall into a DST gap are skipped instead of being reported at a
  wall-clock time that never happens.

## [0.1.0]

### Added
- First release: parser, English descriptions and next run times.
