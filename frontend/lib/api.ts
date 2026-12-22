export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code = "",
  ) {
    super(message);
  }
}

async function request(path: string, token: string | null, init: RequestInit = {}): Promise<Response> {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (init.body) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(API + path, { ...init, headers });
  } catch (error) {
    if (init.signal?.aborted) throw error;
    throw new ApiError(0, "Cannot reach the Twiggy server.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const invalid = body?.detail?.[0];
    const message =
      body?.error?.message ??
      (invalid ? `${invalid.loc.at(-1)}: ${invalid.msg}` : `The request failed (${response.status}).`);
    throw new ApiError(response.status, message, body?.error?.code ?? "");
  }
  return response;
}

export async function api<T>(path: string, token: string | null, method = "GET", body?: unknown): Promise<T> {
  const response = await request(path, token, { method, body: body === undefined ? undefined : JSON.stringify(body) });
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Server-sent events read with fetch, because EventSource cannot send the Authorization header. */
export async function* events<T>(path: string, token: string, init: RequestInit = {}): AsyncGenerator<T> {
  const response = await request(path, token, init);
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const parts = buffer.split("\n\n");
    buffer = parts.pop()!;
    for (const part of parts) {
      if (part.startsWith("data: ")) yield JSON.parse(part.slice(6)) as T;
    }
  }
}
