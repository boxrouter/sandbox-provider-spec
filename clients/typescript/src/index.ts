// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

/**
 * `SpsClient`: a client for any server that implements the Sandbox Provider Spec (SPS) 1.x HTTP API.
 *
 * The wire shapes come from `./generated/openapi.ts`, which `npm run generate` writes from the
 * package's OpenAPI file. The client needs no runtime dependency: it calls the global `fetch`.
 * It checks what it sends, not what it receives: a response is parsed as JSON and typed, not
 * validated against the schema. So a word that a later 1.x minor adds reaches the caller, and every
 * generated word list is open (`'a' | 'b' | (string & {})`). The one exception is a class for
 * another operating system, which `discovery()` leaves out.
 */

import type * as Api from "./generated/openapi.js";

export type * as Api from "./generated/openapi.js";

/** The words that this version of the spec names in a generated open word list. */
type Defined<Word> = Word extends string ? (string extends Word ? never : Word) : never;

// Both lists are fixed for 1.x, and `SpsError` holds only these words.
export type ErrorCode = Defined<Api.Error["code"]>;
export type Outcome = Defined<Api.Error["outcome"]>;
export type Fault = "caller" | "provider";

/** Each error code with the HTTP status that mirrors it and the party at fault (provider-api.md section 11). */
export const ERRORS = {
  invalid_request: { status: 400, fault: "caller" },
  unauthenticated: { status: 401, fault: "caller" },
  forbidden: { status: 403, fault: "caller" },
  not_found: { status: 404, fault: "caller" },
  conflict: { status: 409, fault: "caller" },
  too_large: { status: 413, fault: "caller" },
  unsupported: { status: 422, fault: "caller" },
  quota_exceeded: { status: 402, fault: "caller" },
  rate_limited: { status: 429, fault: "caller" },
  unavailable: { status: 503, fault: "provider" },
  timeout: { status: 504, fault: "provider" },
  provider_error: { status: 500, fault: "provider" },
} as const satisfies Record<ErrorCode, { status: number; fault: Fault }>;

const MAX_ERROR_BYTES = 64 * 1024;
const MAX_JSON_BYTES = 64 * 1024 * 1024; // a run result holds at most two 16 MiB streams, with headroom
const DEFAULT_TIMEOUT_MS = 60_000;
const TIMEOUT_SLACK_MS = 30_000; // added to a timeout that the operation itself carries
const ID = /^[A-Za-z0-9._:-]{1,128}$/;
const IDEMPOTENCY_KEY = /^[a-z0-9][a-z0-9-]{7,62}$/;
const TOKEN = /^[\x21-\x7e]+$/; // printable ASCII with no space, so that it fits a header

/**
 * An operation failed. `code` is the spec's error code and is authoritative; `status` is the HTTP
 * status of the response, or 0 when the client refused the call or got no response. `outcome` says
 * whether the operation had any effect: `failed` means none, `unknown` means that it may have.
 * The message never holds the token.
 */
export class SpsError extends Error {
  readonly code: ErrorCode;
  readonly status: number;
  readonly outcome: Outcome;
  readonly retryAfterSeconds: number | undefined;
  readonly failedStep: number | undefined;
  readonly field: string | undefined;

  constructor(
    code: ErrorCode,
    message: string,
    details: {
      status?: number;
      outcome?: Outcome;
      retryAfterSeconds?: number;
      failedStep?: number;
      field?: string;
    } = {},
  ) {
    super(message);
    this.name = "SpsError";
    this.code = code;
    this.status = details.status ?? 0;
    this.outcome = details.outcome ?? "failed";
    this.retryAfterSeconds = details.retryAfterSeconds;
    this.failedStep = details.failedStep;
    this.field = details.field;
  }

  /** The party at fault, which the code fixes whatever the message says. */
  get fault(): Fault {
    return ERRORS[this.code].fault;
  }
}

export interface SpsClientOptions {
  /** The provider's base URL, such as `https://api.example.com/sps`. Every path is relative to it. */
  baseUrl: string;
  /** The account's bearer token. It is sent only in the `Authorization` header. */
  token: string;
  /** A replacement for the global `fetch`, for a proxy or a test. */
  fetch?: typeof fetch;
  /** Accept plain `http://` for a host that is not loopback. Off by default. */
  allowPlainHttp?: boolean;
}

