import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

/**
 * Typed API client generated from the FastAPI OpenAPI schema (see `npm run gen:api`).
 * Requests go to the same origin; Next.js rewrites /api/* to the backend, so the browser never
 * needs CORS or the backend's address.
 */
export const api = createClient<paths>({ baseUrl: "" });

export type Schemas = components["schemas"];
export type ReviewItem = Schemas["ReviewItemOut"];
export type ReviewStatus = ReviewItem["status"];
export type AuditEvent = Schemas["AuditEventOut"];
export type Health = Schemas["Health"];
export type SystemInfo = Schemas["SystemInfo"];

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/** Unwrap an openapi-fetch result, turning API errors into readable messages. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || result.data === undefined) {
    const detail = (result.error as { detail?: unknown } | undefined)?.detail;
    let message: string;
    if (typeof detail === "string") message = detail;
    else if (Array.isArray(detail))
      message = detail.map((d: { msg?: string }) => d.msg ?? "Invalid value").join("; ");
    else if (result.response.status >= 500)
      message = "The server could not complete the request. Check that the backend is running.";
    else message = `Request failed (${result.response.status})`;
    throw new ApiError(message, result.response.status);
  }
  return result.data;
}
