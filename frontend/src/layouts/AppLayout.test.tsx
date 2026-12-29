import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, Navigate } from "react-router";
import { RouterProvider } from "react-router/dom";
import { expect, it, vi } from "vitest";
import { useProfile } from "@/contexts/ProfileContext";
import SettingsPage from "@/pages/SettingsPage";
import { api } from "@/services/api";
import { ApiError } from "@/services/http";
import { profile } from "@/testing/fixtures";
import { AppLayout } from "./AppLayout";

const Overview = () => <h1>Overview in {useProfile().profile.currency}</h1>;

function open(path: string) {
  const router = createMemoryRouter(
    [
      { path: "/", element: <Navigate to="/app" replace /> },
      {
        Component: AppLayout,
        children: [
          { path: "/app", Component: Overview },
          { path: "/app/settings", Component: SettingsPage },
        ],
      },
    ],
    { initialEntries: [path] },
  );
  render(<RouterProvider router={router} />);
}

it("opens the overview directly, without a sign-in", async () => {
  vi.spyOn(api, "profile").mockResolvedValue(profile());
  open("/");
  await screen.findByRole("heading", { name: "Overview in USD" });
  expect(screen.queryByText(/log in|log out|password/i)).toBeNull();
});

it("offers to try again when the server cannot be reached", async () => {
  vi.spyOn(api, "profile").mockRejectedValueOnce(new ApiError("Not reachable.")).mockResolvedValue(profile());
  open("/app");
  await screen.findByText("Not reachable.");
  await userEvent.click(screen.getByRole("button", { name: /try again/i }));
  await screen.findByRole("heading", { name: "Overview in USD" });
});

it("saves the currency and uses it on the other pages", async () => {
  vi.spyOn(api, "profile").mockResolvedValue(profile({ name: "" }));
  vi.spyOn(api, "capabilities").mockReturnValue(new Promise(() => {}));
  const save = vi.spyOn(api, "updateProfile").mockResolvedValue(profile({ name: "", currency: "INR" }));
  open("/app/settings");
  await userEvent.selectOptions(await screen.findByLabelText("Currency"), "INR");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await screen.findByText("Saved.");
  expect(save).toHaveBeenCalledWith("", "INR");
  await userEvent.click(screen.getByRole("link", { name: "Overview" }));
  await screen.findByRole("heading", { name: "Overview in INR" });
});
