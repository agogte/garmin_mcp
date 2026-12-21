<script lang="ts">
  import type { YearReview } from "../lib/api";
  import { clock, clockTime, distance, hours, integer, longDate, monthName, shortDate } from "../lib/format";
  import { dayNumber, isoFromDay } from "../lib/scale";
  import { METERS, units } from "../lib/units.svelte";
  import ChartCard from "../components/ChartCard.svelte";
  import Columns from "../components/Columns.svelte";
  import Hero from "../components/Hero.svelte";
  import SegmentBar from "../components/SegmentBar.svelte";
  import Segmented from "../components/Segmented.svelte";
  import Stats from "../components/Stats.svelte";
  import TimeChart from "../components/TimeChart.svelte";

  let { years }: { years: Record<string, YearReview> } = $props();

  const keys = $derived(Object.keys(years).sort().reverse());
  let selected = $state("");
  $effect(() => {
    if (!keys.includes(selected)) selected = keys[0] ?? "";
  });

  const y = $derived(years[selected]);
  const prev = $derived(years[String(Number(selected) - 1)]);
  const u = $derived(units.unit);
  const d = (m: number, digits?: number) => distance(m, u, digits);

  const SPORT_COLORS: Record<string, { color: string; ink: "light" | "dark" }> = {
    Running: { color: "var(--s1)", ink: "light" },
    Walking: { color: "var(--s2)", ink: "light" },
    Cycling: { color: "var(--s3)", ink: "light" },
    Swimming: { color: "var(--s4)", ink: "dark" },
    Other: { color: "var(--s5)", ink: "light" },
  };

  // Year over year: cumulative distance on a shared Jan 1 to Dec 31 axis.
  const yoy = $derived.by(() => {
    if (!y) return null;
    const base = dayNumber(`${y.year}-01-01`);
    const len = Math.max(y.cumulative.length, prev?.cumulative.length ?? 0, 365);
    const days = Array.from({ length: len }, (_, i) => base + i);
    const conv = (m: number) => m / METERS[u];
    const thisYear = days.map((_, i) => (i < y.cumulative.length ? conv(y.cumulative[i]![1]) : null));
    const lastYear = prev ? days.map((_, i) => (i < prev.cumulative.length ? conv(prev.cumulative[i]![1]) : null)) : null;
    return { days, thisYear, lastYear };
  });
</script>

