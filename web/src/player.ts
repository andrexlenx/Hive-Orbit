// Plays the sounds of web/src/sound with Web Audio. What to play is decided in soundscape.ts.

import type { SoundSettings } from "./settings.ts";
import { LAYERS, LOOPS, MARGIN, SHOTS, layerGain, loudness, type Layer, type Loop, type Shot } from "./sounds.ts";
import type { Output } from "./soundscape.ts";

const FILES = import.meta.glob<string>("./sound/*.mp3", { query: "?url", import: "default", eager: true });

const MOST_VOICES = 14; // of the sounds that do not repeat, all together
const LOOP_FADE = 0.12; // seconds, as time constants: how fast each thing follows its new gain
const MUSIC_FADE = 2.5;
const PAUSE_FADE = 0.4;
const LET_GO = 4; // seconds of silence after which a loop is stopped
const PAUSED_MUSIC = 0.4; // how much of the music is left in pause
const OPENING = 4; // seconds of "start" before the music comes in
const LONG_LAYER_RATE = 24_000; // Hz: the long layers have nothing above 12 kHz, and take half the memory

interface Voice { source: AudioBufferSourceNode; gain: GainNode }
interface RunningLoop extends Voice { side: StereoPannerNode; silentSince: number | null }
interface Song { start: number; out: GainNode; layers: Map<Layer, Voice | null> } // null while it loads

export class Player implements Output {
  private settings: SoundSettings;
  private context: AudioContext | null = null; // browsers allow it only after a click or a key
  private musicBus!: GainNode;
  private effectsBus!: GainNode;
  private readonly buffers = new Map<string, Promise<AudioBuffer | null>>();
  private readonly ready = new Map<string, AudioBuffer>();
  private readonly loops = new Map<Loop, RunningLoop>();
  private song: Song | null = null;
  private notBefore = 0; // when the music may start
  private voices = 0;

  constructor(settings: SoundSettings) {
    this.settings = settings;
    for (const event of ["pointerdown", "pointerup", "keydown", "visibilitychange"]) document.addEventListener(event, () => this.wake(), true);
  }

  configure(settings: SoundSettings): void {
    this.settings = settings;
    this.wake();
    if (!this.context) return;
    this.musicBus.gain.setTargetAtTime(loudness(settings.music), this.context.currentTime, 0.05);
    this.effectsBus.gain.setTargetAtTime(loudness(settings.effects), this.context.currentTime, 0.05);
  }

  /** Sound stands still while it is off, or while the person looks at another tab. */
  private wake(): void {
    if (!this.settings.on || document.hidden) {
      void this.context?.suspend();
      return;
    }
    if (!this.context) {
      if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return;
      const context = this.context = new AudioContext();
      // many sounds at once stay below the limit
      const limiter = new DynamicsCompressorNode(context, { threshold: -4, knee: 3, ratio: 12, attack: 0.003, release: 0.2 });
      limiter.connect(context.destination);
      this.musicBus = new GainNode(context, { gain: loudness(this.settings.music) });
      this.effectsBus = new GainNode(context, { gain: loudness(this.settings.effects) });
      this.musicBus.connect(limiter);
      this.effectsBus.connect(limiter);
      for (const name of SHOTS) void this.load(name);
    }
    if (this.context.state !== "running") void this.context.resume();
  }

  /** The sound of a file, once: null if it cannot be read. */
  private load(name: string, rate?: number): Promise<AudioBuffer | null> {
    let buffer = this.buffers.get(name);
    if (!buffer) {
      buffer = (async () => {
        const answer = await fetch(FILES[`./sound/${name}.mp3`]!), data = await answer.arrayBuffer();
        const decoded = await (rate ? new OfflineAudioContext(2, 1, rate) : this.context!).decodeAudioData(data);
        this.ready.set(name, decoded);
        return decoded;
      })().catch((problem: unknown) => {
        console.warn(`The sound ${name} cannot be played.`, problem);
        return null;
      });
      this.buffers.set(name, buffer);
    }
    return buffer;
  }

  private get audible(): boolean { return this.context?.state === "running"; }

