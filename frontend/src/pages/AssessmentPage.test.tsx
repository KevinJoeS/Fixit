import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { describe, expect, it, vi } from "vitest";
import { ProfileProvider } from "@/contexts/ProfileContext";
import { api } from "@/services/api";
import { device, profile, result } from "@/testing/fixtures";
import type { Assessment, Session } from "@/types/api";
import AssessmentPage, { amount, initialForm } from "./AssessmentPage";

const saved: Assessment = {
  id: "assessment-1",
  created_at: "2026-01-05T10:00:00Z",
  session_id: "session-1",
  device_id: "device-1",
  inputs: {
    repair_cost: { amount: 80, source: "technician_quote" },
    replacement_cost: { amount: 800, source: "seen_price" },
    parts_availability: "available",
    meets_needs: "yes",
    reliability: "none",
    years_after_repair: 3,
    years_new_device: null,
  },
  result: result(),
};

describe("amount", () => {
  it.each(["", "  ", "abc", "-5", "Infinity"])("treats %j as not given", (value) => {
    expect(amount(value)).toBeNull();
  });
  it("accepts a free repair, but not a free replacement", () => {
    expect(amount("0")).toBe(0);
    expect(amount("0", 0)).toBeNull();
    expect(amount("12.50", 0)).toBe(12.5);
  });
});

describe("initialForm", () => {
  it("starts from the saved answers", () => {
    expect(initialForm(saved, "USD")).toMatchObject({
      repair: "80",
      repairSource: "technician_quote",
      replacement: "800",
      parts: "available",
      yearsRepair: "3",
      yearsNew: "",
    });
  });
  it("drops costs in another currency, because it knows no exchange rate, and keeps the rest", () => {
    expect(initialForm(saved, "INR")).toMatchObject({
      repair: "",
      repairSource: "user_estimate",
      replacement: "",
      parts: "available",
      yearsRepair: "3",
    });
  });
  it("starts empty without a saved assessment", () => {
    expect(initialForm(null, "USD")).toMatchObject({ repair: "", replacement: "", parts: "unknown", needs: "unknown" });
  });
});

describe("the page", () => {
  it("asks the server again after a cost changes, and shows the new recommendation", async () => {
    vi.spyOn(api, "profile").mockResolvedValue(profile());
    vi.spyOn(api, "session").mockResolvedValue({
      id: "session-1",
      device: device(),
      status: "completed",
      alerts: [],
    } as unknown as Session);
    vi.spyOn(api, "latestAssessment").mockResolvedValue(saved);
    const preview = vi.spyOn(api, "previewAssessment").mockImplementation(async (input) =>
      Number(input.repair_cost?.amount) > 500
        ? result({
            outcome: "replacement_may_be_more_economical",
            headline: "Replacement may be more economical",
            reasons: ["The repair costs too much."],
          })
        : result(),
    );
    const save = vi.spyOn(api, "saveAssessment");
    const router = createMemoryRouter([{ path: "/s/:sessionId", Component: AssessmentPage }], {
      initialEntries: ["/s/session-1"],
    });
    render(
      <ProfileProvider>
        <RouterProvider router={router} />
      </ProfileProvider>,
    );
    expect(await screen.findByRole("heading", { name: "Repair recommended" })).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Repair cost in USD"), { target: { value: "700" } });
    expect(await screen.findByRole("heading", { name: "Replacement may be more economical" })).toBeTruthy();
    expect(screen.getByText("The repair costs too much.")).toBeTruthy();
    await waitFor(() => expect(preview).toHaveBeenCalledTimes(2));
    expect(save).not.toHaveBeenCalled(); // trying a price changes nothing that is stored
  });
});
