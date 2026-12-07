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

<header class="hero">
  <p class="t-eyebrow secondary">{eyebrow}</p>
  <div class="figure">
    <span class="t-hero">{value}</span>{#if unit}<span class="unit t-title-2 secondary">{unit}</span>{/if}
    {#if aside}<div class="aside">{@render aside()}</div>{/if}
  </div>
  {#if children}<div class="t-body secondary lede">{@render children()}</div>{/if}
</header>

<style>
  .hero {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  p {
    margin: 0;
  }
  .figure {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 0 var(--sp-2);
  }
  .unit {
    font-weight: 500;
  }
  .aside {
    margin-left: var(--sp-4);
    align-self: center;
  }
  .lede {
    max-width: 60ch;
    margin: 0;
  }
  .lede :global(strong) {
    color: var(--label);
    font-weight: 600;
  }
</style>
