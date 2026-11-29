// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

/** A `fetch` that records each request and answers from a queue. */

export interface Recorded {
  method: string;
  url: URL;
  headers: Headers;
  /** The request body as bytes, whatever its type; empty when there was none. */
  body: Uint8Array;
  redirect: string | undefined;
}

export type Answer = Response | ((request: Recorded) => Response | Promise<Response>) | Error;

async function bytesOf(body: unknown): Promise<Uint8Array> {
  if (body === null || body === undefined) return new Uint8Array();
  if (typeof body === "string") return new TextEncoder().encode(body);
  if (body instanceof Uint8Array) return body;
  if (body instanceof ReadableStream) return new Uint8Array(await new Response(body).arrayBuffer());
  throw new Error("unexpected request body type");
}

export function fakeFetch(...answers: Answer[]): {
  fetch: typeof fetch;
  calls: Recorded[];
} {
  const calls: Recorded[] = [];
  const queue = [...answers];
  const fake = async (input: string | URL | Request, init?: RequestInit): Promise<Response> => {
    const recorded: Recorded = {
      method: init?.method ?? "GET",
      url: new URL(String(input)),
      headers: new Headers(init?.headers),
      body: await bytesOf(init?.body),
      redirect: init?.redirect,
    };
    calls.push(recorded);
    const next = queue.shift();
    if (next === undefined) throw new Error("no answer queued");
    if (next instanceof Error) throw next;
    return typeof next === "function" ? next(recorded) : next;
  };
  return { fetch: fake as typeof fetch, calls };
}

export function json(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

export function errorBody(
  code: string,
  message: string,
  status: number,
  extra: Record<string, unknown> = {},
  headers: Record<string, string> = {},
): Response {
  return json({ error: { code, message, outcome: "failed", ...extra } }, status, headers);
}

export function text(bytes: Uint8Array | string, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(bytes as BodyInit, { status, headers });
}

export function decode(bytes: Uint8Array): string {
  return new TextDecoder().decode(bytes);
}
