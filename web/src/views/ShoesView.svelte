<script lang="ts">
  import type { Shoe } from "../lib/api";
  import { distance, integer, longDate, shortDate } from "../lib/format";
  import { dayNumber, isoFromDay, today } from "../lib/scale";
  import { METERS, units } from "../lib/units.svelte";
  import ChartCard from "../components/ChartCard.svelte";
  import Hero from "../components/Hero.svelte";
  import Meter from "../components/Meter.svelte";
  import TimeChart from "../components/TimeChart.svelte";

  let { shoes }: { shoes: Shoe[] } = $props();

  const u = $derived(units.unit);
  const sorted = $derived(
    shoes.toSorted((a, b) => Number(b.active) - Number(a.active) || (b.wear ?? 0) - (a.wear ?? 0)),
  );
  const lead = $derived(sorted[0]);
  const COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)"];
  const color = (shoe: Shoe) => COLORS[shoes.indexOf(shoe) % COLORS.length]!;

  const STATUS = {
    good: { icon: "✓", text: "In good shape" },
    soon: { icon: "!", text: "Retire soon" },
    retire: { icon: "×", text: "Past its limit" },
    unknown: { icon: "–", text: "No limit set" },
  } as const;

  // Cumulative mileage per shoe on one shared daily axis.
  const mileage = $derived.by(() => {
    const dated = shoes.filter((s) => s.series.length);
    if (!dated.length) return null;
    const first = Math.min(...dated.map((s) => dayNumber(s.series[0]![0])));
    const last = today();
    const days = Array.from({ length: last - first + 1 }, (_, i) => first + i);
    const series = dated.map((s) => {
      const byDay = new Map<number, number>();
      for (const [date, m] of s.series) byDay.set(dayNumber(date), m / METERS[u]);
      let cur: number | null = null;
      const values = days.map((d) => {
        if (byDay.has(d)) cur = byDay.get(d)!;
        return cur;
      });
      return { key: s.name, label: s.name, color: color(s), values };
    });
    return { days, series };
  });
</script>

{#if lead}
  <Hero eyebrow={lead.name} value={distance(lead.distance_m, u, 0)} unit={u}>
    {#if lead.max_m}
      of <strong>{distance(lead.max_m, u, 0)} {u}</strong>.
      {#if lead.status === "retire"}
        Past its limit. Time for a new pair.
      {:else if lead.retire_on && dayNumber(lead.retire_on) - today() > 365}
        At {distance(lead.weekly_m, u)} {u} a week, that's more than a year away.
      {:else if lead.retire_on}
        At {distance(lead.weekly_m, u)} {u} a week, it reaches that around <strong>{longDate(lead.retire_on)}</strong>.
      {:else}
        Not worn in the last four weeks.
      {/if}
    {:else}
      Set a distance limit for this shoe in Garmin Connect to track wear.
    {/if}
  </Hero>

  <section class="card list" aria-label="Shoes">
    {#each sorted as shoe (shoe.name)}
      <article class="shoe">
        <div class="row">
          <div class="name">
            <span class="swatch" style:background={color(shoe)}></span>
            <h2 class="t-headline">{shoe.name}</h2>
            {#if !shoe.active}<span class="t-footnote secondary">Retired</span>{/if}
          </div>
          <span class="status t-footnote {shoe.status}">
            <span class="icon" aria-hidden="true">{STATUS[shoe.status].icon}</span>{STATUS[shoe.status].text}
          </span>
        </div>
        <Meter value={shoe.wear ?? 0} status={shoe.status} label="{shoe.name} wear" />
        <p class="t-footnote secondary meta num">
          <span><b>{distance(shoe.distance_m, u)}</b>{shoe.max_m ? ` / ${distance(shoe.max_m, u, 0)}` : ""} {u}</span>
          <span>{integer(shoe.activities)} {shoe.activities === 1 ? "activity" : "activities"}</span>
          {#if shoe.since}<span>Since {longDate(shoe.since)}</span>{/if}
          {#if shoe.weekly_m > 0}<span>{distance(shoe.weekly_m, u)} {u} / week</span>{/if}
        </p>
      </article>
    {/each}
  </section>

  {#if mileage}
    <ChartCard
      title="Mileage over time"
      subtitle="Cumulative distance logged in each pair."
      legend={mileage.series.map((s) => ({ label: s.label, color: s.color }))}
    >
      <TimeChart
        days={mileage.days}
        range={[mileage.days[0]!, mileage.days.at(-1)!]}
        series={mileage.series}
        endLabels
        height={240}
        label="Cumulative mileage per shoe"
        yFormat={(v) => integer(v)}
      >
        {#snippet tooltip(i)}
          <div class="tip-title">{shortDate(isoFromDay(mileage.days[i]!))}</div>
          {#each mileage.series.filter((s) => s.values[i] != null) as s (s.key)}
            <div class="tip-row"><span><span class="tip-key" style:background={s.color}></span>{s.label}</span><b>{distance(s.values[i]! * METERS[u], u)} {u}</b></div>
          {/each}
        {/snippet}
      </TimeChart>
    </ChartCard>
  {/if}
{:else}
  <div class="empty">
    <p class="t-title-2">No shoes yet</p>
    <p class="t-body secondary">Add a pair under Gear in Garmin Connect, then sync to track its mileage here.</p>
  </div>
{/if}

<style>
  .list {
    display: flex;
    flex-direction: column;
    padding-block: var(--sp-2);
  }
  .shoe {
    display: flex;
    flex-direction: column;
    gap: var(--sp-3);
    padding-block: var(--sp-5);
  }
  /* Inset separator: starts where the text starts, not at the card edge. */
  .shoe + .shoe {
    box-shadow: inset 0 1px 0 var(--hairline);
  }
  .row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--sp-4);
    flex-wrap: wrap;
  }
  .name {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
  }
  h2,
  p {
    margin: 0;
  }
  .swatch {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
  .status {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
    font-weight: 500;
    color: var(--label-2);
  }
  .icon {
    display: inline-grid;
    place-items: center;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    font-size: 11px;
    font-weight: 700;
    background: var(--fill);
    color: var(--label);
  }
  .good .icon {
    background: color-mix(in srgb, var(--good) 18%, transparent);
    color: var(--good-ink);
  }
  .soon {
    color: var(--label);
  }
  .soon .icon {
    background: var(--warn);
    color: #0b0b0b;
  }
  .retire {
    color: var(--critical-ink);
  }
  .retire .icon {
    background: var(--critical);
    color: #fff;
  }
  .meta {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-1) var(--sp-5);
  }
  .meta b {
    color: var(--label);
    font-weight: 600;
  }
  .empty {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    padding-block: var(--sp-9);
    text-align: center;
  }
</style>
