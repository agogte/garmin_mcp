<script lang="ts">
  interface Part {
    label: string;
    value: number;
    color: string;
    /** Label ink inside the fill: white, or near-black on light fills. */
    ink?: "light" | "dark";
    display: string;
  }

  let { parts, label }: { parts: Part[]; label: string } = $props();

  const total = $derived(parts.reduce((s, p) => s + p.value, 0) || 1);
  const shown = $derived(parts.filter((p) => p.value > 0));
</script>

<div class="wrap">
  <div class="bar" role="img" aria-label="{label}: {shown.map((p) => `${p.label} ${Math.round((p.value / total) * 100)}%`).join(', ')}">
    {#each shown as p (p.label)}
      {@const share = p.value / total}
      <div class="part" style:flex-grow={p.value} style:background={p.color} title="{p.label}: {p.display} ({Math.round(share * 100)}%)">
        {#if share >= 0.1}
          <span class="share" class:dark={p.ink === "dark"}>{Math.round(share * 100)}%</span>
        {/if}
      </div>
    {/each}
  </div>
  <ul class="legend t-footnote">
    {#each shown as p (p.label)}
      <li>
        <span class="key" style:background={p.color}></span>
        <span>{p.label}</span>
        <span class="secondary num">{p.display}</span>
      </li>
    {/each}
  </ul>
</div>

<style>
  .wrap {
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
  }
  .bar {
    display: flex;
    gap: 2px;
    height: 28px;
  }
  .part {
    flex-basis: 0;
    min-width: 4px;
    border-radius: 4px;
    display: flex;
    align-items: center;
    padding: 0 var(--sp-2);
    overflow: hidden;
  }
  .share {
    color: #fff;
    font-size: 12px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .share.dark {
    color: #0b0b0b;
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-3) var(--sp-6);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
  }
  .key {
    width: 8px;
    height: 8px;
    border-radius: 2px;
  }
</style>
