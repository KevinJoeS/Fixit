import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { alert, device } from "@/testing/fixtures";
import type { Device, DeviceState } from "@/types/api";
import { ageText, DeviceRows, isGone } from "./DeviceRows";
import { nextEvents } from "./UsageLog";

describe("nextEvents", () => {
  it("offers 'still in use' only after a repair", () => {
    expect(nextEvents([])).not.toContain("in_use");
    expect(nextEvents([{ event: "repaired" }])[0]).toBe("in_use");
  });
  it("offers nothing once the device is gone", () => {
    expect(nextEvents([{ event: "repaired" }, { event: "replaced" }])).toEqual([]);
    expect(nextEvents([{ event: "recycled" }])).toEqual([]);
  });
});

it("tells which devices are gone", () => {
  expect(["replaced", "recycled"].every(isGone)).toBe(true);
  expect(["assessed", "repaired", "kept_in_use", null, undefined].some(isGone)).toBe(false);
});

it("writes the age in words", () => {
  expect(ageText(0.5)).toBe("less than a year old");
  expect(ageText(1)).toBe("about 1 year old");
});

describe("DeviceRows", () => {
  const show = (values: Partial<Device>, state: DeviceState) =>
    render(
      <MemoryRouter>
        <DeviceRows devices={[device(values)]} states={{ "device-1": state }} />
      </MemoryRouter>,
    );

  it("offers a check for a device in use", () => {
    show({}, "assessed");
    expect(screen.getByRole("link", { name: /Start a check.*Acme Book 14/ })).toBeTruthy();
  });

  it("offers no check while a critical alert is open", () => {
    show({ open_alerts: [alert()] }, "assessed");
    expect(screen.queryByRole("link", { name: /Start a check/ })).toBeNull();
    expect(screen.getByRole("link", { name: "Open safety alert" })).toBeTruthy();
  });

  it("offers no check for a replaced device, but still shows its open alert", () => {
    show({}, "replaced");
    expect(screen.queryByRole("link", { name: /Start a check/ })).toBeNull();
    show({ open_alerts: [alert()] }, "replaced");
    expect(screen.getByRole("link", { name: "Open safety alert" })).toBeTruthy();
  });
});
