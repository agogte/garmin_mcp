<script lang="ts">
  import type { Snippet } from "svelte";

  export interface LegendItem {
    label: string;
    color: string;
    mark?: "line" | "dot";
  }

  interface Props {
    title: string;
    subtitle?: string;
    legend?: LegendItem[];
    table?: { caption: string; columns: string[]; rows: (string | number)[][] };
    actions?: Snippet;
    children: Snippet;
  }

  let { title, subtitle, legend = [], table, actions, children }: Props = $props();
  let showTable = $state(false);
  const id = $props.id();
</script>

<section class="card chart-card" aria-labelledby="{id}-title">
  <header>
    <div class="heading">
      <h2 id="{id}-title" class="t-headline">{title}</h2>
      {#if subtitle}<p class="t-footnote secondary">{subtitle}</p>{/if}
    </div>
    {#if actions}<div class="actions">{@render actions()}</div>{/if}
  </header>

  {#if legend.length > 1}
    <ul class="legend t-footnote secondary" aria-label="Legend">
      {#each legend as item (item.label)}
        <li><span class="key {item.mark ?? 'line'}" style:background={item.color}></span>{item.label}</li>
      {/each}
    </ul>
  {/if}

  <div class="plot">{@render children()}</div>

  {#if table}
    <footer>
      <button class="toggle t-footnote pressable" aria-expanded={showTable} aria-controls="{id}-table" onclick={() => (showTable = !showTable)}>
        {showTable ? "Hide data" : "Show data"}
      </button>
    </footer>
    {#if showTable}
      <div class="table-wrap" id="{id}-table">
        <table class="t-footnote">
          <caption class="visually-hidden">{table.caption}</caption>
          <thead><tr>{#each table.columns as c (c)}<th scope="col">{c}</th>{/each}</tr></thead>
          <tbody>
            {#each table.rows as row, r (r)}
              <tr>{#each row as cell, c (c)}<td class:num={c > 0}>{cell}</td>{/each}</tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  {/if}
</section>

<style>
  .chart-card {
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
    min-width: 0;
  }
  header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: var(--sp-4);
    flex-wrap: wrap;
  }
  h2,
  p {
    margin: 0;
  }
  .heading {
    display: flex;
    flex-direction: column;
    gap: var(--sp-1);
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-2) var(--sp-5);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .legend li {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
  }
  .key.line {
    width: 16px;
    height: 2px;
    border-radius: 1px;
  }
  .key.dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
  .plot {
    position: relative;
    min-width: 0;
  }
  footer {
    display: flex;
    justify-content: flex-end;
    margin-top: calc(var(--sp-2) * -1);
  }
  .toggle {
    min-height: 44px;
    padding: 0 var(--sp-2);
    color: var(--accent-ink);
    font-weight: 500;
  }
  .table-wrap {
    max-height: 320px;
    overflow: auto;
    border-radius: var(--r-control);
    background: var(--bg);
  }
  table {
    width: 100%;
    border-collapse: collapse;
  }
  th,
  td {
    padding: var(--sp-2) var(--sp-4);
    text-align: left;
    white-space: nowrap;
  }
  th {
    position: sticky;
    top: 0;
    background: var(--bg);
    color: var(--label-2);
    font-weight: 600;
  }
  td.num,
  th:not(:first-child) {
    text-align: right;
  }
  tbody tr + tr td {
    box-shadow: inset 0 1px 0 var(--hairline);
  }
</style>
