<script lang="ts">
  export interface Stat {
    label: string;
    value: string;
    unit?: string;
    note?: string;
  }

  let { stats }: { stats: Stat[] } = $props();
</script>

<dl class="stats">
  {#each stats as s (s.label)}
    <div class="stat">
      <dt class="t-footnote secondary">{s.label}</dt>
      <dd>
        <span class="t-title-2">{s.value}</span>{#if s.unit}<span class="unit t-callout secondary">{s.unit}</span>{/if}
        {#if s.note}<span class="note t-footnote secondary">{s.note}</span>{/if}
      </dd>
    </div>
  {/each}
</dl>

<style>
  .stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(140px, 40%), 1fr));
    gap: var(--sp-6) var(--sp-5);
    margin: 0;
  }
  .stat {
    display: flex;
    flex-direction: column;
    gap: var(--sp-1);
    min-width: 0;
  }
  dd {
    margin: 0;
  }
  .unit {
    margin-left: var(--sp-1);
  }
  .note {
    display: block;
    margin-top: 2px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
</style>
