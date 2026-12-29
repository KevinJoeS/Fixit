import type { Fault } from "@/types/api";
import { diagramFor } from "./diagram";
import type { Level } from "./diagram/LaptopDiagram";
import { isLeading } from "./FaultList";

/** Numbers the parts that the leading entries point to, in the order of the list. */
export function numberParts(faults: Fault[]): Record<string, number> {
  const numbers: Record<string, number> = {};
  for (const fault of faults) {
    if (!isLeading(fault) || !fault.part || fault.part === "software" || numbers[fault.part]) continue;
    numbers[fault.part] = Object.keys(numbers).length + 1;
  }
  return numbers;
}

interface FaultMapProps {
  category: string;
  faults: Fault[];
  numbers: Record<string, number>;
}

/** The device with the suspected parts picked out. The list beside it says the same in words. */
export function FaultMap({ category, faults, numbers }: FaultMapProps) {
  const Diagram = diagramFor(category);
  if (!Diagram || Object.keys(numbers).length === 0) return null;
  const levels: Record<string, Level> = {};
  for (const fault of faults) {
    if (!fault.part || !(fault.part in numbers)) continue;
    const strong = fault.status === "supported" || fault.status === "professional_inspection";
    if (strong) levels[fault.part] = "strong";
    else if (isLeading(fault)) levels[fault.part] ??= "light";
  }
  return (
    <figure>
      <Diagram
        title="The device drawn as separate layers. The numbers match the list."
        levels={levels}
        callouts={Object.entries(numbers).map(([part, number]) => ({ part, text: String(number) }))}
        className="w-full"
      />
      <figcaption className="mt-2 text-sm text-muted">
        A general drawing, not your exact model. Dark parts have clear evidence, light parts are possible. Leave the
        inside to a technician.
      </figcaption>
    </figure>
  );
}
