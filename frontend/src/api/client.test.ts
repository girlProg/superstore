// A signed-in visitor's session cookie makes Django demand proof a write came from the
// shop's own page (FR-04's basket POST hits this for a staff member browsing the shop).
import { post, read } from "./client";

type FetchMock = ReturnType<typeof stubFetch>;

afterEach(() => {
  vi.unstubAllGlobals();
  document.cookie = "csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/";
});

function stubFetch() {
  const fetchMock = vi.fn<typeof fetch>();
  fetchMock.mockResolvedValue(new Response("{}", { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function sentHeaders(fetchMock: FetchMock): Headers {
  const call = fetchMock.mock.calls[0];
  if (call === undefined) {
    throw new Error("fetch was not called");
  }
  const [, init] = call;
  return new Headers(init?.headers);
}

test("a write sends the token read from the csrftoken cookie", async () => {
  document.cookie = "csrftoken=abc123";
  const fetchMock = stubFetch();

  await post("/api/v1/basket/", { items: [] });

  expect(sentHeaders(fetchMock).get("X-CSRFToken")).toBe("abc123");
});

test("a write sends no token when the cookie is not set", async () => {
  const fetchMock = stubFetch();

  await post("/api/v1/basket/", { items: [] });

  expect(sentHeaders(fetchMock).has("X-CSRFToken")).toBe(false);
});

test("a read sends no token even when the cookie is set", async () => {
  document.cookie = "csrftoken=abc123";
  const fetchMock = stubFetch();

  await read("/api/v1/store/");

  expect(sentHeaders(fetchMock).has("X-CSRFToken")).toBe(false);
});