export interface RequestOptions {
  query?: Iterable<readonly [string, string | number]>;
  /** A JSON request body. */
  body?: unknown;
  headers?: Record<string, string>;
  /** Statuses that count as success. The default is 200. */
  expect?: readonly number[];
  /** How long to wait for the response, in milliseconds. */
  timeoutMs?: number;
  signal?: AbortSignal;
}

export interface WriteOptions {
  /** The body size in bytes. Required for a stream; for a `Uint8Array` it is the array's length. */
  size?: number;
  /** The named user who creates the file (needs the `user_selection` section). */
  user?: string;
  signal?: AbortSignal;
}

function isLoopback(host: string): boolean {
  const name = host.startsWith("[") ? host.slice(1, -1) : host;
  return name === "localhost" || /^127(\.\d{1,3}){3}$/.test(name) || name === "::1";
}

function checkId(value: string, what: string): string {
  if (!ID.test(value) || value === "." || value === "..") {
    throw new SpsError("invalid_request", `${what} is not a valid id`);
  }
  return value;
}

function checkKey(key: string): string {
  if (!IDEMPOTENCY_KEY.test(key)) {
    throw new SpsError("invalid_request", "idempotencyKey is not a valid key");
  }
  return key;
}

function parseBaseUrl(baseUrl: string, allowPlainHttp: boolean): string {
  let url: URL;
  try {
    url = new URL(baseUrl);
  } catch {
    throw new SpsError("invalid_request", "baseUrl must be an http:// or https:// URL");
  }
  if ((url.protocol !== "http:" && url.protocol !== "https:") || !url.hostname) {
    throw new SpsError("invalid_request", "baseUrl must be an http:// or https:// URL");
  }
  // The URL parser drops an empty `@`, `?` or `#`, so look at the text that the caller gave.
  if (url.username || url.password || /^[^/]*\/\/[^/?#]*@/.test(baseUrl) || /[?#]/.test(baseUrl)) {
    throw new SpsError("invalid_request", "baseUrl must have no credentials, query or fragment");
  }
  if (url.protocol === "http:" && !allowPlainHttp && !isLoopback(url.hostname)) {
    throw new SpsError("invalid_request", "plain HTTP is allowed only for loopback");
  }
  return `${url.origin}${url.pathname}`.replace(/\/+$/, "");
}

/** The whole body as text, at most `limit` bytes; the body is cancelled when it is longer. */
async function readText(response: Response, limit: number): Promise<string> {
  if (response.body === null) return "";
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > limit) {
      await reader.cancel();
      throw new SpsError("provider_error", "The response body is too large", {
        status: response.status,
        outcome: "unknown",
      });
    }
    chunks.push(value);
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder().decode(bytes);
}

/** Whether a discovery class is one that this version reads: it runs Linux, which is the default. */
function runsLinux(sandboxClass: unknown): boolean {
  const system = (sandboxClass as { system?: unknown } | null)?.system;
  return system === undefined || system === "linux";
}

/** A stream that passes `source` through and fails unless it carries exactly `size` bytes. */
function exactly(source: ReadableStream<Uint8Array>, size: number): ReadableStream<Uint8Array> {
  let seen = 0;
  return source.pipeThrough(
    new TransformStream<Uint8Array, Uint8Array>({
      transform(chunk, controller) {
        seen += chunk.byteLength;
        if (seen > size) {
          controller.error(new SpsError("invalid_request", "The data is longer than size"));
          return;
        }
        controller.enqueue(chunk);
      },
      flush(controller) {
        if (seen !== size) {
          controller.error(new SpsError("invalid_request", "The data is shorter than size"));
        }
      },
    }),
  );
}

export class SpsClient {
  readonly baseUrl: string;
  // A private field: it is not listed by `console.log`, `JSON.stringify` or `Object.keys`.
  readonly #token: string;
  readonly #fetch: typeof fetch;

  constructor(options: SpsClientOptions) {
    this.baseUrl = parseBaseUrl(options.baseUrl, options.allowPlainHttp ?? false);
    if (!TOKEN.test(options.token)) {
      throw new SpsError("unauthenticated", "The token is empty or not a valid bearer token");
    }
    this.#token = options.token;
    this.#fetch = options.fetch ?? ((input, init) => fetch(input, init));
  }

