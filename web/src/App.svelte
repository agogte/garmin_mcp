<script lang="ts">
  import { onMount } from "svelte";
  import { fetchDashboard, fetchStatus, startSync, type Dashboard, type DashboardResponse, type SyncStatus } from "./lib/api";
  import { relativeTime } from "./lib/format";
  import { adoptGarminUnits, setUnit, units, type Unit } from "./lib/units.svelte";
  import Segmented from "./components/Segmented.svelte";
  import EfficiencyView from "./views/EfficiencyView.svelte";
  import FormView from "./views/FormView.svelte";
  import RecordsView from "./views/RecordsView.svelte";
  import ShoesView from "./views/ShoesView.svelte";
  import YearView from "./views/YearView.svelte";

  type Tab = "form" | "efficiency" | "year" | "shoes" | "records";
  const TABS: { value: Tab; label: string }[] = [
    { value: "form", label: "Form" },
    { value: "efficiency", label: "Efficiency" },
    { value: "year", label: "Year" },
    { value: "shoes", label: "Shoes" },
    { value: "records", label: "Records" },
  ];
  const UNITS: { value: Unit; label: string }[] = [
    { value: "mi", label: "mi" },
    { value: "km", label: "km" },
  ];
  const STALE_MS = 30 * 60 * 1000;

  const fromHash = (): Tab => {
    const h = location.hash.slice(1);
    return TABS.some((t) => t.value === h) ? (h as Tab) : "form";
  };

  let tab = $state<Tab>(fromHash());
  let data = $state<Dashboard | null>(null);
  let status = $state<SyncStatus>({ syncing: false, error: null, synced_at: null });
  let failed = $state(false);
  let now = $state(Date.now());
  let viewport = $state(1024);
  const narrow = $derived(viewport <= 880);

  function apply(res: DashboardResponse) {
    status = { syncing: res.syncing, error: res.error, synced_at: res.synced_at };
    if (!res.empty) {
      data = res;
      adoptGarminUnits(res.unit_system);
    }
  }

  async function refresh() {
    try {
      apply(await fetchDashboard());
      failed = false;
    } catch {
      failed = true;
    }
  }

  async function waitForSync() {
    while (status.syncing) {
      await new Promise((r) => setTimeout(r, 1000));
      try {
        status = await fetchStatus();
      } catch {
        failed = true;
        return;
      }
    }
    await refresh();
  }

  async function sync() {
    if (status.syncing) return;
    try {
      status = await startSync();
      await waitForSync();
    } catch {
      failed = true;
    }
  }

  onMount(() => {
    void (async () => {
      await refresh();
      if (status.syncing) await waitForSync();
      else if (!status.error && (!status.synced_at || Date.now() - new Date(status.synced_at).getTime() > STALE_MS)) await sync();
    })();
    const tick = setInterval(() => (now = Date.now()), 30_000);
    const onhash = () => (tab = fromHash());
    addEventListener("hashchange", onhash);
    return () => {
      clearInterval(tick);
      removeEventListener("hashchange", onhash);
    };
  });

  function selectTab(t: Tab) {
    history.replaceState(null, "", `#${t}`);
    scrollTo({ top: 0 });
  }

  const syncLabel = $derived(
    status.syncing ? "Syncing…" : status.synced_at ? `Updated ${relativeTime(status.synced_at, now)}` : "Not synced",
  );
</script>

<svelte:window bind:innerWidth={viewport} />

<header class="bar">
  <div class="bar-inner">
    <div class="brand">
      <span class="mark" aria-hidden="true"></span>
      <span class="t-headline">Training</span>
    </div>
    <nav class="tabs" aria-label="Sections">
      <Segmented options={TABS} bind:value={tab} label="Section" onchange={selectTab} stretch={narrow} />
    </nav>
    <div class="tools">
      <Segmented options={UNITS} value={units.unit} label="Units" size="small" onchange={setUnit} />
      <button class="sync pressable t-footnote" onclick={sync} disabled={status.syncing} aria-live="polite">
        <svg class="sync-icon" class:spinning={status.syncing} viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
          <path d="M13.5 8a5.5 5.5 0 1 1-1.61-3.89" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
          <path d="M12.5 1.75v2.75h-2.75" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        <span>{syncLabel}</span>
      </button>
    </div>
  </div>
</header>

