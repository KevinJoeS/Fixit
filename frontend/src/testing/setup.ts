import { cleanup, configure } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// The default of one second is too short for a first render while every test file runs at once.
configure({ asyncUtilTimeout: 5_000 });

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
});
