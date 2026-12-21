import { Button, Pressable } from "@/components/ui/button";
import { Icon } from "./ui";
import { direction } from "../knowledge/direction";
import { Mixed } from "../knowledge/Mixed";

/** The next check and the questions offered above the composer. */
export function Suggestions({ nextCheck, onNextCheck, questions, ask }) {
  return (
    <div className="suggestions">
      {nextCheck && (
        <Button size="sm" className="next-check" onClick={onNextCheck}>
          <Icon name="right" size={14} />
          {nextCheck.label}
        </Button>
      )}
      {questions.map((q) => (
        <Pressable
          className="question"
          key={q}
          dir={direction(q)}
          onClick={() => ask(q)}
        >
          <Icon name="reply" size={14} />
          <span>
            <Mixed text={q} />
          </span>
        </Pressable>
      ))}
    </div>
  );
}
