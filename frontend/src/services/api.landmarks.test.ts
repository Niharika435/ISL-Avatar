import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, fetchLandmarkCatalog, fetchLandmarks } from "./api";

describe("fetchLandmarks", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("fetches and returns Hello landmarks", async () => {
    const mockData = {
      sign: "Hello",
      source: "mmpose",
      layout: "coco_wholebody_133",
      frames: 160,
      fps: 30,
      clip: "Hello__session101__clip021.npy",
      body: Array(160).fill(Array(17).fill([0, 0, 0])),
      left_hand: Array(160).fill(Array(21).fill([0, 0, 0])),
      right_hand: Array(160).fill(Array(21).fill([0, 0, 0])),
      notes: [],
    };

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => mockData,
      }),
    );

    const result = await fetchLandmarks("Hello");

    expect(result.sign).toBe("Hello");
    expect(result.source).toBe("mmpose");
    expect(result.body[0]).toHaveLength(17);
    expect(result.left_hand[0]).toHaveLength(21);
    expect(result.right_hand[0]).toHaveLength(21);
  });

  it("throws an error when landmarks are missing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
      }),
    );

    await expect(fetchLandmarks("Unknown")).rejects.toThrow(ApiError);
  });

  it("rejects invalid landmark responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({ sign: "Hello" }),
      }),
    );

    await expect(fetchLandmarks("Hello")).rejects.toThrow(ApiError);
  });
});
describe("fetchLandmarkCatalog", () => {
  it("returns the sign names", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ signs: ["Water"] })));
    await expect(fetchLandmarkCatalog()).resolves.toEqual(["Water"]);
  });

  it("rejects when the request fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("", { status: 500 })));
    await expect(fetchLandmarkCatalog()).rejects.toThrow("HTTP 500");
  });
});
