/**
 * Typed client of the Pathly API (DIP-58).
 *
 * The types come from the backend's OpenAPI schema: `lib/api/openapi.json` is written by
 * `python -m app.jobs.export_openapi` and `npm run api:types` turns it into `lib/api/schema.ts`.
 * So a path, a path parameter, a request body or a response that does not match the API is a type
 * error here. Every error answer becomes an `ApiError` with the API's `code` and `message`
 * (DIP-51); a request that never reaches the API is an `ApiError` with status 0.
 */
import type { paths } from "./schema";

export type Method = "get" | "post" | "put" | "patch" | "delete";

/** Paths that have an operation for `M`. */
export type PathsWith<M extends Method> = {
  [P in keyof paths]: paths[P][M] extends undefined ? never : P;
}[keyof paths];

type Operation<P extends keyof paths, M extends Method> = NonNullable<paths[P][M]>;

type JsonOf<T> = T extends { content: { "application/json": infer B } } ? B : never;

type RequestBody<O> = O extends { requestBody: infer B } ? JsonOf<B> : O extends { requestBody?: infer B } ? JsonOf<NonNullable<B>> : never;

type Success<O> = O extends { responses: infer R }
  ? 200 extends keyof R
    ? JsonOf<R[200]>
    : 201 extends keyof R
      ? JsonOf<R[201]>
      : undefined
  : never;

type PathParams<O> = O extends { parameters: { path: infer P } } ? P : never;
type QueryParams<O> = O extends { parameters: { query?: infer Q } } ? Q : never;

type Present<T, K extends string> = [T] extends [never] ? { [k in K]?: never } : undefined extends T ? { [k in K]?: T } : { [k in K]: T };

/** What one request takes: path parameters and a body exactly when the operation has them. */
export type RequestOptions<P extends keyof paths, M extends Method> = Present<PathParams<Operation<P, M>>, "path"> &
  Present<RequestBody<Operation<P, M>>, "body"> &
  Present<QueryParams<Operation<P, M>>, "query"> & {
    /** Bearer token of the signed-in account; leave out for public endpoints. */
    token?: string | null;
    signal?: AbortSignal;
  };

export type ResponseOf<P extends keyof paths, M extends Method> = Success<Operation<P, M>>;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly requestId: string | null = null,
    /** Seconds to wait, from `Retry-After` on a 429. */
    readonly retryAfter: number | null = null,
    readonly detail: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export const NETWORK_ERROR = "network_error";

export interface Client {
  request<M extends Method, P extends PathsWith<M>>(method: M, path: P, options: RequestOptions<P, M>): Promise<ResponseOf<P, M>>;
}

/** The API's base URL: NEXT_PUBLIC_API_URL at build time, the local backend otherwise. */
export function defaultBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
}

/** `/applications/{application_id}` with `{application_id: 3}` gives `/applications/3`. */
export function fillPath(template: string, params: Record<string, unknown> = {}): string {
  return template.replace(/\{([^}]+)\}/g, (_, name: string) => {
    const value = params[name];
    if (value === undefined || value === null || value === "") throw new Error(`Missing path parameter: ${name}`);
    return encodeURIComponent(String(value));
  });
}

export function queryString(query: Record<string, unknown> = {}): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null) continue;
    for (const item of Array.isArray(value) ? value : [value]) search.append(key, String(item));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

async function errorFrom(response: Response): Promise<ApiError> {
  let body: { code?: unknown; message?: unknown; request_id?: unknown; detail?: unknown } = {};
  try {
    body = await response.json();
  } catch {
    /* not JSON: a proxy or the platform answered; the status still says what happened */
  }
  const retry = Number(response.headers.get("Retry-After"));
  return new ApiError(
    response.status,
    typeof body.code === "string" ? body.code : `http_${response.status}`,
    typeof body.message === "string" ? body.message : `The request failed (${response.status})`,
    typeof body.request_id === "string" ? body.request_id : response.headers.get("X-Request-ID"),
    Number.isFinite(retry) && retry > 0 ? retry : null,
    body.detail ?? null,
  );
}

export function createClient({ baseUrl: base = defaultBaseUrl(), fetch: fetchImpl }: { baseUrl?: string; fetch?: typeof fetch } = {}): Client {
  const baseUrl = base.replace(/\/+$/, "");
  const send = fetchImpl ?? ((input: RequestInfo | URL, init?: RequestInit) => fetch(input, init));
  return {
    async request(method, path, options) {
      const { path: params, query, body, token, signal } = options as {
        path?: Record<string, unknown>;
        query?: Record<string, unknown>;
        body?: unknown;
        token?: string | null;
        signal?: AbortSignal;
      };
      const headers: Record<string, string> = { Accept: "application/json" };
      if (body !== undefined) headers["Content-Type"] = "application/json";
      if (token) headers.Authorization = `Bearer ${token}`;
      let response: Response;
      try {
        response = await send(`${baseUrl}${fillPath(path, params)}${queryString(query)}`, {
          method: method.toUpperCase(),
          headers,
          body: body === undefined ? undefined : JSON.stringify(body),
          signal,
          credentials: "omit", // the token travels in the Authorization header, never in a cookie
          cache: "no-store",
        });
      } catch (error) {
        if (signal?.aborted) throw error;
        throw new ApiError(0, NETWORK_ERROR, "Cannot reach the Pathly API. Check your connection and try again.");
      }
      if (!response.ok) throw await errorFrom(response);
      if (response.status === 204) return undefined as never;
      return (await response.json()) as never;
    },
  };
}

export const api: Client = createClient();