{#if y}
  {#if keys.length > 1}
    <div class="years full">
      <Segmented options={keys.map((k) => ({ value: k, label: k }))} bind:value={selected} label="Year" />
    </div>
  {/if}

  <Hero eyebrow="{y.year} in review" value={d(y.distance_m, 0)} unit={u}>
    <strong>{integer(y.activities)}</strong> activities on <strong>{y.active_days}</strong> days, and
    <strong>{hours(y.duration_s)}</strong> on the move.
  </Hero>

  <Stats
    stats={[
      { label: "Runs", value: integer(y.runs), note: `${d(y.run_distance_m, 0)} ${u}` },
      { label: "Elevation gain", value: integer(u === "mi" ? y.elevation_m * 3.28084 : y.elevation_m), unit: u === "mi" ? "ft" : "m" },
      { label: "Calories", value: integer(y.calories), unit: "kcal" },
      {
        label: "Longest streak",
        value: String(y.longest_streak?.days ?? 0),
        unit: "days",
        note: y.longest_streak ? `${shortDate(y.longest_streak.start)} to ${shortDate(y.longest_streak.end)}` : undefined,
      },
      {
        label: "Longest run",
        value: y.longest_run ? d(y.longest_run.distance_m) : "–",
        unit: y.longest_run ? u : undefined,
        note: y.longest_run ? `${clock(y.longest_run.duration_s)} · ${shortDate(y.longest_run.date)}` : undefined,
      },
      {
        label: "Earliest start",
        value: y.earliest_start ? clockTime(y.earliest_start.time) : "–",
        note: y.earliest_start ? longDate(y.earliest_start.date) : undefined,
      },
      {
        label: "Busiest month",
        value: y.busiest_month ? monthName(y.busiest_month.month, "long") : "–",
        note: y.busiest_month ? `${d(y.busiest_month.distance_m, 0)} ${u}` : undefined,
      },
      { label: "Activity days", value: String(y.active_days), note: `of ${y.cumulative.length}` },
    ]}
  />

  <ChartCard
    title="Distance by month"
    subtitle="All activities, in {u === 'mi' ? 'miles' : 'kilometers'}."
    table={{
      caption: `Distance by month, ${y.year}`,
      columns: ["Month", `Distance (${u})`, "Time", "Activities"],
      rows: y.monthly.map((m) => [monthName(m.month, "long"), d(m.distance_m), hours(m.duration_s), m.count]),
    }}
  >
    <Columns
      label="Distance by month in {y.year}"
      color="var(--s1)"
      labels={y.monthly.map((m) => monthName(m.month).slice(0, 3))}
      values={y.monthly.map((m) => m.distance_m / METERS[u])}
    >
      {#snippet tooltip(i)}
        {@const m = y.monthly[i]!}
        <div class="tip-title">{monthName(m.month, "long")}</div>
        <div class="tip-row"><span>Distance</span><b>{d(m.distance_m)} {u}</b></div>
        <div class="tip-row"><span>Time</span><b>{hours(m.duration_s)}</b></div>
        <div class="tip-row"><span>Activities</span><b>{m.count}</b></div>
      {/snippet}
    </Columns>
  </ChartCard>

  <div class="pair">
    {#if yoy}
      <ChartCard
        title="Year over year"
        subtitle="Cumulative distance from January 1."
        legend={yoy.lastYear ? [{ label: String(y.year), color: "var(--s1)" }, { label: String(y.year - 1), color: "var(--s-muted)" }] : []}
      >
        <TimeChart
          days={yoy.days}
          range={[yoy.days[0]!, yoy.days.at(-1)!]}
          endLabels
          height={240}
          label="Cumulative distance, {y.year} vs {y.year - 1}"
          yFormat={(v) => integer(v)}
          series={[
            ...(yoy.lastYear ? [{ key: "last", label: String(y.year - 1), color: "var(--s-muted)", values: yoy.lastYear }] : []),
            { key: "this", label: String(y.year), color: "var(--s1)", values: yoy.thisYear },
          ]}
        >
          {#snippet tooltip(i)}
            <div class="tip-title">{shortDate(isoFromDay(yoy.days[i]!))}</div>
            {#if yoy.thisYear[i] != null}<div class="tip-row"><span><span class="tip-key" style:background="var(--s1)"></span>{y.year}</span><b>{integer(yoy.thisYear[i]!)} {u}</b></div>{/if}
            {#if yoy.lastYear?.[i] != null}<div class="tip-row"><span><span class="tip-key" style:background="var(--s-muted)"></span>{y.year - 1}</span><b>{integer(yoy.lastYear[i]!)} {u}</b></div>{/if}
          {/snippet}
        </TimeChart>
      </ChartCard>
    {/if}

    <ChartCard title="Time by sport" subtitle="Share of {hours(y.duration_s)} moving time.">
      <SegmentBar
        label="Time by sport"
        parts={y.sports.map((s) => ({
          label: s.sport,
          value: s.duration_s,
          color: SPORT_COLORS[s.sport]?.color ?? "var(--s5)",
          ink: SPORT_COLORS[s.sport]?.ink ?? "light",
          display: hours(s.duration_s),
        }))}
      />
    </ChartCard>
  </div>
{/if}

<style>
  .years {
    display: flex;
    justify-content: center;
    padding: var(--sp-6) var(--sp-5) 0;
    background: var(--canvas);
    margin-bottom: calc(var(--sp-5) * -1);
  }
  .pair {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr));
    gap: var(--sp-5);
    align-items: start;
  }
</style>
