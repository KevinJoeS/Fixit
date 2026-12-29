import { Check, ChevronDown, ChevronRight, LoaderCircle } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { ApiError } from "@/services/http";
import type { Question } from "@/types/api";
import { Button } from "./ui/Button";
import { ErrorNotice } from "./ui/Notice";

const NONE = "none";
/** Longer lists fold their groups, so that every group fits on the screen at once. */
const LONG_LIST = 12;
const ROW =
  "flex min-h-13 w-full items-center gap-3 rounded-control border border-edge bg-surface px-4 py-3 text-left hover:border-accent hover:bg-wash disabled:opacity-60";

interface QuestionFormProps {
  question: Question;
  pending: boolean;
  error: ApiError | null;
  onAnswer: (values: string[]) => void;
  /** Moves the keyboard here when a new question replaces the last one. */
  focus?: boolean;
}

type Option = Question["options"][number];

/** Neighbours with the same group belong together. Options without a group stand on their own. */
export function groupOptions(options: Option[]): { name: string | null; options: Option[] }[] {
  const groups: { name: string | null; options: Option[] }[] = [];
  for (const option of options) {
    const name = option.group ?? null;
    const last = groups.at(-1);
    if (last?.name === name) last.options.push(option);
    else groups.push({ name, options: [option] });
  }
  return groups;
}

/** Ticking "none" clears the rest, and ticking anything else clears "none". */
export function toggle(chosen: string[], value: string): string[] {
  if (chosen.includes(value)) return chosen.filter((item) => item !== value);
  if (value === NONE) return [NONE];
  return [...chosen.filter((item) => item !== NONE), value];
}

export function QuestionForm({ question, pending, error, onAnswer, focus = false }: QuestionFormProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  const id = useId();
  const [chosen, setChosen] = useState<string[]>(question.values);
  const [sent, setSent] = useState<string | null>(null);

  useEffect(() => {
    if (focus) heading.current?.focus();
  }, [focus]);

  const optionGroups = groupOptions(question.options);
  const answers = (options: Option[]) => (
    <ul className={optionGroups.length > 1 ? "grid gap-2 sm:grid-cols-2" : "space-y-2"}>
      {options.map((option) => {
        const current = question.values.includes(option.value);
        const waiting = pending && sent === option.value;
        return (
          <li key={option.value}>
            <button
              type="button"
              disabled={pending}
              onClick={() => {
                setSent(option.value);
                onAnswer([option.value]);
              }}
              className={`${ROW} ${current ? "border-accent bg-accent-soft" : ""}`}
            >
              <span className="flex-1">
                {option.label}
                {current && <span className="ml-2 text-sm text-muted">Your answer now</span>}
              </span>
              {waiting ? (
                <LoaderCircle aria-hidden className="size-5 animate-spin text-accent" />
              ) : (
                <ChevronRight aria-hidden className="size-5 text-muted" />
              )}
            </button>
          </li>
        );
      })}
    </ul>
  );

  return (
    <div>
      <h2 ref={heading} id={id} tabIndex={-1} className="text-2xl font-bold outline-none sm:text-[1.75rem]">
        {question.text}
      </h2>
      {question.help && <p className="mt-2 text-lg">{question.help}</p>}
      {question.reason && <p className="mt-2 text-muted">{question.reason}</p>}
      <div className="mt-6 space-y-6">
        {question.kind === "single" ? (
          <div role="group" aria-labelledby={id}>
            {optionGroups.map((group, index) =>
              group.name === null ? (
                <div key={`own-${index}`} className={index > 0 ? "mt-5" : optionGroups.length > 1 ? "mb-5" : ""}>
                  {answers(group.options)}
                </div>
              ) : (
                <details
                  key={group.name}
                  open={
                    question.options.length <= LONG_LIST ||
                    group.options.some((option) => question.values.includes(option.value))
                  }
                  className="group border-t border-line last:border-b"
                >
                  <summary className="flex min-h-13 list-none items-center justify-between gap-3 py-3 text-lg font-bold hover:text-accent [&::-webkit-details-marker]:hidden">
                    {group.name}
                    <ChevronDown
                      aria-hidden
                      className="size-5 shrink-0 text-muted transition-transform group-open:rotate-180"
                    />
                  </summary>
                  <div className="pb-5">{answers(group.options)}</div>
                </details>
              ),
            )}
          </div>
        ) : (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (chosen.length) onAnswer(chosen);
            }}
          >
            <fieldset aria-labelledby={id} disabled={pending}>
              <ul className="space-y-2">
                {question.options.map((option) => (
                  <li key={option.value}>
                    <label
                      className={`${ROW} has-checked:border-accent has-checked:bg-accent-soft has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent ${option.value === NONE ? "mt-5 font-semibold" : ""}`}
                    >
                      <input
                        type="checkbox"
                        checked={chosen.includes(option.value)}
                        onChange={() => setChosen(toggle(chosen, option.value))}
                        className="size-5 shrink-0 accent-accent outline-none"
                      />
                      {option.label}
                    </label>
                  </li>
                ))}
              </ul>
            </fieldset>
            <Button type="submit" pending={pending} disabled={!chosen.length} className="mt-5">
              <Check aria-hidden className="size-4" />
              Continue
            </Button>
          </form>
        )}
        <ErrorNotice error={error} />
      </div>
    </div>
  );
}
