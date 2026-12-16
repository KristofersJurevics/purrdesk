"""Yapılandırma: masa.toml + masa.local.toml (yerel olan üste biner). Plan §4.2, §5.

Göreli yollar depo köküne göre çözülür. Sır bu dosyalara yazılmaz.
"""

import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import runtime

DEFAULT_ROOT = Path(__file__).resolve().parents[3]
LOOPBACK_HOST = "127.0.0.1"  # plan §4.8: daemon yalnız bu adrese bağlanır
VALID_ACCOUNT_TOOLS = frozenset({"claude", "agy", "codex", "opencode", "api"})
DEFAULT_SEAL_PROMPT = "Devir notunu güncelle ve bitince tek satır MÜHÜRLENDİ yaz."


DEFAULT_BOARD_REL = "projeler/Yönetim/Yönetim - devir.md"
DEFAULT_IDEA_SOURCES: tuple[str, ...] = ("inbox.md", "02-notlar/Proje fikirleri.md")
_MAX_IDEA_SOURCES = 32
_CLOSED_DIR_NAMES = frozenset({"ozel", ".depolar"})


def _board_rel(raw: Any) -> str:
    """`[paths] vault_board`: pano notunun vault'a göreli yolu. Mutlak yol ya da `..` kabul edilmez (varsayılana düşer)."""
    if not isinstance(raw, str) or not raw.strip():
        return DEFAULT_BOARD_REL
    parts = raw.replace("\\", "/").strip().split("/")
    if raw.startswith(("/", "\\")) or ":" in raw or any(x in ("..", "") for x in parts):
        return DEFAULT_BOARD_REL
    return "/".join(parts)


def _idea_sources(raw: Any) -> tuple[str, ...]:
    """`[ideas] sources`: vault'ta açık izin listesiyle fikir taranacak göreli yollar.

    Mutlak yol, sürücü harfi, `..` ve kapalı klasörler (`ozel`, `.depolar`) reddedilir.
    Ayar yoksa varsayılan liste döner; açıkça boş liste (`sources = []`) verilirse boş kalır.
    """
    if not isinstance(raw, dict) or "sources" not in raw:
        return DEFAULT_IDEA_SOURCES
    items = raw.get("sources")
    if not isinstance(items, list):
        return DEFAULT_IDEA_SOURCES
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, str) or not item.strip():
            continue
        cleaned = item.replace("\\", "/").strip()
        if cleaned.startswith("/") or ":" in cleaned or "\x00" in cleaned:
            continue
        parts = cleaned.split("/")
        if any(p in ("", ".", "..") for p in parts):
            continue
        if any(p.casefold().replace("ö", "o").strip().rstrip(". ") in _CLOSED_DIR_NAMES for p in parts):
            continue
        norm = "/".join(parts)
        key = norm.casefold()
        if key not in seen:
            seen.add(key)
            out.append(norm)
            if len(out) >= _MAX_IDEA_SOURCES:
                break
    return tuple(out)


def _seal(raw: Any) -> tuple[str, float]:
    """P27 `[seal]`: bozuk değer açılışı engellemez, varsayılana düşer. İstem tek satır (Enter gönderir)."""
    raw = raw if isinstance(raw, dict) else {}
    prompt = raw.get("prompt")
    prompt = " ".join(prompt.split())[:1000] if isinstance(prompt, str) and prompt.strip() else DEFAULT_SEAL_PROMPT
    t = raw.get("timeout_s", 300)
    timeout = float(t) if isinstance(t, (int, float)) and not isinstance(t, bool) and 10 <= t <= 3600 else 300.0
    return prompt, timeout


@dataclass(frozen=True)
class TermLogConfig:
    """P32 `[terminal_log]`: kalıcı terminal kaydı. Bozuk değer açılışı engellemez, varsayılana düşer."""
    enabled: bool = True
    file_mib: int = 8  # dosya başına ham bayt
    file_s: float = 60.0  # dosya başına süre
    days: float = 14.0  # saklama
    quota_mib: int = 2048  # toplam disk kotası


LOG_LEVELS = ("INFO", "DEBUG", "WARNING", "ERROR")


@dataclass(frozen=True)
class LogConfig:
    """`[log]`: yapılandırılmış günlük ve tanılama olayları ayarı. Bozuk değer açılışı engellemez, varsayılana düşer."""
    level: str = "INFO"  # INFO | DEBUG | WARNING | ERROR
    days: int = 14  # diagnostic_events saklama süresi (gün)
    file_mib: int = 1  # daemon.log / events.jsonl döndürme boyutu (MiB)
    backup_count: int = 4  # döndürülen yedek dosya sayısı
    slow_ms: int = 500  # bu süreyi aşan komut/araç yavaş sayılır (uyarı + işaret)


