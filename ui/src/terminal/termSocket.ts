// Terminal soketi istemcisi (plan §4.3, §4.5): /ws/term/{id}, ilk metin çerçevesi attach; ikili giriş/çıkış.
// Kopunca titreşimli artan beklemeyle yeniden bağlanır; tek seferde tek soket (eski soket bırakılır).
import type { ErrorCode } from "../lib/protocol.gen";
import { jitteredDelay, STABLE_MS } from "../lib/socket";
import type { DaemonInfo } from "../lib/socket";

/** connecting: ilk bağlanış · online: çıktı akıyor · offline: kopuk, yeniden deneniyor · yalnız exited/not_found kalıcı. */
export type TermState = "connecting" | "online" | "offline" | "exited" | "unauthorized" | "not_found" | "failed";

/** delayed: girdi daemon kuyruğunda, bir kez yazılacak · dropped: kuyruk dolu, girdi alınmadı. */
export type InputTrouble = "delayed" | "dropped";

export interface TermHandlers {
  /** `replay`: programa daha önce iletilmiş tampon (içindeki sorgular eskidir, yanıtlanmaz). */
  onData(bytes: Uint8Array, replay: boolean): void;
  /** Sunucu `resync` yolladı: ekran sıfırlanır, ardından tampon baştan gelir. */
  onReset(): void;
  onState(state: TermState, detail?: string): void;
  onExit(code: number | null): void;
  onInputTrouble(kind: InputTrouble): void;
}

const FINAL: ReadonlySet<TermState> = new Set(["exited", "not_found"]);
const encoder = new TextEncoder();
/** Bağlantı kurulurken yazılan tuşlar bu kadar bekler; daha eskisi beklenmedik anda çalışmasın diye atılır. */
const HOLD_MS = 5_000;
const HOLD_BYTES = 16_384;

/** onBinary dizgesi: her karakter bir bayt (xterm sözleşmesi). */
export function binaryStringBytes(s: string): Uint8Array {
  const out = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i) & 0xff;
  return out;
}

export class TermSocket {
  private ws: WebSocket | null = null;
  private attempt = 0;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;
  private stableTimer: ReturnType<typeof setTimeout> | null = null;
  private disposed = false;
  /** Her connect() bir numara alır; getInfo beklerken yenisi başlarsa eskisi vazgeçer (çift soket yarışı). */
  private gen = 0;
  /** Sunucu her bağlanışta ve her resync'te ilk ikili çerçeve olarak eski tamponu yollar. */
  private expectReplay = true;
  private state: TermState = "connecting";
  private size: { cols: number; rows: number };
  private held: { bytes: Uint8Array; at: number }[] = [];

  constructor(
    private readonly id: string,
    private readonly getInfo: () => Promise<DaemonInfo | null>,
    private readonly handlers: TermHandlers,
    size: { cols: number; rows: number },
  ) {
    this.size = size;
  }

  get current(): TermState { return this.state; }

  /** Her bağlanışta artar: gecikmeli ikinci yazım aynı bağlantıda mı diye bakılır. */
  get connection(): number { return this.gen; }

  start(): void {
    void this.connect();
  }

  /** Sekme kapanınca: soket kapanır, zamanlayıcılar silinir, bir daha bağlanmaz. */
  dispose(): void {
    this.disposed = true;
    this.held = [];
    this.clearTimers();
    const ws = this.ws;
    this.ws = null;
    ws?.close();
  }

  /** Ekranı tampondan yeniden kur: soket bırakılır, hemen yeniden bağlanılır (sunucu sıfırlama + tampon yollar). */
  reattach(): void {
    if (this.disposed || FINAL.has(this.state)) return;
    this.clearTimers();
    const ws = this.ws;
    this.ws = null;
    ws?.close();
    void this.connect();
  }

  /** Yazıldıysa true; soket kopuk ya da yeniden bağlanıyorsa false. */
  write(text: string): boolean {
    return this.sendBytes(encoder.encode(text));
  }

  /** Kullanıcının tuşları: terminal açılırken (ya da ekran yeniden kurulurken) yazılan ilk harfler kaybolmaz. */
  type(text: string): void { this.typeBytes(encoder.encode(text)); }

  writeBinary(s: string): void { this.typeBytes(binaryStringBytes(s)); }

