<script lang="ts">
  import { onMount } from "svelte";
  import { fetchDashboard, fetchStatus, startSync, type Dashboard, type DashboardResponse, type SyncStatus } from "./lib/api";
  import { relativeTime } from "./lib/format";
  import { adoptGarminUnits, setUnit, units, type Unit } from "./lib/units.svelte";
  import SignIn from "./components/SignIn.svelte";
  import { theme, toggleTheme } from "./lib/theme.svelte";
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

  function apply(res: DashboardResponse) {
    status = { syncing: res.syncing, error: res.error, synced_at: res.synced_at, needs_code: res.needs_code };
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

  const signedOut = $derived(status.error === "not_logged_in");

  const syncLabel = $derived(
    status.syncing ? "Syncing…" : status.synced_at ? `Updated ${relativeTime(status.synced_at, now)}` : "Not synced",
  );
</script>

<header class="nav">
  <nav class="nav-inner" aria-label="Sections">
    {#if signedOut}
      <span class="nav-title">Training</span>
    {:else}
      {#each TABS as t (t.value)}
        <a href="#{t.value}" aria-current={tab === t.value ? "page" : undefined} onclick={() => scrollTo({ top: 0 })}>{t.label}</a>
      {/each}
    {/if}
  </nav>
  <button
    class="theme pressable"
    onclick={toggleTheme}
    aria-label={theme.current === "dark" ? "Switch to light mode" : "Switch to dark mode"}
    title={theme.current === "dark" ? "Light mode" : "Dark mode"}
  >
    <svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      {#if theme.current === "dark"}
        <circle cx="8" cy="8" r="2.9" />
        <path d="M8 1v1.4M8 13.6V15M1 8h1.4M13.6 8H15M3.05 3.05l1 1M11.95 11.95l1 1M3.05 12.95l1-1M11.95 4.05l1-1" />
      {:else}
        <path d="M13.6 9.6A6 6 0 0 1 6.4 2.4a6 6 0 1 0 7.2 7.2Z" />
      {/if}
    </svg>
  </button>
</header>
{#if !signedOut}
  <div class="sub">
    <div class="sub-inner">
      <span class="t-headline">{TABS.find((t) => t.value === tab)?.label}</span>
      <div class="tools">
        <Segmented options={UNITS} value={units.unit} label="Units" size="small" onchange={setUnit} />
        <button class="sync pressable t-footnote" onclick={sync} disabled={status.syncing} aria-live="polite">{syncLabel}</button>
      </div>
    </div>
  </div>
{/if}

<main>
  {#if status.error === "not_logged_in"}
    <SignIn needsCode={status.needs_code ?? false} ondone={sync} />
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
      <button class="primary pressable " onclick={sync}>Try again</button>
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
  .nav {
    position: relative;
    background: var(--nav);
    color: var(--on-dark);
    padding-top: env(safe-area-inset-top);
  }
  .nav-inner {
    display: flex;
    justify-content: center;
    gap: var(--sp-1);
    height: 44px;
  }
  .nav a,
  .nav-title {
    display: grid;
    place-items: center;
    padding: 0 var(--sp-3);
    font-size: 12px;
    letter-spacing: -0.12px;
    color: var(--on-dark-2);
    text-decoration: none;
  }
  .nav a[aria-current],
  .nav-title {
    color: var(--on-dark);
    font-weight: 600;
  }
  .theme {
    position: absolute;
    right: max(var(--sp-1), calc(50% - 560px - var(--sp-3)));
    bottom: 0;
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    color: var(--on-dark-2);
  }
  .nav :focus-visible {
    outline-color: var(--focus-on-dark);
    outline-offset: -4px;
  }
  @media (max-width: 480px) {
    .nav-inner:has(a) {
      justify-content: flex-start;
      gap: 0;
      padding-left: var(--sp-2);
    }
    .nav a {
      padding: 0 var(--sp-2);
    }
  }
  .sub {
    position: sticky;
    top: 0;
    z-index: 10;
    background: color-mix(in srgb, var(--bg) 80%, transparent);
    backdrop-filter: saturate(180%) blur(20px);
    -webkit-backdrop-filter: saturate(180%) blur(20px);
  }
  .sub-inner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: min(100% - 2 * var(--sp-4), 1120px);
    height: 52px;
    margin: 0 auto;
  }
  .tools {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
  }
  .sync {
    min-height: 44px;
    color: var(--accent-ink);
    white-space: nowrap;
  }
  .sync:disabled {
    color: var(--label-2);
    cursor: default;
  }

  .view {
    padding-bottom: var(--sp-9);
    animation: enter var(--spring-snappy-dur) var(--spring-snappy) both;
  }
  .view > :global(*) {
    width: min(100% - 2 * var(--sp-4), 1120px);
    margin: var(--sp-5) auto 0;
  }
  .view > :global(.full) {
    width: 100%;
    margin-top: 0;
  }
  .view > :global(.full + :not(.full)) {
    margin-top: var(--sp-8);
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
  .primary {
    margin-top: var(--sp-4);
    min-height: 44px;
    padding: 0 var(--sp-5);
    border-radius: var(--r-pill);
    background: var(--accent);
    color: var(--on-dark);
  }

  /* -------------------------------------------------------------- loading */
  .skeleton {
    max-width: 1120px;
    margin: 0 auto;
    padding: var(--sp-8) var(--sp-5);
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
    padding: var(--sp-6) var(--sp-5) var(--sp-7);
    text-align: center;
    font-size: 12px;
  }
</style>
