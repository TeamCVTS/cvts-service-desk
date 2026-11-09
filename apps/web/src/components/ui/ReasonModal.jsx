import { useState } from "react";
import { Button, ErrorNote, Field, Modal, Textarea } from ".";

/** Asks for free text (reason / summary) before a status change. */
export default function ReasonModal({ title, label, confirmLabel = "Confirm", tone = "primary", required = true, hint, onConfirm, onClose }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function go() {
    if (required && !text.trim()) return setError(`${label} is required.`);
    setBusy(true);
    setError("");
    try {
      await onConfirm(text.trim());
      onClose();
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }
  return (
    <Modal title={title} onClose={onClose}
      footer={<><Button onClick={onClose}>Back</Button><Button tone={tone} busy={busy} onClick={go}>{confirmLabel}</Button></>}>
      <Field label={label} hint={hint}><Textarea autoFocus value={text} onChange={(e) => setText(e.target.value)} /></Field>
      <ErrorNote>{error}</ErrorNote>
    </Modal>
  );
}
