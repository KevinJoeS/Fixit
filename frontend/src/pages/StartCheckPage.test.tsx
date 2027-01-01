import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { expect, it, vi } from "vitest";
import { api } from "@/services/api";
import { device } from "@/testing/fixtures";
import type { Capabilities, Category, Session } from "@/types/api";
import StartCheckPage from "./StartCheckPage";

const gemini = { available: true, provider: "Google Gemini", model: "gemini-test", online: true };
const none = { available: false, provider: null, model: null, online: false };

async function open(language_model: Capabilities["language_model"]) {
  vi.spyOn(api, "device").mockResolvedValue(device());
  vi.spyOn(api, "categories").mockResolvedValue([{ slug: "laptop", image_views: [] } as unknown as Category]);
  vi.spyOn(api, "capabilities").mockResolvedValue({
    language_model,
    vision: { available: false, provider: null, model: null },
    photos: { max_mb: 8, max_per_upload: 10 },
  });
  const start = vi.spyOn(api, "startSession").mockResolvedValue({ id: "s1", status: "in_progress" } as Session);
  const router = createMemoryRouter(
    [
      { path: "/devices/:deviceId/diagnose", element: <StartCheckPage /> },
      { path: "/app/sessions/:id", element: <p>Started</p> },
    ],
    { initialEntries: ["/devices/device-1/diagnose"] },
  );
  render(<RouterProvider router={router} />);
  fireEvent.change(await screen.findByLabelText(/What is wrong/), { target: { value: "It acts strange" } });
  return start;
}

const submit = () => fireEvent.click(screen.getByRole("button", { name: "Start the check" }));

it("sends nothing to an online model unless the user ticks the box", async () => {
  const start = await open(gemini);
  expect(screen.getByRole<HTMLInputElement>("checkbox", { name: /Google Gemini/ }).checked).toBe(false);
  submit();
  await waitFor(() => expect(start).toHaveBeenCalledWith(expect.any(String), "It acts strange", [], false));
});

it("passes the consent on for this check", async () => {
  const start = await open(gemini);
  // The description belongs to the box, so that a screen reader reads it out before the user agrees.
  fireEvent.click(screen.getByRole("checkbox", { name: /Google Gemini/, description: /people may read it/ }));
  submit();
  await waitFor(() => expect(start).toHaveBeenCalledWith(expect.any(String), "It acts strange", [], true));
});

it("does not offer what the server does not have", async () => {
  await open(none);
  expect(screen.queryByRole("checkbox")).toBeNull();
});