  private typeBytes(b: Uint8Array): void {
    if (!this.held.length && this.sendBytes(b)) return;
    // Yalnız kısa açılışta bekletilir; bağlantı koptuğunda yazılan, sonradan kendiliğinden çalışmaz.
    if (this.disposed || (this.state !== "connecting" && this.state !== "online")) return;
    if (this.held.reduce((n, h) => n + h.bytes.length, b.length) <= HOLD_BYTES) this.held.push({ bytes: b, at: Date.now() });
  }

  private flushHeld(): void {
    const held = this.held;
    this.held = [];
    for (const h of held) if (Date.now() - h.at <= HOLD_MS) this.sendBytes(h.bytes);
  }

  resize(cols: number, rows: number): void {
    if (cols < 1 || rows < 1) return;
    if (cols === this.size.cols && rows === this.size.rows) return;
    this.size = { cols, rows };
    this.sendText({ type: "resize", cols, rows });
  }

  private sendBytes(b: Uint8Array): boolean {
    if (this.ws?.readyState !== WebSocket.OPEN || this.state !== "online" || !b.length) return false;
    this.ws.send(b);
    return true;
  }

  private sendText(frame: object): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(frame));
  }

  private setState(s: TermState, detail?: string): void {
    this.state = s;
    if (s !== "connecting" && s !== "online") this.held = [];
    this.handlers.onState(s, detail);
  }

  private async connect(): Promise<void> {
    if (this.disposed || FINAL.has(this.state)) return;
    const gen = ++this.gen;
    const info = await this.getInfo();
    if (this.disposed || gen !== this.gen) return;
    if (!info) {
      if (this.state !== "unauthorized") this.setState("offline");
      return this.retry();
    }
    const ws = new WebSocket(`ws://127.0.0.1:${info.port}/ws/term/${encodeURIComponent(this.id)}`);
    ws.binaryType = "arraybuffer";
    this.ws = ws;
    this.expectReplay = true;
    ws.onopen = () => {
      if (this.ws !== ws) return;
      ws.send(JSON.stringify({ type: "attach", token: info.token, cols: this.size.cols, rows: this.size.rows }));
    };
    ws.onmessage = (ev) => { if (this.ws === ws) this.onMessage(ev.data); };
    ws.onclose = () => {
      if (this.ws !== ws) return;
      this.ws = null;
      if (this.stableTimer) clearTimeout(this.stableTimer);
      if (!this.disposed && !FINAL.has(this.state)) this.retry();
    };
  }

  private onMessage(data: unknown): void {
    if (data instanceof ArrayBuffer) {
      if (this.state !== "online" && !FINAL.has(this.state)) {
        this.setState("online");
        this.stableTimer = setTimeout(() => { this.attempt = 0; }, STABLE_MS);
      }
      const replay = this.expectReplay;
      this.expectReplay = false;
      if (this.held.length) this.flushHeld();
      this.handlers.onData(new Uint8Array(data), replay);
      return;
    }
    let frame: { type?: string; code?: ErrorCode; message?: string; exit_code?: number | null };
    try {
      frame = JSON.parse(String(data));
    } catch {
      return;
    }
    if (frame.type === "resync") {
      this.expectReplay = true;
      this.handlers.onReset();
    } else if (frame.type === "exit") {
      this.setState("exited");
      this.handlers.onExit(frame.exit_code ?? null);
    } else if (frame.type === "error") {
      const code = frame.code;
      if (code === "unauthorized") {
        // Daemon yeniden başlarken token yarışı olabilir: taze token ile sınırlı bekleme dışında yeniden dene.
        this.setState("unauthorized", frame.message);
        const ws = this.ws;
        this.ws = null;
        ws?.close();
        this.retry();
      } else if (code === "not_found") this.setState("not_found", frame.message);
      else if (this.state === "online") { // geçersiz tek çerçeve: oturum sürer
        if (code === "busy") this.handlers.onInputTrouble("delayed");
        else if (code === "limit_reached") this.handlers.onInputTrouble("dropped");
      }
      else this.setState("failed", frame.message);
    }
  }

  private retry(): void {
    // Yetki reddi kullanıcıya görünür kalır (bloklayan hata); taze token ile yeniden bağlanınca "online" olur.
    if (this.state !== "unauthorized") this.setState(this.attempt === 0 && this.state === "connecting" ? "connecting" : "offline");
    this.retryTimer = setTimeout(() => void this.connect(), jitteredDelay(this.attempt++));
  }

  private clearTimers(): void {
    if (this.retryTimer) clearTimeout(this.retryTimer);
    if (this.stableTimer) clearTimeout(this.stableTimer);
    this.retryTimer = this.stableTimer = null;
  }
}
