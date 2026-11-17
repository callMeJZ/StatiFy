import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../services/api";
import type { Dataset } from "../types/api";
import { collectDatasetLibraries } from "./useDashboardData";

afterEach(() => vi.restoreAllMocks());
const datasets = Array.from({length:12},(_,i)=>({id:String(i),name:`Dataset ${i}`} as Dataset));

describe("paged library loading", () => {
  it("limits concurrency and retains successful collections after a partial failure", async () => {
    let active = 0; let maximum = 0;
    async function load(id:string, fail=false) {
      active++; maximum=Math.max(maximum,active);
      await new Promise((resolve)=>setTimeout(resolve,1)); active--;
      if (fail && id === "2") throw new Error("offline");
      return [];
    }
    vi.spyOn(api,"listResults").mockImplementation((id)=>load(id,true));
    vi.spyOn(api,"listReports").mockImplementation((id)=>load(id));
    const result=await collectDatasetLibraries(datasets);
    expect(maximum).toBeLessThanOrEqual(8);
    expect(Object.keys(result.results)).toHaveLength(11);
    expect(Object.keys(result.reports)).toHaveLength(12);
    expect(result.errors).toEqual(["Results for Dataset 2 could not load."]);
  });

  it("reuses current collections without refetching them", async () => {
    const saved=vi.spyOn(api,"listResults").mockResolvedValue([]);
    const reports=vi.spyOn(api,"listReports").mockResolvedValue([]);
    const cache=new Map();
    await collectDatasetLibraries(datasets,cache);
    await collectDatasetLibraries(datasets,cache);
    expect(saved).toHaveBeenCalledTimes(12);
    expect(reports).toHaveBeenCalledTimes(12);
  });
});
