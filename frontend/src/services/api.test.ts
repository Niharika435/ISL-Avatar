import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, fetchGloss, fetchSequence, transcribeAudio } from "./api";
import { MAX_GLOSSES, MAX_TEXT_LENGTH, parseGlossInput } from "./glossInput";

afterEach(() => vi.unstubAllGlobals());

function stubFetch(impl: () => Promise<Response>) {
  vi.stubGlobal("fetch", vi.fn(impl));
}

const GLOSS_REPLY = {
  original_text: "Wave", normalized_text: "wave", is_question: false,
  items: [{ kind: "sign", gloss: "TEST_WAVE", source: "wave" }], glosses: ["TEST_WAVE"],
  dropped_words: [], unknown_words: [], rules_applied: [], rules_validated: false, fully_supported: true,
};

describe("fetchSequence", () => {
  it("returns the plan from the server", async () => {
    const plan = { items: [], total_duration_ms: 0, transition_ms: 250, missing_count: 0, all_validated: false };
    stubFetch(async () => new Response(JSON.stringify(plan), { status: 200 }));
    await expect(fetchSequence(["A"])).resolves.toEqual(plan);
  });

  it("sends the glosses as JSON to /api/sequence", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await fetchSequence(["TEST_WAVE", "TEST_YES"]);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/sequence");
    expect(JSON.parse(init.body as string)).toEqual({ glosses: ["TEST_WAVE", "TEST_YES"] });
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
    stubFetch(async () => new Response(JSON.stringify({ hello: 1 }), { status: 200 }));
    await expect(fetchSequence(["A"])).rejects.toBeInstanceOf(ApiError);
  });

  it("rejects a reply that is not JSON", async () => {
    stubFetch(async () => new Response("<html>", { status: 200 }));
    await expect(fetchSequence(["A"])).rejects.toBeInstanceOf(ApiError);
  });
});

describe("fetchGloss", () => {
  it("returns the translation from the server", async () => {
    stubFetch(async () => new Response(JSON.stringify(GLOSS_REPLY), { status: 200 }));
    await expect(fetchGloss("Wave")).resolves.toEqual(GLOSS_REPLY);
  });

  it("sends the text as JSON to /api/gloss", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify(GLOSS_REPLY), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await fetchGloss("Please wave");
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/gloss");
    expect(JSON.parse(init.body as string)).toEqual({ text: "Please wave" });
  });

  it("shows the server's own explanation when it gives one", async () => {
    stubFetch(async () => new Response(JSON.stringify({ detail: "The sentence is too long to translate at once." }), { status: 422 }));
    await expect(fetchGloss("x")).rejects.toThrow(/too long/);
  });

  it("falls back to a general message for a structured 422", async () => {
    stubFetch(async () => new Response(JSON.stringify({ detail: [{ msg: "bad" }] }), { status: 422 }));
    await expect(fetchGloss("x")).rejects.toThrow(/not accepted/);
  });

  it("explains when the server cannot be reached", async () => {
    stubFetch(async () => {
      throw new TypeError("Failed to fetch");
    });
    await expect(fetchGloss("x")).rejects.toThrow(/backend is running/);
  });

  it("rejects a reply in the wrong format", async () => {
    stubFetch(async () => new Response(JSON.stringify({ nope: true }), { status: 200 }));
    await expect(fetchGloss("x")).rejects.toBeInstanceOf(ApiError);
  });

  it("reports other server errors", async () => {
    stubFetch(async () => new Response("oops", { status: 503 }));
    await expect(fetchGloss("x")).rejects.toThrow(/HTTP 503/);
  });
});

describe("input helpers", () => {
  it("splits on spaces and commas and ignores extra separators", () => {
    expect(parseGlossInput("  A, B   C,,D ")).toEqual(["A", "B", "C", "D"]);
  });
  it("returns an empty list for blank input", () => {
    expect(parseGlossInput("  , ")).toEqual([]);
  });
  it("exposes the same limits as the backend", () => {
    expect(MAX_GLOSSES).toBe(50);
    expect(MAX_TEXT_LENGTH).toBe(300);
  });
});
describe("transcribeAudio", () => {
  const TRANSCRIPTION_REPLY = {
    text: "hello how are you",
    language: "en",
    confidence: 0.95,
    low_confidence: false,
  };

  it("returns the recognized speech from the server", async () => {
    stubFetch(async () =>
      new Response(JSON.stringify(TRANSCRIPTION_REPLY), { status: 200 }),
    );

    const audio = new Blob(["fake audio"], { type: "audio/webm" });

    await expect(transcribeAudio(audio)).resolves.toEqual(
      TRANSCRIPTION_REPLY,
    );
  });

  it("sends audio to /api/transcribe with the correct content type", async () => {
    const fetchMock = vi.fn(async () =>
      new Response(JSON.stringify(TRANSCRIPTION_REPLY), { status: 200 }),
    );

    vi.stubGlobal("fetch", fetchMock);

    const audio = new Blob(["fake audio"], { type: "audio/webm" });

    await transcribeAudio(audio);

    const [url, init] = fetchMock.mock.calls[0] as unknown as [
      string,
      RequestInit,
    ];

    expect(url).toBe("/api/transcribe");
    expect(init.method).toBe("POST");
    expect(init.headers).toEqual({ "Content-Type": "audio/webm" });
    expect(init.body).toBe(audio);
  });

  it("rejects an invalid transcription response", async () => {
    stubFetch(async () =>
      new Response(JSON.stringify({ invalid: true }), { status: 200 }),
    );

    const audio = new Blob(["fake audio"], { type: "audio/webm" });

    await expect(transcribeAudio(audio)).rejects.toBeInstanceOf(ApiError);
  });
});