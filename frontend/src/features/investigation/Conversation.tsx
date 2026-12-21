import { useState, type ReactNode, type Ref } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { MessageActions } from "@/components/blocks/message-actions";
import { ToolCallCard } from "@/components/blocks/tool";
import type { Schema } from "@/lib/api";
import { ReplyProgress } from "./activity";
import { LogLines } from "./LogLines";
import { TypedAnswer } from "./TypedAnswer";
import { deliver, settle, type Thread } from "./thread";
import { direction } from "../knowledge/direction";
import { Mixed } from "../knowledge/Mixed";

function Sources({
  sources,
  onOpen,
}: {
  sources: Schema["Evidence"][];
  onOpen?: () => void;
}) {
  const logs = sources.find((s) => s.title === "Logs");
  const others = sources.filter((s) => s !== logs);
  const count = others.length === 1 ? "1 source" : others.length + " sources";
  return (
    <>
      {logs && (
        <LogLines entries={logs.result.entries as Schema["LogEntry"][]} />
      )}
      {others.length > 0 && onOpen && (
        <p className="chat-links">
          <Button variant="link" className="mention" onClick={onOpen}>
            {count}
          </Button>
        </p>
      )}
      {others.length > 0 && !onOpen && (
        <details className="answer-sources">
          <summary>{count}</summary>
          {others.map((source, i) => (
            <div className="check" key={source.title + i}>
              <ToolCallCard
                name={source.title}
                result={source.result}
                status="success"
                defaultOpen
              />
            </div>
          ))}
        </details>
      )}
    </>
  );
}

/** The questions and answers of one chat. */
export function Conversation({
  id,
  thread: { messages, asking, pending },
  after,
  onSources,
}: {
  id: string;
  thread: Thread;
  /** Anything that belongs right below the answer at this position. */
  after?: (index: number) => ReactNode;
  /** Where the sources are listed. Without it they open under the answer. */
  onSources?: () => void;
}) {
  // What was already said when the chat opened does not enter again.
  const [before] = useState(messages.length);
  return (
    <section className="history" aria-label="Conversation" aria-live="polite">
      {messages.map((m, i) =>
        m.q !== undefined ? (
          <div className="bubble" key={i} data-still={i < before || undefined}>
            <div dir={direction(m.q)}>
              <Mixed text={m.q} />
            </div>
          </div>
        ) : (
          <div key={i} data-still={i < before || undefined}>
            <article>
              <TypedAnswer
                text={m.ans}
                animate={Boolean(m.fresh)}
                onDone={() => settle(id, i)}
              />
              {!m.fresh && (
                <>
                  <Sources sources={m.sources} onOpen={onSources} />
                  <MessageActions text={m.ans} actions={["copy", "feedback"]} />
                </>
              )}
            </article>
            {after?.(i)}
          </div>
        ),
      )}
      {asking && <p role="status">Thinking…</p>}
      {pending && (
        <ReplyProgress answer={pending} onReady={() => deliver(id)} />
      )}
    </section>
  );
}

export function Composer({
  draft,
  onDraft,
  onSend,
  busy,
  placeholder,
  onFocus,
  inputRef,
  children,
}: {
  draft: string;
  onDraft: (text: string) => void;
  onSend: () => void;
  busy: boolean;
  placeholder: string;
  onFocus?: () => void;
  inputRef?: Ref<HTMLTextAreaElement>;
  /** What the question is about, next to the send button. */
  children?: ReactNode;
}) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSend();
      }}
    >
      <Textarea
        bare
        ref={inputRef}
        dir="auto"
        maxLength={2000}
        rows={2}
        value={draft}
        onFocus={onFocus}
        onChange={(e) => onDraft(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            onSend();
          }
        }}
        aria-label="Ask Atlas"
        placeholder={placeholder}
      />
      <div className="actions">
        <span className="context">{children}</span>
        <span className="spacer" />
        <Button
          type="submit"
          size="icon-sm"
          className="send rounded-full disabled:bg-subtle disabled:text-muted-foreground disabled:opacity-100"
          aria-label="Send"
          disabled={!draft.trim() || busy}
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M12 19V5m-6 6 6-6 6 6" />
          </svg>
        </Button>
      </div>
    </form>
  );
}
