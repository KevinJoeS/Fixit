import { describe, expect, it } from "vitest";
import { formatDate, formatMoney, plural, today } from "./format";
import { answerSource } from "./labels";

describe("formatMoney", () => {
  it("puts the currency code first, because several currencies share a sign", () => {
    expect(formatMoney(14000, "INR")).toBe("INR 14,000");
    expect(formatMoney(0, "USD")).toBe("USD 0");
  });
  it("shows cents only when there are some", () => {
    expect(formatMoney(12.5, "EUR")).toBe("EUR 12.50");
    expect(formatMoney(12, "EUR")).toBe("EUR 12");
  });
});

describe("dates", () => {
  it("does not move a plain date to the day before", () => {
    expect(formatDate("2026-03-01")).toBe("1 Mar 2026");
  });
  it("gives today in the form that date fields need", () => {
    expect(today()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });
});

it("counts in words", () => {
  expect(plural(1, "year")).toBe("1 year");
  expect(plural(1200, "year")).toBe("1,200 years");
  expect(plural(2, "battery", "batteries")).toBe("2 batteries");
});

it("names the source of an answer only when the user did not give it", () => {
  expect(answerSource("description")).toBe("Taken from your description");
  expect(answerSource("device")).toBe("Taken from the device details");
  expect(answerSource("user")).toBeUndefined();
  expect(answerSource(null)).toBeUndefined();
});