def _log(raw: Any) -> LogConfig:
    raw = raw if isinstance(raw, dict) else {}
    lvl = raw.get("level", "INFO")
    level = lvl.strip().upper() if isinstance(lvl, str) and lvl.strip().upper() in LOG_LEVELS else "INFO"
    return LogConfig(
        level=level,
        days=int(_num(raw, "days", 14, 1, 365)),
        file_mib=int(_num(raw, "file_mib", 1, 1, 64)),
        backup_count=int(_num(raw, "backup_count", 4, 0, 10)),
        slow_ms=int(_num(raw, "slow_ms", 500, 10, 600_000)),
    )


@dataclass(frozen=True)
class NoteMediaConfig:
    """Paket C `[notes]`: notlara eklenen resim/video boyut üst sınırları (MB). Bozuk değer varsayılana düşer."""
    max_image_mb: int = 25
    max_video_mb: int = 300
    gc_grace_s: int = 600  # yeni yüklenen blob bu süre GC'den muaf

    @property
    def max_image_bytes(self) -> int:
        return self.max_image_mb * 1024 * 1024

    @property
    def max_video_bytes(self) -> int:
        return self.max_video_mb * 1024 * 1024


def _num(raw: dict, key: str, default: float, lo: float, hi: float) -> float:
    v = raw.get(key, default)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else default


def _termlog(raw: Any) -> TermLogConfig:
    raw = raw if isinstance(raw, dict) else {}
    on = raw.get("enabled", True)
    return TermLogConfig(
        enabled=on if isinstance(on, bool) else True,
        file_mib=int(_num(raw, "file_mib", 8, 1, 256)), file_s=_num(raw, "file_s", 60, 5, 3600),
        days=_num(raw, "days", 14, 1, 365), quota_mib=int(_num(raw, "quota_mib", 2048, 16, 1_048_576)))


def _note_media(raw: Any) -> NoteMediaConfig:
    raw = raw if isinstance(raw, dict) else {}
    return NoteMediaConfig(
        max_image_mb=int(_num(raw, "max_image_mb", 25, 1, 1024)),
        max_video_mb=int(_num(raw, "max_video_mb", 300, 1, 4096)),
        gc_grace_s=int(_num(raw, "gc_grace_s", 600, 0, 86400)),
    )


@dataclass(frozen=True)
class AccountConfig:
    id: str
    label: str
    tool: str
    env: dict[str, str]
    order: int = 0
    default: bool = False  # P23: aracın kalıcı başlatma varsayılanı (`default = true`)
    # W1-D: yalnız tool="api" (anahtar burada DEĞİL, Windows Credential Manager'da)
    provider: str = ""
    base_url: str = ""
    budget_usd: float | None = None


@dataclass(frozen=True)
class AccountSwitchConfig:
    """P26: `[account_switch]` (masa.local.toml). auto kapalıyken hiçbir otomatik geçiş yapılmaz."""
    auto: bool = False
    threshold_pct: int = 95
    caps: tuple[tuple[str, int], ...] = ()  # (hesap kimliği, tavan %)

    def limit_for(self, acc_id: str) -> int:
        """Hesabın dolu sayıldığı yüzde: eşik ile hesap tavanının küçüğü."""
        cap = dict(self.caps).get(acc_id)
        return min(self.threshold_pct, cap) if cap is not None else self.threshold_pct


