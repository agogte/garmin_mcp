<script lang="ts" generics="T extends string">
  import { Spring } from "../lib/spring.svelte";

  interface Props {
    options: { value: T; label: string }[];
    value: T;
    label: string;
    size?: "regular" | "small";
    /** Fill the container, segments sharing the width equally. */
    stretch?: boolean;
    onchange?: (value: T) => void;
  }

  let { options, value = $bindable(), label, size = "regular", stretch = false, onchange }: Props = $props();

  let buttons: HTMLButtonElement[] = $state([]);
  const x = new Spring(0, { response: 0.32, damping: 0.78, precision: 0.1 });
  const w = new Spring(0, { response: 0.32, damping: 0.78, precision: 0.1 });
  let placed = false;

  function measure() {
    const i = options.findIndex((o) => o.value === value);
    const el = buttons[i];
    if (!el) return;
    x.set(el.offsetLeft, { instant: !placed });
    w.set(el.offsetWidth, { instant: !placed });
    placed = true;
  }

  $effect(() => {
    void value;
    void options.length;
    measure();
  });

  $effect(() => {
    const ro = new ResizeObserver(() => {
      placed = false;
      measure();
    });
    for (const b of buttons) if (b) ro.observe(b);
    return () => ro.disconnect();
  });

  function select(v: T) {
    if (v === value) return;
    value = v;
    onchange?.(v);
  }

  function onkeydown(e: KeyboardEvent) {
    const i = options.findIndex((o) => o.value === value);
    const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = options[(i + step + options.length) % options.length];
    if (next) {
      select(next.value);
      buttons[options.indexOf(next)]?.focus();
    }
  }
</script>

<div class="track {size}" class:stretch role="radiogroup" aria-label={label} tabindex="-1" {onkeydown}>
  <span class="thumb" aria-hidden="true" style:transform="translateX({x.current}px)" style:width="{w.current}px"></span>
  {#each options as option, i (option.value)}
    <button
      bind:this={buttons[i]}
      class="segment"
      class:selected={option.value === value}
      role="radio"
      aria-checked={option.value === value}
      tabindex={option.value === value ? 0 : -1}
      onclick={() => select(option.value)}
    >
      <span class="text" data-label={option.label}>{option.label}</span>
    </button>
  {/each}
</div>

<style>
  .track {
    position: relative;
    display: inline-flex;
    padding: 3px;
    border-radius: var(--r-control);
    background: var(--fill);
    isolation: isolate;
  }
  .thumb {
    position: absolute;
    top: 3px;
    bottom: 3px;
    left: 0;
    border-radius: var(--r-thumb);
    background: var(--thumb);
    box-shadow: var(--shadow-thumb);
    z-index: -1;
    will-change: transform, width;
  }
  .segment {
    position: relative;
    height: 32px;
    padding: 0 var(--sp-4);
    border-radius: var(--r-thumb);
    font-size: 14px;
    font-weight: 500;
    letter-spacing: -0.01em;
    color: var(--label-2);
    white-space: nowrap;
    transition:
      color var(--spring-snappy-dur) var(--spring-snappy),
      transform var(--spring-snappy-dur) var(--spring-snappy);
  }
  .segment:hover {
    color: var(--label);
  }
  .segment:active {
    transform: scale(0.96);
    transition-duration: var(--press-dur);
  }
  .segment.selected {
    color: var(--label);
  }
  /* Reserve the semibold width so labels don't shift when selected. */
  .text {
    display: inline-grid;
  }
  .text::after {
    content: attr(data-label);
    font-weight: 600;
    visibility: hidden;
    height: 0;
  }
  .selected .text {
    font-weight: 600;
  }
  .stretch {
    display: flex;
    width: 100%;
  }
  .stretch .segment {
    flex: 1;
    padding: 0 var(--sp-2);
  }
  .small .segment {
    height: 28px;
    padding: 0 var(--sp-3);
    font-size: 13px;
  }
  /* 44pt hit area on touch, without changing the visual. */
  @media (pointer: coarse) {
    .segment::before {
      content: "";
      position: absolute;
      inset: -6px 0;
    }
  }
</style>
