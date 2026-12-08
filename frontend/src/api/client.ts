export class RequestFailed extends Error {
  readonly status: number;
  readonly body: unknown;

  constructor(status: number, body: unknown) {
    super(`The request failed with status ${String(status)}`);
    this.status = status;
    this.body = body;
  }
}

async function request<T>(address: string, init?: RequestInit): Promise<T> {
  const response = await fetch(address, init);
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    throw new RequestFailed(response.status, body);
  }
  return response.json().then((body: T) => body);
}

export function read<T>(address: string): Promise<T> {
  return request<T>(address);
}

export function post<T>(address: string, body: object): Promise<T> {
  const headers = { "Content-Type": "application/json" };
  return request<T>(address, { method: "POST", headers, body: JSON.stringify(body) });
}

export function patch<T>(address: string, token: string, change: object | FormData): Promise<T> {
  const headers: Record<string, string> = { "X-CSRFToken": token };
  const isForm = change instanceof FormData;
  if (!isForm) {
    headers["Content-Type"] = "application/json";
  }
  const body = isForm ? change : JSON.stringify(change);
  return request<T>(address, { method: "PATCH", headers, body });
}
