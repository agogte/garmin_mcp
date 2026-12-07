<script lang="ts">
  import type { Snippet } from "svelte";
  import { Spring } from "../lib/spring.svelte";
  import Tooltip from "./Tooltip.svelte";
  import { linear, monthLabel, monthTicks, nearestIndex, niceTicks, path } from "../lib/scale";

  export interface TimeSeries {
    key: string;
    label: string;
    color: string;
    /** null = no data that day (the line stops). */
    values: (number | null)[];
    area?: boolean;
  }

  interface Props {
    /** Day numbers (see scale.dayNumber), ascending, one per value. */
    days: number[];
    series: TimeSeries[];
    /** Visible day range; changes animate with a spring. */
    range: [number, number];
    height?: number;
    /** One series drawn above/below zero in two colors. */
    diverging?: { pos: string; neg: string };
    /** Labeled horizontal reference lines. */
    references?: { y: number; label: string }[];
    yFormat?: (v: number) => string;
    endLabels?: boolean;
    showXAxis?: boolean;
    /** Index into days under the pointer; shared between linked charts. */
    hover?: number | null;
    label: string;
    tooltip?: Snippet<[number]>;
  }

  let {
    days,
    series,
    range,
    height = 240,
    diverging,
    references = [],
    yFormat = (v) => String(Math.round(v)),
    endLabels = false,
    showXAxis = true,
    hover = $bindable(null),
    label,
    tooltip,
  }: Props = $props();

  let width = $state(0);
  // Ticks live in the left gutter so they never collide with end labels on the right.
  const M = $derived({ top: 12, right: endLabels ? (width < 480 ? 64 : 96) : 8, bottom: showXAxis ? 32 : 8, left: 44 });

  const x0 = new Spring(0, { precision: 0.01 });
  const x1 = new Spring(0, { precision: 0.01 });
  const yLo = new Spring(0, { precision: 0.01 });
  const yHi = new Spring(1, { precision: 0.01 });
  let placed = false;

  const visible = $derived.by(() => {
    const out: number[] = [];
    days.forEach((d, i) => {
      if (d >= range[0] && d <= range[1]) out.push(i);
    });
    return out;
  });

  $effect(() => {
    const vals = visible.flatMap((i) => series.map((s) => s.values[i] ?? null)).filter((v): v is number => v !== null);
    const refs = references.map((r) => r.y);
    let lo = Math.min(0, ...vals, ...refs);
    let hi = Math.max(1, ...vals, ...refs);
    const pad = (hi - lo) * 0.08;
    hi += pad;
    if (lo < 0) lo -= pad;
    const instant = !placed;
    x0.set(range[0], { instant });
    x1.set(range[1], { instant });
    yLo.set(lo, { instant });
    yHi.set(hi, { instant });
    placed = true;
  });

  const plotW = $derived(Math.max(0, width - M.left - M.right));
  const plotH = $derived(height - M.top - M.bottom);
  const sx = $derived(linear([x0.current, x1.current], [M.left, M.left + plotW]));
  const sy = $derived(linear([yLo.current, yHi.current], [M.top + plotH, M.top]));
  const zeroY = $derived(sy(0));

  // Draw one point past each edge so lines run off the plot instead of stopping short.
  const drawn = $derived.by(() => {
    const out: number[] = [];
    days.forEach((d, i) => {
      if (d >= x0.current - 2 && d <= x1.current + 2) out.push(i);
    });
    return out;
  });

  const lines = $derived(
    series.map((s) => {
      const idx = drawn.filter((i) => s.values[i] != null);
      const pts = idx.map((i) => [sx(days[i] ?? 0), sy(s.values[i] ?? 0)] as [number, number]);
      const first = pts[0];
      const last = pts[pts.length - 1];
      const area = (s.area || diverging) && first && last ? `${path(pts)}L${last[0].toFixed(1)},${zeroY}L${first[0].toFixed(1)},${zeroY}Z` : "";
      return { ...s, d: path(pts), area, end: last, endValue: s.values[idx.at(-1) ?? 0] ?? 0 };
    }),
  );

  const yTicks = $derived(niceTicks(yLo.current, yHi.current, Math.max(2, Math.round(plotH / 64))));
  const xTicks = $derived(monthTicks(Math.ceil(x0.current), Math.floor(x1.current), Math.max(2, Math.floor(plotW / 72))));

  // End labels: spread apart when two lines end close together.
  const ends = $derived.by(() => {
    const items = lines
      .filter((l) => l.end)
      .map((l) => ({ key: l.key, label: l.label, y: l.end![1], value: l.endValue }))
      .sort((a, b) => a.y - b.y);
    for (let i = 1; i < items.length; i++) {
      const prev = items[i - 1]!;
      const cur = items[i]!;
      if (cur.y - prev.y < 32) cur.y = prev.y + 32;
    }
    return items;
  });

  // Reference labels sit just above their line; skip any that would touch the one above.
  const refLabels = $derived.by(() => {
    const kept: { label: string; y: number }[] = [];
    for (const r of references.map((r) => ({ label: r.label, y: sy(r.y) })).sort((a, b) => a.y - b.y)) {
      const prev = kept.at(-1);
      if (r.y - 6 > M.top && (!prev || r.y - prev.y >= 18)) kept.push(r);
    }
    return new Set(kept.map((k) => k.label));
  });

  const crossX = new Spring(0, { response: 0.14, damping: 1, precision: 0.1 });
  let crossShown = false;
  $effect(() => {
    if (hover === null || days[hover] === undefined) {
      crossShown = false;
      return;
    }
    crossX.set(sx(days[hover]!), { instant: !crossShown });
    crossShown = true;
  });

  function onpointermove(e: PointerEvent) {
    const rect = (e.currentTarget as SVGElement).getBoundingClientRect();
    const px = e.clientX - rect.left;
    const day = x0.current + ((px - M.left) / Math.max(1, plotW)) * (x1.current - x0.current);
    const lo = visible[0];
    const hi = visible.at(-1);
    if (lo === undefined || hi === undefined) return;
    hover = Math.max(lo, Math.min(hi, nearestIndex(days, day)));
  }

  function onkeydown(e: KeyboardEvent) {
    const lo = visible[0];
    const hi = visible.at(-1);
    if (lo === undefined || hi === undefined) return;
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    hover = Math.max(lo, Math.min(hi, (hover ?? hi) + step));
  }

  const clipId = $props.id();
