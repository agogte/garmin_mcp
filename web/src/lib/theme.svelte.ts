export type Theme = "light" | "dark";

const KEY = "garmin-dashboard:theme";
const system = matchMedia("(prefers-color-scheme: dark)");
const systemTheme = (): Theme => (system.matches ? "dark" : "light");

function stored(): Theme | null {
  try {
    const v = localStorage.getItem(KEY);
    return v === "light" || v === "dark" ? v : null;
  } catch {
    return null;
  }
}

let choice = stored();
export const theme = $state<{ current: Theme }>({ current: choice ?? systemTheme() });

function apply(): void {
  theme.current = choice ?? systemTheme();
  if (choice) document.documentElement.dataset.theme = choice;
  else delete document.documentElement.dataset.theme;
}

/** Switch theme. Picking the one the system already uses goes back to following the system. */
export function toggleTheme(): void {
  const next: Theme = theme.current === "dark" ? "light" : "dark";
  choice = next === systemTheme() ? null : next;
  try {
    if (choice) localStorage.setItem(KEY, choice);
    else localStorage.removeItem(KEY);
  } catch {
    // Private mode: the choice just won't persist.
  }
  apply();
}

system.addEventListener("change", apply);
apply();
