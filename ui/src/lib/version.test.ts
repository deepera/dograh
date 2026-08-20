import { describe, expect, it } from "vitest";

import { formatVersion, shortCommit } from "./version";

describe("formatVersion", () => {
  it("writes the sub version in parentheses after the main one", () => {
    expect(formatVersion("1.45.0", "shuwa-0.0.4")).toBe("v1.45.0 (shuwa-0.0.4)");
  });

  it("omits the parenthetical when the sub version is unknown", () => {
    // The backend is unreachable, or predates the field. "(unknown)" would read
    // as a fault in the version rather than in the connection.
    expect(formatVersion("1.45.0", "unknown")).toBe("v1.45.0");
    expect(formatVersion("1.45.0", undefined)).toBe("v1.45.0");
    expect(formatVersion("1.45.0", "")).toBe("v1.45.0");
  });

  it("falls back to dev when the main version is missing", () => {
    expect(formatVersion(undefined, "shuwa-0.0.4")).toBe("vdev (shuwa-0.0.4)");
  });
});

describe("shortCommit", () => {
  it("shortens a full sha to twelve characters", () => {
    expect(shortCommit("6402956a1977422ecdecfe4d144a68d13d8d2711")).toBe("6402956a1977");
  });

  it("keeps the dirty marker, which is the point of showing it", () => {
    expect(shortCommit("6402956a1977422ecdecfe4d144a68d13d8d2711-dirty")).toBe(
      "6402956a1977-dirty",
    );
  });

  it("passes unknown through untouched", () => {
    expect(shortCommit("unknown")).toBe("unknown");
    expect(shortCommit(undefined)).toBe("unknown");
  });
});