</script>

<div class="chart" bind:clientWidth={width} style:height="{height}px">
  {#if width > 0}
    <!-- Pointer and arrow-key exploration is for sighted users; the data table is the screen-reader equivalent. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <svg
      {width}
      {height}
      role="img"
      aria-label={label}
      tabindex="0"
      {onpointermove}
      onpointerleave={() => (hover = null)}
      onblur={() => (hover = null)}
      {onkeydown}
    >
      <defs>
        <clipPath id="{clipId}-plot"><rect x={M.left} y={0} width={plotW} {height} /></clipPath>
        {#if diverging}
          <clipPath id="{clipId}-above"><rect x={M.left} y={0} width={plotW} height={Math.max(0, zeroY)} /></clipPath>
          <clipPath id="{clipId}-below"><rect x={M.left} y={zeroY} width={plotW} height={Math.max(0, height - zeroY)} /></clipPath>
        {/if}
      </defs>

      <g class="grid">
        {#each yTicks as t (t)}
          <line x1={M.left} x2={M.left + plotW} y1={sy(t)} y2={sy(t)} class:baseline={t === 0} />
          <text x={M.left - 8} y={sy(t)} dy="0.32em" class="tick" text-anchor="end">{yFormat(t)}</text>
        {/each}
      </g>

      {#each references as r (r.label)}
        <g class="reference">
          <line x1={M.left} x2={M.left + plotW} y1={sy(r.y)} y2={sy(r.y)} />
          {#if refLabels.has(r.label)}<text x={M.left + 4} y={sy(r.y) - 6} class="ref-label">{r.label}</text>{/if}
        </g>
      {/each}

      <g clip-path="url(#{clipId}-plot)">
        {#each lines as l (l.key)}
          {#if diverging}
            <path d={l.area} style:fill={diverging.pos} opacity="0.12" clip-path="url(#{clipId}-above)" />
            <path d={l.area} style:fill={diverging.neg} opacity="0.12" clip-path="url(#{clipId}-below)" />
            <path d={l.d} class="line" style:stroke={diverging.pos} clip-path="url(#{clipId}-above)" />
            <path d={l.d} class="line" style:stroke={diverging.neg} clip-path="url(#{clipId}-below)" />
          {:else}
            {#if l.area}<path d={l.area} style:fill={l.color} opacity="0.1" />{/if}
            <path d={l.d} class="line" style:stroke={l.color} />
          {/if}
        {/each}
      </g>

      {#if endLabels}
        {#each ends as e (e.key)}
          <text x={M.left + plotW + 12} y={e.y} dy="-0.2em" class="end-value">{yFormat(e.value)}</text>
          <text x={M.left + plotW + 12} y={e.y} dy="1.05em" class="end-label">{e.label}</text>
        {/each}
      {/if}

      {#if showXAxis}
        <g class="x-axis">
          {#each xTicks as t (t)}
            <text x={sx(t)} y={height - 8} class="tick" text-anchor="middle">{monthLabel(t)}</text>
          {/each}
        </g>
      {/if}

      {#if hover !== null && days[hover] !== undefined}
        <g class="cross" transform="translate({crossX.current},0)">
          <line y1={M.top} y2={M.top + plotH} />
          {#each lines.filter((l) => l.values[hover!] != null) as l (l.key)}
            {@const v = l.values[hover] ?? 0}
            <circle
              cy={sy(v)}
              r="4.5"
              style:fill={diverging ? (v >= 0 ? diverging.pos : diverging.neg) : l.color}
            />
          {/each}
        </g>
      {/if}
    </svg>

    {#if tooltip}
      <Tooltip x={hover !== null && days[hover] !== undefined ? sx(days[hover]!) : null} y={M.top} {width}>
        {#if hover !== null}{@render tooltip(hover)}{/if}
      </Tooltip>
    {/if}
  {/if}
</div>

<style>
  .chart {
    position: relative;
    width: 100%;
    touch-action: pan-y;
    user-select: none;
  }
  svg {
    display: block;
    overflow: visible;
    outline-offset: 4px;
  }
  .grid line {
    stroke: var(--grid);
    stroke-width: 1;
    shape-rendering: crispEdges;
  }
  .grid line.baseline {
    stroke: var(--axis);
  }
  .tick {
    fill: var(--label-2);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }
  .reference line {
    stroke: var(--axis);
    stroke-width: 1;
    shape-rendering: crispEdges;
  }
  .ref-label {
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: 4px;
    stroke-linejoin: round;
    fill: var(--label-2);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  .line {
    fill: none;
    stroke-width: 2;
    stroke-linejoin: round;
    stroke-linecap: round;
  }
  .end-value {
    fill: var(--label);
    font-size: 15px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .end-label {
    fill: var(--label-2);
    font-size: 12px;
  }
  .cross line {
    stroke: var(--label-3);
    stroke-width: 1;
  }
  .cross circle {
    stroke: var(--surface);
    stroke-width: 2;
  }
</style>
