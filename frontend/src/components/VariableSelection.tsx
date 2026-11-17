import { useId } from "react";

export type VariableMode = "one" | "two" | "multiple";
export function variableSelectionValid(mode: VariableMode, values: string[]) {
  const count = values.filter(Boolean).length;
  return new Set(values.filter(Boolean)).size === count && (mode === "multiple" ? count >= 3 && count <= 11 : count === (mode === "two" ? 2 : 1));
}

export function VariableSelection({ columns, values, onChange, mode, onModeChange, disabled = false }: {
  columns: { name: string; variable_type?: string | null }[];
  values: string[];
  onChange: (values: string[]) => void;
  mode: VariableMode;
  onModeChange: (mode: VariableMode) => void;
  disabled?: boolean;
}) {
  const hint = useId();
  return <div className="variable-selection">
    <label className="field-label">How many variables?<select value={mode} disabled={disabled} onChange={(event) => {
      const next = event.target.value as VariableMode;
      onModeChange(next);
      onChange(next === "multiple" ? values.filter(Boolean) : next === "two" ? [values[0] ?? "", values[1] ?? ""] : [values[0] ?? ""]);
    }}><option value="one">One variable</option><option value="two">Two variables</option><option value="multiple">Multiple variables (3–11)</option></select></label>
    <p className="form-help" id={hint}>These selections suggest suitable methods. Choose dependent and independent variable roles when you set up the analysis below.</p>
    {mode === "multiple" ? <fieldset className="variable-fieldset" aria-describedby={hint} disabled={disabled}><legend>Choose variables ({values.filter(Boolean).length}/11 selected)</legend><div className="variable-checklist">{columns.map((column) => <label className="variable-checkbox" key={column.name}><input type="checkbox" checked={values.includes(column.name)} disabled={!values.includes(column.name) && values.length >= 11} onChange={(event) => onChange(event.target.checked ? [...values.filter(Boolean), column.name] : values.filter((value) => value !== column.name))} /><span>{column.name}<small>{column.variable_type ?? "unclassified"}</small></span></label>)}</div><p className="form-help">Select at least three variables. Multiple linear regression requires one numerical outcome and at least two numerical predictors.</p></fieldset> : Array.from({ length: mode === "two" ? 2 : 1 }, (_, index) => <label className="field-label" key={index}>{mode === "one" ? "Variable" : index === 0 ? "First variable" : "Second variable"}<select value={values[index] ?? ""} disabled={disabled} required onChange={(event) => {
      const next = [...values]; next[index] = event.target.value; onChange(next);
    }}><option value="">Choose a variable</option>{columns.filter((column) => !values.some((value, position) => position !== index && value === column.name)).map((column) => <option key={column.name} value={column.name}>{column.name} · {column.variable_type ?? "unclassified"}</option>)}</select></label>)}
  </div>;
}
