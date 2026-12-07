export type Unit = "mi" | "km";

const KEY = "garmin-dashboard:unit";
export const METERS: Record<Unit, number> = { mi: 1609.344, km: 1000 };

function stored(): Unit | null {
  try {
    const v = localStorage.getItem(KEY);
    return v === "mi" || v === "km" ? v : null;
  } catch {
    return null;
  }
}

export const units = $state<{ unit: Unit; chosen: boolean }>({ unit: stored() ?? "km", chosen: stored() !== null });

export function setUnit(unit: Unit): void {
  units.unit = unit;
  units.chosen = true;
  try {
    localStorage.setItem(KEY, unit);
  } catch {
    // Private mode: the choice just won't persist.
  }
}

/** Follow Garmin's unit setting until the viewer picks one. */
export function adoptGarminUnits(system: string | null): void {
  if (!units.chosen && system) units.unit = system === "metric" ? "km" : "mi";
}
