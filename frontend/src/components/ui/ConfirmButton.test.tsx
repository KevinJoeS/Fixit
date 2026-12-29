import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { type ReactNode } from "react";
import { expect, it, vi } from "vitest";
import { ConfirmButton } from "./ConfirmButton";

const show = (children?: ReactNode) => {
  const onConfirm = vi.fn();
  render(
    <ConfirmButton label="Delete device" question="Delete it for good?" confirmLabel="Delete" onConfirm={onConfirm}>
      {children}
    </ConfirmButton>,
  );
  return onConfirm;
};

it("asks before it acts", async () => {
  const onConfirm = show();
  await userEvent.click(screen.getByRole("button", { name: "Delete device" }));
  expect(onConfirm).not.toHaveBeenCalled();
  expect(screen.getByText("Delete it for good?")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(onConfirm).toHaveBeenCalledOnce();
});

it("does not delete when Enter is pressed twice", async () => {
  const onConfirm = show();
  screen.getByRole("button", { name: "Delete device" }).focus();
  await userEvent.keyboard("{Enter}{Enter}");
  expect(onConfirm).not.toHaveBeenCalled();
  expect(document.activeElement).toBe(screen.getByRole("button", { name: "Delete device" }));
});

it("lets Enter confirm from its own input", async () => {
  const onConfirm = show(<input aria-label="Reason" />);
  await userEvent.click(screen.getByRole("button", { name: "Delete device" }));
  await userEvent.type(screen.getByLabelText("Reason"), "sold{Enter}");
  expect(onConfirm).toHaveBeenCalledOnce();
});
