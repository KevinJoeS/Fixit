import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { evidence, fault } from "@/testing/fixtures";
import { FaultList } from "./FaultList";
import { numberParts } from "./FaultMap";

const charger = fault({
  status: "supported",
  evidence: [
    evidence("The socket works.", { direction: "weakens" }),
    evidence("The charging light stays off."),
    evidence("The cable is frayed.", { source: "photo" }),
  ],
  uncertainties: ["Not known: whether another charger works."],
});
const board = fault({ key: "board", name: "Main board fault", part: "mainboard" });
const socket = fault({ key: "socket", name: "Socket problem", part: null, status: "ruled_out", evidence: [evidence("Another lamp works there.", { direction: "rules_out" })] });
const crack = fault({ key: "crack", name: "Cracked casing", part: "casing", status: "supported", explains_problem: false });

describe("FaultList", () => {
  it("shows the status of each cause, first what speaks for it and then what speaks against it", () => {
    const { container } = render(<FaultList faults={[charger]} />);
    expect(screen.getByRole("heading", { name: /Faulty charger/ }).textContent).toContain("Supported");
    expect(within(container).getAllByRole("listitem").slice(1).map((item) => item.textContent)).toEqual([
      "For: The charging light stays off.",
      "For: The cable is frayed.photo",
      "Against: The socket works.",
    ]);
    expect(container.textContent).toContain("Not known: whether another charger works.");
  });

  it("never puts a number on how likely a cause is", () => {
    const { container } = render(<FaultList faults={[charger, board, socket, crack]} />);
    expect(container.textContent).not.toMatch(/\d|%|probab|likelihood/i);
  });

  it("keeps damage that does not explain the problem apart from the causes", () => {
    render(<FaultList faults={[crack, charger]} />);
    const headings = screen.getAllByRole("heading").map((heading) => heading.textContent);
    expect(headings[0]).toContain("Faulty charger");
    expect(headings[1]).toBe("Separate damage in your photos");
    expect(headings[2]).toContain("Cracked casing");
  });

  it("folds causes that are out of the running or have no evidence yet", () => {
    const { container } = render(<FaultList compact faults={[charger, board, socket]} />);
    expect([...container.querySelectorAll("details")].map((row) => row.open)).toEqual([true, false, false]);
    expect(container.textContent).toContain("Nothing speaks for or against it yet.");
  });
});

describe("numberParts", () => {
  it("numbers the parts of the leading causes in the order of the list", () => {
    const second = fault({ key: "cable", name: "Frayed cable", part: "charger" });
    const software = fault({ key: "driver", part: "software", status: "supported" });
    expect(numberParts([charger, second, software, socket, board])).toEqual({ charger: 1, mainboard: 2 });
  });
  it("leaves causes that are ruled out off the drawing", () => {
    expect(numberParts([fault({ status: "ruled_out" }), fault({ status: "less_likely" })])).toEqual({});
  });
});