<main>
  {#if status.error === "not_logged_in"}
    <div class="state">
      <p class="t-title-1">Sign in to Garmin first</p>
      <p class="t-body secondary">Run <code>./run</code> in the garmin-mcp folder to sign in. Your password goes only to Garmin and is never saved.</p>
      <button class="primary pressable t-headline" onclick={sync}>Try again</button>
    </div>
  {:else if !data && (status.syncing || !failed) && !status.error}
    <div class="skeleton" aria-busy="true" aria-label="Loading your training data">
      <div class="sk sk-eyebrow"></div>
      <div class="sk sk-hero"></div>
      <div class="sk sk-line"></div>
      <div class="sk-row">{#each [0, 1, 2, 3] as i (i)}<div class="sk sk-stat"></div>{/each}</div>
      <div class="sk sk-card"></div>
      <p class="t-footnote secondary">{status.syncing ? "Fetching your activities from Garmin…" : ""}</p>
    </div>
  {:else if !data}
    <div class="state">
      <p class="t-title-1">Couldn't load your data</p>
      <p class="t-body secondary">
        {status.error === "sync_failed" ? "Garmin didn't respond as expected. It may be busy; try again in a minute." : "The dashboard server isn't reachable. Is garmin-dashboard still running?"}
      </p>
      <button class="primary pressable t-headline" onclick={sync}>Try again</button>
    </div>
  {:else}
    {#key tab}
      <div class="view">
        {#if tab === "form" && data.load.today}
          <FormView load={data.load} />
        {:else if tab === "efficiency"}
          <EfficiencyView efficiency={data.efficiency} />
        {:else if tab === "year"}
          <YearView years={data.years} />
        {:else if tab === "shoes"}
          <ShoesView shoes={data.shoes} />
        {:else if tab === "records"}
          <RecordsView records={data.records} />
        {:else}
          <div class="state"><p class="t-title-2">No activities yet</p><p class="t-body secondary">Record a workout on your watch, then sync.</p></div>
        {/if}
      </div>
    {/key}
  {/if}
</main>

<footer class="foot t-footnote secondary">
  Runs on this computer. Data comes straight from Garmin Connect and never leaves your machine.
</footer>

<style>
  /* --------------------------------------------------------------- header */
  .bar {
    position: sticky;
    top: 0;
    z-index: 10;
    background: color-mix(in srgb, var(--bg) 72%, transparent);
    backdrop-filter: saturate(180%) blur(20px);
    -webkit-backdrop-filter: saturate(180%) blur(20px);
    box-shadow: 0 1px 0 var(--hairline);
    padding-top: env(safe-area-inset-top);
  }
  .bar-inner {
    max-width: 1120px;
    margin: 0 auto;
    padding: var(--sp-3) var(--sp-6);
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: var(--sp-4);
  }
  .brand {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
  }
  .mark {
    width: 20px;
    height: 20px;
    border-radius: 6px;
    background: linear-gradient(135deg, var(--s1), color-mix(in srgb, var(--s1) 60%, var(--s3)));
  }
  .tools {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: var(--sp-3);
  }
  .sync {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
    min-height: 44px;
    padding: 0 var(--sp-2);
    color: var(--label-2);
    white-space: nowrap;
  }
  .sync:hover:not(:disabled) {
    color: var(--label);
  }
  .sync:disabled {
    cursor: default;
  }
  .sync-icon.spinning {
    animation: spin 0.9s linear infinite;
  }
  @keyframes spin {
    to {
      rotate: 360deg;
    }
  }

  @media (max-width: 880px) {
    .bar-inner {
      grid-template-columns: 1fr auto;
      padding: var(--sp-3) var(--sp-4);
    }
    .tabs {
      grid-column: 1 / -1;
      grid-row: 2;
    }
    .sync span {
      display: none;
    }
  }

  /* ----------------------------------------------------------------- main */
  main {
    max-width: 1120px;
    margin: 0 auto;
    padding: var(--sp-8) var(--sp-6) var(--sp-9);
  }
  @media (max-width: 640px) {
    main {
      padding: var(--sp-7) var(--sp-4) var(--sp-8);
    }
  }
  .view {
    display: flex;
    flex-direction: column;
    gap: var(--sp-8);
    animation: enter var(--spring-snappy-dur) var(--spring-snappy) both;
  }
  @keyframes enter {
    from {
      opacity: 0;
      translate: 0 12px;
    }
  }

  .state {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--sp-3);
    padding-block: var(--sp-9);
    text-align: center;
  }
  .state p {
    margin: 0;
    max-width: 48ch;
  }
  code {
    font-family: ui-monospace, "SF Mono", Menlo, monospace;
    font-size: 0.9em;
    padding: 2px 6px;
    border-radius: 6px;
    background: var(--fill);
    color: var(--label);
  }
  .primary {
    margin-top: var(--sp-4);
    min-height: 44px;
    padding: 0 var(--sp-5);
    border-radius: var(--r-pill);
    background: var(--accent);
    color: #fff;
  }

  /* -------------------------------------------------------------- loading */
  .skeleton {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  .sk {
    border-radius: 8px;
    background: linear-gradient(90deg, var(--fill) 0%, var(--fill-strong) 50%, var(--fill) 100%) 0 0 / 200% 100%;
    animation: shimmer 1.4s linear infinite;
  }
  .sk-eyebrow {
    width: 120px;
    height: 16px;
  }
  .sk-hero {
    width: 240px;
    height: 80px;
    border-radius: 16px;
  }
  .sk-line {
    width: min(480px, 100%);
    height: 20px;
    margin-bottom: var(--sp-6);
  }
  .sk-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: var(--sp-5);
    margin-bottom: var(--sp-6);
  }
  .sk-stat {
    height: 56px;
  }
  .sk-card {
    height: 360px;
    border-radius: var(--r-card);
  }
  @keyframes shimmer {
    to {
      background-position: -200% 0;
    }
  }

  .foot {
    max-width: 1120px;
    margin: 0 auto;
    padding: 0 var(--sp-6) var(--sp-7);
    text-align: center;
  }
</style>
