import { render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { Impact } from "@/types/api";
import { ImpactOverview } from "./ImpactOverview";

// As if the chart code could not be loaded.
vi.mock("./CountBarsChart", () => {
  throw new Error("offline");
});

const impact: Impact = {
  devices_assessed: 5,
  devices_repaired: 2,
  devices_kept_in_use: 1,
  devices_replaced: 1,
  waste_avoided_kg: 2.1,
  potential_waste_kg: 4,
  additional_years: 3,
  outcomes: { repair_recommended: 2 },
  devices: [],
  notes: ["Weights are planning values."],
  as_of: "2026-01-05",
};

it("keeps confirmed and potential savings apart", () => {
  render(<ImpactOverview impact={impact} />);
  const figure = (label: string) => screen.getByText(label).parentElement?.textContent;
  expect(figure("E-waste avoided")).toContain("2.1 kgConfirmed: 1 device repaired and still in use");
  expect(figure("Could still be avoided")).toContain("4 kgPotential:");
  expect(figure("Extra years of use")).toContain("Your own estimates");
});

it("shows every number even when the charts cannot be loaded", async () => {
  render(<ImpactOverview impact={impact} />);
  const table = screen.getByRole("table", { name: "What FixIt recommended" });
  expect(within(table).getAllByRole("row").map((row) => row.textContent)).toEqual([
    "Repair recommended2 devices",
    "Professional inspection required0 devices",
    "Replacement may be more economical0 devices",
  ]);
  await new Promise((resolve) => setTimeout(resolve, 50));
  const drawing = screen.getAllByText("Kept in use after repair")[0]?.parentElement;
  expect(drawing?.textContent).toBe("Kept in use after repair1");
});
