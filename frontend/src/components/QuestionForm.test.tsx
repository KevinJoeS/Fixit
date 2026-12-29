import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { question } from "@/testing/fixtures";
import type { Question } from "@/types/api";
import { groupOptions, QuestionForm, toggle } from "./QuestionForm";

const show = (values: Partial<Question>, props: { pending?: boolean; focus?: boolean } = {}) => {
  const onAnswer = vi.fn();
  const view = render(
    <QuestionForm question={question(values)} pending={false} error={null} onAnswer={onAnswer} {...props} />,
  );
  return { onAnswer, ...view };
};

const HAZARDS: Partial<Question> = {
  key: "safety_screen",
  kind: "multiple",
  options: [
    { value: "smoke", label: "Smoke" },
    { value: "swelling", label: "Swelling" },
    { value: "none", label: "None of these" },
  ],
};

describe("toggle", () => {
  it("adds and removes a value", () => {
    expect(toggle(["a"], "b")).toEqual(["a", "b"]);
    expect(toggle(["a", "b"], "a")).toEqual(["b"]);
  });
  it("never keeps a hazard together with none", () => {
    expect(toggle(["smoke", "swelling"], "none")).toEqual(["none"]);
    expect(toggle(["none"], "smoke")).toEqual(["smoke"]);
  });
});

describe("a question with several answers", () => {
  it("cannot be skipped by continuing without an answer", async () => {
    const { onAnswer } = show(HAZARDS);
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "Continue" }).disabled).toBe(true);
    await userEvent.click(screen.getByLabelText("Smoke"));
    await userEvent.click(screen.getByLabelText("Swelling"));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(onAnswer).toHaveBeenCalledExactlyOnceWith(["smoke", "swelling"]);
  });

  it("clears the hazards when none is ticked", async () => {
    const { onAnswer } = show(HAZARDS);
    await userEvent.click(screen.getByLabelText("Smoke"));
    await userEvent.click(screen.getByLabelText("None of these"));
    expect(screen.getByLabelText<HTMLInputElement>("Smoke").checked).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(onAnswer).toHaveBeenCalledExactlyOnceWith(["none"]);
  });
});

describe("a question with one answer", () => {
  it("sends the chosen answer", async () => {
    const { onAnswer } = show({ reason: "This tells a charger from a board fault." });
    expect(screen.getByText("This tells a charger from a board fault.")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "No" }));
    expect(onAnswer).toHaveBeenCalledExactlyOnceWith(["no"]);
  });

  it("accepts no second answer while the first is on its way", async () => {
    const { onAnswer } = show({}, { pending: true });
    await userEvent.click(screen.getByRole("button", { name: "Yes" }));
    expect(onAnswer).not.toHaveBeenCalled();
  });

  it("marks the answer that is being changed", () => {
    show({ values: ["no"] });
    expect(screen.getByRole("button", { name: /^No/ }).textContent).toContain("Your answer now");
    expect(screen.getByRole("button", { name: "Yes" })).toBeTruthy();
  });

  it("takes the keyboard focus when it replaces another question", () => {
    show({}, { focus: true });
    expect(document.activeElement).toBe(screen.getByRole("heading"));
  });
});

describe("a long list of problems", () => {
  const options = ["Power", "Screen"].flatMap((group) =>
    Array.from({ length: 7 }, (_, index) => ({ value: `${group}-${index}`, label: `${group} problem ${index}`, group })),
  );
  const own = { value: "not_listed", label: "Something else" };

  it("groups neighbours and leaves the rest on its own", () => {
    const groups = groupOptions([...options, own]);
    expect(groups.map((group) => [group.name, group.options.length])).toEqual([
      ["Power", 7],
      ["Screen", 7],
      [null, 1],
    ]);
  });

  it("is folded, except where the current answer is", () => {
    const { container } = show({ options: [...options, own], values: ["Screen-3"] });
    const [power, display] = container.querySelectorAll("details");
    expect(power?.open).toBe(false);
    expect(display?.open).toBe(true);
    expect(screen.getByRole("button", { name: "Something else" })).toBeTruthy();
  });

  it("is open while it is short", () => {
    const { container } = show({ options: options.slice(5, 9) });
    expect([...container.querySelectorAll("details")].every((group) => group.open)).toBe(true);
  });
});
