import { Field, Input, Select, Textarea } from ".";

/** Renders a catalogue item's field definitions. */
export default function DynamicForm({ fields, values, onChange, errors = {} }) {
  const set = (key, v) => onChange({ ...values, [key]: v });
  return (
    <div className="space-y-3">
      {fields.map((f) => (
        <Field key={f.key} label={`${f.label}${f.required ? " *" : ""}`} error={errors[f.key]}>
          {f.kind === "select" ? (
            <Select value={values[f.key] ?? ""} onChange={(e) => set(f.key, e.target.value)}>
              <option value="">Choose...</option>
              {f.options.map((o) => <option key={o}>{o}</option>)}
            </Select>
          ) : f.kind === "longtext" ? (
            <Textarea value={values[f.key] ?? ""} placeholder={f.placeholder ?? ""} onChange={(e) => set(f.key, e.target.value)} />
          ) : (
            <Input type={f.kind === "date" ? "date" : f.kind === "number" ? "number" : "text"}
              value={values[f.key] ?? ""} placeholder={f.placeholder ?? ""} onChange={(e) => set(f.key, e.target.value)} />
          )}
        </Field>
      ))}
    </div>
  );
}
