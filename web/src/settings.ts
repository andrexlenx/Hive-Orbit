// What each person chooses for their own browser. The language is in i18n/index.ts.

const ANIMATIONS_KEY = "hive-orbit.animations";

/** The saved choice, or what the system of the person asks for. */
export function initialAnimations(): boolean {
  const saved = localStorage.getItem(ANIMATIONS_KEY);
  return saved ? saved === "on" : !matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function saveAnimations(on: boolean): void {
  localStorage.setItem(ANIMATIONS_KEY, on ? "on" : "off");
}
