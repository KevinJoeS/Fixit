import { useState } from "react";
import { useAction } from "@/hooks/useAction";
import { api } from "@/services/api";
import type { Device, UsageEvent } from "@/types/api";
import { formatDate, plural, today } from "@/utils/format";
import { USAGE_EVENT } from "@/utils/labels";
import { Button } from "./ui/Button";
import { Choices, Field, TextInput } from "./ui/Field";
import { ErrorNotice } from "./ui/Notice";

const LABELS: Record<UsageEvent, string> = {
  repaired: "It was repaired",
  in_use: "It is still in use",
  replaced: "I replaced it",
  recycled: "I recycled it",
};

/** What can happen next, given what is already on record. */
export function nextEvents(history: { event: UsageEvent }[]): UsageEvent[] {
  const last = history.at(-1)?.event;
  if (last === "replaced" || last === "recycled") return [];
  if (last === "repaired" || last === "in_use") return ["in_use", "repaired", "replaced", "recycled"];
  return ["repaired", "replaced", "recycled"];
}

function UsageForm({ device, onChange }: UsageLogProps) {
  const options = nextEvents(device.usage_history);
  const [event, setEvent] = useState<UsageEvent>(options[0] ?? "repaired");
  const [date, setDate] = useState(today);
  const [years, setYears] = useState("");
  const [note, setNote] = useState("");
  const save = useAction(async () => {
    onChange(
      await api.addUsageEvent(device.id, {
        event,
        occurred_on: date,
        expected_additional_years: event === "in_use" && years ? Number(years) : null,
        note: note.trim() || null,
      }),
    );
  });
  return (
    <form
      className="max-w-2xl space-y-4"
      onSubmit={(submitted) => {
        submitted.preventDefault();
        void save.run();
      }}
    >
      <Choices
        legend="What happened?"
        value={event}
        options={options.map((value) => ({ value, label: LABELS[value] }))}
        onChange={setEvent}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Date" error={save.error?.fields.occurred_on}>
          {(control) => (
            <TextInput
              {...control}
              type="date"
              required
              min={device.usage_history.at(-1)?.occurred_on}
              max={today()}
              value={date}
              onChange={(changed) => setDate(changed.target.value)}
            />
          )}
        </Field>
        {event === "in_use" && (
          <Field
            label="Years you expect to keep using it"
            optional
            error={save.error?.fields.expected_additional_years}
          >
            {(control) => (
              <TextInput
                {...control}
                type="number"
                min={0.5}
                max={30}
                step={0.5}
                value={years}
                onChange={(changed) => setYears(changed.target.value)}
              />
            )}
          </Field>
        )}
        <Field label="Note" optional className="sm:col-span-2">
          {(control) => (
            <TextInput
              {...control}
              maxLength={500}
              value={note}
              onChange={(changed) => setNote(changed.target.value)}
            />
          )}
        </Field>
      </div>
      <ErrorNotice error={save.error} />
      <Button type="submit" variant="secondary" pending={save.pending}>
        Record this
      </Button>
    </form>
  );
}

interface UsageLogProps {
  device: Device;
  onChange: (device: Device) => void;
}

export function UsageLog({ device, onChange }: UsageLogProps) {
  const undo = useAction(async () => onChange(await api.undoUsageEvent(device.id)));
  const history = device.usage_history;
  const open = nextEvents(history).length > 0;
  return (
    <div className="space-y-6">
      {history.length > 0 && (
        <div className="space-y-2">
          <ol className="rows">
            {history.map((entry) => (
              <li key={entry.id} className="py-2.5">
                <span className="font-semibold">{USAGE_EVENT[entry.event]}</span>, {formatDate(entry.occurred_on)}
                {entry.expected_additional_years !== null && (
                  <span className="text-muted">
                    . Expected to last {plural(entry.expected_additional_years, "more year")}
                  </span>
                )}
                {entry.note && <p className="text-muted">{entry.note}</p>}
              </li>
            ))}
          </ol>
          <Button variant="quiet" pending={undo.pending} onClick={() => undo.run()}>
            Undo the last entry
          </Button>
          <ErrorNotice error={undo.error} />
        </div>
      )}
      {open && <UsageForm key={history.length} device={device} onChange={onChange} />}
    </div>
  );
}
