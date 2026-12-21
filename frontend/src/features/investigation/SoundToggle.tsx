import { useSyncExternalStore } from "react";
import { Volume2, VolumeX } from "lucide-react";
import { Button } from "@/components/ui/button";
import { onSoundChange, setSoundOn, soundOn } from "@/lib/sound";

/** Turns the sounds of Atlas on or off for this browser. */
export function SoundToggle() {
  const on = useSyncExternalStore(onSoundChange, soundOn, () => true);
  return (
    <Button
      variant="ghost"
      size="icon-sm"
      aria-label="Sounds"
      aria-pressed={on}
      title={on ? "Turn sounds off" : "Turn sounds on"}
      onClick={() => setSoundOn(!on)}
    >
      {on ? <Volume2 aria-hidden="true" /> : <VolumeX aria-hidden="true" />}
    </Button>
  );
}
