import type { ComponentProps, ComponentType } from "react";
import { LaptopDiagram } from "./LaptopDiagram";

/** One drawing per device category. A category without one simply shows no drawing. */
const DIAGRAMS: Record<string, ComponentType<ComponentProps<typeof LaptopDiagram>>> = { laptop: LaptopDiagram };

export function diagramFor(category: string) {
  return DIAGRAMS[category];
}
