export class RequestFailed extends Error {
  readonly status: number;
  readonly body: unknown;

  constructor(status: number, body: unknown) {
    super(`The request failed with status ${String(status)}`);
    this.status = status;
    this.body = body;
  }
}

// Django reads a visitor's session cookie on every write, so it must see this too,
// proving the request came from the shop's own page rather than another site.
function csrfToken(): string | null {
  const value = /(?:^|; )csrftoken=([^;]+)/.exec(document.cookie)?.[1];
  return value === undefined ? null : decodeURIComponent(value);
}

async function rawRequest(address: string, init?: RequestInit): Promise<Response> {
  const headers = new Headers(init?.headers);
  if (init?.method !== undefined && init.method !== "GET" && !headers.has("X-CSRFToken")) {
    const token = csrfToken();
    if (token !== null) {
      headers.set("X-CSRFToken", token);
    }
  }
  const response = await fetch(address, { ...init, headers });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    throw new RequestFailed(response.status, body);
  }
  return response;
}

async function request<T>(address: string, init?: RequestInit): Promise<T> {
  const response = await rawRequest(address, init);
  return response.json().then((body: T) => body);
}

export function read<T>(address: string): Promise<T> {
  return request<T>(address);
}

export function post<T>(address: string, body: object): Promise<T> {
  const headers = { "Content-Type": "application/json" };
  return request<T>(address, { method: "POST", headers, body: JSON.stringify(body) });
}

/** Flattens a DRF validation error body, nested under its field names, into sentences. */
export function errorSentences(body: unknown): string[] {
  if (typeof body === "string") return [body];
  if (typeof body !== "object" || body === null) return [];
  return Object.values(body).flatMap(errorSentences);
}

function written<T>(
  method: "POST" | "PATCH",
  address: string,
  token: string,
  change: object | FormData,
): Promise<T> {
  const headers: Record<string, string> = { "X-CSRFToken": token };
  const isForm = change instanceof FormData;
  if (!isForm) {
    headers["Content-Type"] = "application/json";
  }
  const body = isForm ? change : JSON.stringify(change);
  return request<T>(address, { method, headers, body });
}

export function patch<T>(address: string, token: string, change: object | FormData): Promise<T> {
  return written<T>("PATCH", address, token, change);
}

export function create<T>(address: string, token: string, change: object | FormData): Promise<T> {
  return written<T>("POST", address, token, change);
}

export function destroy(address: string, token: string): Promise<null> {
  return rawRequest(address, { method: "DELETE", headers: { "X-CSRFToken": token } }).then(
    () => null,
  );
}
