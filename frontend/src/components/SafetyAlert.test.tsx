import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { alert } from "@/testing/fixtures";
import { criticalAlerts, openAlerts, SafetyAlert } from "./SafetyAlert";

const critical = alert({ id: "critical" });
const caution = alert({ id: "caution", severity: "caution" });
const closed = alert({ id: "closed", resolved_at: "2026-02-01T09:00:00Z", resolution: "Inspected by a technician." });

describe("which alerts count", () => {
  it("puts critical alerts first and leaves closed ones out", () => {
    expect(openAlerts([caution, closed, critical]).map((item) => item.id)).toEqual(["critical", "caution"]);
  });
  it("lets only open critical alerts stop the troubleshooting", () => {
    expect(criticalAlerts([caution, closed])).toEqual([]);
    expect(criticalAlerts([caution, closed, critical])).toEqual([critical]);
  });
});

describe("SafetyAlert", () => {
  it("announces a critical alert with everything the user has to do", () => {
    render(<SafetyAlert alert={critical} focus />);
    const box = screen.getByRole("alert");
    expect(document.activeElement).toBe(box);
    expect(screen.getByRole("heading", { name: "Possible swollen battery" })).toBeTruthy();
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual(critical.actions);
    expect(box.textContent).toContain("Raised because of: Swelling, or a bulging case or trackpad");
  });

  it("does not interrupt for a closed alert, and says how it was closed", () => {
    const { container } = render(<SafetyAlert alert={closed} />);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(container.textContent).toContain("Closed on 1 Feb 2026. Inspected by a technician.");
  });
});
