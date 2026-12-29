import { render, screen } from "@testing-library/react";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { describe, expect, it, vi } from "vitest";
import { api } from "@/services/api";
import { alert, fault } from "@/testing/fixtures";
import type { Report } from "@/types/api";
import ReportPage from "./ReportPage";

const NOTHING_ANSWERED = "The check stopped before any question was answered.";

const report = (snapshot: Partial<Report["snapshot"]>): Report => ({
  id: "report-1",
  created_at: "2026-01-05T10:00:00Z",
  title: "Acme Book 14: device check",
  session_id: "session-1",
  device_id: "device-1",
  device_name: "Acme Book 14",
  outcome: null,
  snapshot: {
    device: { name: "Acme Book 14", condition: "good", warranty_status: "none", age_years: 4, specifications: [] },
    problem: { description: "It does not charge.", title: null },
    images: [],
    answers: [],
    faults: [],
    alerts: [],
    summary: "A summary.",
    steps: [],
    technician_questions: [],
    uncertainties: [],
    assessment: null,
    recommendation: null,
    disclaimer: "Not a certified technician's diagnosis.",
    ...snapshot,
  } as unknown as Report["snapshot"],
});

async function open(snapshot: Partial<Report["snapshot"]>) {
  vi.spyOn(api, "report").mockResolvedValue(report(snapshot));
  const router = createMemoryRouter([{ path: "/app/reports/:reportId", element: <ReportPage /> }], {
    initialEntries: ["/app/reports/report-1"],
  });
  render(<RouterProvider router={router} />);
  await screen.findByRole("heading", { name: "Summary" });
}

describe("ReportPage", () => {
  it("shows the danger and no other steps after a stopped check", async () => {
    await open({ alerts: [alert()] });
    screen.getByRole("heading", { name: "Possible swollen battery" });
    screen.getByText(NOTHING_ANSWERED);
    expect(screen.queryByRole("heading", { name: "What to do next" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Causes and evidence" })).toBeNull();
  });

  it("lists the causes, the answers and where an answer came from", async () => {
    await open({
      faults: [fault({ status: "supported" })],
      answers: [{ question: "Does the light come on?", answer: "No", source: "description" }],
    });
    screen.getByRole("heading", { name: "Causes and evidence" });
    screen.getByRole("heading", { name: "What to do next" });
    expect(screen.getByText("Does the light come on?").parentElement?.textContent).toMatch(/No.*description/i);
    expect(screen.queryByText(NOTHING_ANSWERED)).toBeNull();
  });
});
