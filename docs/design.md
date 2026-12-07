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
        L["garmin-mcp-login"] -- "writes once" --> T
    end
    S <-->|"HTTPS"| G["Garmin Connect"]
    D <-->|"HTTPS"| G
```

Three entry points share one package and one session token:

| Entry point | Role | Talks to |
|---|---|---|
| `garmin-mcp-login` | Exchanges password + MFA for tokens, then forgets the password | `sso.garmin.com` |
| `garmin-mcp` | MCP server over stdio: 13 read/write tools | Garmin Connect API |
| `garmin-dashboard` | Local HTTP server: syncs, caches, computes metrics, serves the UI | Garmin Connect API, your browser on loopback |

### Dashboard data flow

1. **Sync** (`dashboard/data.py`): all activity summaries (paged, 100 at a time), shoes with their stats and activities, personal records and the unit setting. Only the fields the charts use are kept. The result is written atomically to `~/.garmin_mcp/cache/dashboard.json` (0600).
2. **Metrics** (`dashboard/metrics.py`): pure functions over the cache, recomputed on every request. Sub-millisecond for a few thousand activities, so there's no second cache to go stale.
3. **UI** (`web/`): fetches `/api/dashboard` once, re-syncs in the background when the cache is over 30 minutes old, and converts units in the browser.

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

The dashboard aims to feel calm and precise. It follows Apple's Human Interface Guidelines without imitating any product.

**Principles**

- **One primary element per view.** Each view leads with a single hero figure and one sentence explaining it. Everything else is quieter.
- **Space over lines.** Whitespace and surface tints separate things; borders only appear where they carry meaning, such as inset separators in lists.
- **Depth from light, not ink.** Cards use a hairline ring plus soft, layered shadows, never a heavy drop shadow or a bright outline.
- **Data is the only loud thing.** Grids are 1px and recessive, marks are thin, and labels are sparing.

All values live in [`web/src/styles/tokens.css`](../web/src/styles/tokens.css).

### Color

| Role | Light | Dark |
|---|---|---|
| Page | `#f5f5f7` | `#0f0f10` |
| Surface | `#ffffff` | `#1c1c1e` |
| Label | `#1d1d1f` | `#f5f5f7` |
| Secondary label | `#6e6e73` (4.9:1) | `#a1a1a6` (7.2:1) |
| Hairline | `rgb(0 0 0 / 0.08)` | `rgb(255 255 255 / 0.08)` |
| Accent | `#0071e3` | `#2997ff` |
| Grid / axis | `#ececee` / `#c7c7cc` | `#2c2c2e` / `#48484a` |

Neutrals are calibrated off-whites and elevated grays; there's no `#000` or `#fff` used as a background block. Dark mode is designed separately, not inverted.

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
| Hero | 56–88px (fluid) / 1.0 | 600 | −0.045em |
| Title 1 | 32 / 40 | 600 | −0.028em |
| Title 2 | 24 / 32 | 600 | −0.022em |
| Headline | 17 / 24 | 600 | −0.022em |
| Body | 17 / 28 | 400 | −0.016em |
| Footnote | 13 / 18 | 400 | −0.004em |
| Eyebrow | 12 / 16, uppercase | 600 | +0.06em |

Large figures use proportional digits; axis ticks and tables use tabular digits so columns line up.

### Space and shape

- **Spacing:** a 4pt base on an 8pt rhythm: 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64 · 96. Views separate sections by 64; cards pad 32 (24 on phones).
- **Radii:** cards 28, tiles 20, controls 12, thumbs 9 (control radius minus its 3px padding, so corners stay concentric). Where the browser supports `corner-shape: squircle`, cards get continuous curves.
- **Touch targets:** at least 44pt. Visually smaller controls get invisible hit areas on touch screens.

### Motion

Motion uses damped springs specified the way Apple specifies them, with a response and a damping fraction:

| Spring | Response | Damping | Used for |
|---|---|---|---|
| Snappy | 0.30s | 0.86 | Press feedback, view entrance, chart zoom |
| Lively | 0.32s | 0.70 | Selection thumbs, hovered points (one small overshoot) |
| Tracking | 0.14–0.22s | 0.9–1.0 | Crosshair and tooltip following the pointer |

- **JavaScript springs** ([`web/src/lib/spring.svelte.ts`](../web/src/lib/spring.svelte.ts)) integrate the physics at 240 Hz. Setting a new target mid-flight keeps the current position and velocity, so motion redirects instead of restarting; changing a chart's time range mid-zoom just bends the animation toward the new range.
- **CSS springs** are `linear()` curves sampled from the same physics, so CSS transitions match the JavaScript feel. They also retarget from their current value when interrupted.
- **Press feedback** lands on pointer-down (scale 0.97, 160ms) and commits on release, so you can drag off a button to cancel.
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
- Status is never color alone: the shoe meter pairs its color with an icon and a label ("Retire soon", "Past its limit").
- The layout works down to 320px wide with no horizontal scrolling.

## Security model

See [SECURITY.md](../SECURITY.md). In short:

- Credentials never leave your machine, and the password is never stored.
- The dashboard listens on loopback only, checks the `Host` header, guards its one write request against CSRF, and serves a CSP that blocks every remote resource.
- The Docker image holds no secrets. Tokens stay in a bind-mounted folder, the container runs as your user on a read-only filesystem with all capabilities dropped, and compose publishes the port on `127.0.0.1` only.
