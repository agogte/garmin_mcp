export const DAY_MS = 86_400_000;

/** Whole days since the epoch for a calendar date. UTC-based, so time zones and DST never shift it. */
export function dayNumber(iso: string): number {
  const [y = 1970, m = 1, d = 1] = iso.slice(0, 10).split("-").map(Number);
  return Date.UTC(y, m - 1, d) / DAY_MS;
}

export function fromDayNumber(day: number): Date {
  return new Date(day * DAY_MS);
}

/** Calendar date (YYYY-MM-DD) for a day number. */
export function isoFromDay(day: number): string {
  return fromDayNumber(day).toISOString().slice(0, 10);
}

/** Day number of today's local calendar date. */
export function today(): number {
  const now = new Date();
  return Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / DAY_MS;
}

export function linear(domain: [number, number], range: [number, number]) {
  const [d0, d1] = domain;
  const [r0, r1] = range;
  const k = d1 === d0 ? 0 : (r1 - r0) / (d1 - d0);
  return (v: number) => r0 + (v - d0) * k;
}

/** Round tick values: 0, 10, 20... or 0, 0.5, 1.0... */
export function niceTicks(min: number, max: number, count = 4): number[] {
  if (max <= min) return [min];
  const raw = (max - min) / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = ([1, 2, 2.5, 5, 10].find((s) => s * mag >= raw) ?? 10) * mag;
  const out: number[] = [];
  for (let v = Math.ceil(min / step) * step; v <= max + step * 1e-9; v += step) {
    out.push(Math.round(v / step) * step);
  }
  return out;
}

export function niceMax(max: number, count = 4): number {
  const ticks = niceTicks(0, max, count);
  const last = ticks[ticks.length - 1] ?? max;
  return last < max ? last + (ticks[1] ?? max) : last;
}

/** Month-start ticks across a day range, thinned to fit. */
export function monthTicks(d0: number, d1: number, maxTicks: number): number[] {
  const out: number[] = [];
  const start = fromDayNumber(d0);
  const y = start.getUTCFullYear();
  let m = start.getUTCMonth() + (start.getUTCDate() === 1 ? 0 : 1);
  for (;;) {
    const day = Date.UTC(y, m, 1) / DAY_MS;
    if (day > d1) break;
    out.push(day);
    m += 1;
  }
  const stride = Math.max(1, Math.ceil(out.length / Math.max(1, maxTicks)));
  return out.filter((_, i) => i % stride === 0);
}

export function monthLabel(day: number): string {
  const d = fromDayNumber(day);
  return d.getUTCMonth() === 0
    ? String(d.getUTCFullYear())
    : d.toLocaleDateString(undefined, { month: "short", timeZone: "UTC" });
}

export function path(points: [number, number][]): string {
  return points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");
}

export function nearestIndex(xs: number[], x: number): number {
  let lo = 0;
  let hi = xs.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if ((xs[mid] ?? 0) < x) lo = mid;
    else hi = mid;
  }
  return Math.abs((xs[lo] ?? 0) - x) <= Math.abs((xs[hi] ?? 0) - x) ? lo : hi;
}