def _pct_int(value: Any, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise ValueError(f"{what} 1-100 arası tam sayı olmalı")
    return value


def parse_account_switch(raw: Any) -> AccountSwitchConfig:
    if raw is None:
        return AccountSwitchConfig()
    if not isinstance(raw, dict):
        raise ValueError("[account_switch] bir tablo olmalı")
    auto = raw.get("auto", False)
    if not isinstance(auto, bool):
        raise ValueError("account_switch.auto true/false olmalı")
    threshold = _pct_int(raw.get("threshold_pct", 95), "account_switch.threshold_pct")
    caps_raw = raw.get("caps", {})
    if not isinstance(caps_raw, dict):
        raise ValueError("[account_switch.caps] bir tablo olmalı")
    caps = tuple(sorted((str(k), _pct_int(v, f"account_switch.caps.{k}")) for k, v in caps_raw.items()))
    return AccountSwitchConfig(auto=auto, threshold_pct=threshold, caps=caps)


def _switch_or_default(raw: Any) -> AccountSwitchConfig:
    """Bozuk geçiş ayarı daemon açılışını engellemez: otomatik geçiş kapalı sayılır (güvenli taraf)."""
    try:
        return parse_account_switch(raw)
    except ValueError:
        return AccountSwitchConfig()


def expand_env_value(value: str) -> str:
    """`~` ve `%USERPROFILE%` / ortam değişkeni yer tutucularını genişletir."""
    tilde = value == "~" or value.startswith(("~/", "~\\"))
    if tilde:
        value = os.path.expanduser(value)
    if "%USERPROFILE%" in value and "USERPROFILE" not in os.environ:
        value = value.replace("%USERPROFILE%", str(Path.home()))
    expanded = os.path.expandvars(value)
    return os.path.normpath(expanded) if tilde else expanded


def expand_env(raw: Any) -> dict[str, str]:
    """Ortam değişkeni tablosunu doğrular ve değerlerini genişletir."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("env bir tablo olmalı")
    out: dict[str, str] = {}
    for k, v in raw.items():
        if not isinstance(k, str) or not k.strip():
            raise ValueError("env anahtarı boş olmayan metin olmalı")
        if isinstance(v, bool) or not isinstance(v, (str, int, float)):
            raise ValueError(f"env[{k!r}] değeri metin ya da sayı olmalı")
        out[k] = expand_env_value(str(v))
    return out


def _parse_profiles(raw_profiles: Any) -> dict[str, dict[str, Any]]:
    if raw_profiles is None:
        return {}
    if not isinstance(raw_profiles, dict):
        raise ValueError("profiles bir tablo olmalı")
    out: dict[str, dict[str, Any]] = {}
    for name, spec in raw_profiles.items():
        if isinstance(spec, dict):
            copied = dict(spec)
            if "env" in spec:
                copied["env"] = expand_env(spec["env"])
            out[name] = copied
        else:
            out[name] = spec
    return out


API_PROVIDERS = frozenset({"openai", "anthropic", "gemini", "openrouter", "groq", "mistral", "deepseek", "custom"})


def _api_fields(item: dict[str, Any], tool: str, idx: int) -> dict[str, Any]:
    """tool="api" alanları: provider, base_url (yalnız custom), budget_usd (boş = uyarısız). Diğer araçlarda yok sayılır."""
    if tool != "api":
        return {}
    prov = item.get("provider")
    if not isinstance(prov, str) or prov not in API_PROVIDERS:
        raise ValueError(f"accounts[{idx}].provider geçersiz: {prov!r}")
    base = item.get("base_url", "")
    if not isinstance(base, str):
        raise ValueError(f"accounts[{idx}].base_url metin olmalı")
    if prov == "custom" and not base.strip():
        raise ValueError(f"accounts[{idx}].base_url özel sağlayıcıda zorunlu")
    bud = item.get("budget_usd")
    if bud is not None and (isinstance(bud, bool) or not isinstance(bud, (int, float)) or not 0 < bud <= 1_000_000):
        raise ValueError(f"accounts[{idx}].budget_usd 0'dan büyük sayı olmalı")
    return {"provider": prov, "base_url": base.strip(), "budget_usd": None if bud is None else float(bud)}


def _parse_accounts(raw_accounts: Any) -> tuple[AccountConfig, ...]:
    if raw_accounts is None:
        return ()
    if not isinstance(raw_accounts, list):
        raise ValueError("[[accounts]] bir liste olmalı")
    items: list[tuple[int, int, AccountConfig]] = []
    seen: set[str] = set()
    for idx, item in enumerate(raw_accounts):
        if not isinstance(item, dict):
            raise ValueError(f"accounts[{idx}] bir tablo olmalı")
        acc_id = item.get("id")
        if not isinstance(acc_id, str) or not acc_id.strip():
            raise ValueError(f"accounts[{idx}].id boş olmayan metin olmalı")
        acc_id = acc_id.strip()
        if acc_id in seen:
            raise ValueError(f"yinelenen hesap kimliği: {acc_id!r}")
        seen.add(acc_id)
        tool = item.get("tool")
        if not isinstance(tool, str) or tool not in VALID_ACCOUNT_TOOLS:
            raise ValueError(f"accounts[{idx}].tool geçersiz: {tool!r}")
        raw_label = item.get("label")
        if raw_label is not None and not isinstance(raw_label, str):
            raise ValueError(f"accounts[{idx}].label metin olmalı")
        label = raw_label.strip() if isinstance(raw_label, str) and raw_label.strip() else acc_id
        raw_order = item.get("order", idx)
        if isinstance(raw_order, bool) or not isinstance(raw_order, int):
            raise ValueError(f"accounts[{idx}].order tam sayı olmalı")
        raw_default = item.get("default", False)
        if not isinstance(raw_default, bool):
            raise ValueError(f"accounts[{idx}].default true/false olmalı")
        env = expand_env(item.get("env"))
        items.append((raw_order, idx, AccountConfig(id=acc_id, label=label, tool=tool, env=env, order=raw_order,
                                                    default=raw_default, **_api_fields(item, tool, idx))))
    items.sort(key=lambda x: (x[0], x[1]))
    return tuple(x[2] for x in items)


@dataclass(frozen=True)
class ComponentConfig:
    """U7 `[components.<ad>]`: daemon'un yan süreci (ör. Asistan). Varsayılan KAPALI (fail-closed): kapalı bileşen
    hiç süreç başlatmaz. Bozuk tanım daemon açılışını engellemez; `error` dolu ve kapalı sayılır."""
    name: str
    label: str = ""
    enabled: bool = False
    command: tuple[str, ...] = ()  # {runtime_python} ve {port} yer tutucuları
    cwd: str = ""  # depo köküne göreli ya da mutlak; boşsa depo kökü
    port_range: tuple[int, int] | None = None  # yoksa bileşen port istemez
    auto_restart: bool = True
    max_restarts: int = 3  # penceredeki hızlı çökme sınırı; aşılınca `failed`
    health_path: str = ""  # boş değilse port üzerinde GET ile yoklanır
    start_timeout_s: float = 15.0
    stop_timeout_s: float = 5.0
    mcp: bool = False
    env: dict[str, str] = field(default_factory=dict)
    error: str = ""
    autostart: bool = True  # False: daemon açılışında başlamaz, yalnız istenince (component.start)


def _component(name: str, raw: Any, daemon_port: int) -> ComponentConfig:
    try:
        if not isinstance(raw, dict):
            raise ValueError("tablo olmalı")
        enabled = raw.get("enabled", False)
        auto = raw.get("auto_restart", True)
        mcp = raw.get("mcp", False)
        autostart = raw.get("autostart", True)
        if not all(isinstance(x, bool) for x in (enabled, auto, mcp, autostart)):
            raise ValueError("enabled/auto_restart/mcp/autostart true/false olmalı")
        cmd = raw.get("command", [])
        if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) and x for x in cmd):
            raise ValueError("command boş olmayan metin listesi olmalı")
        _check_obscura_command(name, cmd)
        pr = raw.get("port_range")
        rng = None
        if pr is not None:
            if (not isinstance(pr, list) or len(pr) != 2 or not all(
                    isinstance(x, int) and not isinstance(x, bool) and 1024 <= x <= 65535 for x in pr) or pr[0] > pr[1]):
                raise ValueError("port_range [alt, üst] (1024-65535) olmalı")
            if pr[0] <= daemon_port <= pr[1]:
                raise ValueError("port_range daemon portunu içeremez")
            rng = (pr[0], pr[1])
        mx = raw.get("max_restarts", 3)
        if isinstance(mx, bool) or not isinstance(mx, int) or not 1 <= mx <= 20:
            raise ValueError("max_restarts 1-20 tam sayı olmalı")
        hp = raw.get("health_path", "")
        if not isinstance(hp, str) or (hp and not hp.startswith("/")):
            raise ValueError("health_path '/' ile başlamalı")
        if hp and rng is None:
            raise ValueError("health_path için port_range gerekli")
        cwd = raw.get("cwd", "")
        label = raw.get("label", "")
        if not isinstance(cwd, str) or not isinstance(label, str):
            raise ValueError("cwd/label metin olmalı")
        return ComponentConfig(
            name=name, label=label.strip() or name, enabled=enabled, command=tuple(cmd), cwd=cwd, port_range=rng,
            auto_restart=auto, max_restarts=mx, health_path=hp, mcp=mcp, env=expand_env(raw.get("env")),
            autostart=autostart,
            start_timeout_s=_num(raw, "start_timeout_s", 15.0, 1.0, 300.0),
            stop_timeout_s=_num(raw, "stop_timeout_s", 5.0, 0.2, 60.0))
    except ValueError as e:
        return ComponentConfig(name=name, label=name, error=f"bozuk tanım: {e}")


OBSCURA_UNSAFE_FLAGS = frozenset({"--stealth", "--allow-private-network", "--allow-file-access", "--identity"})
OBSCURA_PORTS = (9330, 9349)
_SHELLS = frozenset({"cmd", "powershell", "pwsh", "bash", "sh", "wsl", "wscript", "cscript", "mshta"})
_BACKSLASH_ESCAPE_SHELLS = frozenset({"bash", "sh", "wsl"})
_EXE_SUFFIXES = frozenset({"", ".exe", ".com", ".bat", ".cmd"})
_SHELL_UNESCAPE = str.maketrans("", "", "^`\"'")
_SHELL_CMD_FLAGS = frozenset({"/c", "/k"})


def _shell_tokens(text: str, *, backslash_escape: bool = False, with_head: bool = False,
                  initial_head: bool = True, end_head: list[bool] | None = None) -> list[str] | list[tuple[str, bool]]:
    """Kabuk metnini tırnak/kaçış farkındalıklı belirteçlere böler: tırnaklı boşluklu yollar tek belirteç kalır,
    `^`/backtick sonraki karakteri literal yapar, bash/sh/wsl'de ters bölü kaçışı atılır; ayırıcılar:
    boşluk, & | ; ( ) < > @ { } , = . satır sonu da komut başıdır. `with_head=True`: her belirteçle komut başı mı
    (ilk belirteç ya da operatör/bayrak sonrası) bilgisini döndürür. `end_head`: metin sonundaki head durumu."""
    tokens: list[tuple[str, bool]] = []
    cur: list[str] = []
    quote: str | None = None
    started = False
    head = initial_head
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if quote is not None:
            if ch == quote:
                quote = None
            elif ch in ("^", "`"):
                if i + 1 < n:
                    cur.append(text[i + 1])
                    i += 1
            elif ch == "\\" and backslash_escape:
                pass  # bash kaçışlı ters bölü: obs\cura / obs\\cura
            else:
                cur.append(ch)
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            started = True
            i += 1
            continue
        if ch == "." and not cur and head and i + 1 < n and (text[i + 1] in ("'", '"') or text[i + 1].isspace()):
            i += 1  # PowerShell dot-source çağrı operatörü: .'obscura.exe' / . './obscura'
            continue
        if ch in ("^", "`"):
            if i + 1 < n:
                cur.append(text[i + 1])
                i += 2
            else:
                i += 1
            started = True
            continue
        if ch == "\\" and backslash_escape:
            i += 1
            started = True
            continue
        if ch.isspace() or ch in "&|;()<>@{},=":
            if started or cur:
                tok = "".join(cur)
                tokens.append((tok, head))
                cur, started = [], False
                head = tok.lower() in _SHELL_CMD_FLAGS  # /c ya da /k sonrası komut başı
            if ch in "&|;({\r\n":  # satır sonu da yeni komut başıdır (çok satırlı kabuk atlatmaları)
                head = True
            i += 1
            continue
        cur.append(ch)
        started = True
        i += 1
    if started or cur:
        tok = "".join(cur)
        tokens.append((tok, head))
        head = tok.lower() in _SHELL_CMD_FLAGS
    if end_head is not None:
        end_head.append(head)
    return tokens if with_head else [tok for tok, _head in tokens]


def _obscura_arg(a: str, *, allow_extless_path: bool = False) -> bool:
    """Tek belirteç Obscura çalıştırılabilir adı mı? Veri dosyaları (.json/.toml/...) dışarıda kalır; 8.3 kısa ad
    (OBSCUR~1.EXE) da yakalanır. Kaçış/tırnak işaretleri (^, backtick, tırnak) temizlenir. `allow_extless_path`:
    komut başındaki uzantısız yol (C:\\tools\\obscura, ./obscura) da yürütülebilir sayılır; argümanlarda False."""
    full = a.strip().translate(_SHELL_UNESCAPE).strip().rstrip(". ")
    has_sep = "/" in full or "\\" in full
    base = full.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].strip()
    base = re.sub(r"^[a-zA-Z]:", "", base).strip()  # sürücü-göreli C:obscura.exe
    base = base.split(":", 1)[0].strip().rstrip(". ")  # ADS (obscura.exe::$DATA)
    if not base:
        return False
    suf = Path(base).suffix.lower()
    if suf not in _EXE_SUFFIXES:
        return False
    if has_sep and not suf and not allow_extless_path:
        return False  # C:\code\obscura gibi klasör yolu argüman olarak komut adı sayılmaz (YP)
    stem = Path(base).stem.lower()
    if stem.startswith("obscura"):
        return True
    m = re.fullmatch(r"([a-z]{4,6})~\d+", stem)
    return bool(m and "obscura".startswith(m.group(1)))


def _check_obscura_command(name: str, cmd: list[str]) -> None:
    """Obscura bileşeni: kabuk sarmalayıcısı yok; her argüman kırpılıp boşlukla bölünerek bayraklar aranır (tek argümanda
    gizlenen `--stealth` yakalanır); `--host` yalnız 127.0.0.1 (CDP LAN'a açılamaz)."""
    def stem(a: str) -> str:
        return Path(a.strip().strip("\"'").rstrip(". ")).stem.lower()

    shell_name = stem(cmd[0])
    shell = shell_name in _SHELLS
    bslash = shell_name in _BACKSLASH_ESCAPE_SHELLS

    def token_is_obscura(tok: str, head: bool = False) -> bool:
        if not tok:
            return False
        if _obscura_arg(tok, allow_extless_path=head):
            return True
        if tok[:2].lower() in ("/c", "/k"):  # /cobscura.exe ya da /c,obscura.exe (tırnaklı blok)
            parts = _shell_tokens(tok[2:], backslash_escape=bslash, with_head=True)
            if not parts:
                return _obscura_arg(tok[2:].translate(_SHELL_UNESCAPE), allow_extless_path=True)
            return any(_obscura_arg(sub, allow_extless_path=h) for sub, h in parts)
        return False

    def scan_shell(args: list[str]) -> bool:
        # Kabuk sarmalayıcıda ayrı argv elemanları arasında head durumu korunur: bayrak sonrası ilk argüman komut başı,
        # sonraki düz argümanlar değil; operatörle (`&&`, `;`, satır sonu...) biten argümandan sonra yine komut başı.
        head_state = True
        command_started = False
        for a in args:
            low = a.strip().lower()
            if low in ("/c", "/k", "-command") or (low == "-c" and not command_started):
                head_state = True  # -Command, /c, /k, -c: sonraki argüman komut başı
                command_started = True
                continue
            if not command_started and shell_name != "cmd" and low.startswith("-"):
                continue  # diğer kabuk seçenekleri (-NoProfile ...) komut başı sayılmaz
            command_started = True
            end: list[bool] = []
            toks = _shell_tokens(a, backslash_escape=bslash, with_head=True,
                                 initial_head=head_state, end_head=end)
            if any(token_is_obscura(tok, h) for tok, h in toks):
                return True
            if end:
                head_state = end[0]
        return False

    # Tespit tüm argümanlarda çalıştırılabilir adla yapılır: conhost/wt/env gibi sarmalayıcılar da yakalanır,
    # ancak `--config obscura.json` gibi veri argümanları yanlış pozitif vermez.
    if name.lower() != "obscura":
        hit = scan_shell(cmd[1:]) if shell else any(
            _obscura_arg(a, allow_extless_path=(i == 0)) for i, a in enumerate(cmd))
        if not hit:
            return
    if shell:
        raise ValueError("obscura kabuk sarmalayıcısıyla (cmd/powershell) çalıştırılamaz")
    tokens = [t.strip("\"'") for a in cmd for t in a.split()]
    for i, t in enumerate(tokens):
        flag, _, val = t.lower().partition("=")
        if flag in OBSCURA_UNSAFE_FLAGS or flag.startswith("obscura_allow_"):
            raise ValueError("obscura için güvensiz bayrak (--stealth / özel ağ / dosya erişimi) kullanılamaz")
        if flag == "--host":
            host = val if "=" in t else (tokens[i + 1] if i + 1 < len(tokens) else "")
            if host != LOOPBACK_HOST:
                raise ValueError(f"obscura --host yalnız {LOOPBACK_HOST} olabilir")


@dataclass(frozen=True)
class McpExternalConfig:
    """`[mcp_external]`: dış MCP sunucu istemcisi sınırları. Bozuk değer güvenli varsayılana düşer."""
    timeout_s: float = 10.0
    max_servers: int = 16
    max_tools: int = 100


def _mcp_external(raw: Any) -> McpExternalConfig:
    raw = raw if isinstance(raw, dict) else {}
    return McpExternalConfig(
        timeout_s=_num(raw, "timeout_s", 10.0, 0.2, 60.0),
        max_servers=int(_num(raw, "max_servers", 16, 1, 64)),
        max_tools=int(_num(raw, "max_tools", 100, 1, 500)),
    )


@dataclass(frozen=True)
class AraclarConfig:
    """`[araclar]`: dış yardımcı araçlar (fastsh, Obscura, pmd). Hepsi isteğe bağlı; bozuk değer yok sayılır."""
    klasor: str = ""  # araçların arandığı ek klasör (PATH'ten önce)
    paths: dict[str, str] = field(default_factory=dict)  # fastsh/obscura/pmd: tam yol (dosya ya da klasör)
    pmd_stil: str = ""  # PDF için CSS (Türkçe yazı tipi); boşsa sistem Arial'i
    obscura_serve: bool = False  # True: "obscura" bileşeni (başsız tarayıcı, CDP) tanımlanır; istenince başlar
    obscura_ports: tuple[int, int] = OBSCURA_PORTS


def _araclar(raw: Any) -> AraclarConfig:
    raw = raw if isinstance(raw, dict) else {}

    def text(key: str) -> str:
        v = raw.get(key, "")
        return expand_env_value(v.strip()) if isinstance(v, str) and v.strip() else ""

    rng = raw.get("obscura_ports")
    ok = (isinstance(rng, list) and len(rng) == 2 and all(isinstance(x, int) and not isinstance(x, bool)
                                                           and 1024 <= x <= 65535 for x in rng) and rng[0] <= rng[1])
    serve = raw.get("obscura_serve", False)
    return AraclarConfig(
        klasor=text("klasor"), paths={k: text(k) for k in ("fastsh", "obscura", "pmd") if text(k)},
        pmd_stil=text("pmd_stil"), obscura_serve=serve is True,
        obscura_ports=(rng[0], rng[1]) if ok else OBSCURA_PORTS)


def _obscura_component(araclar: AraclarConfig) -> dict[str, Any] | None:
    """`obscura_serve = true` iken yerleşik bileşen tanımı: yalnız 127.0.0.1, boş port, --stealth/özel ağ yok."""
    if not araclar.obscura_serve:
        return None
    from .araclar import bul

    exe = bul.resolve_path("obscura", araclar)
    if exe is None:
        return {"enabled": False, "command": ["obscura"], "label": "Obscura"}
    return {"enabled": True, "label": "Obscura (başsız tarayıcı)", "autostart": False,
            "command": [str(exe), "serve", "--host", LOOPBACK_HOST, "--port", "{port}"], "cwd": str(exe.parent),
            "port_range": list(araclar.obscura_ports), "health_path": "/json/version", "start_timeout_s": 30}


def _parse_components(raw: Any, daemon_port: int, araclar: AraclarConfig | None = None) -> tuple[ComponentConfig, ...]:
    raw = dict(raw) if isinstance(raw, dict) else {}
    builtin = _obscura_component(araclar) if araclar is not None else None
    if builtin is not None and "obscura" not in raw:  # kullanıcının kendi [components.obscura] tanımı önceliklidir
        raw["obscura"] = builtin
    return tuple(_component(str(n), v, daemon_port) for n, v in sorted(raw.items())
                 if str(n).replace("-", "").replace("_", "").isalnum() and len(str(n)) <= 64)


@dataclass(frozen=True)
class Config:
    root: Path
    host: str
    port: int
    vault_root: Path
    code_root: Path
    data_dir: Path
    max_terminals: int
    profiles: dict[str, dict[str, Any]]
    max_exited: int = 8
    # `port` başlangıçta ilk adaydır; daemon portu bağladıktan sonra gerçekte kullanılan porta güncellenir.
    # port_fixed: --port verildi (dolu ise hata, başka adaya geçilmez). port_pref: ayar dosyasındaki port (yoksa None:
    # kullanıcı başına otomatik); dolu ise sıradaki kullanıcı adayına geçilir.
    port_fixed: bool = False
    port_pref: int | None = None
    accounts: tuple[AccountConfig, ...] = ()
    chef_dir: Path | None = None  # şef terminallerinin klasörü (varsayılan code_root/yonetim)
    account_switch: AccountSwitchConfig = AccountSwitchConfig()
    seal_prompt: str = DEFAULT_SEAL_PROMPT  # P27: [seal] prompt
    seal_timeout_s: float = 300.0  # P27: [seal] timeout_s
    templates: tuple[dict[str, Any], ...] = ()  # P34: [[templates]] ham kayıtlar (doğrulama templates.py'de)
    quota_pool_file: Path | None = None  # P33: [quota] pool_file (ücretsiz havuz göstergesi; yoksa bilinmiyor)
    quota_pool_url: str = ""  # W1-D: [quota] pool_url (yalnız loopback; pool_file ile aynı JSON sözleşmesi)
    terminal_log: TermLogConfig = TermLogConfig()  # P32: [terminal_log]
    log: LogConfig = LogConfig()  # 0.5.0: [log] yapılandırılmış günlük + tanılama
    note_media: NoteMediaConfig = NoteMediaConfig()  # Paket C: [notes]
    components: tuple[ComponentConfig, ...] = ()  # U7: [components.<ad>]
    araclar: AraclarConfig = AraclarConfig()  # [araclar]: fastsh, Obscura, pmd
    vault_board: str = DEFAULT_BOARD_REL  # [paths] vault_board: global pano notu (yoksa sessizce atlanır)
    idea_sources: tuple[str, ...] = DEFAULT_IDEA_SOURCES  # [ideas] sources: açık izin listeli vault fikir yolları
    mcp_external: McpExternalConfig = McpExternalConfig()  # [mcp_external]: dış MCP sunucu istemcisi

    @property
    def chef_cwd(self) -> Path:
        """Şef (proje seçilmeden) açılan terminalin klasörü: var olan ilk klasör (şef → vault → kod kökü → ev dizini).
        Hiçbiri yoksa vault kökü döner (terminal "bulunamadı" iletisiyle reddeder)."""
        for cand in (self.chef_dir, self.vault_root, self.code_root, Path.home()):
            if cand is not None and cand.is_dir():
                return cand
        return self.vault_root

    @property
    def runtime_dir(self) -> Path:
        return self.data_dir / "runtime"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def daemon_json(self) -> Path:
        return self.runtime_dir / "daemon.json"

    @property
    def notes_media_dir(self) -> Path:
        return self.data_dir / "notes-media"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "raporlar"


def _merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, val in over.items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], val)
        else:
            out[key] = val
    return out