  /** Play a sound once. What is not loaded yet is left out: later, it would be out of place. */
  play(name: Shot, gain = 1, side = 0): void {
    const buffer = this.ready.get(name);
    if (!buffer || !this.context || !this.audible || this.voices >= MOST_VOICES || this.settings.effects === 0) return;
    const source = new AudioBufferSourceNode(this.context, { buffer });
    source.connect(new GainNode(this.context, { gain })).connect(new StereoPannerNode(this.context, { pan: side })).connect(this.effectsBus);
    this.voices++;
    source.onended = () => { this.voices--; };
    source.start();
  }

  /** The first notes of the music: the rest follows. */
  opening(): void {
    this.play("start");
    if (this.context && this.audible) this.notBefore = this.context.currentTime + OPENING;
  }

  loop(name: Loop, gain: number, side: number, pace: number): void {
    const { context } = this;
    if (!context || !this.audible) return;
    const running = this.loops.get(name), now = context.currentTime;
    if (!running) {
      if (gain < 0.01) return;
      const buffer = this.ready.get(name);
      if (!buffer) { void this.load(name); return; }
      const panner = new StereoPannerNode(context, { pan: side });
      const voice = this.repeat(buffer, LOOPS[name], panner);
      panner.connect(this.effectsBus);
      voice.source.playbackRate.value = pace;
      voice.source.start(now, MARGIN + Math.random() * LOOPS[name]);
      voice.gain.gain.setTargetAtTime(gain, now, LOOP_FADE);
      this.loops.set(name, { ...voice, side: panner, silentSince: null });
      return;
    }
    running.gain.gain.setTargetAtTime(gain, now, LOOP_FADE);
    if (gain >= 0.01) {
      running.silentSince = null;
      running.side.pan.setTargetAtTime(side, now, LOOP_FADE);
      running.source.playbackRate.setTargetAtTime(pace, now, LOOP_FADE);
    } else if (now - (running.silentSince ??= now) > LET_GO) {
      running.source.stop();
      this.loops.delete(name);
    }
  }

  private repeat(buffer: AudioBuffer, seconds: number, out: AudioNode): Voice {
    const source = new AudioBufferSourceNode(this.context!, { buffer, loop: true, loopStart: MARGIN, loopEnd: MARGIN + seconds });
    const gain = new GainNode(this.context!, { gain: 0 });
    source.connect(gain).connect(out);
    return { source, gain };
  }

  /** The music of a swarm that has grown so far. It starts with the calm layer; the others join in step. */
  music(growth: number, paused: boolean): void {
    const { context } = this;
    if (!context || !this.audible || (!this.song && this.settings.music === 0)) return;
    const now = context.currentTime;
    if (!this.song) {
      const out = new GainNode(context, { gain: 1 });
      out.connect(this.musicBus);
      this.song = { start: -1, out, layers: new Map() };
    }
    const song = this.song;
    song.out.gain.setTargetAtTime(paused ? PAUSED_MUSIC : 1, now, PAUSE_FADE);
    LAYERS.forEach((layer, k) => {
      const playing = song.layers.get(layer);
      if (playing) playing.gain.gain.setTargetAtTime(layerGain(layer, growth), now, MUSIC_FADE);
      else if (playing === undefined && growth >= (LAYERS[k - 1]?.from ?? -1)) void this.join(song, layer); // when the one before it comes in
    });
  }

  private async join(song: Song, layer: Layer): Promise<void> {
    song.layers.set(layer, null);
    if (layer !== LAYERS[0]) await this.load(LAYERS[0].name, LONG_LAYER_RATE); // the calm layer sets the time
    const buffer = await this.load(layer.name, layer.seconds > 60 ? LONG_LAYER_RATE : undefined);
    if (!buffer || !this.context || this.song !== song) return;
    const soon = this.context.currentTime + 0.05;
    if (song.start < 0) song.start = Math.max(soon, this.notBefore);
    const voice = this.repeat(buffer, layer.seconds, song.out), at = Math.max(soon, song.start);
    voice.source.start(at, MARGIN + ((at - song.start) % layer.seconds));
    song.layers.set(layer, voice); // still silent: the next call to `music` brings it in
  }

  /** The simulation is over: everything but the interface fades away. */
  silence(): void {
    const { song, context } = this;
    for (const name of this.loops.keys()) this.loop(name, 0, 0, 1);
    this.song = null;
    if (!song || !context) return;
    song.out.gain.cancelScheduledValues(context.currentTime);
    song.out.gain.setTargetAtTime(0, context.currentTime, 0.5);
    for (const voice of song.layers.values()) voice?.source.stop(context.currentTime + 4);
  }
}
