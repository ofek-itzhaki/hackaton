import { Button, Pressable } from "@/components/ui/button";
import { Icon } from "./ui";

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
        <Pressable className="question" key={q} onClick={() => ask(q)}>
          <Icon name="reply" size={14} />
          {q}
        </Pressable>
      ))}
    </div>
  );
}
