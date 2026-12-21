# Design

How garmin-mcp is put together, and the design system behind its dashboard.

## Architecture

```mermaid
flowchart LR
    subgraph mac["Your machine"]
        A["AI assistant<br/>(any MCP client)"] <-->|"stdio"| S["garmin-mcp<br/>MCP server"]
        B["Browser"] <-->|"HTTP · 127.0.0.1 only"| D["garmin-dashboard<br/>sync · cache · metrics"]
        D --> C[("~/.garmin_mcp/cache<br/>0600 · summaries only")]
        S -. "token" .-> T[("~/.garmin_mcp/tokens<br/>0600")]
        D -. "token" .-> T
        D -- "sign-in writes" --> T
        L["garmin-mcp-login"] -- "writes once" --> T
    end
    S <-->|"HTTPS"| G["Garmin Connect"]
    D <-->|"HTTPS"| G
    D -->|"HTTPS · password + code"| SSO["sso.garmin.com"]
    L -->|"HTTPS · password + code"| SSO
```

Three entry points share one package and one session token:

| Entry point | Role | Talks to |
|---|---|---|
| `garmin-mcp-login` | Exchanges password + MFA for tokens, then forgets the password | `sso.garmin.com` |
| `garmin-mcp` | MCP server over stdio: 13 read/write tools | Garmin Connect API |
| `garmin-dashboard` | Local HTTP server: signs in, syncs, caches, computes metrics, serves the UI | Garmin Connect API, `sso.garmin.com` to sign in, your browser on loopback |

### Dashboard data flow

1. **Sync** (`dashboard/data.py`): all activity summaries (paged, 100 at a time), shoes with their stats and activities, personal records and the unit setting. Only the fields the charts use are kept. The result is written atomically to `~/.garmin_mcp/cache/dashboard.json` (0600).
2. **Metrics** (`dashboard/metrics.py`): pure functions over the cache, recomputed on every request. Sub-millisecond for a few thousand activities, so there's no second cache to go stale.
3. **UI** (`web/`): fetches `/api/dashboard` once, re-syncs in the background when the cache is over 30 minutes old, and converts units in the browser.

### Sign-in flow

The page shows the sign-in form whenever a sync reports `not_logged_in`, which covers a missing token file and a session Garmin has expired.

| Request | Body | Result |
|---|---|---|
| `POST /api/login` | `email`, `password` | `ok`, `needs_code`, `wrong_login`, `rate_limited` or `unreachable` |
| `POST /api/login/code` | `code` | `ok`, `wrong_code` (can retry), `expired`, `rate_limited` or `unreachable` |
| `POST /api/login/cancel` | none | Forgets a sign-in that's waiting for a code |

`auth.SignIn` keeps at most one half-finished sign-in, in memory, for 10 minutes and without the password. `/api/status` reports `needs_code`, so reloading the page returns to the code step.

## Metrics

