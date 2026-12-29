import { useState } from "react";
import { useAction } from "@/hooks/useAction";
import { api } from "@/services/api";
import type { Alert } from "@/types/api";
import { Button } from "./ui/Button";
import { Choices } from "./ui/Field";
import { ErrorNotice } from "./ui/Notice";

type Reason = "inspected" | "mistake";

/** Closing a safety alert always needs a reason, and never happens with one click. */
export function AlertActions({ alert, onResolved }: { alert: Alert; onResolved: () => void }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<Reason | "">("");
  const resolve = useAction(async () => {
    if (!reason) return;
    await api.resolveAlert(alert.id, reason);
    onResolved();
  });
  if (!open) {
    return (
      <Button variant="secondary" onClick={() => setOpen(true)}>
        This alert no longer applies
      </Button>
    );
  }
  return (
    <form
      className="space-y-4 rounded-control border border-line bg-surface p-4"
      onSubmit={(event) => {
        event.preventDefault();
        void resolve.run();
      }}
    >
      <Choices<Reason | "">
        legend="Why does it no longer apply?"
        value={reason}
        options={[
          { value: "inspected", label: "A professional checked the device and says it is safe" },
          { value: "mistake", label: "I reported it by mistake" },
        ]}
        onChange={setReason}
      />
      <ErrorNotice error={resolve.error} />
      <div className="flex flex-wrap gap-3">
        <Button type="submit" pending={resolve.pending} disabled={!reason}>
          Close the alert
        </Button>
        <Button variant="secondary" onClick={() => setOpen(false)}>
          Keep it open
        </Button>
      </div>
    </form>
  );
}
