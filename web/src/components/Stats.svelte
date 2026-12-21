<script lang="ts">
  export interface Stat {
    label: string;
    value: string;
    unit?: string;
    note?: string;
  }

  let { stats }: { stats: Stat[] } = $props();
</script>

<div class="band full"><dl class="stats">
  {#each stats as s (s.label)}
    <div class="stat">
      <dt class="label">{s.label}</dt>
      <dd>
        <span class="value">{s.value}</span>{#if s.unit}<span class="unit t-footnote">{s.unit}</span>{/if}
        {#if s.note}<span class="note t-footnote">{s.note}</span>{/if}
      </dd>
    </div>
  {/each}
</dl></div>

<style>
  .band {
    background: var(--tile-dark);
    color: var(--on-dark);
    padding: var(--sp-8) var(--sp-5);
  }
  .label {
    font-weight: 600;
  }
  .value {
    font-family: var(--font-display);
    font-size: 34px;
    line-height: 1.18;
    font-weight: 600;
    white-space: nowrap;
  }
  .unit,
  .note {
    color: var(--on-dark-2);
  }
  .stats {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: var(--sp-6) var(--sp-5);
    max-width: 1080px;
    margin: 0 auto;
    text-align: center;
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
  @media (max-width: 833px) {
    .stats {
      grid-template-columns: repeat(2, 1fr);
    }
    .value {
      font-size: 28px;
    }
    .note {
      white-space: normal;
    }
  }
</style>
