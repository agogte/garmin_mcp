<script lang="ts">
  import type { Snippet } from "svelte";

  interface Props {
    eyebrow: string;
    value: string;
    unit?: string;
    aside?: Snippet;
    children?: Snippet;
  }

  let { eyebrow, value, unit, aside, children }: Props = $props();
</script>

<header class="hero full">
  <p class="t-eyebrow">{eyebrow}</p>
  <div class="figure">
    <span class="t-hero">{value}</span>{#if unit}<span class="unit t-title-2 secondary">{unit}</span>{/if}
    {#if aside}<div class="aside">{@render aside()}</div>{/if}
  </div>
  {#if children}<div class="lede">{@render children()}</div>{/if}
</header>

<style>
  .hero {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: var(--sp-3);
    padding: var(--sp-9) var(--sp-5);
    background: var(--canvas);
  }
  p {
    margin: 0;
  }
  .figure {
    display: flex;
    align-items: baseline;
    justify-content: center;
    flex-wrap: wrap;
    gap: 0 var(--sp-2);
  }
  .unit {
    font-weight: 400;
  }
  .aside {
    flex-basis: 100%;
    margin-top: var(--sp-2);
  }
  .lede {
    max-width: 34em;
    text-wrap: balance;
    margin: 0;
    font-family: var(--font-display);
    font-size: 21px;
    line-height: 1.38;
    letter-spacing: 0.1px;
    color: var(--label-2);
  }
  .lede :global(strong) {
    color: var(--label);
    font-weight: 600;
  }
</style>
