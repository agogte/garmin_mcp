<script lang="ts">
  import type { Snippet } from "svelte";
  import { linear, monthLabel, monthTicks, niceTicks, path } from "../lib/scale";
  import Tooltip from "./Tooltip.svelte";

  interface Props {
    /** [day number, value] per session. */
    points: [number, number][];
    /** [day number, value] rolling trend. */
    trend: [number, number][];
    color: string;
    height?: number;
    yFormat?: (v: number) => string;
    label: string;
    tooltip?: Snippet<[number]>;
  }

  let { points, trend, color, height = 220, yFormat = (v) => v.toFixed(2), label, tooltip }: Props = $props();

  let width = $state(0);
  let hover = $state<number | null>(null);
  const M = { top: 12, right: 8, bottom: 32, left: 44 };

  const plotW = $derived(Math.max(0, width - M.left - M.right));
  const plotH = $derived(height - M.top - M.bottom);

  const xDomain = $derived.by((): [number, number] => {
    const xs = points.map((p) => p[0]);
    const lo = Math.min(...xs);
    const hi = Math.max(...xs);
    return [lo - 3, hi + 3];
  });
  const yDomain = $derived.by((): [number, number] => {
    const ys = points.map((p) => p[1]);
    const lo = Math.min(...ys);
    const hi = Math.max(...ys);
    const pad = Math.max((hi - lo) * 0.15, 0.02);
    return [lo - pad, hi + pad];
  });

  const sx = $derived(linear(xDomain, [M.left, M.left + plotW]));
  const sy = $derived(linear(yDomain, [M.top + plotH, M.top]));
  const yTicks = $derived(niceTicks(yDomain[0], yDomain[1], 4));
  const xTicks = $derived(monthTicks(Math.ceil(xDomain[0]), Math.floor(xDomain[1]), Math.max(2, Math.floor(plotW / 72))));
  const trendPath = $derived(path(trend.map(([d, v]) => [sx(d), sy(v)])));

  function onpointermove(e: PointerEvent) {
    const rect = (e.currentTarget as SVGElement).getBoundingClientRect();
    const px = e.clientX - rect.left;
    const py = e.clientY - rect.top;
    let best: number | null = null;
    let bestD = 40 * 40; // generous hit radius: 40px, well over the 8px mark
    points.forEach(([d, v], i) => {
      const dx = sx(d) - px;
      const dy = sy(v) - py;
      const dist = dx * dx + dy * dy * 0.25;
      if (dist < bestD) {
        bestD = dist;
        best = i;
      }
    });
    hover = best;
  }

  function onkeydown(e: KeyboardEvent) {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step || !points.length) return;
    e.preventDefault();
    hover = Math.max(0, Math.min(points.length - 1, (hover ?? points.length - 1) + step));
  }

  const hovered = $derived(hover !== null ? points[hover] : undefined);
</script>

<div class="chart" bind:clientWidth={width} style:height="{height}px">
  {#if width > 0 && points.length}
    <!-- Pointer and arrow-key exploration is for sighted users; the data table is the screen-reader equivalent. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <svg {width} {height} role="img" aria-label={label} tabindex="0" {onpointermove} onpointerleave={() => (hover = null)} onblur={() => (hover = null)} {onkeydown}>
      <g class="grid">
        {#each yTicks as t (t)}
          <line x1={M.left} x2={M.left + plotW} y1={sy(t)} y2={sy(t)} />
          <text x={M.left - 8} y={sy(t)} dy="0.32em" class="tick" text-anchor="end">{yFormat(t)}</text>
        {/each}
      </g>
      <g class="dots">
        {#each points as [d, v], i (i)}
          <circle cx={sx(d)} cy={sy(v)} r="4" style:fill={color} class:active={hover === i} class:dim={hover !== null && hover !== i} />
        {/each}
      </g>
      <path d={trendPath} class="trend" style:stroke={color} />
      {#if trend.length}
        {@const last = trend[trend.length - 1]!}
        <circle cx={sx(last[0])} cy={sy(last[1])} r="5" style:fill={color} class="end" />
      {/if}
      <g class="x-axis">
        {#each xTicks as t (t)}
          <text x={sx(t)} y={height - 8} class="tick" text-anchor="middle">{monthLabel(t)}</text>
        {/each}
      </g>
    </svg>
    {#if tooltip}
      <Tooltip x={hovered ? sx(hovered[0]) : null} y={hovered ? Math.max(0, sy(hovered[1]) - 80) : 0} {width}>
        {#if hover !== null}{@render tooltip(hover)}{/if}
      </Tooltip>
    {/if}
  {:else if width > 0}
    <p class="empty t-callout secondary">No sessions in this category yet.</p>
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
    shape-rendering: crispEdges;
  }
  .tick {
    fill: var(--label-2);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }
  .dots circle {
    opacity: 0.4;
    stroke: var(--surface);
    stroke-width: 2;
    transform-box: fill-box;
    transform-origin: center;
    transition:
      opacity 160ms linear,
      transform var(--spring-lively-dur) var(--spring-lively);
  }
  .dots circle.active {
    opacity: 1;
    transform: scale(1.5);
  }
  .dots circle.dim {
    opacity: 0.25;
  }
  .trend {
    fill: none;
    stroke-width: 2;
    stroke-linejoin: round;
    stroke-linecap: round;
  }
  .end {
    stroke: var(--surface);
    stroke-width: 2;
  }
  .empty {
    margin: 0;
    padding-top: var(--sp-8);
    text-align: center;
  }
</style>
