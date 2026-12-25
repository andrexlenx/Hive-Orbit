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

const SOUND_KEY = "hive-orbit.sound";

/** Volumes go from 0 to 100. */
export interface SoundSettings { on: boolean; music: number; effects: number }
const FIRST_SOUND: SoundSettings = { on: true, music: 55, effects: 75 };

export function initialSound(): SoundSettings {
  try {
    const saved = JSON.parse(localStorage.getItem(SOUND_KEY) ?? "null") as Partial<SoundSettings> | null;
    const volume = (x: unknown, otherwise: number) => (typeof x === "number" && x >= 0 && x <= 100 ? x : otherwise);
    return { on: saved?.on !== false, music: volume(saved?.music, FIRST_SOUND.music), effects: volume(saved?.effects, FIRST_SOUND.effects) };
  } catch {
    return FIRST_SOUND;
  }
}

export function saveSound(s: SoundSettings): void {
  localStorage.setItem(SOUND_KEY, JSON.stringify(s));
}
