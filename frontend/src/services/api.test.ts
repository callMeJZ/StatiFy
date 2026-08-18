import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "./api";

describe("FastAPI client", () => {
  afterEach(() => vi.restoreAllMocks());

  it("calls the FastAPI health endpoint", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "ok" }), { status: 200 })));
    await expect(api.health()).resolves.toEqual({ status: "ok" });
    expect(fetch).toHaveBeenCalledWith("http://localhost:8000/api/health", expect.any(Object));
  });
});

