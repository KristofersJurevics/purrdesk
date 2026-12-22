// W1-D: API bütçe uyarıları. Ana ekranda dikkat satırı (%80 ve %100) ve eşik aşılınca tek seferlik bildirim.
import { useEffect, useRef } from "react";
import { Dot } from "../../components/ui";
import { KotaSeridi } from "../../components/KotaSeridi";
import { alertText, budgetAlerts, newAlerts } from "../../lib/apiAccounts";
import { kotaCopy } from "../../metin/kota";
import { useStore } from "../../lib/store";
import { t, uiLang } from "../../lib/dil";

export function BudgetStrip() {
  const accounts = useStore((s) => s.accounts);
  const quota = useStore((s) => s.quota);
  const go = useStore((s) => s.go);
  const alerts = budgetAlerts(accounts);
  const hasLocal = (quota?.local_usage?.length ?? 0) > 0;
  if (alerts.length === 0 && !hasLocal) return null;
  const copy = kotaCopy(uiLang());
  return (
    <div className="budget-strip-wrap" data-testid="butce-ve-kota-serit">
      {alerts.length > 0 && (
        <button type="button" className="comp-badge" data-testid="butce-satiri" onClick={() => go("panel", { panelId: "limit" })}
          aria-label={t(`API bütçe uyarısı: ${alerts.map(alertText).join("; ")}. Limit sayfasını aç`, `API budget warning: ${alerts.map(alertText).join("; ")}. Open the Limits page`)}>
          <Dot tone={alerts.some((a) => a.state === "over") ? "red" : "violet"} shape="square" />
          <span>{alerts.map(alertText).join(" · ")}</span>
        </button>
      )}
      {hasLocal && (
        <section className="kota-seridi-kart" aria-label={copy.seritBaslik} data-testid="home-kota-seridi">
          <span className="meta faint">{copy.seritBaslik}</span>
          <KotaSeridi />
        </section>
      )}
    </div>
  );
}

/** Eşik yeni aşılınca üst çubukta bildirim (toast). Açılışta zaten aşılmış olanlar da bir kez bildirilir. */
export function ApiBudgetWatcher() {
  const accounts = useStore((s) => s.accounts);
  const loaded = useStore((s) => s.loaded);
  const seen = useRef(new Map<string, number>());
  useEffect(() => {
    if (!loaded) return;
    const fresh = newAlerts(accounts, seen.current);
    if (fresh.length > 0) useStore.getState().set({ notice: fresh.map(alertText).join(" · ") });
  }, [accounts, loaded]);
  return null;
}
