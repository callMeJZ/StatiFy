import { useEffect, useId, useRef, useState } from "react";
import { Icon } from "./Icons";

export function ConfirmDeleteDialog({ kind, name, onConfirm, onCancel }: {
  kind: "dataset" | "report";
  name: string;
  onConfirm: () => Promise<void>;
  onCancel: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const inFlight = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const id = useId();
  useEffect(() => {
    const element = dialog.current!;
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    element.showModal();
    cancel.current?.focus();
    return () => { element.close(); if (previous?.isConnected) previous.focus(); };
  }, []);

  async function remove() {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true); setError("");
    try { await onConfirm(); onCancel(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : `Could not delete this ${kind}. Please try again.`); }
    finally { inFlight.current = false; setBusy(false); }
  }

  return <dialog ref={dialog} className="delete-dialog" role="alertdialog" aria-labelledby={`${id}-title`} aria-describedby={`${id}-description`} aria-busy={busy} onCancel={(event) => { event.preventDefault(); if (!inFlight.current) onCancel(); }}>
    <div className="delete-dialog-heading"><span className="delete-dialog-icon"><Icon name="trash" size={23} /></span><button type="button" className="icon-button" disabled={busy} onClick={onCancel} aria-label="Close delete confirmation"><Icon name="close" size={18} /></button></div>
    <h2 id={`${id}-title`}>Delete {kind}?</h2>
    <p className="delete-item-name">{name}</p>
    <p id={`${id}-description`}>{kind === "dataset" ? "This permanently removes this dataset, its rows and columns, saved analyses, and generated reports." : "This permanently removes this generated report and its stored PDF. Your dataset and saved analyses stay available."} This cannot be undone.</p>
    {error && <p className="form-error" role="alert">{error}</p>}
    <div className="delete-dialog-actions"><button ref={cancel} type="button" className="button button-outline" disabled={busy} onClick={onCancel}>Cancel</button><button type="button" className="button button-danger" disabled={busy} onClick={() => void remove()}>{busy ? "Deleting…" : `Delete ${kind}`}<Icon name="trash" size={16} /></button></div>
  </dialog>;
}
