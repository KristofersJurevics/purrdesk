import { useState } from "react";
import { reopenTerminal, resumableSession } from "../app/actions";
import { t } from "../lib/dil";
import { useStore } from "../lib/store";

/** Süreç bitince: aynı bölmede yeniden aç ya da oturumu sürdür. */
export function EndedActions({ id }: { id: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const canResume = useStore((s) => resumableSession(id, s) !== null);
  const run = (resume: boolean) => {
    setBusy(true);
    setError("");
    reopenTerminal(id, resume).catch((e: Error) => {
      setError(e.message || t("Terminal açılamadı", "Could not open terminal"));
      setBusy(false);
    });
  };
  return (
    <>
      {canResume && <button type="button" className="btn" disabled={busy} onClick={() => run(true)}>{t("Oturumu sürdür", "Resume session")}</button>}
      <button type="button" className="btn" disabled={busy} onClick={() => run(false)}>{t("Yeniden aç", "Open again")}</button>
      {error && <span className="error-text" role="alert">{error}</span>}
    </>
  );
}
