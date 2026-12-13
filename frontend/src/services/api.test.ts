import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, fetchSequence } from "./api";
import { MAX_GLOSSES, parseGlossInput } from "./glossInput";

afterEach(() => vi.unstubAllGlobals());

function stubFetch(impl: () => Promise<Response>) {
  vi.stubGlobal("fetch", vi.fn(impl));
}

describe("fetchSequence", () => {
  it("returns the plan from the server", async () => {
    const plan = {
      items: [],
      total_duration_ms: 0,
      transition_ms: 250,
      missing_count: 0,
      all_validated: false,
    };

    stubFetch(async () => new Response(JSON.stringify(plan), { status: 200 }));
    await expect(fetchSequence(["A"])).resolves.toEqual(plan);
  });

  it("sends the glosses as JSON to /api/sequence", async () => {
    const fetchMock = vi.fn(async () =>
      new Response(JSON.stringify({ items: [] }), { status: 200 }),
    );

    vi.stubGlobal("fetch", fetchMock);
    await fetchSequence(["TEST_WAVE", "TEST_YES"]);

    const [url, init] = fetchMock.mock.calls[0] as unknown as [
      string,
      RequestInit,
    ];

    expect(url).toBe("/api/sequence");
    expect(JSON.parse(init.body as string)).toEqual({
      glosses: ["TEST_WAVE", "TEST_YES"],
    });
  });

  it("explains when the server cannot be reached", async () => {
    stubFetch(async () => {
      throw new TypeError("Failed to fetch");
    });

    await expect(fetchSequence(["A"])).rejects.toThrow(/backend is running/);
  });

  it("explains a rejected gloss list (HTTP 422)", async () => {
    stubFetch(async () => new Response("{}", { status: 422 }));
    await expect(fetchSequence(["A"])).rejects.toThrow(/not accepted/);
  });

  it("reports other server errors", async () => {
    stubFetch(async () => new Response("oops", { status: 500 }));
    await expect(fetchSequence(["A"])).rejects.toThrow(/HTTP 500/);
  });

  it("rejects a reply that is not a plan", async () => {
    stubFetch(async () =>
      new Response(JSON.stringify({ hello: 1 }), { status: 200 }),
    );

    await expect(fetchSequence(["A"])).rejects.toBeInstanceOf(ApiError);
  });

  it("rejects a reply that is not JSON", async () => {
    stubFetch(async () => new Response("<html>", { status: 200 }));
    await expect(fetchSequence(["A"])).rejects.toBeInstanceOf(ApiError);
  });
});

describe("parseGlossInput", () => {
  it("splits on spaces and commas and ignores extra separators", () => {
    expect(parseGlossInput("  A, B   C,,D ")).toEqual(["A", "B", "C", "D"]);
  });

  it("returns an empty list for blank input", () => {
    expect(parseGlossInput("  , ")).toEqual([]);
  });

  it("exposes the same limit as the backend", () => {
    expect(MAX_GLOSSES).toBe(50);
  });
});