// Yeniden oynatma koruması: daemon'un yolladığı tamponda programların ESKİ sorguları (DA, DSR/CPR, DECRQM, OSC renk…)
// durur. xterm onları yeniden yanıtlarsa yanıt kabuğa tuş gibi gider ("[?1;2c" çöpü). Replay ayrıştırılırken sorgular
// yutulur; kullanıcının yazdığına hiç dokunulmaz. Canlı sorgular yanıtlanmaya devam eder.
import type { Terminal } from "@xterm/xterm";

const FOCUS_REPORT = new Set(["\x1b[I", "\x1b[O"]);

export interface ReplayGuard {
  /** Replay parçası xterm'e verilirken. */
  begin(): void;
  /** xterm o parçayı bitirince (write geri çağrısı). Odak kipi açık kaldıysa yutulan son durumu döndürür. */
  end(): string | null;
  /** Replay'deki odak kipi değişiminin ürettiği bildirim mi? Öyleyse yazılmaz. */
  swallows(data: string): boolean;
}

export function createReplayGuard(term: Terminal): ReplayGuard {
  let active = false;
  let focus: string | null = null;
  const query = () => active;
  const colorQuery = (data: string) => active && data.includes("?"); // renk AYARI geçer, sorgusu geçmez
  const p = term.parser;
  p.registerCsiHandler({ final: "c" }, query); // DA1
  p.registerCsiHandler({ prefix: ">", final: "c" }, query); // DA2
  p.registerCsiHandler({ final: "n" }, query); // DSR, CPR
  p.registerCsiHandler({ prefix: "?", final: "n" }, query);
  p.registerCsiHandler({ intermediates: "$", final: "p" }, query); // DECRQM
  p.registerCsiHandler({ prefix: "?", intermediates: "$", final: "p" }, query);
  p.registerDcsHandler({ intermediates: "$", final: "q" }, query); // DECRQSS
  for (const osc of [4, 10, 11, 12]) p.registerOscHandler(osc, colorQuery);

  return {
    begin() { active = true; focus = null; },
    end() {
      active = false;
      const last = focus;
      focus = null;
      return last !== null && term.modes.sendFocusMode ? last : null;
    },
    swallows(data) {
      if (!active || !FOCUS_REPORT.has(data)) return false;
      focus = data;
      return true;
    },
  };
}
