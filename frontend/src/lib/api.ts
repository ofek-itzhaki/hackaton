import createClient from "openapi-fetch";
import type { paths, components } from "@/generated/api";
export type Schema = components["schemas"];
export const api = createClient<paths>({ baseUrl: "/" });

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await call;
  if (!response.ok) {
    const detail = (error as { detail?: unknown } | undefined)?.detail;
    throw new ApiError(
      response.status,
      typeof detail === "string"
        ? detail
        : "Request failed (" + response.status + ")",
    );
  }
  return data as T;
}