def _read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as f:
        return tomllib.load(f)


def _pool_file(raw: Any, root: Path) -> Path | None:
    value = raw.get("pool_file") if isinstance(raw, dict) else None
    return (root / expand_env_value(value)).resolve() if isinstance(value, str) and value.strip() else None


def _pool_url(raw: Any) -> str:
    value = raw.get("pool_url") if isinstance(raw, dict) else None
    return value.strip() if isinstance(value, str) else ""


def ensure_default_dirs(cfg: Config) -> list[Path]:
    """Kurulum klasörünün altındaki varsayılan kod kökü (paket varsayılanı `code`) yoksa oluşturulur: temiz kurulumda
    terminal/şef klasörü "bulunamadı" demesin. Kurulum kökü dışındaki (kullanıcının seçtiği) yollara dokunulmaz; vault
    burada oluşturulmaz (boş klasör sihirbazın "vault yok" algısını bozar; vault'u sihirbaz kurar)."""
    made: list[Path] = []
    root = cfg.root.resolve()
    for d in (cfg.code_root,):
        try:
            if not d.exists() and d.resolve().is_relative_to(root) and d.resolve() != root:
                d.mkdir(parents=True, exist_ok=True)
                made.append(d)
        except OSError:
            pass
    return made


def _port_pref(raw: Any) -> int | None:
    """`[daemon] port`: yok ya da 0 = kullanıcı başına otomatik; 1-65535 tamsayı = tercih edilen port."""
    if raw is None or (raw == 0 and not isinstance(raw, bool)):
        return None
    if isinstance(raw, bool) or not isinstance(raw, int) or not 0 < raw < 65536:
        raise ValueError(f"masa.toml [daemon] port 1-65535 tamsayı (ya da otomatik için 0/boş) olmalı (verilen: {raw!r})")
    return raw


