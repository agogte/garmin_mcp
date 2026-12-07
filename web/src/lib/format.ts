import { METERS, type Unit } from "./units.svelte";

const nf = (digits: number) =>
  new Intl.NumberFormat(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });

export function distance(m: number, unit: Unit, digits?: number): string {
  const v = m / METERS[unit];
  return nf(digits ?? (v >= 100 ? 0 : 1)).format(v);
}

export function integer(v: number): string {
  return nf(0).format(Math.round(v));
}

export function compact(v: number): string {
  return new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 }).format(v);
}

export function signed(v: number, digits = 1): string {
  const s = nf(digits).format(Math.abs(v));
  return v > 0 ? `+${s}` : v < 0 ? `−${s}` : s;
}

/** 1:05:09 or 26:30 */
export function clock(seconds: number): string {
  const s = Math.round(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
}

/** 96h 12m, or 42m */
export function hours(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = Math.round((seconds % 3600) / 60);
  return h ? `${integer(h)}h ${m}m` : `${m}m`;
}

/** Pace per unit from a speed in m/s, e.g. 8:32. */
export function pace(speed: number, unit: Unit): string {
  return speed > 0 ? clock(METERS[unit] / speed) : "–";
}

export function paceFromTime(seconds: number, meters: number, unit: Unit): string {
  return clock((seconds / meters) * METERS[unit]);
}

const parse = (iso: string) => new Date(`${iso.slice(0, 10)}T12:00:00`);

export function shortDate(iso: string): string {
  return parse(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function longDate(iso: string): string {
  return parse(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export function monthName(month: number, style: "short" | "long" = "short"): string {
  return new Date(2000, month - 1, 1).toLocaleDateString(undefined, { month: style });
}

export function relativeTime(iso: string, now = Date.now()): string {
  const mins = Math.round((now - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const h = Math.round(mins / 60);
  if (h < 24) return `${h}h ago`;
  return `${Math.round(h / 24)}d ago`;
}

export function clockTime(hhmm: string): string {
  const [h = 0, m = 0] = hhmm.split(":").map(Number);
  return new Date(2000, 0, 1, h, m).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}
