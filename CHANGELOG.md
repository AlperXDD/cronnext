# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.5.0] - 2026-12-12

### Changed
- Errors explain syntax from other schedulers instead of saying only "invalid value":
  - a 6- or 7-field expression points at the Quartz/Spring seconds (and year) field;
  - `?`, `L`, `W` and `#` are named as Quartz syntax;
  - `@every 5m` is named as Go cron syntax;
  - `@reboot` as a single expression says it has no next run time;
  - an unknown macro gets a did-you-mean (`@dialy` → `@daily`).
- A backwards range says how to write it: `22-2` → `22-23,0-2`, `fri-sun` → `5-7`.
- A space after a comma (`1, 15`) is reported as such instead of as a wrong field count or an
  empty item.

## [0.4.0] - 2026-12-12

### Added
- Warnings for valid-but-suspicious expressions, on stderr and as `warnings` in JSON:
  `* 3 * * *` (every minute for an hour), day-of-month and day-of-week both set (cron ORs
  them), day 29/30/31 skipped in short months, Feb 29, and `*/7`-style steps that leave an
  uneven gap at the wrap. Crontab warnings carry line numbers.
- `--strict`: exit 1 when anything gets a warning.
- `lint()` in the library.

### Fixed
- Descriptions for minute lists inside hour ranges were unreadable: `* 3 * * *` listed all 60
  minutes "past hours 3"; it is now "Every minute from 03:00-03:59".

## [0.3.0] - 2026-12-11

### Added
- `-c/--crontab FILE|-` lists every job of a crontab by its next run, on one clock, and reports
  broken lines with line numbers (exit code 2). `CRON_TZ=` lines are honoured, `--system` reads
  `/etc/crontab` lines with a user column, `@reboot` jobs are listed last.
- `--prev` shows the most recent past runs; `prev_runs()` in the library.
- `parse_crontab()` and `Job` for library use; JSON output includes `direction`.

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
