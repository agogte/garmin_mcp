# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.2.0] - 2026-12-22

### Added
- `update_workout`: edit an existing workout's name, description or steps in place, and optionally put it on the Garmin calendar in the same call. Days it is already scheduled on get the edited version.
- `unschedule_workout`: take a workout off the Garmin calendar, from today up to a year ahead. The workout stays in the library, and past days are left alone.

## [1.1.0] - 2026-12-20

### Added
- **Sign in from the dashboard.** With no valid session, the dashboard shows a sign-in page (with one-time code support) instead of sending you to the terminal. The password goes only to Garmin and is never saved or logged. `garmin-mcp-login` still works.
- **Light/dark toggle** in the dashboard's top bar. It follows your system until you change it, and remembers your choice.

### Changed
- **New dashboard design:** a slim black section bar with a frosted title bar, centered headline figures, a dark band for key stats, and flat hairline cards. Blue is now used only for things you can click; chart colors are unchanged.
- `./run dashboard` no longer asks for your login in the terminal.

### Fixed
- When Garmin expires or revokes the saved session, the dashboard now asks you to sign in again instead of reporting a failed sync.

## [1.0.0] - 2026-12-07

### Added
- **Docker:** a multi-stage `Dockerfile` and `compose.yaml` with `dashboard`, `login` and `mcp` services. The image is non-root and read-only, holds no secrets (tokens are bind-mounted), and publishes the dashboard on loopback only. CI builds and smoke-tests it.
- **Design docs:** [`docs/design.md`](docs/design.md) covers the architecture, metric definitions and the dashboard design system (color, type, space and spring motion specs).
- **Local analytics dashboard** (`./run dashboard`, served at `127.0.0.1:8765`): fitness/fatigue/form with zones, aerobic and anaerobic efficiency trends, year in review, shoe mileage with retirement projection, and personal records. Built with Svelte 5, TypeScript and Vite, with no chart or animation libraries. The server is loopback-only, checks the `Host` header, guards its one write request against CSRF, and serves a strict CSP; its cache keeps only the fields it needs, with owner-only permissions.
- `list_pacepro_plans` and `get_pacepro_plan`: read PacePro race-pacing plans, including per-split target pace and cumulative time. GPS points are only included on request.
- `create_pacepro_plan`: create a course-free PacePro plan from a distance and goal time, with mile or km splits that are even or follow a gradual negative/positive split. Short leftover distance is folded into the final split, as Garmin does.
- `delete_pacepro_plan`.
- `./run` keeps the server in the background and exits cleanly on `c` or Ctrl-C.

### Fixed
- CI: the gitleaks secret scan now has `pull-requests: read`, so it works on pull requests.

## 0.1.0 - 2026-10-15

### Added
- MCP server (stdio) with 9 tools:
  - Read: `list_activities`, `get_activity_detail`, `get_daily_summary`, `get_training_status`
  - Write: `create_workout`, `schedule_workout`, `list_workouts`, `get_workout`, `delete_workout`
- Compact workout step format with repeats, time/distance/lap-button end conditions, and pace, speed, heart-rate, power and cadence targets (ranges or zones). It's validated before anything is uploaded.
- `garmin-mcp-login`: a one-time interactive login with MFA support. Only session tokens are stored, never the password. Includes `--check` and `--logout`.
- `./run`: a one-command setup that syncs dependencies, logs in if needed, installs the server to `~/.local/bin` and starts it.
- Privacy guardrails: a Garmin-only network boundary, owner-only token storage, token-free tool output, and errors re-raised with readable messages.
- Test suite (workout builder, MCP tools over an in-memory client, auth, privacy boundary), plus CI on Linux and macOS for Python 3.12–3.14, ruff, pyright and gitleaks.

[Unreleased]: https://github.com/agogte/garmin_mcp/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/agogte/garmin_mcp/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/agogte/garmin_mcp/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/agogte/garmin_mcp/releases/tag/v1.0.0
