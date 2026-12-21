<script lang="ts">
  import type { PersonalRecord } from "../lib/api";
  import { clock, compact, distance, integer, longDate, paceFromTime } from "../lib/format";
  import { units } from "../lib/units.svelte";
  import Hero from "../components/Hero.svelte";

  let { records }: { records: PersonalRecord[] } = $props();

  const u = $derived(units.unit);
  const running = $derived(records.filter((r) => r.kind === "time" || r.kind === "distance"));
  const daily = $derived(records.filter((r) => r.kind === "steps" || r.kind === "days"));
  const latest = $derived(running.filter((r) => r.date).toSorted((a, b) => (b.date ?? "").localeCompare(a.date ?? ""))[0]);

  function value(r: PersonalRecord): { main: string; unit?: string } {
    switch (r.kind) {
      case "time":
        return { main: clock(r.value) };
      case "distance":
        return { main: distance(r.value, u), unit: u };
      case "steps":
        return { main: r.value >= 100_000 ? compact(r.value) : integer(r.value), unit: "steps" };
      case "days":
        return { main: integer(r.value), unit: r.value === 1 ? "day" : "days" };
    }
  }

  function detail(r: PersonalRecord): string | null {
    return r.kind === "time" && r.distance_m ? `${paceFromTime(r.value, r.distance_m, u)} /${u}` : null;
  }
</script>

{#if latest}
  {@const v = value(latest)}
  <Hero eyebrow="Latest personal best · {latest.label}" value={v.main} unit={v.unit}>
    {#if detail(latest)}<strong>{detail(latest)}</strong> pace.{" "}{/if}Set {latest.date ? longDate(latest.date) : ""}{latest.activity
      ? ` on “${latest.activity}”`
      : ""}.
  </Hero>
{/if}

{#if running.length}
  <section aria-labelledby="running-records">
    <h2 id="running-records" class="t-title-2">Running</h2>
    <div class="grid">
      {#each running as r (r.type_id)}
        {@const v = value(r)}
        <article class="tile" class:latest={r === latest}>
          <p class="t-footnote secondary label">{r.label}</p>
          <p class="figure"><span class="t-title-1">{v.main}</span>{#if v.unit}<span class="t-callout secondary unit">{v.unit}</span>{/if}</p>
          <p class="t-footnote secondary">{[detail(r), r.date ? longDate(r.date) : null].filter(Boolean).join(" · ")}</p>
        </article>
      {/each}
    </div>
  </section>
{/if}

{#if daily.length}
  <section aria-labelledby="daily-records">
    <h2 id="daily-records" class="t-title-2">Steps and streaks</h2>
    <div class="grid">
      {#each daily as r (r.type_id)}
        {@const v = value(r)}
        <article class="tile">
          <p class="t-footnote secondary label">{r.label}</p>
          <p class="figure"><span class="t-title-1">{v.main}</span>{#if v.unit}<span class="t-callout secondary unit">{v.unit}</span>{/if}</p>
          <p class="t-footnote secondary">{r.date ? longDate(r.date) : ""}</p>
        </article>
      {/each}
    </div>
  </section>
{/if}

{#if !records.length}
  <div class="empty">
    <p class="t-title-2">No records yet</p>
    <p class="t-body secondary">Garmin sets personal bests automatically as you log runs. They will show up here after a sync.</p>
  </div>
{/if}

<style>
  section {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  section + section {
    padding-top: var(--sp-6);
  }
  h2,
  p {
    margin: 0;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr));
    gap: var(--sp-4);
  }
  .tile {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    padding: var(--sp-5);
    border-radius: var(--r-tile);
    background: var(--surface);
    box-shadow: var(--shadow-card);
  }
  .tile.latest {
    box-shadow: inset 0 0 0 2px var(--focus);
  }
  .label {
    font-weight: 400;
  }
  .figure {
    font-variant-numeric: tabular-nums;
  }
  .unit {
    margin-left: var(--sp-1);
  }
  .empty {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    padding-block: var(--sp-9);
    text-align: center;
  }
</style>
