import { Pressable } from "@/components/ui/button";
import { Control, Icon, labels } from "./ui";

/** Replays the investigation and moves between its five stations. */
export function Playbar({
  end,
  pause,
  running,
  run,
  playback,
  stage,
  live,
  select,
  follow,
  onFollow,
}) {
  return (
    <div className="playbar">
      <Control
        name={end ? "replay" : pause ? "play" : "pause"}
        label={running ? "Live" : end ? "Replay" : pause ? "Resume" : "Pause"}
        disabled={running || !run}
        action={playback}
      />
      <div className="rail">
        {labels.map((name, i) => (
          <Pressable
            key={name}
            data-rail={i}
            className={(stage === i ? "here " : "") + (live === i ? "now" : "")}
            onClick={() => select(i)}
            aria-current={stage === i ? "step" : undefined}
          >
            <i />
            {name}
          </Pressable>
        ))}
      </div>
      <Pressable
        className="follow"
        aria-pressed={follow}
        disabled={!run}
        onClick={onFollow}
      >
        <Icon name="target" />
        {follow ? "Following" : "Follow"}
      </Pressable>
    </div>
  );
}
