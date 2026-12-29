import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { api } from "@/services/api";
import { ApiError } from "@/services/http";
import type { Explanation } from "@/types/api";
import { ExplainBox } from "./ExplainBox";

async function ask(reply: Explanation | ApiError) {
  const explain = vi.spyOn(api, "explain");
  if (reply instanceof ApiError) explain.mockRejectedValue(reply);
  else explain.mockResolvedValue(reply);
  const onStopped = vi.fn();
  const view = render(<ExplainBox sessionId="session-1" onStopped={onStopped} />);
  await userEvent.click(screen.getByText("I don't understand this question"));
  await userEvent.type(screen.getByLabelText("What is unclear?"), "Where is the light?");
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(explain).toHaveBeenCalledExactlyOnceWith("session-1", "Where is the light?");
  return { onStopped, text: view.container.textContent };
}

it("says when a language model wrote the text", async () => {
  const { text } = await ask({ text: "Look beside the charging port.", method: "llm", safety_stopped: false });
  expect(text).toContain("Look beside the charging port.");
  expect(text).toContain("Written by a language model and checked by the safety rules.");
});

it("says when the text comes from the rules instead", async () => {
  const { text } = await ask({ text: "The light is near the port.", method: "rules", safety_stopped: false });
  expect(text).toContain("From FixIt's rules");
  expect(text).not.toContain("Written by a language model");
});

it("ends the check instead of explaining when the message describes a danger", async () => {
  const { onStopped, text } = await ask({ text: "It smokes because…", method: "llm", safety_stopped: true });
  expect(onStopped).toHaveBeenCalledOnce();
  expect(text).not.toContain("It smokes");
});

it("shows why no explanation came", async () => {
  const { text, onStopped } = await ask(new ApiError("Too many questions. Try again later.", 429));
  expect(text).toContain("Too many questions. Try again later.");
  expect(onStopped).not.toHaveBeenCalled();
});
