import { describe, expect, it } from "vitest";
import { APP_NAME } from "./config";

describe("config", () => {
  it("has the product name", () => {
    expect(APP_NAME).toContain("ISL Avatar");
  });
});