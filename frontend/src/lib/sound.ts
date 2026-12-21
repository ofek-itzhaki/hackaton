// Short interface sounds, synthesized with Web Audio so no audio file ships.
// The palette follows the categories of bencho.dev/sounds: selection, actions,
// feedback and notifications.

export type Sound =
  /** A panel or tool opens. */
  | "tick"
  /** A question leaves for Atlas. */
  | "send"
  /** Atlas starts writing an answer. */
  | "reply"
  /** A new alert joins the incident. */
  | "alert"
  /** An investigation finished and its report is ready. */
  | "done"
  /** A question or an investigation failed. */
  | "fail"
  /** A new fault comes in. The loudest sound, so it is noticed. */
  | "fault"
  /** Atlas moves to another place on the map. Barely there. */
  | "move";

type Tone = {
  freq: number;
  /** Where the pitch glides to, if it moves. */
  to?: number;
  wave: OscillatorType;
  /** Start after the sound begins, in seconds. */
  at: number;
  length: number;
  gain: number;
};

const tone = (
  freq: number,
  at: number,
  length: number,
  gain: number,
  wave: OscillatorType = "sine",
  to?: number,
): Tone => ({ freq, at, length, gain, wave, to });

export const palette: Record<Sound, Tone[]> = {
  tick: [tone(1800, 0, 0.05, 0.25, "triangle")],
  send: [tone(660, 0, 0.14, 0.35, "sine", 990)],
  // A bright, glassy tick around 2.3 kHz with a softer octave under it.
  reply: [tone(2300, 0, 0.12, 0.25, "triangle"), tone(1150, 0, 0.2, 0.2)],
  alert: [tone(880, 0, 0.2, 0.4), tone(1320, 0.2, 0.3, 0.4)],
  done: [
    tone(1047, 0, 0.5, 0.3),
    tone(1319, 0.1, 0.5, 0.3),
    tone(1568, 0.2, 0.8, 0.3),
  ],
  fail: [
    tone(440, 0, 0.22, 0.35, "triangle"),
    tone(330, 0.22, 0.34, 0.35, "triangle"),
  ],
  // Two rising-falling pairs, like a pager, with a sine to round them out.
  fault: [
    tone(880, 0, 0.16, 0.45, "triangle"),
    tone(880, 0, 0.16, 0.2),
    tone(660, 0.17, 0.16, 0.45, "triangle"),
    tone(660, 0.17, 0.16, 0.2),
    tone(880, 0.4, 0.16, 0.45, "triangle"),
    tone(880, 0.4, 0.16, 0.2),
    tone(660, 0.57, 0.26, 0.45, "triangle"),
    tone(660, 0.57, 0.26, 0.2),
  ],
  move: [tone(320, 0, 0.18, 0.07, "sine", 540)],
};

// A burst of alerts from one fault sounds once, not a hundred times.
const spacing: Partial<Record<Sound, number>> = {
  alert: 2000,
  fault: 1500,
  move: 150,
  tick: 60,
};
const last = new Map<Sound, number>();

const KEY = "relay.sound";
const listeners = new Set<() => void>();
let context: AudioContext | null = null;

function storage(): Storage | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    // Storage can be blocked by the browser's privacy settings.
    return null;
  }
}

export const soundOn = () => storage()?.getItem(KEY) !== "off";

export function setSoundOn(on: boolean) {
  storage()?.setItem(KEY, on ? "on" : "off");
  for (const notify of listeners) notify();
  if (on) play("tick");
}

export function onSoundChange(notify: () => void) {
  listeners.add(notify);
  return () => void listeners.delete(notify);
}

function audio(): AudioContext | null {
  if (typeof window === "undefined" || !("AudioContext" in window)) return null;
  context ??= new AudioContext();
  // Browsers keep audio suspended until the person interacts with the page.
  if (context.state === "suspended") void context.resume();
  return context;
}

// Wake audio on the first interaction, so the first sound is not lost while
// the browser resumes it.
if (typeof window !== "undefined") {
  const unlock = () => {
    audio();
    window.removeEventListener("pointerdown", unlock);
    window.removeEventListener("keydown", unlock);
  };
  window.addEventListener("pointerdown", unlock);
  window.addEventListener("keydown", unlock);
}

/** Plays a sound unless the person turned sounds off. Never throws. */
export function play(sound: Sound) {
  if (!soundOn()) return;
  const ctx = audio();
  if (!ctx || ctx.state !== "running") return;
  const now = performance.now();
  if (now - (last.get(sound) ?? -Infinity) < (spacing[sound] ?? 0)) return;
  last.set(sound, now);
  const start = ctx.currentTime + 0.005;
  for (const t of palette[sound]) {
    const osc = ctx.createOscillator();
    const env = ctx.createGain();
    const begin = start + t.at;
    const end = begin + t.length;
    osc.type = t.wave;
    osc.frequency.setValueAtTime(t.freq, begin);
    if (t.to) osc.frequency.exponentialRampToValueAtTime(t.to, end);
    env.gain.setValueAtTime(0.0001, begin);
    env.gain.exponentialRampToValueAtTime(t.gain, begin + 0.008);
    env.gain.exponentialRampToValueAtTime(0.0001, end);
    osc.connect(env).connect(ctx.destination);
    osc.start(begin);
    osc.stop(end + 0.02);
  }
}
