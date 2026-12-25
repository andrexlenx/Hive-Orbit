// Three islands above every view: what runs, the views, the time.

import { useRef, useState } from "react";
import { useI18n } from "../i18n/index.ts";
import logo from "../logo.svg";
import type { Command } from "../protocol.ts";
import type { SoundSettings } from "../settings.ts";
import { Choice, LanguageMenu, useDismiss } from "./controls.tsx";
import { GearIcon } from "./icons.tsx";

export type View = "map" | "statistics" | "ring";
const VIEWS: View[] = ["map", "statistics", "ring"];

export function TopBar({ name, view, tick, paused, speed, speeds, animations, sound, onView, onAnimations, onSound, send, onLanguage }: {
  name: string; view: View; tick: number; paused: boolean; speed: number; speeds: number[];
  animations: boolean; onAnimations: (on: boolean) => void; sound: SoundSettings; onSound: (s: SoundSettings) => void; onView: (v: View) => void; send: (c: Command) => void; onLanguage: (locale: string) => void;
}) {
  const { t, number, percent } = useI18n();
  const [menu, setMenu] = useState(false), gear = useRef<HTMLDivElement>(null);
  useDismiss(menu, gear, () => setMenu(false));
  return (
    <header className="bar">
      <div className="island name" title={name}><img src={logo} alt={t.title} width="34" height="34" /><h1>{name}</h1></div>
      <nav className="island" aria-label={t.views}>
        {VIEWS.map((v) => <button key={v} aria-current={v === view ? "page" : undefined} onClick={() => onView(v)}>{t[v]}</button>)}
      </nav>
      <div className="island time">
        <span className="muted">{t.tick} <b>{number(tick)}</b></span>
        <button className="pause" data-sound="none" onClick={() => send({ command: "pause", value: !paused })}>{paused ? t.resume : t.pause}</button>
        <Choice label={t.speed} value={speed} onChange={(value) => send({ command: "speed", value })}
          options={speeds.map((v) => ({ value: v, label: `${number(v, Number.isInteger(v) ? 0 : 1)}×` }))} />
        <div ref={gear} className="gear">
          <button className="quiet" aria-label={t.menu} title={t.menu} aria-expanded={menu} onClick={() => setMenu(!menu)}><GearIcon /></button>
          {menu && (
            <div className="popup">
              <LanguageMenu onChange={onLanguage} />
              <label className="switch">
                {t.animations}
                <input type="checkbox" role="switch" checked={animations} onChange={(e) => onAnimations(e.target.checked)} />
              </label>
              <label className="switch">
                {t.sound}
                <input type="checkbox" role="switch" checked={sound.on} onChange={(e) => onSound({ ...sound, on: e.target.checked })} />
              </label>
              {(["music", "effects"] as const).map((k) => (
                <label key={k} className="volume">
                  {t[k]}<span>{percent(sound[k] / 100)}</span>
                  <input type="range" min="0" max="100" step="5" disabled={!sound.on} value={sound[k]} onChange={(e) => onSound({ ...sound, [k]: Number(e.target.value) })} />
                </label>
              ))}
              <button className="quiet" data-sound="none" onClick={() => send({ command: "exit" })}>{t.exit}</button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
