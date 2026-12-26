import { describe, expect, it, vi } from "vitest";
import type { SignLandmarks } from "../types/landmarks";
import { matchSigns, resolveSigns } from "./landmarkSequence";

const CATALOG = ["Goodmorning", "Good", "Hello", "Thankyou", "Water"];
const data = { body: [[[0, 0, 1]]] } as unknown as SignLandmarks;

describe("matchSigns", () => {
  it("matches ignoring case and punctuation, joining phrases", () => {
    const found = matchSigns(["GOOD", "MORNING", "THANK_YOU", "WATER"], CATALOG);
    expect(found.map((m) => m.sign)).toEqual(["Goodmorning", "Thankyou", "Water"]);
    expect(found.map((m) => m.position)).toEqual([0, 1, 2]);
  });

  it("leaves missing signs missing, with no near matches", () => {
    const found = matchSigns(["WATERS", "BOOK"], CATALOG);
    expect(found.map((m) => m.sign)).toEqual([null, null]);
  });
});

describe("resolveSigns", () => {
  it("keeps order, fetches repeats once and marks missing signs", async () => {
    const fetchSign = vi.fn().mockResolvedValue(data);
    const result = await resolveSigns(
      matchSigns(["WATER", "BOOK", "WATER"], CATALOG),
      fetchSign,
    );
    expect(result.map((r) => r.status)).toEqual(["ready", "unavailable", "ready"]);
    expect(fetchSign).toHaveBeenCalledTimes(1);
  });

  it("reports a failed request without losing the other signs", async () => {
    const result = await resolveSigns(
      matchSigns(["HELLO", "WATER"], CATALOG),
      async (name) => {
        if (name === "Hello") throw new Error("HTTP 500");
        return data;
      },
    );
    expect(result[0]).toMatchObject({ status: "failed", message: "HTTP 500" });
    expect(result[1].status).toBe("ready");
  });

  it("rejects when a newer request has aborted this one", async () => {
    const controller = new AbortController();
    const pending = resolveSigns(
      matchSigns(["WATER"], CATALOG),
      async () => data,
      controller.signal,
    );
    controller.abort();
    await expect(pending).rejects.toThrow();
  });
});
