<script lang="ts">
  import type { Dashboard } from "../lib/api";
  import { integer, longDate, shortDate, signed } from "../lib/format";
  import { dayNumber } from "../lib/scale";
  import ChartCard from "../components/ChartCard.svelte";
  import Hero from "../components/Hero.svelte";
  import Segmented from "../components/Segmented.svelte";
  import Stats from "../components/Stats.svelte";
  import TimeChart from "../components/TimeChart.svelte";

  let { load }: { load: Dashboard["load"] } = $props();

  type Range = "42" | "90" | "182" | "365" | "all";
  const RANGES: { value: Range; label: string }[] = [
    { value: "42", label: "6W" },
    { value: "90", label: "3M" },
    { value: "182", label: "6M" },
    { value: "365", label: "1Y" },
    { value: "all", label: "All" },
  ];

  let range = $state<Range>("90");
  let hover = $state<number | null>(null);

  const days = $derived(load.days.map((d) => dayNumber(d.date)));
  const span = $derived.by((): [number, number] => {
    const last = days.at(-1) ?? 0;
    const first = days[0] ?? 0;
    return range === "all" ? [first, last] : [Math.max(first, last - Number(range)), last];
  });

  const today = $derived(load.today!);
  const week = $derived(load.days.slice(-7).reduce((s, d) => s + d.load, 0));
  const pct = (v: number | null) => (v === null ? "\u2013" : `${signed(v, 0)}%`);
  const one = (v: number) => v.toFixed(1);

  const visibleRows = $derived(load.days.filter((_, i) => (days[i] ?? 0) >= span[0]));
</script>

<Hero eyebrow="Form today" value={pct(today.form_pct)}>
  {#snippet aside()}{#if today.zone}<span class="zone t-title-2">{today.zone.name}</span>{/if}{/snippet}
  {#if today.zone}
    {today.zone.blurb} Fitness <strong>{one(today.fitness)}</strong>, fatigue <strong>{one(today.fatigue)}</strong>.
  {:else}
    Form shows up once a few weeks of training have built up your fitness.
  {/if}
</Hero>

<Stats
  stats={[
    { label: "Fitness", value: one(today.fitness), note: "42-day load" },
    { label: "Fatigue", value: one(today.fatigue), note: "7-day load" },
    { label: "Ramp rate", value: signed(today.ramp), unit: "/ wk", note: "Fitness change, last 7 days" },
    { label: "Load this week", value: integer(week), note: "Garmin training load" },
  ]}
/>

<ChartCard
  title="Fitness and fatigue"
  subtitle={load.last_estimated
    ? `Garmin training load, weighted over 42 and 7 days. Before ${longDate(load.last_estimated)}, Garmin reported no load, so it's estimated from heart-rate zones.`
    : "Garmin training load, weighted over 42 and 7 days. Form is fitness minus fatigue."}
  legend={[
    { label: "Fitness", color: "var(--s1)" },
    { label: "Fatigue", color: "var(--s2)" },
  ]}
  table={{
    caption: "Daily fitness, fatigue and form",
    columns: ["Date", "Load", "Fitness", "Fatigue", "Form"],
    rows: visibleRows.toReversed().map((d) => [longDate(d.date), integer(d.load), one(d.fitness), one(d.fatigue), pct(d.form_pct)]),
  }}
>
  {#snippet actions()}
    <Segmented options={RANGES} bind:value={range} label="Time range" size="small" />
  {/snippet}

  <TimeChart
    {days}
    range={span}
    bind:hover
    endLabels
    height={260}
    showXAxis={false}
    label="Fitness and fatigue over time"
    series={[
      { key: "fitness", label: "Fitness", color: "var(--s1)", values: load.days.map((d) => d.fitness), area: true },
      { key: "fatigue", label: "Fatigue", color: "var(--s2)", values: load.days.map((d) => d.fatigue) },
    ]}
  >
    {#snippet tooltip(i)}
      {@const d = load.days[i]!}
      <div class="tip-title">{shortDate(d.date)}</div>
      <div class="tip-row"><span><span class="tip-key" style:background="var(--s1)"></span>Fitness</span><b>{one(d.fitness)}</b></div>
      <div class="tip-row"><span><span class="tip-key" style:background="var(--s2)"></span>Fatigue</span><b>{one(d.fatigue)}</b></div>
      <div class="tip-row"><span>Form</span><b>{pct(d.form_pct)}</b></div>
      <div class="tip-row"><span>Load</span><b>{integer(d.load)}</b></div>
    {/snippet}
  </TimeChart>

  <div class="form-plot">
    <p class="t-footnote secondary form-title">Form, % of fitness</p>
    <TimeChart
      {days}
      range={span}
      bind:hover
      endLabels
      height={220}
      label="Form over time"
      yFormat={pct}
      diverging={{ pos: "var(--pos)", neg: "var(--neg)" }}
      references={[
        { y: 20, label: "Transition" },
        { y: 5, label: "Fresh" },
        { y: -10, label: "Neutral" },
        { y: -30, label: "Optimal" },
      ]}
      series={[{ key: "form", label: "Form", color: "var(--label-2)", values: load.days.map((d) => d.form_pct) }]}
    />
  </div>
</ChartCard>

<style>
  .zone {
    color: var(--label);
  }
  .form-plot {
    margin-top: var(--sp-6);
  }
  .form-title {
    margin: 0 0 var(--sp-2);
  }
</style>
