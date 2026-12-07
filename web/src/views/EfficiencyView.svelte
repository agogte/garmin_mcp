<script lang="ts">
  import type { Dashboard, EfficiencySeries } from "../lib/api";
  import { distance, longDate, pace, signed } from "../lib/format";
  import { dayNumber } from "../lib/scale";
  import { units } from "../lib/units.svelte";
  import ChartCard from "../components/ChartCard.svelte";
  import DotTrend from "../components/DotTrend.svelte";
  import Hero from "../components/Hero.svelte";
  import Stats from "../components/Stats.svelte";

  let { efficiency }: { efficiency: Dashboard["efficiency"] } = $props();

  const aerobic = $derived(efficiency.aerobic);
  const anaerobic = $derived(efficiency.anaerobic);
  const weeks = $derived(Math.round(aerobic.window_days / 7));
  const ef = (v: number) => v.toFixed(2);
  const latest = (s: EfficiencySeries) => s.trend.at(-1)?.ef;

  const change = $derived(aerobic.change_pct);

  function table(s: EfficiencySeries, caption: string) {
    return {
      caption,
      columns: ["Date", "Run", "Distance", "Pace", "Avg HR", "m / beat"],
      rows: s.points.toReversed().map((p) => [
        longDate(p.date),
        p.name,
        `${distance(p.distance_m, units.unit)} ${units.unit}`,
        pace(p.speed, units.unit),
        p.hr,
        ef(p.ef),
      ]),
    };
  }
</script>

<Hero
  eyebrow="Aerobic efficiency, last {weeks} weeks"
  value={change === null ? "–" : `${signed(change)}%`}
>
  {#if change === null}
    Not enough easy runs yet to compare two {weeks}-week windows. Keep logging them.
  {:else}
    On easy runs you cover <strong>{Math.abs(change).toFixed(1)}% {change >= 0 ? "more" : "less"}</strong> ground per heartbeat
    than in the {weeks} weeks before.
  {/if}
</Hero>

<Stats
  stats={[
    { label: "Aerobic, now", value: latest(aerobic) ? ef(latest(aerobic)!) : "–", unit: "m / beat", note: `${weeks}-week rolling median` },
    { label: "Anaerobic, now", value: latest(anaerobic) ? ef(latest(anaerobic)!) : "–", unit: "m / beat", note: `${weeks}-week rolling median` },
    { label: "Anaerobic change", value: anaerobic.change_pct === null ? "–" : `${signed(anaerobic.change_pct)}%`, note: `vs prior ${weeks} weeks` },
    { label: "Runs analyzed", value: String(aerobic.points.length + anaerobic.points.length), note: `${aerobic.points.length} easy, ${anaerobic.points.length} hard` },
  ]}
/>

{#snippet tip(s: EfficiencySeries, i: number)}
  {@const p = s.points[i]!}
  <div class="tip-title">{p.name}</div>
  <div class="tip-row"><span>{longDate(p.date)}</span><b>{distance(p.distance_m, units.unit)} {units.unit}</b></div>
  <div class="tip-row"><span>Pace</span><b>{pace(p.speed, units.unit)} /{units.unit}</b></div>
  <div class="tip-row"><span>Avg HR</span><b>{p.hr} bpm</b></div>
  <div class="tip-row"><span>Efficiency</span><b>{ef(p.ef)} m / beat</b></div>
{/snippet}

<div class="pair">
  <ChartCard
    title="Aerobic efficiency"
    subtitle="Easy runs: under 10% of time in zones 4 to 5."
    table={table(aerobic, "Easy runs and their efficiency")}
  >
    <DotTrend
      label="Aerobic efficiency per easy run, with rolling median"
      color="var(--s1)"
      points={aerobic.points.map((p) => [dayNumber(p.date), p.ef])}
      trend={aerobic.trend.map((p) => [dayNumber(p.date), p.ef])}
      yFormat={ef}
    >
      {#snippet tooltip(i)}{@render tip(aerobic, i)}{/snippet}
    </DotTrend>
  </ChartCard>

  <ChartCard
    title="Anaerobic efficiency"
    subtitle="Hard sessions: anaerobic effect 2.0+ or 25%+ in zones 4 to 5."
    table={table(anaerobic, "Hard sessions and their efficiency")}
  >
    <DotTrend
      label="Anaerobic efficiency per hard session, with rolling median"
      color="var(--s2)"
      points={anaerobic.points.map((p) => [dayNumber(p.date), p.ef])}
      trend={anaerobic.trend.map((p) => [dayNumber(p.date), p.ef])}
      yFormat={ef}
    >
      {#snippet tooltip(i)}{@render tip(anaerobic, i)}{/snippet}
    </DotTrend>
  </ChartCard>
</div>

<p class="t-footnote secondary note">
  Efficiency is meters per heartbeat: average speed (grade-adjusted when available) over average heart rate. It rises as your
  aerobic engine improves. Hard sessions include recoveries, so compare them with each other, not with easy runs.
</p>

<style>
  .pair {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr));
    gap: var(--sp-5);
  }
  .note {
    max-width: 72ch;
    margin: 0;
  }
</style>
