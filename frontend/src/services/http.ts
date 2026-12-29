import axios, { AxiosError } from "axios";

/** Every failed request becomes one of these, with a message that is ready to show. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fields: Record<string, string>;

  constructor(message: string, status = 0, code = "unknown", fields: Record<string, string> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

interface ErrorBody {
  code?: string;
  message?: string;
  fields?: Record<string, string>;
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (!(error instanceof AxiosError)) return new ApiError("Something went wrong. Reload the page and try again.");
  if (error.code === "ECONNABORTED") {
    return new ApiError("FixIt took too long to answer. Try again in a moment.", 0, "timeout");
  }
  const { response } = error;
  if (!response) {
    return new ApiError("FixIt cannot be reached. Check your connection and try again.", 0, "offline");
  }
  const body = (response.data ?? {}) as ErrorBody;
  if (response.status === 413) {
    return new ApiError(body.message ?? "These files are too large together. Upload fewer at a time.", 413, "too_large");
  }
  const fallback = "FixIt had a problem on its side. Try again in a moment.";
  return new ApiError(body.message ?? fallback, response.status, body.code, body.fields);
}

// Photo analysis can take a while, so the limit is generous.
export const http = axios.create({ baseURL: import.meta.env.VITE_API_URL ?? "/api", timeout: 100_000 });

http.interceptors.response.use(undefined, (error: unknown) => Promise.reject(toApiError(error)));
