import { Circle, CircleDashed, CircleDot, CircleMinus, CircleSlash, Wrench } from "lucide-react";
import type { FaultStatus } from "@/types/api";
import { FAULT_STATUS } from "@/utils/labels";

const MARKS: Record<FaultStatus, { icon: typeof Circle; tone: string }> = {
  supported: { icon: CircleDot, tone: "bg-accent px-2.5 text-white font-bold" },
  professional_inspection: { icon: Wrench, tone: "bg-accent px-2.5 text-white font-bold" },
  possible: { icon: Circle, tone: "bg-accent-soft px-2.5 text-accent-deep font-semibold" },
  unknown: { icon: CircleDashed, tone: "text-muted" },
  less_likely: { icon: CircleMinus, tone: "text-muted" },
  ruled_out: { icon: CircleSlash, tone: "text-muted" },
};

/** The evidence status of a fault. Shape and words carry it, so colour is never the only sign. */
export function StatusMark({ status }: { status: FaultStatus }) {
  const { icon: Icon, tone } = MARKS[status];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full py-0.5 ${tone}`}>
      <Icon aria-hidden className="size-4 shrink-0" strokeWidth={2.25} />
      {/* Lines the words up with the text beside the mark, not the bottom of the icon. */}
      <span className="self-baseline">{FAULT_STATUS[status].label}</span>
    </span>
  );
}
