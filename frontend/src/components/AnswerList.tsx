import { useEffect, useRef, useState } from "react";
import { useAction } from "@/hooks/useAction";
import { api } from "@/services/api";
import type { Question, Session } from "@/types/api";
import { answerSource } from "@/utils/labels";
import { QuestionForm } from "./QuestionForm";
import { Button } from "./ui/Button";

interface AnswerListProps {
  sessionId: string;
  answered: Question[];
  onChange: (session: Session) => void;
}

/** Earlier answers, each of which can still be changed. */
export function AnswerList({ sessionId, answered, onChange }: AnswerListProps) {
  const [editing, setEditing] = useState<string | null>(null);
  const list = useRef<HTMLUListElement>(null);
  const last = useRef<string | null>(null);
  // The form that had the keyboard focus is gone, so the focus goes back to the button that opened it.
  useEffect(() => {
    if (!editing && last.current) list.current?.querySelector<HTMLElement>(`[data-question="${last.current}"]`)?.focus();
    last.current = editing;
  }, [editing]);
  const change = useAction(async (key: string, values: string[]) => {
    const session = await api.answer(sessionId, key, values);
    setEditing(null);
    onChange(session);
  });

  return (
    <ul ref={list} className="rows">
      {answered.map((question) => (
        <li key={question.key} className="py-3">
          {editing === question.key ? (
            <div className="space-y-4 py-2">
              <QuestionForm
                focus
                question={question}
                pending={change.pending}
                error={change.error}
                onAnswer={(values) => change.run(question.key, values)}
              />
              <Button variant="secondary" onClick={() => setEditing(null)}>
                Keep my answer
              </Button>
            </div>
          ) : (
            <div className="flex items-start justify-between gap-4">
              <div className="min-w-0">
                <p className="text-sm text-muted">{question.text}</p>
                <p className="font-semibold">{question.answer}</p>
                {answerSource(question.source) && (
                  <p className="text-sm text-muted">
                    {answerSource(question.source)}
                    {question.quote && <>: “{question.quote}”</>}
                  </p>
                )}
              </div>
              <Button
                variant="quiet"
                data-question={question.key}
                onClick={() => {
                  change.clear();
                  setEditing(question.key);
                }}
              >
                Change<span className="sr-only"> the answer to: {question.text}</span>
              </Button>
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