  toString(): string {
    return `<SpsClient ${this.baseUrl} (token hidden)>`;
  }

  // --- plumbing -------------------------------------------------------------------------------

  #scrub(text: string): string {
    return text.split(this.#token).join("[redacted]");
  }

  /** Send one request and return the response with its body unread when its status is expected. */
  async #send(
    method: string,
    path: string,
    init: {
      query?: Iterable<readonly [string, string | number]>;
      body?: BodyInit | null;
      headers?: Record<string, string>;
      expect?: readonly number[];
      timeoutMs?: number;
      signal?: AbortSignal;
      duplex?: boolean;
    },
  ): Promise<Response> {
    const parameters = new URLSearchParams();
    for (const [name, value] of init.query ?? []) parameters.append(name, String(value));
    const search = parameters.size > 0 ? `?${parameters.toString()}` : "";
    const signals: AbortSignal[] = [];
    if (init.timeoutMs !== undefined) signals.push(AbortSignal.timeout(init.timeoutMs));
    if (init.signal !== undefined) signals.push(init.signal);
    const request: RequestInit & { duplex?: "half" } = {
      method,
      headers: {
        Accept: "application/json, application/octet-stream",
        "Accept-Encoding": "identity",
        ...init.headers,
        Authorization: `Bearer ${this.#token}`,
      },
      redirect: "manual",
      body: init.body ?? null,
      ...(signals.length > 0 ? { signal: AbortSignal.any(signals) } : {}),
      ...(init.duplex ? { duplex: "half" as const } : {}),
    };
    let response: Response;
    try {
      response = await this.#fetch(`${this.baseUrl}${path}${search}`, request);
    } catch (error) {
      throw transportError(error, init.signal);
    }
    if ((init.expect ?? [200]).includes(response.status)) return response;
    try {
      throw await this.#errorFor(response);
    } finally {
      await response.body?.cancel().catch(() => undefined);
    }
  }

  async #errorFor(response: Response): Promise<SpsError> {
    const status = response.status;
    if (response.type === "opaqueredirect" || (status >= 300 && status < 400)) {
      return new SpsError("provider_error", "The provider answered with a redirect", {
        status,
        outcome: "unknown",
      });
    }
    const unreadable = new SpsError(
      "provider_error",
      `The provider answered with HTTP ${status} and no valid error body`,
      { status, outcome: "unknown" },
    );
    let document: unknown;
    try {
      document = JSON.parse(await readText(response, MAX_ERROR_BYTES));
    } catch (error) {
      return error instanceof SpsError ? error : unreadable;
    }
    const error = (document as { error?: Partial<Api.Error> } | null)?.error;
    if (
      typeof error !== "object" ||
      error === null ||
      typeof error.code !== "string" ||
      !Object.hasOwn(ERRORS, error.code) ||
      typeof error.message !== "string"
    ) {
      return unreadable;
    }
    const code = error.code as ErrorCode;
    // The fault is fixed by the code: only a provider fault, or a streamed upload of the wrong
    // size (`invalid_request`), may have an unknown outcome.
    const outcome =
      error.outcome === "unknown" && (ERRORS[code].fault === "provider" || code === "invalid_request")
        ? "unknown"
        : "failed";
    const header = response.headers.get("Retry-After") ?? "";
    const retry =
      typeof error.retry_after_seconds === "number"
        ? error.retry_after_seconds
        : /^\d+$/.test(header)
          ? Number(header)
          : undefined;
    return new SpsError(code, this.#scrub(error.message.slice(0, 1024)), {
      status,
      outcome,
      ...(retry !== undefined ? { retryAfterSeconds: retry } : {}),
      ...(typeof error.failed_step === "number" ? { failedStep: error.failed_step } : {}),
      ...(typeof error.field === "string" ? { field: error.field } : {}),
    });
  }

  async #json<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
    const hasBody = options.body !== undefined;
    const response = await this.#send(method, path, {
      ...options,
      timeoutMs: options.timeoutMs ?? DEFAULT_TIMEOUT_MS,
      body: hasBody ? JSON.stringify(options.body) : null,
      headers: { ...(hasBody ? { "Content-Type": "application/json" } : {}), ...options.headers },
    });
    return this.#parse<T>(response);
  }

  /**
   * Call any operation that answers with JSON, such as an optional one. `path` starts with `/v1/`.
   * Name the result type from the generated file, for example
   * `client.request<Api.LabelsUpdateResponse>("PATCH", `/v1/sandboxes/${id}/labels`, { body })`.
   * A path segment that comes from a caller is the caller's to check: the typed methods check theirs.
   */
  async request<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
    return this.#json<T>(method, path, options);
  }

  static #sandbox(sandboxId: string, tail = ""): string {
    return `/v1/sandboxes/${checkId(sandboxId, "sandboxId")}${tail}`;
  }

  // --- required operations --------------------------------------------------------------------

  /**
   * `GET /v1/discovery`: what this account can create, and the prices. A class for another
   * system than Linux is left out (rule `provider-api/other-systems-left-out`).
   */
  async discovery(): Promise<Api.Discovery> {
    const discovery = await this.#json<Api.Discovery>("GET", "/v1/discovery");
    if (!Array.isArray(discovery?.classes)) return discovery;
    return { ...discovery, classes: discovery.classes.filter(runsLinux) };
  }

  /**
   * `POST /v1/sandboxes`. Repeating a call with the same `idempotencyKey` returns the first sandbox.
   * Without one, a key is generated: pass your own to retry after an `unknown` outcome.
   */
  async create(
    request: Api.CreateData["body"],
    options: { idempotencyKey?: string; signal?: AbortSignal } = {},
  ): Promise<Api.Sandbox> {
    const key = checkKey(options.idempotencyKey ?? crypto.randomUUID());
    return this.#json("POST", "/v1/sandboxes", {
      body: request,
      headers: { "Idempotency-Key": key },
      expect: [200, 201],
      ...(options.signal ? { signal: options.signal } : {}),
    });
  }

  /** `GET /v1/sandboxes/{sandbox_id}`. */
  async get(sandboxId: string): Promise<Api.Sandbox> {
    return this.#json("GET", SpsClient.#sandbox(sandboxId));
  }

  /** `GET /v1/sandboxes`: the sandboxes that have not ended, with every given label. */
  async list(options: { labels?: Record<string, string>; cursor?: string; limit?: number } = {}): Promise<Api.SandboxPage> {
    const query: [string, string | number][] = [];
    for (const [key, value] of Object.entries(options.labels ?? {})) {
      if (key === "" || key.includes("=")) {
        throw new SpsError("invalid_request", "A label filter key is empty or holds `=`");
      }
      query.push(["label", `${key}=${value}`]);
    }
    if (options.cursor !== undefined) query.push(["cursor", options.cursor]);
    if (options.limit !== undefined) query.push(["limit", options.limit]);
    return this.#json("GET", "/v1/sandboxes", { query });
  }

  /** `DELETE /v1/sandboxes/{sandbox_id}`: returns once the provider accepted it; repeating it succeeds. */
  async destroy(sandboxId: string): Promise<Api.DestroyResult> {
    return this.#json("DELETE", SpsClient.#sandbox(sandboxId));
  }

  /** `POST /v1/sandboxes/{sandbox_id}/run`: run a command and wait for its exit code and output. */
  async run(sandboxId: string, request: Api.RunData["body"]): Promise<Api.RunResult> {
    return this.#json("POST", SpsClient.#sandbox(sandboxId, "/run"), {
      body: request,
      timeoutMs: (request.timeout_ms ?? DEFAULT_TIMEOUT_MS) + TIMEOUT_SLACK_MS,
    });
  }

  /**
   * `GET /v1/sandboxes/{sandbox_id}/files?path=`: the file's bytes as a stream. A stream that ends
   * before the last byte fails with an error: it never yields a short file. Cancel it to stop early.
   */
  async filesRead(
    sandboxId: string,
    path: string,
    options: { signal?: AbortSignal } = {},
  ): Promise<ReadableStream<Uint8Array>> {
    const response = await this.#send("GET", SpsClient.#sandbox(sandboxId, "/files"), {
      query: [["path", path]],
      ...options,
    });
    const encoding = (response.headers.get("Content-Encoding") ?? "identity").toLowerCase();
    if (encoding !== "identity" || response.body === null) {
      await response.body?.cancel().catch(() => undefined);
      throw new SpsError("provider_error", "The file body is missing or has a content encoding", {
        status: response.status,
        outcome: "unknown",
      });
    }
    return response.body;
  }

  /**
   * `PUT /v1/sandboxes/{sandbox_id}/files?path=`: write the whole file. A stream needs `size`; a body
   * that is shorter or longer than `size` fails with `invalid_request` and outcome `unknown`.
   */
  async filesWrite(
    sandboxId: string,
    path: string,
    data: Uint8Array | ReadableStream<Uint8Array>,
    options: WriteOptions = {},
  ): Promise<Api.FileInfo> {
    const isStream = !(data instanceof Uint8Array);
    const size = options.size ?? (isStream ? undefined : data.byteLength);
    if (size === undefined || !Number.isSafeInteger(size) || size < 0) {
      throw new SpsError("invalid_request", "size must be a non-negative integer, and a stream needs it");
    }
    if (!isStream && data.byteLength !== size) {
      throw new SpsError("invalid_request", "The data is not size bytes long");
    }
    const query: [string, string][] = [["path", path]];
    if (options.user !== undefined) query.push(["user", options.user]);
    const response = await this.#send("PUT", SpsClient.#sandbox(sandboxId, "/files"), {
      query,
      body: isStream ? exactly(data, size) : (data as Uint8Array<ArrayBuffer>),
      headers: { "Content-Type": "application/octet-stream", "Content-Length": String(size) },
      duplex: isStream,
      ...(options.signal ? { signal: options.signal } : {}),
    });
    return this.#parse<Api.FileInfo>(response);
  }

  /** `POST /v1/sandboxes/{sandbox_id}/processes`: start a background process; returns at once. */
  async processStart(sandboxId: string, request: Api.ProcessStartData["body"]): Promise<Api.Process> {
    return this.#json("POST", SpsClient.#sandbox(sandboxId, "/processes"), { body: request });
  }

  /** `GET .../processes/{process_id}/output`: new output since `cursor`, and the exit status. */
  async processOutput(
    sandboxId: string,
    processId: string,
    options: { cursor?: string; waitMs?: number } = {},
  ): Promise<Api.OutputPage> {
    const waitMs = options.waitMs ?? 0;
    const query: [string, string | number][] = [["wait_ms", waitMs]];
    if (options.cursor !== undefined) query.push(["cursor", options.cursor]);
    return this.#json(
      "GET",
      SpsClient.#sandbox(sandboxId, `/processes/${checkId(processId, "processId")}/output`),
      { query, timeoutMs: waitMs + TIMEOUT_SLACK_MS },
    );
  }

  /** `GET /v1/sandboxes/{sandbox_id}/cost`: what the sandbox cost so far, or finally. */
  async cost(sandboxId: string, options: { createdAt?: string } = {}): Promise<Api.Cost> {
    const query = options.createdAt === undefined ? [] : [["created_at", options.createdAt] as const];
    return this.#json("GET", SpsClient.#sandbox(sandboxId, "/cost"), { query });
  }

  async #parse<T>(response: Response): Promise<T> {
    try {
      return JSON.parse(await readText(response, MAX_JSON_BYTES)) as T;
    } catch (error) {
      if (error instanceof SpsError) throw error;
      throw new SpsError("provider_error", "The response was not valid JSON", {
        status: response.status,
        outcome: "unknown",
      });
    }
  }
}

/** The error for a failed connection. The text names the kind of failure only: the library's own
 * message may quote a URL or a header. */
function transportError(error: unknown, signal: AbortSignal | undefined): SpsError {
  if (error instanceof SpsError) return error;
  const name = error instanceof Error ? error.name : "Error";
  if (signal?.aborted) {
    return new SpsError("unavailable", "The call was cancelled", { outcome: "unknown" });
  }
  if (name === "TimeoutError" || name === "AbortError") {
    return new SpsError("timeout", `The provider did not answer in time (${name})`, { outcome: "unknown" });
  }
  return new SpsError("provider_error", `The connection to the provider failed (${name})`, {
    outcome: "unknown",
  });
}
