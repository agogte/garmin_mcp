<div align="center">

# garmin-mcp

**Talk to your Garmin data. Push workouts to your watch. Your password never touches disk.**

A local-first [Model Context Protocol](https://modelcontextprotocol.io) server that gives AI assistants structured access to Garmin Connect. It reads activities, sleep, HRV and training status, and builds interval workouts that sync straight to your watch.

[![CI](https://github.com/agogte/garmin_mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/agogte/garmin_mcp/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![MCP](https://img.shields.io/badge/MCP-server-8A2BE2)
![Typed](https://img.shields.io/badge/typing-pyright-informational)

**English** · [Français](README.fr.md)

</div>

<p align="center"><img src="docs/images/form.png" width="720" alt="Dashboard Form view: fitness, fatigue and form over the last months"></p>

<sub>Example session (illustrative numbers):</sub>

```text
You:       How did my long runs this month compare to last month?
Assistant: [list_activities → get_activity_detail ×6]
           Avg pace on long runs improved from 5:41 to 5:28 /km at nearly the same
           average HR (146 → 147 bpm), so your aerobic efficiency is up ~4%. Cardiac
           drift in the final third dropped from 6.2% to 3.9% on the 18 km runs.

You:       Build me 5×1 km at 4:30–4:45 with 2-minute jog recoveries for Thursday.
Assistant: [create_workout → schedule_workout]
           Done: "Thursday Intervals" (≈33 min) is on your Garmin calendar
           for Thursday and will sync to your watch.
```

## Why

Garmin Connect has great data and no public API for individuals; the official Health API requires a business partnership. Existing community tools ask you to put your password in an `.env` file or hand it to a hosted service. **garmin-mcp takes the stricter route:**

- 🔐 **Your password is never stored.** You type it once, into a local sign-in page or a hidden terminal prompt; only a session token is saved, with owner-only permissions.
- 🏠 **Nothing leaves your machine except calls to Garmin itself.** There's no backend, relay or telemetry, and CI enforces the network boundary.
- ⌚ **Two-way:** it reads your training data *and* writes structured workouts with real pace, HR and power targets to your watch.
- 🧱 **Structured JSON out:** tools return clean, unit-consistent data (meters, seconds, m/s), so the assistant does the analysis, not the formatting.

## How it works

```mermaid
flowchart LR
    subgraph mac["Your machine"]
        A["AI assistant<br/>(any MCP client)"] <-->|"stdio · JSON-RPC"| S["garmin-mcp<br/>server"]
        S -. "reads / refreshes" .-> T[("~/.garmin_mcp/tokens<br/>0600 · tokens only")]
        L["sign-in<br/>(local page or terminal)"] -- "writes once" --> T
    end
    S <-->|"HTTPS"| G["Garmin Connect API<br/>connectapi.garmin.com"]
    L -->|"HTTPS · password + MFA"| SSO["sso.garmin.com"]
```

1. The dashboard's sign-in page (or `garmin-mcp-login` in a terminal) exchanges your password (and MFA code) for session tokens directly with Garmin SSO, then discards the password.
2. Your MCP client launches `garmin-mcp` over stdio. The server resumes from the token file and auto-refreshes it; it has no code path that accepts a password.
3. Each tool call becomes one or more requests to Garmin's API, and the result comes back as structured JSON.

See [SECURITY.md](SECURITY.md) for the full threat model and dependency audit, and [docs/design.md](docs/design.md) for the architecture, metric definitions and dashboard design system.

## Quick start

**Requirements:** macOS or Linux, [uv](https://docs.astral.sh/uv/), a Garmin Connect account.

```bash
git clone https://github.com/agogte/garmin_mcp.git
cd garmin_mcp
./run
```

`./run` syncs dependencies, prompts for your Garmin login if there's no valid session (MFA is supported), installs the server to `~/.local/bin/garmin-mcp`, and prints the command to register with your MCP client.

Then add the server to your client's MCP config. It needs no arguments and **no environment variables**:

```json
{
  "mcpServers": {
    "garmin": { "command": "/Users/you/.local/bin/garmin-mcp" }
  }
}
```

Restart your client and ask it something like *"What was my sleep score and resting HR this week?"*

### With Docker

Prefer containers? You only need Docker; there's no Python or Node to install.

```bash
docker compose up -d              # dashboard at http://127.0.0.1:8765; sign in there
docker compose run --rm login     # or sign in from the terminal instead
```

To use the MCP server from a client, point it at the container:

```json
{
  "mcpServers": {
    "garmin": {
      "command": "docker",
      "args": ["compose", "-f", "/path/to/garmin_mcp/compose.yaml", "run", "--rm", "-i", "mcp"]
    }
  }
}
```

Tokens and the dashboard cache stay in `~/.garmin_mcp` on your machine, mounted into the container; nothing secret goes into the image. The container runs as your user, on a read-only filesystem with every Linux capability dropped, and the dashboard port is published on `127.0.0.1` only. On Linux, set `GARMIN_UID=$(id -u)` and `GARMIN_GID=$(id -g)` so the container can read your token file.

## Tools

| Tool | What it does |
|---|---|
| `list_activities` | Recent activities, filterable by date range and sport. Duration, distance, HR, pace, power, cadence, training load, training effect. |
| `get_activity_detail` | One activity in depth: summary, laps/splits, HR and power time-in-zone, plus an optional downsampled time series. |
| `get_daily_summary` | Steps, resting HR, stress, body battery, intensity minutes, and sleep score and stages for a day. |
| `get_training_status` | Training status and load, VO2max, and training readiness (depends on your device). |
| `create_workout` | Builds a structured workout (run, bike, swim, walk, hike) and saves it to your Garmin library. |
| `update_workout` | Edits a workout's name, description or steps in place, and can schedule it in the same call. |
| `schedule_workout` | Puts a workout on your Garmin calendar, from where it syncs to the watch. |
| `unschedule_workout` | Takes a workout off your calendar (today and later) and keeps it in your library. |
| `list_workouts` / `get_workout` / `delete_workout` | Manage your workout library. |
| `list_pacepro_plans` / `get_pacepro_plan` | Your PacePro race-pacing plans: goal time and pace, pacing strategy, and per-split targets (GPS points optional). |
| `create_pacepro_plan` | Creates a new PacePro plan from a distance and goal time, with mile or km splits that are even or gradually faster/slower (`split_change_pct`). Splits always add up to the goal time. Never modifies existing plans. |
| `delete_pacepro_plan` | Deletes a PacePro plan. |

Sections that fail independently, such as power zones for a run without a power meter, are reported in an `errors` field instead of failing the whole call.

### Workout format

A compact, validated step format. Each step ends after `duration_s`, after `distance_m`, or (if neither is set) when you press the lap button:

```json
[
  {"type": "warmup", "duration_s": 600, "target": {"kind": "hr_zone", "zone": 2}},
  {"type": "repeat", "iterations": 5, "steps": [
    {"type": "interval", "distance_m": 1000, "target": {"kind": "pace", "low": "4:30", "high": "4:45"}},
    {"type": "recovery", "duration_s": 120}
  ]},
  {"type": "cooldown"}
]
```

| Target `kind` | Values |
|---|---|
| `pace` | `"m:ss"` per km, or per mile with `"unit": "mile"` |
| `speed` | km/h, or mph with `"unit": "mile"` |
| `heart_rate` / `power` / `cadence` | `low`–`high` range (bpm / watts / spm or rpm) |
| `hr_zone` / `power_zone` | `zone` number |

Invalid workouts, like a repeat with no steps or both a duration and a distance, are rejected before anything is sent to Garmin.

## Dashboard

A local analytics dashboard for the things Garmin Connect doesn't show you. Start it with `./run dashboard`, then open http://127.0.0.1:8765. The first time, it asks you to sign in to Garmin, with a one-time code if your account uses one.

| View | What it shows |
|---|---|
| **Form** | Fitness (42-day load), fatigue (7-day load) and form, with zones from fresh to overreaching. Days where Garmin reported no training load are backfilled from heart-rate zones, calibrated against your own activities. |
| **Efficiency** | Meters per heartbeat on easy runs (aerobic) and hard sessions (anaerobic), each with a rolling 6-week median and the change against the 6 weeks before. |
| **Year** | Year in review: distance, time, elevation, streaks, longest run, earliest start, distance by month, year-over-year pace, and time by sport. |
| **Shoes** | Mileage per pair against its limit, with a projected retirement date from your recent weekly volume. |
| **Records** | Personal bests (1K to marathon, longest run) with pace, plus step and streak records. |

<p align="center"><img src="docs/images/signin.png" width="560" alt="Sign-in page: Garmin email and password, with a note that the password is never saved"></p>

<table>
<tr>
<td><img src="docs/images/efficiency.png" alt="Efficiency view: meters per heartbeat on easy and hard runs with rolling medians"></td>
<td><img src="docs/images/year.png" alt="Year in review: totals, streaks, distance by month and time by sport"></td>
</tr>
<tr>
<td><img src="docs/images/shoes.png" alt="Shoes view: mileage per pair against its limit with projected retirement dates"></td>
<td><img src="docs/images/records.png" alt="Records view: personal bests from 1K to marathon with pace"></td>
</tr>
</table>

Every chart has hover details, arrow-key exploration and a data table. The UI follows your system's light or dark mode, with a toggle in the top bar to override it, and works at phone width.

The design system, metric definitions and motion specs are in [docs/design.md](docs/design.md). It's built with Svelte 5, TypeScript and Vite, with hand-drawn SVG charts and physically modeled spring animation; there's no chart or animation library. The Python side ([`src/garmin_mcp/dashboard`](src/garmin_mcp/dashboard)) syncs from Garmin, caches the data and computes the metrics. It binds to `127.0.0.1` only, rejects requests whose `Host` header isn't its own, needs a custom header for every write request, and serves a Content-Security-Policy that blocks every remote resource. See [SECURITY.md](SECURITY.md#dashboard).

## Commands

```bash
./run                              # setup + start (interactive)
./run dashboard                    # build the UI and open the local dashboard (needs Node.js)
docker compose up -d               # or run the dashboard in Docker
./run --help
uv run garmin-mcp-login            # (re)login; only needed if Garmin expires your session
uv run garmin-mcp-login --check    # verify the saved session
uv run garmin-mcp-login --logout   # delete local tokens
```

## Development

```bash
uv sync
uv run pytest          # 64 tests, no network: fake Garmin client + in-memory MCP client
uv run ruff check . && uv run ruff format --check .
uv run pyright

cd web && npm ci
npm run dev            # UI with hot reload at 127.0.0.1:5173 (run `uv run garmin-dashboard` alongside for the API)
npm run check          # svelte-check, strict TypeScript
```

```
src/garmin_mcp/
  server.py     MCP server and tool definitions
  workouts.py   step format → Garmin workout JSON
  auth.py       token-only session resume + interactive login CLI
  dashboard/    local dashboard: Garmin sync + cache, metrics, 127.0.0.1 server
web/            dashboard UI (Svelte 5, TypeScript, Vite)
docs/design.md  architecture, metrics and design system
Dockerfile, compose.yaml
tests/          workout builder, tools, auth, dashboard, privacy-boundary tests
```

CI runs lint, format, type check and tests on Ubuntu and macOS for Python 3.12–3.14, type-checks and builds the dashboard UI, builds and smoke-tests the Docker image, and runs a gitleaks secret scan.

## Roadmap

- **More dashboard views:** race-day form projection, heat-adjusted efficiency, aerobic decoupling, critical pace/power curves, recovery correlations, route heatmaps, and street coverage.
- **Training-plan builder:** generate a periodized block, push it to the watch, and score how well you executed each session.

## Disclaimer

This is an independent project, not affiliated with or endorsed by Garmin. It uses the community-maintained [`garminconnect`](https://github.com/cyberjunky/python-garminconnect) library, which talks to the same endpoints as the Garmin Connect app. Those endpoints are unofficial and can change. Use it with your own account and at your own risk.

## License

[MIT](LICENSE) © Advait Gogte
