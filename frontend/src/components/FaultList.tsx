import { Camera, ChevronDown, Minus, Plus } from "lucide-react";
import type { Evidence, Fault, FaultStatus } from "@/types/api";
import { FAULT_STATUS } from "@/utils/labels";
import { StatusMark } from "./StatusMark";

const LEADING: FaultStatus[] = ["supported", "professional_inspection", "possible"];
export const isLeading = (fault: Pick<Fault, "status">) => LEADING.includes(fault.status);

function Statements({ evidence }: { evidence: Evidence[] }) {
  return (
    <ul className="space-y-1">
      {evidence.map((item) => {
        const supports = item.direction === "supports";
        const Icon = supports ? Plus : Minus;
        return (
          <li key={item.statement} className="flex gap-2">
            <Icon aria-hidden className={`mt-1 size-4 shrink-0 ${supports ? "text-accent" : "text-muted"}`} />
            <span>
              <span className="sr-only">{supports ? "For: " : "Against: "}</span>
              {item.statement}
              {item.source === "photo" && (
                <span className="ml-1.5 inline-flex items-center gap-1 text-sm text-muted">
                  <Camera aria-hidden className="size-3.5" />
                  photo
                </span>
              )}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function Details({ fault }: { fault: Fault }) {
  const ordered = [...fault.evidence].sort(
    (a, b) => Number(b.direction === "supports") - Number(a.direction === "supports"),
  );
  return (
    <div className="space-y-2 text-[0.95rem]">
      {ordered.length > 0 ? (
        <Statements evidence={ordered} />
      ) : (
        <p className="text-muted">
          {/* While a check runs, a cause is possible before any answer says so. */}
          {fault.status === "possible"
            ? "A known cause of this problem. Nothing speaks for or against it yet."
            : FAULT_STATUS[fault.status].meaning}
        </p>
      )}
      {fault.uncertainties.length > 0 && <p className="text-sm text-muted">{fault.uncertainties.join(" ")}</p>}
    </div>
  );
}

interface FaultListProps {
  faults: Fault[];
  /** The number of each part in the drawing beside this list. */
  numbers?: Record<string, number>;
  /** Folds causes that are not in the lead, or that nothing speaks for or against yet. */
  compact?: boolean;
}

/** Every possible cause with its status, and what speaks for and against it. Separate damage follows below. */
export function FaultList({ faults, numbers = {}, compact = false }: FaultListProps) {
  const causes = faults.filter((fault) => fault.explains_problem);
  const separate = faults.filter((fault) => !fault.explains_problem);
  return (
    <>
      <Rows faults={causes} numbers={numbers} compact={compact} heading="h3" />
      {separate.length > 0 && (
        <div className="mt-8">
          <h3 className="font-bold">Separate damage in your photos</h3>
          <p className="pb-3 text-[0.95rem] text-muted">It does not explain the problem you described.</p>
          <Rows faults={separate} numbers={numbers} compact={compact} heading="h4" />
        </div>
      )}
    </>
  );
}

function Rows({ faults, numbers, compact, heading: Heading }: Required<FaultListProps> & { heading: "h3" | "h4" }) {
  return (
    <ul className="rows">
      {faults.map((fault) => {
        const number = fault.part ? numbers[fault.part] : undefined;
        const title = (
          <span className="flex min-w-0 flex-1 flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <span className={isLeading(fault) ? "font-bold" : "font-semibold text-muted"}>
              {number !== undefined && (
                <span className="mr-2 inline-grid size-6 place-items-center rounded-full bg-ink text-sm font-bold text-white">
                  <span className="sr-only">In the drawing: </span>
                  {number}
                </span>
              )}
              {fault.name}
            </span>
            <span className="text-sm">
              <StatusMark status={fault.status} />
            </span>
          </span>
        );
        if (!compact) {
          return (
            <li key={fault.key} className="space-y-2 py-3">
              <Heading className="flex text-base">{title}</Heading>
              <Details fault={fault} />
            </li>
          );
        }
        return (
          <li key={fault.key}>
            <details open={isLeading(fault) && fault.evidence.length > 0} className="group">
              <summary className="flex min-h-11 list-none items-center gap-3 py-2 [&::-webkit-details-marker]:hidden">
                <Heading className="flex min-w-0 flex-1 text-base">{title}</Heading>
                <ChevronDown
                  aria-hidden
                  className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180"
                />
              </summary>
              <div className="pr-7 pb-4">
                <Details fault={fault} />
              </div>
            </details>
          </li>
        );
      })}
    </ul>
  );
}