| Metric | Definition |
|---|---|
| **Fitness** | Exponentially weighted daily training load, 42-day time constant: `fitness += (load − fitness) / 42` |
| **Fatigue** | The same with a 7-day time constant |
| **Form** | `(fitness − fatigue) / fitness`, as a percentage. Hidden while fitness < 10, where the ratio is noise. |
| **Form zones** | Transition > +20% · Fresh +5 to +20 · Neutral −10 to +5 · Optimal −30 to −10 · Overreaching < −30. They're relative to fitness, so they hold on Garmin's load scale (which isn't TSS). |
| **Load backfill** | Where Garmin reports no load, Edwards TRIMP (zone minutes × zone number) times your median Garmin-load-per-TRIMP from activities that have both. Estimated days are flagged in the API and disclosed in the UI. |
| **Efficiency** | Meters per heartbeat: `speed (m/min) / average HR`, grade-adjusted when Garmin provides it |
| **Aerobic session** | A run ≥ 15 min with < 10% of its time in HR zones 4–5 and anaerobic training effect < 1.0 |
| **Anaerobic session** | A run ≥ 15 min with anaerobic training effect ≥ 2.0, or ≥ 25% of its time in zones 4–5 |
| **Efficiency trend** | 42-day rolling median. The headline change compares the median of the last 42 days with the 42 days before. |
| **Shoe retirement** | Remaining distance to the shoe's limit ÷ average weekly distance over the last 28 days |

## Design system

The dashboard uses the visual language of apple.com's product pages: large centered headlines, full-width bands and one blue. It borrows the style only, not Apple's logo, imagery or copy.

**Principles**

- **One primary element per view.** Each view leads with a single hero figure and one sentence explaining it. Everything else is quieter.
- **Color changes divide sections.** Full-width bands go from white to near-black to off-white, with no lines between them.
- **Flat.** Cards have a 1px hairline edge. There are no shadows or decorative gradients.
- **Blue means clickable.** `--accent` is the only interactive color. Chart colors are data, not decoration, so they keep their own palette.

All values live in [`web/src/styles/tokens.css`](../web/src/styles/tokens.css).

### Color

| Role | Light | Dark |
|---|---|---|
| Page | `#f5f5f7` | `#000000` |
| Hero band, cards | `#ffffff` | `#1d1d1f` |
| Stats band | `#272729` | `#272729` |
| Section bar | `#000000` | `#000000` |
| Label | `#1d1d1f` | `#f5f5f7` |
| Secondary label | `#6e6e73` (4.9:1) | `#a1a1a6` |
| On dark / secondary | `#ffffff` / `#cccccc` | same |
| Hairline | `#e0e0e0` | `#333333` |
| Field edge | `#86868b` (3.6:1) | `#7c7c80` |
| Button | `#0066cc` | `#0066cc` |
| Link | `#0066cc` | `#2997ff` |
| Focus and selection ring | `#0071e3` | `#2997ff` |
| Grid / axis | `#ececee` / `#c7c7cc` | `#2c2c2e` / `#48484a` |

Each token holds both values through `light-dark()`. The page follows the system theme; the toggle in the section bar sets `data-theme` on `<html>` and remembers it in the browser. Switching back to the theme the system uses clears the override.

**Chart series** use five categorical slots in a fixed order, so a color always follows the same entity:

| Slot | Light | Dark |
|---|---|---|
| 1 | `#257de0` | `#338ced` |
| 2 | `#f47230` | `#e76624` |
| 3 | `#00b894` | `#00a888` |
| 4 | `#f2a600` | `#d28e05` |
| 5 | `#ee7fac` | `#e24d8b` |

The palette was validated for color-vision deficiency: adjacent pairs have ΔE ≥ 11 (OKLab ×100) in both modes. Slots 2–5 fall under 3:1 contrast on white, so every chart also has a legend, direct labels and a data table, and identity never depends on color alone. Form uses a diverging blue/red pair around a neutral zero line. Status colors (good, warning, critical) are reserved for status and always come with an icon and words.

### Typography

System fonts only (SF Pro on Apple platforms, with optical sizing). No web fonts, so nothing is fetched.

| Style | Size / line | Weight | Tracking |
|---|---|---|---|
| Hero figure | 56–80px (fluid) / 1.07 | 600 | −0.28px |
| Title 1 | 40 / 1.1 | 600 | 0 |
| Title 2 | 28 / 1.14 | 600 | +0.196px |
| Headline, eyebrow | 21 / 1.19 | 600 | +0.231px |
| Body | 17 / 1.47 | 400 | −0.374px |
| Footnote | 14 / 1.43 | 400 | −0.224px |
| Section bar | 12 | 400 | −0.12px |

Interface text uses weights 400 and 600.

Large figures use proportional digits; axis ticks and tables use tabular digits so columns line up.

### Space and shape

- **Spacing:** a 4pt base on an 8pt rhythm: 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64 · 80. Hero bands pad 80, the stats band 64, cards 32 (24 on phones), with 24 between cards.
- **Radii:** cards 18, data tables 8, and full pills for buttons, fields and selections. Bands are square.
- **Bars:** the black section bar is 44px and scrolls away; the 52px title bar sticks, with a translucent blur.
- **Touch targets:** at least 44pt. Visually smaller controls get invisible hit areas on touch screens.

### Motion

Motion uses damped springs specified the way Apple specifies them, with a response and a damping fraction:

| Spring | Response | Damping | Used for |
|---|---|---|---|
| Snappy | 0.30s | 0.86 | Press feedback, view entrance, chart zoom |
| Lively | 0.32s | 0.70 | Selection rings, hovered points (one small overshoot) |
| Tracking | 0.14–0.22s | 0.9–1.0 | Crosshair and tooltip following the pointer |

- **JavaScript springs** ([`web/src/lib/spring.svelte.ts`](../web/src/lib/spring.svelte.ts)) integrate the physics at 240 Hz. Setting a new target mid-flight keeps the current position and velocity, so motion redirects instead of restarting; changing a chart's time range mid-zoom just bends the animation toward the new range.
- **CSS springs** are `linear()` curves sampled from the same physics, so CSS transitions match the JavaScript feel. They also retarget from their current value when interrupted.
- **Press feedback** lands on pointer-down (scale 0.95, 160ms) and commits on release, so you can drag off a button to cancel.
- **Reduced motion:** with `prefers-reduced-motion`, springs snap and transitions collapse to 1ms.

### Charts

Charts are hand-drawn SVG with no chart library:

- 2px lines with round joins, area washes at 10% opacity, and 8px markers with a 2px surface-colored ring.
- Columns are at most 24px wide, rounded 4px at the data end and square at the baseline.
- There's one y-axis per chart; two measures with different units get two charts.
- A legend appears when there are two or more series, with direct end labels as a supplement. Labels that would collide step aside or are dropped.
- Hover gives a crosshair (on time series) or a per-mark highlight, with a translucent tooltip that flips sides near the edge. Arrow keys walk through the data.
- "Show data" opens the underlying table, which is the screen-reader equivalent of each chart.

### Accessibility

- Text contrast meets WCAG AA everywhere, and body text targets AAA.
- Segmented controls are radio groups with arrow-key navigation.
- Form errors pair their color with an icon and words, are announced to screen readers, and move focus to the field to fix.
- Status is never color alone: the shoe meter pairs its color with an icon and a label ("Retire soon", "Past its limit").
- The layout works down to 320px wide with no horizontal scrolling.

## Security model

See [SECURITY.md](../SECURITY.md). In short:

- Credentials never leave your machine, and the password is never stored.
- The dashboard listens on loopback only, checks the `Host` header, guards every write request against CSRF, and serves a CSP that blocks every remote resource.
- The Docker image holds no secrets. Tokens stay in a bind-mounted folder, the container runs as your user on a read-only filesystem with all capabilities dropped, and compose publishes the port on `127.0.0.1` only.