def load_config(root: Path | None = None, port: int | None = None) -> Config:
    root = (root or DEFAULT_ROOT).resolve()
    raw = _merge(_read(root / "masa.toml"), _read(root / "masa.local.toml"))
    paths = raw.get("paths", {})
    daemon = raw.get("daemon", {})
    host = daemon.get("host", LOOPBACK_HOST)
    if host != LOOPBACK_HOST:
        raise ValueError(f"masa.toml [daemon] host yalnız {LOOPBACK_HOST!r} olabilir (verilen: {host!r}); dış ağa açılmaz")

    def resolve(key: str, default: str) -> Path:
        return (root / paths.get(key, default)).resolve()

    terminal = raw.get("terminal", {})
    pref = _port_pref(daemon.get("port"))
    data_dir = resolve("data_dir", "data")
    araclar = _araclar(raw.get("araclar"))
    if port is not None or pref is not None:
        eff_port = port if port is not None else pref
        components = _parse_components(raw.get("components"), eff_port, araclar)
    else:
        # Otomatik port bileşen aralıklarından kaçınır; bu yüzden aralık denetimi burada değil aday seçiminde yapılır.
        components = _parse_components(raw.get("components"), 0, araclar)
        avoid = tuple(c.port_range for c in components if c.port_range is not None)
        eff_port = runtime.port_candidates(data_dir, None, avoid)[0]
    seal_prompt, seal_timeout = _seal(raw.get("seal"))
    return Config(
        root=root,
        host=host,
        port=eff_port,
        port_fixed=port is not None,
        port_pref=pref,
        vault_root=resolve("vault_root", "../vault"),
        code_root=resolve("code_root", ".."),
        data_dir=data_dir,
        max_terminals=int(terminal.get("max_terminals", 16)),
        profiles=_parse_profiles(raw.get("profiles", {})),
        max_exited=int(terminal.get("max_exited", 8)),
        accounts=_parse_accounts(raw.get("accounts")),
        account_switch=_switch_or_default(raw.get("account_switch")),
        seal_prompt=seal_prompt,
        quota_pool_file=_pool_file(raw.get("quota"), root),
        quota_pool_url=_pool_url(raw.get("quota")),
        seal_timeout_s=seal_timeout,
        templates=tuple(t for t in (raw.get("templates") or []) if isinstance(t, dict)),
        terminal_log=_termlog(raw.get("terminal_log")),
        log=_log(raw.get("log")),
        note_media=_note_media(raw.get("notes")),
        vault_board=_board_rel(paths.get("vault_board")),
        idea_sources=_idea_sources(raw.get("ideas")),
        components=components,
        araclar=araclar,
        mcp_external=_mcp_external(raw.get("mcp_external")),
        chef_dir=(resolve("chef_dir", "") if paths.get("chef_dir")
                  else (root / paths.get("code_root", "..") / "yonetim").resolve()),
    )
