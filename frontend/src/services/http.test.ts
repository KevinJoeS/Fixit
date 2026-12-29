import { AxiosError, AxiosHeaders, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { describe, expect, it } from "vitest";
import { ApiError, http, toApiError } from "./http";

const config = { headers: new AxiosHeaders() } as InternalAxiosRequestConfig;
const failure = (status: number, data: unknown = {}) =>
  new AxiosError("failed", undefined, config, null, { status, data, headers: {}, config, statusText: "" } as AxiosResponse);

describe("toApiError", () => {
  it("keeps the server's message, code and fields", () => {
    const error = toApiError(failure(422, { code: "invalid", message: "Check the form.", fields: { brand: "Required" } }));
    expect(error).toMatchObject({ status: 422, code: "invalid", message: "Check the form.", fields: { brand: "Required" } });
  });
  it("explains a missing connection and a slow answer differently", () => {
    expect(toApiError(new AxiosError("x")).code).toBe("offline");
    expect(toApiError(new AxiosError("x", "ECONNABORTED")).code).toBe("timeout");
  });
  it("explains an upload that a proxy refused before it reached FixIt", () => {
    expect(toApiError(failure(413, "<html>")).message).toMatch(/too large/);
  });
  it("never shows the text of an unexpected error", () => {
    expect(toApiError(new TypeError("x is undefined")).message).not.toContain("undefined");
    expect(toApiError(failure(500)).message).toMatch(/problem on its side/);
  });
});

it("turns every failed request into an error that is ready to show", async () => {
  http.defaults.adapter = async () => {
    throw failure(409, { code: "open_safety_alert", message: "Close the alert first." });
  };
  const error = await http.get("/x").catch((reason: unknown) => reason);
  expect(error).toBeInstanceOf(ApiError);
  expect(error).toMatchObject({ status: 409, code: "open_safety_alert", message: "Close the alert first." });
});
