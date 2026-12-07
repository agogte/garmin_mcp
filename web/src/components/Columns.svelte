<script lang="ts">
  import type { Snippet } from "svelte";
  import { Spring } from "../lib/spring.svelte";
  import { linear, niceMax, niceTicks } from "../lib/scale";
  import Tooltip from "./Tooltip.svelte";

  interface Props {
    labels: string[];
    values: number[];
    color: string;
    height?: number;
    yFormat?: (v: number) => string;
    label: string;
    tooltip?: Snippet<[number]>;
  }

  let { labels, values, color, height = 240, yFormat = (v) => String(Math.round(v)), label, tooltip }: Props = $props();

  let width = $state(0);
  let hover = $state<number | null>(null);
  const M = { top: 28, right: 8, bottom: 32, left: 44 };
  const BAR_MAX = 24;
  const R = 4;

  const plotW = $derived(Math.max(0, width - M.left - M.right));
  const plotH = $derived(height - M.top - M.bottom);
  const band = $derived(plotW / Math.max(1, values.length));
  const barW = $derived(Math.min(BAR_MAX, band * 0.56));

  // Bars grow from the baseline; a new dataset springs the scale, not the layout.
  const yMax = new Spring(1, { precision: 0.001 });
  const grow = new Spring(0, { response: 0.45, damping: 0.86, precision: 0.001 });
  $effect(() => {
    yMax.set(niceMax(Math.max(1, ...values), 4));
  });
  $effect(() => {
    grow.set(1);
  });

  const sy = $derived(linear([0, yMax.current], [M.top + plotH, M.top]));
  const ticks = $derived(niceTicks(0, yMax.current, 4));
  const peak = $derived(values.indexOf(Math.max(...values)));

  /** Column with a 4px rounded top, square at the baseline. */
  function bar(cx: number, v: number): string {
    const h = Math.max(0, (M.top + plotH - sy(v)) * grow.current);
    if (h <= 0) return "";
    const r = Math.min(R, h, barW / 2);
    const x = cx - barW / 2;
    const y = M.top + plotH - h;
    const b = M.top + plotH;
    return `M${x},${b}V${y + r}Q${x},${y} ${x + r},${y}H${x + barW - r}Q${x + barW},${y} ${x + barW},${y + r}V${b}Z`;
  }

  function onkeydown(e: KeyboardEvent) {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    hover = Math.max(0, Math.min(values.length - 1, (hover ?? -1) + step));
  }
</script>

<div class="chart" bind:clientWidth={width} style:height="{height}px">
  {#if width > 0}
    <!-- Pointer and arrow-key exploration is for sighted users; the data table is the screen-reader equivalent. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <svg {width} {height} role="img" aria-label={label} tabindex="0" onpointerleave={() => (hover = null)} onblur={() => (hover = null)} {onkeydown}>
      <g class="grid">
        {#each ticks as t (t)}
          <line x1={M.left} x2={M.left + plotW} y1={sy(t)} y2={sy(t)} class:baseline={t === 0} />
          <text x={M.left - 8} y={sy(t)} dy="0.32em" class="tick" text-anchor="end">{yFormat(t)}</text>
        {/each}
      </g>
      {#each values as v, i (i)}
        {@const cx = M.left + band * (i + 0.5)}
        <g class="col" class:dim={hover !== null && hover !== i}>
          <path d={bar(cx, v)} style:fill={color} />
          {#if i === peak && v > 0}
            <text x={cx} y={sy(v) - 8} text-anchor="middle" class="value">{yFormat(v)}</text>
          {/if}
          <text x={cx} y={height - 8} text-anchor="middle" class="tick">{labels[i]}</text>
          <!-- Hit target: the whole band, not just the bar. -->
          <rect x={cx - band / 2} y={M.top} width={band} height={plotH} fill="transparent" role="presentation" onpointerenter={() => (hover = i)} />
        </g>
      {/each}
    </svg>
    {#if tooltip}
      <Tooltip x={hover !== null ? M.left + band * (hover + 0.5) : null} y={M.top} {width}>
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
  .value {
    fill: var(--label);
    font-size: 13px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .col path {
    transition: opacity 160ms linear;
  }
  .col.dim path {
    opacity: 0.35;
  }
</style>
