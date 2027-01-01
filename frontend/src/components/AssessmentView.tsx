import { ArrowLeftRight, CircleHelp, Recycle, ScanSearch, Wrench } from "lucide-react";
import type { AssessmentResult, Outcome } from "@/types/api";
import { OUTCOME } from "@/utils/labels";

const ICONS: Record<Outcome, typeof Wrench> = {
  repair_recommended: Wrench,
  professional_inspection_required: ScanSearch,
  replacement_may_be_more_economical: Recycle,
};

/** The recommendation and the reasons for it. */
interface OutcomePanelProps {
  outcome: Outcome;
  reasons: string[];
  /** One level below the heading that this panel stands under. */
  heading: "h2" | "h3";
}

export function OutcomePanel({ outcome, reasons, heading: Heading }: OutcomePanelProps) {
  const Icon = ICONS[outcome];
  return (
    <div className="on-dark rounded-panel bg-accent-deep p-6 text-white sm:p-7">
      <p className="font-semibold text-accent-soft">Recommendation</p>
      <Heading className="mt-1 flex items-start gap-3 text-2xl font-extrabold sm:text-3xl">
        <Icon aria-hidden className="mt-1 size-7 shrink-0" />
        {OUTCOME[outcome]}
      </Heading>
      <ul className="mt-4 list-disc space-y-1.5 pl-5">
        {reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
    </div>
  );
}

export function ComparisonTable({ rows }: { rows: AssessmentResult["comparison"] }) {
  return (
    <table className="w-full text-left">
      <thead>
        <tr className="border-b-2 border-ink align-bottom">
          <th scope="col" className="py-2 pr-3 font-bold">
            Factor
          </th>
          <th scope="col" className="w-[36%] py-2 pr-3 font-bold">
            Repair
          </th>
          <th scope="col" className="w-[32%] py-2 font-bold">
            Replacement
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.factor} className="border-b border-line align-top">
            <th scope="row" className="py-2.5 pr-3 font-semibold">
              {row.factor}
            </th>
            <td className="py-2.5 pr-3">{row.repair}</td>
            <td className="py-2.5">{row.replacement}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const LEANS = {
  repair: { label: "For repair", icon: Wrench, tone: "text-accent font-semibold" },
  replacement: { label: "For replacement", icon: Recycle, tone: "text-ink font-semibold" },
  neutral: { label: "Neither", icon: ArrowLeftRight, tone: "text-muted" },
  unknown: { label: "Not known", icon: CircleHelp, tone: "text-muted" },
};

/** Which way each factor pulls. The cost ratio is one row among several. */
export function FactorList({ factors }: { factors: AssessmentResult["factors"] }) {
  return (
    <ul className="rows">
      {factors.map((factor) => {
        const lean = LEANS[factor.leans];
        return (
          <li key={factor.key} className="grid gap-x-6 gap-y-0.5 py-2.5 sm:grid-cols-[1fr_auto] sm:items-baseline">
            <div className="min-w-0">
              <p className="font-semibold">{factor.label}</p>
              <p className="text-[0.95rem] text-muted">{factor.finding}</p>
            </div>
            <p className={`inline-flex items-center gap-1.5 text-sm ${lean.tone}`}>
              <lean.icon aria-hidden className="size-4 shrink-0" />
              <span className="self-baseline">
                {lean.label}
                {factor.weight > 1 && ", strongly"}
              </span>
            </p>
          </li>
        );
      })}
    </ul>
  );
}
