import { useEffect, useRef } from "react";
import "boopface";
import { Pressable } from "@/components/ui/button";
import { useAutoScroll } from "../investigation/autoscroll";
import { Composer, Conversation } from "../investigation/Conversation";
import { SoundToggle } from "../investigation/SoundToggle";
import { patchThread, sendQuestion, useThread } from "../investigation/thread";
import { useAskInfrastructure } from "./mutations";

const suggestions = [
  "Which devices had errors?",
  "What happened in DC-02?",
  "Is anything slow on the servers?",
];

/** A chat about the logs of every datacenter, not tied to an incident. */
export function InfrastructureChat({ id }: { id: string }) {
  const thread = useThread(id);
  const { messages, draft, asking, pending } = thread;
  const request = useAskInfrastructure();
  const scroll = useRef<HTMLDivElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const face = useRef<HTMLElement>(null);
  const busy = asking || !!pending;
  const { glide, follow } = useAutoScroll(
    scroll,
    busy || messages.some((m) => m.q === undefined && m.fresh),
  );
  useEffect(() => {
    face.current?.setAttribute("skin", "2309");
    face.current?.setAttribute("view", "3d");
    composer.current?.focus({ preventScroll: true });
  }, []);
  useEffect(() => {
    if (!messages.length) return;
    if (messages.at(-1)?.q !== undefined) glide("end");
    else follow();
  }, [messages]);
  function ask(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    void sendQuestion(id, question, "Logs", request.mutateAsync({ question }));
  }
  const empty = messages.length === 0;
  return (
    <section className="infra" aria-label="Infrastructure chat">
      <header className="infra-head">
        <boop-face
          ref={face}
          size="46"
          auto-sleep="0"
          petting="false"
          press-squeeze="false"
          antenna-drag="false"
          aria-hidden="true"
        />
        <div>
          <strong>Atlas</strong>
          <small>Logs from every datacenter</small>
        </div>
        <span className="ms-auto">
          <SoundToggle />
        </span>
      </header>
      <div className="thread" ref={scroll}>
        <div className="infra-column">
          {empty && (
            <div className="infra-start">
              <h1>Ask about the infrastructure</h1>
              <p>Name a device, a datacenter or a problem.</p>
            </div>
          )}
          <Conversation id={id} thread={thread} />
        </div>
      </div>
      <div className="composer infra-column">
        {empty && !busy && (
          <div className="suggestions">
            {suggestions.map((q) => (
              <Pressable className="question" key={q} onClick={() => ask(q)}>
                {q}
              </Pressable>
            ))}
          </div>
        )}
        <Composer
          draft={draft}
          onDraft={(text) => patchThread(id, () => ({ draft: text }))}
          onSend={() => ask(draft)}
          busy={busy}
          placeholder="Ask about the logs"
          inputRef={composer}
        >
          All logs
        </Composer>
      </div>
    </section>
  );
}
