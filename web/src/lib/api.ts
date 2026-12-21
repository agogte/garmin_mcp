// Types mirror garmin_mcp/dashboard/metrics.py. Units: meters, seconds, m/s.

export interface LoadDay {
  date: string;
  load: number;
  /** Load estimated from heart-rate zones (Garmin reported none). */
  estimated: boolean;
  fitness: number;
  fatigue: number;
  form: number;
  /** null while fitness is too low for the ratio to mean anything. */
  form_pct: number | null;
}

export interface LoadToday extends LoadDay {
  zone: { name: string; blurb: string } | null;
  ramp: number;
}

export interface EfficiencyPoint {
  date: string;
  ef: number;
  speed: number;
  hr: number;
  distance_m: number;
  name: string;
  id: number | null;
}

export interface EfficiencySeries {
  points: EfficiencyPoint[];
  trend: { date: string; ef: number }[];
  change_pct: number | null;
  window_days: number;
}

export interface YearReview {
  year: number;
  activities: number;
  runs: number;
  distance_m: number;
  run_distance_m: number;
  duration_s: number;
  elevation_m: number;
  calories: number;
  active_days: number;
  longest_streak: { days: number; start: string; end: string } | null;
  longest_run: { distance_m: number; duration_s: number; date: string; name: string } | null;
  earliest_start: { time: string; date: string; name: string } | null;
  busiest_month: { month: number; distance_m: number } | null;
  monthly: { month: number; distance_m: number; duration_s: number; count: number }[];
  sports: { sport: string; duration_s: number }[];
  cumulative: [number, number][];
}

export interface Shoe {
  name: string;
  distance_m: number;
  max_m: number | null;
  wear: number | null;
  status: "good" | "soon" | "retire" | "unknown";
  activities: number;
  since: string | null;
  active: boolean;
  weekly_m: number;
  retire_on: string | null;
  series: [string, number][];
}

export interface PersonalRecord {
  type_id: number;
  label: string;
  kind: "time" | "distance" | "steps" | "days";
  value: number;
  date: string | null;
  activity: string | null;
  distance_m?: number;
}

export interface SyncStatus {
  syncing: boolean;
  error: "not_logged_in" | "sync_failed" | null;
  synced_at: string | null;
  /** Garmin wants a one-time code before the sign-in can finish. */
  needs_code?: boolean;
}

export interface Dashboard extends SyncStatus {
  empty?: false;
  unit_system: string | null;
  activity_count: number;
  load: { days: LoadDay[]; today: LoadToday | null; estimated_days: number; last_estimated: string | null };
  efficiency: { aerobic: EfficiencySeries; anaerobic: EfficiencySeries };
  years: Record<string, YearReview>;
  shoes: Shoe[];
  records: PersonalRecord[];
}

export type DashboardResponse = Dashboard | (SyncStatus & { empty: true });

async function getJSON<T>(path: string): Promise<T> {
  const res = await fetch(path, { headers: { Accept: "application/json" } });
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return (await res.json()) as T;
}

export const fetchDashboard = () => getJSON<DashboardResponse>("/api/dashboard");
export const fetchStatus = () => getJSON<SyncStatus>("/api/status");

export const startSync = () => post<SyncStatus>("/api/sync");

export type SignInResult = { state: "ok" | "needs_code" | "wrong_login" | "wrong_code" | "expired" | "rate_limited" | "unreachable" };

async function post<T>(path: string, body: unknown = {}): Promise<T> {
  const res = await fetch(path, {
    method: "POST",
    headers: { "X-Garmin-Dashboard": "1", "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return (await res.json()) as T;
}

export const signIn = (email: string, password: string) => post<SignInResult>("/api/login", { email, password });
export const sendCode = (code: string) => post<SignInResult>("/api/login/code", { code });
export const cancelSignIn = () => post<SyncStatus>("/api/login/cancel");
