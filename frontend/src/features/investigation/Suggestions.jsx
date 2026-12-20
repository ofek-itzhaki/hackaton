import { Button } from "@/components/ui/button";
import { Icon } from "./ui";

/** The next check and the questions offered above the composer. */
export function Suggestions({ nextCheck, onNextCheck, questions, ask }) {
  return (
    <div className="suggestions">
      {nextCheck && (
        <Button
          variant="primary"
          size="sm"
          className="next-check"
          icon={<Icon name="right" size={14} />}
          onClick={onNextCheck}
        >
          {nextCheck.label}
        </Button>
      )}
      {questions.map((q) => (
        <button className="question" key={q} onClick={() => ask(q)}>
          <Icon name="reply" size={14} />
          {q}
        </button>
      ))}
    </div>
  );
}
