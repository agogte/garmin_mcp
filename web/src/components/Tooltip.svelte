<script lang="ts">
  import type { Snippet } from "svelte";
  import { Spring } from "../lib/spring.svelte";

  interface Props {
    /** Anchor in plot coordinates, or null when hidden. */
    x: number | null;
    y: number;
    width: number;
    children: Snippet;
  }

  let { x, y, width, children }: Props = $props();

  let boxWidth = $state(0);
  const left = new Spring(0, { response: 0.22, damping: 0.9, precision: 0.2 });
  const top = new Spring(0, { response: 0.22, damping: 0.9, precision: 0.2 });
  let shown = false;

  $effect(() => {
    if (x === null) {
      shown = false;
      return;
    }
    // Flip to the left of the anchor near the right edge; never leave the plot.
    const gap = 16;
    const target = x + gap + boxWidth > width ? x - gap - boxWidth : x + gap;
    left.set(Math.max(0, Math.min(target, width - boxWidth)), { instant: !shown });
    top.set(Math.max(0, y), { instant: !shown });
    shown = true;
  });
</script>

<div
  bind:clientWidth={boxWidth}
  class="tip t-footnote"
  class:visible={x !== null}
  role="status"
  aria-live="polite"
  style:transform="translate({left.current}px, {top.current}px)"
>
  {@render children()}
</div>

<style>
  .tip {
    position: absolute;
    top: 0;
    left: 0;
    min-width: 160px;
    padding: var(--sp-3) var(--sp-4);
    border-radius: 14px;
    background: var(--surface-raised);
    backdrop-filter: saturate(180%) blur(24px);
    -webkit-backdrop-filter: saturate(180%) blur(24px);
    box-shadow: var(--shadow-float);
    pointer-events: none;
    opacity: 0;
    scale: 0.96;
    transition:
      opacity 120ms linear,
      scale var(--spring-snappy-dur) var(--spring-snappy);
    z-index: 2;
  }
  .tip.visible {
    opacity: 1;
    scale: 1;
  }
  .tip :global(.tip-title) {
    font-weight: 600;
    color: var(--label);
    margin-bottom: var(--sp-1);
  }
  .tip :global(.tip-row) {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--sp-4);
    color: var(--label-2);
  }
  .tip :global(.tip-row b) {
    color: var(--label);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .tip :global(.tip-key) {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: var(--sp-2);
  }
</style>
