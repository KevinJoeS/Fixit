import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CostSlider, niceStep } from "./CostSlider";

describe("niceStep", () => {
  it.each([
    [800, 10],
    [100, 1],
    [24000, 500],
    [0.5, 0.01],
  ])("gives round amounts for a price of %d", (price, step) => {
    expect(niceStep(price)).toBeCloseTo(step);
  });
});

describe("CostSlider", () => {
  const show = (repair: number, ratio: number | null = 15) => {
    const onChange = vi.fn();
    const view = render(
      <CostSlider
        repair={repair}
        replacement={24000}
        currency="INR"
        switchPoint={ratio === null ? null : { amount: 240 * ratio, ratio }}
        onChange={onChange}
      />,
    );
    return { onChange, text: view.container.textContent };
  };

  it.each([1000, 14000])("states the limit so that it is true at a repair cost of %d", (repair) => {
    const { text } = show(repair);
    expect(text).toContain("a repair makes sense up to about INR 3,600. Above that, a replacement may be more economical.");
  });

  it("names no limit when the price does not decide", () => {
    expect(show(14000, null).text).not.toContain("makes sense");
  });

  it("reads out the amount and its share, and reports a new amount", () => {
    const { onChange } = show(12000);
    const slider = screen.getByRole("slider", { name: "Try another repair cost" });
    expect(slider.getAttribute("aria-valuetext")).toBe("INR 12,000, 50% of the replacement cost");
    fireEvent.change(slider, { target: { value: "3000" } });
    expect(onChange).toHaveBeenCalledExactlyOnceWith(3000);
  });
});
