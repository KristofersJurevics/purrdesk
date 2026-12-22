// K4 + U3: kurulum sihirbazı, vault inceleme, depo tarama ve araç kurulumu eylemleri (yalnız kullanıcı onayıyla).
import { client } from "../connection";
import type {
  ProjectSuggestion, SetupProgress, SetupStatus, SetupWizardSubmitParams, VaultInspectResult, WizardState,
} from "../../lib/protocol.gen";
import { codeMissing, isRunning, mergeRpcStatus, SETUP_CODE_SKIP_KEY, SETUP_DISMISSED_KEY, vaultMissing } from "../../lib/setup";
import type { InstallTarget } from "../../lib/setup";
import { useStore } from "../../lib/store";
import { notifyActionError } from "./errorNotice";
import { setSetting } from "./sessionActions";
import { t, uiLang, type Lang } from "../../lib/dil";
import { setupErrorText } from "../../metin/setup";
import type { ControlError } from "../../lib/socket";

export async function refreshSetup(): Promise<SetupStatus | null> {
  try {
    const status = await client.request("setup.status", {});
    if (!Array.isArray(status?.tools)) return null; // bozuk/eski yanıt: ekran hiç açılmaz
    useStore.setState({ setup: status });
    return status;
  } catch {
    return null; // eski daemon: ekran hiç açılmaz
  }
}

/** Kurulum ilerleme olayı hiç gelmezse bu süreden sonra bekleme hata ile biter (indirme + kurulum için bol pay). */
export const SETUP_INSTALL_TIMEOUT_MS = 10 * 60 * 1000;

/** Seçilen araçları sırayla kurar; her hedef için bitiş olayı (bitti/hata/atlandi-ag/iptal) beklenir. İptalde kuyruk durur. */
export async function installSetupTargets(targets: InstallTarget[]): Promise<void> {
  for (const target of targets) {
    let settled = false;
    let cleanup = () => {};
    let resolveDone!: (p: SetupProgress) => void;
    let rejectDone!: (e: Error) => void;
    const done = new Promise<SetupProgress>((resolve, reject) => { resolveDone = resolve; rejectDone = reject; });
    // İstek kendisi hata verirse done reddi işlenmemiş sayılmasın; hata try/catch'te ele alınır.
    done.catch(() => undefined);
    const finish = (p: SetupProgress) => {
      if (settled) return;
      settled = true;
      cleanup();
      resolveDone(p);
    };
    const fail = (e: Error) => {
      if (settled) return;
      settled = true;
      cleanup();
      rejectDone(e);
    };
    const unsubProgress = useStore.subscribe((s) => {
      const p = s.setup?.last?.find((x) => x.target === target);
      if (p && !isRunning(p)) finish(p);
    });
    const unsubConn = useStore.subscribe((s, prev) => {
      if (s.conn === prev.conn) return;
      if (s.conn === "offline" || s.conn === "mismatch" || s.conn === "unauthorized") {
        fail(new Error(t("Bağlantı koptu; kurulum tamamlanamadı.", "Connection lost; setup could not finish.")));
      }
    });
    const timer = setTimeout(
      () => fail(new Error(t("Kurulum yanıt vermedi; zaman aşımı.", "Setup did not respond; timed out."))),
      SETUP_INSTALL_TIMEOUT_MS,
    );
    cleanup = () => {
      unsubProgress();
      unsubConn();
      clearTimeout(timer);
    };
    try {
      // Önceki denemenin sonucu bitiş sayılmasın: yeni deneme başlayana dek son ilerleme temizlenir.
      useStore.setState((s) => ({ setup: s.setup && { ...s.setup, last: (s.setup.last ?? []).filter((x) => x.target !== target), busy: target } }));
      const reply = await client.request("setup.install", { target });
      useStore.setState((s) => ({ setup: mergeRpcStatus(s.setup, reply) }));
      // Yanıt bitiş durumunu doğrudan taşıyorsa (olay kaçmışsa) bekleme burada da çözülür.
      const replyLast = reply?.last?.find((x) => x.target === target);
      if (replyLast && !isRunning(replyLast)) finish(replyLast);
      const result = await done;
      if (result.phase === "iptal") return;
    } catch (e) {
      cleanup();
      useStore.setState((s) => ({
        setup: s.setup && {
          ...s.setup,
          busy: null,
          last: [
            ...(s.setup.last ?? []).filter((x) => x.target !== target),
            { target, phase: "hata", message: (e as Error).message || t("Kurulum başlatılamadı", "Couldn't start setup") },
          ],
        },
      }));
    } finally {
      cleanup();
      useStore.setState((s) => (s.setup && s.setup.busy === target ? { setup: { ...s.setup, busy: null } } : s));
    }
  }
  // Zaman aşımı/kopma hatası daemon durumunda yoktur: tazeleme bu hatayı silmesin.
  const failed = (useStore.getState().setup?.last ?? []).filter((p) => p.phase === "hata");
  await refreshSetup();
  if (failed.length > 0) {
    useStore.setState((s) => ({
      setup: s.setup && {
        ...s.setup,
        busy: null,
        last: [
          ...failed,
          ...(s.setup.last ?? []).filter((p) => !failed.some((f) => f.target === p.target)),
        ],
      },
    }));
  }
}

