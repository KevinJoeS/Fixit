import type { Results, Step } from "@/types/api";
import { FAULT_STATUS } from "@/utils/labels";
import { StatusMark } from "./StatusMark";

export function Bullets({ items }: { items: string[] }) {
  return (
    <ul className="max-w-3xl list-disc space-y-1.5 pl-5">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

function StepList({ title, steps }: { title: string; steps: Step[] }) {
  if (!steps.length) return null;
  return (
    <div>
      <h3 className="pb-2 font-bold">{title}</h3>
      <ol className="list-decimal space-y-2 pl-6">
        {steps.map((step) => (
          <li key={step.text}>
            {step.text}
            {step.fault && <span className="block text-sm text-muted">For: {step.fault}</span>}
          </li>
        ))}
      </ol>
    </div>
  );
}

/** Safe steps for the user, apart from the work that belongs to a professional. */
export function NextSteps({ steps }: { steps: Results["steps"] }) {
  return (
    <div className="max-w-3xl space-y-6">
      <StepList title="You can do this yourself" steps={steps.filter((step) => step.who === "you")} />
      <StepList title="Leave this to a technician" steps={steps.filter((step) => step.who === "technician")} />
    </div>
  );
}

export function StatusKey() {
  return (
    <details className="mt-4">
      <summary className="min-h-11 py-2 font-semibold text-accent">What the statuses mean</summary>
      <dl className="grid gap-x-6 gap-y-2 pt-2 sm:grid-cols-[16rem_1fr]">
        {(Object.keys(FAULT_STATUS) as (keyof typeof FAULT_STATUS)[]).map((status) => (
          <div key={status} className="contents">
            <dt>
              <StatusMark status={status} />
            </dt>
            <dd className="mb-2 sm:mb-0">{FAULT_STATUS[status].meaning}</dd>
          </div>
        ))}
      </dl>
      <p className="pt-3 text-sm text-muted">
        FixIt gives no percentages, because nobody has measured how often each fault occurs.
      </p>
    </details>
  );
}
