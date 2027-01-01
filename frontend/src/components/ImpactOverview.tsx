import type { Impact, Outcome } from "@/types/api";
import { formatNumber, plural } from "@/utils/format";
import { OUTCOME } from "@/utils/labels";
import { CountBars } from "./CountBars";

function Figure({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="rounded-control bg-wash p-4">
      <dt className="font-semibold">{label}</dt>
      <dd>
        <span className="block text-4xl font-extrabold tracking-tight text-accent-deep">{value}</span>
        <span className="block text-sm text-muted">{note}</span>
      </dd>
    </div>
  );
}

/** Confirmed and potential savings stay apart: a recommendation is not a repair. */
export function ImpactOverview({ impact }: { impact: Impact }) {
  return (
    <div className="space-y-8">
      <dl className="grid gap-4 sm:grid-cols-3">
        <Figure
          label="E-waste avoided"
          value={`${formatNumber(impact.waste_avoided_kg)} kg`}
          note={`Confirmed: ${plural(impact.devices_kept_in_use, "device")} repaired and still in use`}
        />
        <Figure
          label="Could still be avoided"
          value={`${formatNumber(impact.potential_waste_kg)} kg`}
          note="Potential: a repair is recommended or done, but its use is not confirmed"
        />
        <Figure
          label="Extra years of use"
          value={formatNumber(impact.additional_years)}
          note="Your own estimates for the confirmed devices"
        />
      </dl>
      <div className="grid gap-8 xl:grid-cols-2">
        <CountBars
          title="What FixIt recommended"
          unit="device"
          rows={(Object.keys(OUTCOME) as Outcome[]).map((key) => ({
            label: OUTCOME[key],
            count: impact.outcomes[key] ?? 0,
          }))}
        />
        <CountBars
          title="What happened to your devices"
          unit="device"
          rows={[
            { label: "Assessed", count: impact.devices_assessed },
            { label: "Repaired", count: impact.devices_repaired },
            { label: "Kept in use after repair", count: impact.devices_kept_in_use },
            { label: "Replaced", count: impact.devices_replaced },
          ]}
        />
      </div>
      <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
        {impact.notes.map((note) => (
          <li key={note}>{note}</li>
        ))}
      </ul>
    </div>
  );
}
