import { type FormEvent, type ReactNode, useState } from "react";
import { Button } from "./Button";

interface ConfirmButtonProps {
  /** What the button does, such as "Delete photo". */
  label: string;
  question: string;
  confirmLabel: string;
  pending?: boolean;
  onConfirm: () => void;
  children?: ReactNode;
}

/** Asks once more, in place, before something that cannot be undone. */
export function ConfirmButton({ label, question, confirmLabel, pending, onConfirm, children }: ConfirmButtonProps) {
  const [step, setStep] = useState<"idle" | "asking" | "cancelled">("idle");
  if (step !== "asking") {
    return (
      <Button variant="danger" onClick={() => setStep("asking")} autoFocus={step === "cancelled"}>
        {label}
      </Button>
    );
  }
  const confirm = (event: FormEvent) => {
    event.preventDefault();
    onConfirm();
  };
  return (
    <form aria-label={label} onSubmit={confirm} className="space-y-3 rounded-control border border-danger p-4">
      <p className="font-semibold">{question}</p>
      {children}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" variant="danger" pending={pending}>
          {confirmLabel}
        </Button>
        {/* The question replaced the button that had the focus. A second Enter must not delete anything. */}
        <Button variant="secondary" disabled={pending} onClick={() => setStep("cancelled")} autoFocus={!children}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
