import { afterEach, describe, expect, it, vi } from "vitest";

const store = new Map<string, string>();
vi.stubGlobal("localStorage", {
  getItem: (k: string) => store.get(k) ?? null,
  setItem: (k: string, v: string) => void store.set(k, v),
});

const { onSoundChange, palette, play, setSoundOn, soundOn } =
  await import("./sound");

afterEach(() => store.clear());

describe("sound", () => {
  it("is on until the person turns it off, and remembers the choice", () => {
    expect(soundOn()).toBe(true);
    setSoundOn(false);
    expect(soundOn()).toBe(false);
    setSoundOn(true);
    expect(soundOn()).toBe(true);
  });

  it("tells listeners when the choice changes", () => {
    const notify = vi.fn();
    const stop = onSoundChange(notify);
    setSoundOn(false);
    stop();
    setSoundOn(true);
    expect(notify).toHaveBeenCalledTimes(1);
  });

  it("plays nothing and does not throw where there is no audio", () => {
    expect(() => play("done")).not.toThrow();
  });

  it("makes a new fault the loudest sound and a move the quietest", () => {
    const peak = (tones: { gain: number }[]) =>
      tones.reduce((sum, t) => sum + t.gain, 0);
    const levels = Object.values(palette).map(peak);
    expect(peak(palette.fault)).toBe(Math.max(...levels));
    expect(peak(palette.move)).toBe(Math.min(...levels));
  });

  it("keeps every sound short", () => {
    for (const tones of Object.values(palette)) {
      const end = Math.max(...tones.map((t) => t.at + t.length));
      expect(end).toBeLessThanOrEqual(1);
    }
  });
});
