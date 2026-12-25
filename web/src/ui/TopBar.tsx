// Three islands above every view: what runs, the views, the time.

import { useRef, useState } from "react";
import { useI18n } from "../i18n/index.ts";
import logo from "../logo.svg";
import { SESSION_FILE } from "../files.ts";
import type { Command } from "../protocol.ts";
import type { SoundSettings } from "../settings.ts";
import { Choice, FileButton, LanguageMenu, Switch, useDismiss } from "./controls.tsx";
import { GearIcon } from "./icons.tsx";
import { LossDialog } from "./LossDialog.tsx";

export type View = "map" | "statistics" | "ring";
const VIEWS: View[] = ["map", "statistics", "ring"];

export function TopBar({ name, view, tick, paused, speed, speeds, animations, sound, onView, onAnimations, onSound, send, onLanguage, onSave, onLoad }: {
  name: string; view: View; tick: number; paused: boolean; speed: number; speeds: number[];
  animations: boolean; onAnimations: (on: boolean) => void; sound: SoundSettings; onSound: (s: SoundSettings) => void; onView: (v: View) => void; send: (c: Command) => void; onLanguage: (locale: string) => void;
  onSave: () => void; onLoad: (file: File) => void;
}) {
  const { t, number, percent } = useI18n();
  const [menu, setMenu] = useState(false), gear = useRef<HTMLDivElement>(null);
  /** What would end the simulation, until the person confirms: the exit, or a file to load. */
  const [ending, setEnding] = useState<"exit" | File | null>(null);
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
                <Switch checked={animations} onChange={onAnimations} />
              </label>
              <label className="switch">
                {t.sound}
                <Switch checked={sound.on} onChange={(on) => onSound({ ...sound, on })} />
              </label>
              {(["music", "effects"] as const).map((k) => (
                <label key={k} className="volume">
                  {t[k]}<span>{percent(sound[k] / 100)}</span>
                  <input type="range" min="0" max="100" step="5" disabled={!sound.on} value={sound[k]} onChange={(e) => onSound({ ...sound, [k]: Number(e.target.value) })} />
                </label>
              ))}
              <hr />
              <button className="quiet" onClick={() => { onSave(); setMenu(false); }}>{t.saveSimulation}</button>
              <FileButton className="quiet" accept={SESSION_FILE} onFile={(f) => { setEnding(f); setMenu(false); }}>{t.loadSimulation}</FileButton>
              <button className="quiet" onClick={() => { setEnding("exit"); setMenu(false); }}>{t.exit}</button>
            </div>
          )}
        </div>
      </div>
      {ending && (
        <LossDialog title={ending === "exit" ? t.exitTitle : t.loadTitle(ending.name)} action={ending === "exit" ? t.exit : t.loadConfirm} silent={ending === "exit"} onCancel={() => setEnding(null)}
          onConfirm={() => { setEnding(null); if (ending === "exit") send({ command: "exit" }); else onLoad(ending); }} />
      )}
    </header>
  );
}