function daemonErrorText(e: unknown, fallback: string, lang: Lang): string {
  const ce = e as Partial<ControlError> & { message?: string };
  if (ce && typeof ce.messageCode === "string") {
    return setupErrorText(ce.messageCode, ce.messageParams ?? null, typeof ce.message === "string" ? ce.message : "", lang);
  }
  return (e instanceof Error ? e.message : "") || fallback;
}

/** Vault (ve isteğe bağlı kod) klasörünü masa.local.toml'a yazdırır; hata iletisini döner, başarıda null. */
export async function configureVault(vaultRoot: string, codeRoot?: string, lang: Lang = uiLang()): Promise<string | null> {
  try {
    const reply = await client.request("setup.configure", { vault_root: vaultRoot, code_root: codeRoot?.trim() ? codeRoot : null });
    useStore.setState((s) => ({ setup: s.setup ? { ...mergeRpcStatus(s.setup, reply), config: reply.config } : reply }));
    return null;
  } catch (e) {
    return daemonErrorText(e, t("Ayar kaydedilemedi", "Couldn't save the setting"), lang);
  }
}

export async function cancelSetup(): Promise<void> {
  try {
    const reply = await client.request("setup.cancel", {});
    useStore.setState((s) => ({ setup: mergeRpcStatus(s.setup, reply) }));
  } catch (e) {
    notifyActionError(e, t("Kurulum iptal edilemedi", "Couldn't cancel setup"));
  }
}

/** Pencereyi kapatır; kurulum sürmüyorsa ya da yeniden başlatma beklenmiyorsa bir daha kendiliğinden açılmaz (Ayarlar'dan açılır).
 * Sihirbaz tamamlanıp bitiş ekranından çıkıldığında (`completed: true`) bayat `restart_needed` olsa bile tercih kaydedilir. */
export async function dismissSetup(opts?: { completed?: boolean }): Promise<void> {
  useStore.setState({ setupOpen: false, setupInitialStep: null, setupInitialLang: null });
  const st = useStore.getState().setup;
  if (st?.busy || (!opts?.completed && st?.config?.restart_needed)) return; // kurulum sürerken ya da yeniden başlatma beklenirken "atla" sayılmaz
  try {
    await setSetting(SETUP_DISMISSED_KEY, true);
  } catch (e) {
    notifyActionError(e, t("Kurulum tercihi kaydedilemedi", "Couldn't save the setup preference"));
  }
  if (st && codeMissing(st) && !vaultMissing(st) && st.config) {
    try {
      await setSetting(SETUP_CODE_SKIP_KEY, st.config.code_root);
    } catch (e) {
      notifyActionError(e, t("Kod klasörü atlama tercihi kaydedilemedi", "Couldn't save the skip-code-folder choice"));
    }
  }
}

/** U3: seçilen vault klasörünü inceler (boş / tanınan / tanınmayan dolu + OneDrive). */
export async function inspectVaultPath(
  path: string,
  lang: Lang = uiLang(),
): Promise<{ result: VaultInspectResult | null; error: string | null }> {
  try {
    const result = await client.request("setup.inspect_vault", { path });
    return { result, error: null };
  } catch (e) {
    return { result: null, error: daemonErrorText(e, t("Vault klasörü incelenemedi", "Couldn't check the vault folder"), lang) };
  }
}

/** U3: kod klasöründeki 1-2 derinlikteki git depolarını tarar. */
export async function scanCodeProjects(
  codeRoot: string,
  vaultRoot?: string | null,
  lang: Lang = uiLang(),
): Promise<{ projects: ProjectSuggestion[]; error: string | null }> {
  try {
    const res = await client.request("setup.scan_code_projects", {
      code_root: codeRoot,
      vault_root: vaultRoot?.trim() ? vaultRoot : null,
    });
    return { projects: res.projects ?? [], error: null };
  } catch (e) {
    return { projects: [], error: daemonErrorText(e, t("Kod klasörü taranamadı", "Couldn't scan the code folder"), lang) };
  }
}

/** U3: kayıtlı sihirbaz durumunu ve algılanan 4 ajan aracını okur. */
export async function fetchWizardStatus(): Promise<WizardState | null> {
  try {
    return await client.request("setup.wizard_status", {});
  } catch {
    return null;
  }
}

/** v0.4 P5: Vault eksik/kurulmamışken Tanışma Sihirbazı'ndan doğrudan kurulum sihirbazının vault adımına yönlendirir. */
export function openSetupAtVault(lang?: "tr" | "en"): void {
  useStore.setState({ setupOpen: true, setupInitialStep: "vault", setupInitialLang: lang ?? null });
}

/** U3: sihirbaz seçimlerini uygular (iskelet, proje kartları, masa.local.toml, durum.json); hata iletisi ya da null döner. */
export async function submitWizard(params: SetupWizardSubmitParams): Promise<string | null> {
  const lang: Lang = params.lang === "en" ? "en" : "tr";
  try {
    const reply = await client.request("setup.wizard_submit", params);
    useStore.setState((s) => ({ setup: s.setup ? { ...mergeRpcStatus(s.setup, reply), config: reply.config } : reply }));
    return null;
  } catch (e) {
    return daemonErrorText(e, t("Kurulum tamamlanamadı", "Couldn't finish setup"), lang);
  }
}
