import { useState } from "react";
import { useAction } from "@/hooks/useAction";
import { api } from "@/services/api";
import type { Explanation } from "@/types/api";
import { Button } from "./ui/Button";
import { Field, TextInput } from "./ui/Field";
import { ErrorNotice } from "./ui/Notice";

interface ExplainBoxProps {
  sessionId: string;
  /** Called when the message itself described a danger, which ends the check. */
  onStopped: () => void;
}

/** Asks the language model to explain the open question. It cannot add steps or change the result. */
export function ExplainBox({ sessionId, onStopped }: ExplainBoxProps) {
  const [message, setMessage] = useState("");
  const [reply, setReply] = useState<Explanation | null>(null);
  const ask = useAction(async () => {
    const result = await api.explain(sessionId, message);
    setReply(result);
    if (result.safety_stopped) onStopped();
  });
  return (
    <details className="border-t border-line pt-3">
      <summary className="min-h-11 py-2 font-semibold text-accent">I don't understand this question</summary>
      <form
        className="mt-2 space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          void ask.run();
        }}
      >
        <Field label="What is unclear?">
          {(control) => (
            <TextInput
              {...control}
              value={message}
              maxLength={500}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="e.g. Where do I find that light?"
            />
          )}
        </Field>
        <Button type="submit" variant="secondary" pending={ask.pending} disabled={message.trim().length < 2}>
          Ask
        </Button>
        <ErrorNotice error={ask.error} />
        <div aria-live="polite">
          {reply && !reply.safety_stopped && (
            <div className="rounded-control bg-wash p-4">
              <p>{reply.text}</p>
              <p className="mt-2 text-sm text-muted">
                {reply.method === "llm"
                  ? "Written by a language model and checked by the safety rules."
                  : "From FixIt's rules, because the language model gave no usable answer."}
              </p>
            </div>
          )}
        </div>
      </form>
    </details>
  );
}
