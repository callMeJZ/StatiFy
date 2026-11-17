import { act, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DatasetDetailPage, DatasetListPage } from "./DatasetPages";
import { ReportsPage } from "./ReportPages";
import { api } from "../services/api";
import { navigate } from "../routes";
import type { Dataset, DatasetDetail, DatasetPreview, DatasetSummary } from "../types/api";

vi.mock("../services/api", () => ({ api: { deleteDataset: vi.fn(), deleteReport: vi.fn(), getDataset: vi.fn(), previewDataset: vi.fn(), summarizeDataset: vi.fn() } }));
vi.mock("../routes", () => ({ navigate: vi.fn() }));

const dataset: Dataset = { id: "study-1", name: "Student study", source_type: "csv", row_count: 42, column_count: 3, created_at: "2026-10-13", updated_at: "2026-10-13" };
const other: Dataset = { ...dataset, id: "study-2", name: "Other study" };
let container: HTMLDivElement;
let root: Root;
const originalShowModal = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, "showModal");
const originalClose = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, "close");

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", { configurable: true, value: function (this: HTMLDialogElement) { this.open = true; } });
  Object.defineProperty(HTMLDialogElement.prototype, "close", { configurable: true, value: function (this: HTMLDialogElement) { this.open = false; } });
  container = document.createElement("div"); document.body.append(container); root = createRoot(container);
});
afterEach(async () => {
  await act(async () => root.unmount()); container.remove(); vi.resetAllMocks(); vi.unstubAllGlobals();
  if (originalShowModal) Object.defineProperty(HTMLDialogElement.prototype, "showModal", originalShowModal);
  else delete (HTMLDialogElement.prototype as Partial<HTMLDialogElement>).showModal;
  if (originalClose) Object.defineProperty(HTMLDialogElement.prototype, "close", originalClose);
  else delete (HTMLDialogElement.prototype as Partial<HTMLDialogElement>).close;
});

const render = async (node: ReactNode) => { await act(async () => root.render(node)); };
const click = async (selector: string) => { await act(async () => container.querySelector<HTMLButtonElement>(selector)!.click()); };

describe("dataset and report deletion", () => {
  it("cancels without deleting, retries failures, and removes only the confirmed dataset", async () => {
    const refresh = vi.fn();
    await render(<DatasetListPage datasets={[dataset, other]} loading={false} search="" onRefresh={refresh} />);
    expect(container.querySelector("a button")).toBeNull();
    await click('[aria-label="Delete dataset Student study"]');
    expect(navigate).not.toHaveBeenCalled();
    expect(container.querySelector("dialog")?.textContent).toContain("saved analyses, and generated reports");
    expect(document.activeElement?.textContent).toBe("Cancel");
    await click(".delete-dialog-actions .button-outline");
    expect(api.deleteDataset).not.toHaveBeenCalled();
    expect(container.querySelector("dialog")).toBeNull();
    await click('[aria-label="Delete dataset Student study"]');
    vi.mocked(api.deleteDataset).mockRejectedValueOnce(new Error("Could not remove PDF file"));
    await click(".delete-dialog-actions .button-danger");
    expect(container.querySelector('[role="alert"]')?.textContent).toContain("Could not remove PDF file");
    expect(container.querySelectorAll(".dataset-list-row")).toHaveLength(2);
    expect(refresh).not.toHaveBeenCalled();
    vi.mocked(api.deleteDataset).mockResolvedValueOnce(undefined);
    await click(".delete-dialog-actions .button-danger");
    expect(api.deleteDataset).toHaveBeenLastCalledWith(dataset.id);
    expect(refresh).toHaveBeenCalledOnce();
    expect(container.querySelectorAll(".dataset-list-row")).toHaveLength(1);
    expect(container.querySelector(".dataset-list-row")?.textContent).toContain(other.name);
    expect(container.querySelector("dialog")).toBeNull();
  });

  it("waits for report deletion, blocks repeat requests and Escape while busy, and preserves the other report", async () => {
    const refresh = vi.fn();
    const reports = ["one", "two"].map((id) => ({ id, dataset_id: dataset.id, name: `Report ${id}`, created_at: "2026-10-13" }));
    await render(<ReportsPage data={{ datasets: [dataset], results: {}, reports: { [dataset.id]: reports } }} loading={false} onRefresh={refresh} />);
    await click('[aria-label="Delete report Report one"]');
    let finish!: () => void;
    vi.mocked(api.deleteReport).mockImplementationOnce(() => new Promise<void>((resolve) => { finish = resolve; }));
    await click(".delete-dialog-actions .button-danger");
    await click(".delete-dialog-actions .button-danger");
    expect(api.deleteReport).toHaveBeenCalledOnce();
    expect(api.deleteReport).toHaveBeenCalledWith(dataset.id, "one");
    expect(container.querySelector<HTMLButtonElement>(".delete-dialog-actions .button-outline")!.disabled).toBe(true);
    await act(async () => container.querySelector("dialog")!.dispatchEvent(new Event("cancel", { cancelable: true, bubbles: true })));
    expect(container.querySelector("dialog")).not.toBeNull();
    expect(refresh).not.toHaveBeenCalled();
    await act(async () => finish());
    expect(refresh).toHaveBeenCalledOnce();
    expect(container.querySelectorAll(".report-list-item")).toHaveLength(1);
    expect(container.querySelector(".report-list-item")?.textContent).toContain("Report two");
  });

  it("returns to the dataset list after deletion from a dataset's detail page", async () => {
    const refresh = vi.fn();
    const detail: DatasetDetail = { ...dataset, columns: [] };
    const preview: DatasetPreview = { dataset_id: dataset.id, columns: [], rows: [], offset: 0, limit: 20, total_rows: 42 };
    const summary: DatasetSummary = { dataset_id: dataset.id, columns: [], row_count: 42, column_count: 3, has_invalid_values: false, has_missing_values: false };
    vi.mocked(api.getDataset).mockResolvedValue(detail);
    vi.mocked(api.previewDataset).mockResolvedValue(preview);
    vi.mocked(api.summarizeDataset).mockResolvedValue(summary);
    vi.mocked(api.deleteDataset).mockResolvedValue(undefined);
    await render(<DatasetDetailPage datasetId={dataset.id} onRefresh={refresh} />);
    await click(".page-actions .button-danger");
    await click(".delete-dialog-actions .button-danger");
    expect(api.deleteDataset).toHaveBeenCalledWith(dataset.id);
    expect(refresh).toHaveBeenCalledOnce();
    expect(navigate).toHaveBeenCalledWith("/datasets");
  });
});
