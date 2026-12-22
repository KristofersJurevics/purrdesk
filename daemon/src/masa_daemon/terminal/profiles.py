"""Profiller, komut satırı, ortam ve çalışma dizini denetimi. Plan §4.5."""

import os
import re
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..config import VALID_ACCOUNT_TOOLS, expand_env
from ..paths import real_path
from . import yalitim
from .yalitim import daemon_python_izini_ayikla, sirlari_ayikla

# v1'deki başlangıç satırı: kabuk açılışında UTF-8 kod sayfası
PS_INIT = "chcp 65001 > $null; [Console]::OutputEncoding=[Text.Encoding]::UTF8"
_PWSH = {"pwsh", "pwsh.exe", "powershell", "powershell.exe"}
_TOOL_RE = re.compile(r"(?:^|[^a-z0-9])(claude|agy|codex|opencode)(?:$|[^a-z0-9])")
_PLAN_FLAG_RE = re.compile(r"--permission-mode(?:=|\s+)plan\b|--mode(?:=|\s+)plan\b")
_ENV_TOOL_RE = re.compile(r"(?:^|[^a-z0-9])(claude|agy|codex|opencode|gemini)(?:$|[^a-z0-9])")
_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]|\x1bc")
# P26: yalnız Claude Code / Codex'in kendi limit iletileri. Genel "rate limit reached/exceeded" ve "rate_limit_error"
# metinleri (ajanın okuduğu kod, log, belge) yanlış alarm verdiği için çıkarıldı; birincil tetik hesap kullanım verisi.
_LIMIT_RE = re.compile(
    r"(?:you(?:'ve| have)\s+(?:hit|reached)\s+your\s+(?:usage\s+|session\s+|weekly\s+)?limit"
    r"|claude\s+(?:ai\s+)?usage\s+limit\s+reached"
    r"|(?:5-hour|weekly|opus|session)\s+limit\s+reached\s*[·•∙|-]?\s*resets?)",
    re.IGNORECASE,
)
# Ortamsız (ev dizinli) hesapta daemon ortamından miras kalabilecek dizin değişkeni temizlenir (P26)
HOME_DIR_VARS = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME"}
# Antigravity: hesap yalıtımını kuran değişkenler (accounts.agy_env); ana (ortamsız) hesapta miras alınmaz
AGY_HOME_VARS = (
    "GEMINI_HOME", "ANTIGRAVITY_GEMINI_DIR", "ANTIGRAVITY_APP_DATA_DIR", "JETSKI_APP_DATA_DIR",
    "ANTIGRAVITY_SIDECAR_APP_DATA_DIR", "AGY_CLI_FORCE_FILE_TOKEN_STORAGE",
)
# OpenCode: yalıtımı kuran XDG değişkenleri (accounts.opencode_env) + config'i ezen ev değişkenleri; opencode
# terminalinde daemon ortamından miras alınmaz (OPENCODE_CONFIG_DIR XDG_CONFIG_HOME'u ezer, canlı doğrulandı).
OPENCODE_HOME_VARS = (
    "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME",
    "OPENCODE_CONFIG_DIR", "OPENCODE_CONFIG", "OPENCODE_CONFIG_CONTENT", "OPENCODE_TEST_HOME",
    "OPENCODE_PERMISSION", "OPENCODE_MODEL", "OPENCODE_SERVER_PASSWORD", "OPENCODE_SESSION_ID",
)


def profile_tool(name: str, profile: Mapping[str, Any]) -> str | None:
    """Profilin ait olduğu AI aracını (claude|agy|codex) döner; genel kabuksa None."""
    explicit = profile.get("tool")
    if isinstance(explicit, str) and explicit in VALID_ACCOUNT_TOOLS:
        return explicit
    parts = [name.lower(), str(profile.get("command", "")).lower(), *(str(a).lower() for a in profile.get("args", []))]
    m = _TOOL_RE.search(" ".join(parts))
    return m.group(1) if m else None


def plan_mode(spec: Any) -> bool:
    """0.5.0: profil plan modunda mı? Argümanlarda doğrulanmış bayrak aranır (claude `--permission-mode plan`,
    agy `--mode plan`); profil adına güvenilmez (kullanıcı profili aynı adı taşıyabilir)."""
    if not isinstance(spec, Mapping):
        return False
    args = spec.get("args")
    if not isinstance(args, list):
        return False
    return bool(_PLAN_FLAG_RE.search(" ".join(str(a) for a in args)))


def env_tool(name: str, profile: Mapping[str, Any], account_tool: str | None = None) -> str | None:
    """Ortam ayıklaması için terminalin ajan aracı (claude|agy|codex|gemini); düz kabuksa None.
    Profilden çıkmazsa (ör. pwsh + Claude hesabı) hesabın aracı kullanılır: kullanıcı o aracı bilerek seçti."""
    explicit = profile.get("tool")
    if isinstance(explicit, str) and explicit in yalitim.AJAN_ARACLARI:
        return explicit
    parts = [name.lower(), str(profile.get("command", "")).lower(), *(str(a).lower() for a in profile.get("args", []))]
    m = _ENV_TOOL_RE.search(" ".join(parts))
    if m:
        return m.group(1)
    return account_tool if account_tool in yalitim.AJAN_ARACLARI else None


def home_tool_for(profile_name: str, profile: Mapping[str, Any], account: Any) -> str | None:
    """Terminalin ev aracı: hesap varsa ortamsız hesapta hesabın aracı, ortamlı hesapta None (profil env'i geçer);
    hesap yoksa profilin aracı (ör. opencode profili hesapsız açıldığında miras XDG/OPENCODE_* temizlensin)."""
    if account is not None:
        return getattr(account, "tool", None) if not getattr(account, "env", None) else None
    return profile_tool(profile_name, profile)


class RateLimitDetector:
    """Terminal çıktısından hız/kullanım limiti iletisini tanır; içerik saklamaz/loglamaz."""

    def __init__(self, window: int = 2048, *, muted: bool = False) -> None:
        # Sürdürülen oturum eski konuşmayı yeniden basar: içindeki eski limit iletisi, ilk istem gidene kadar sayılmaz.
        self.muted = muted
        self._window = window
        self._tail = ""
        self.triggered = False

    def reset(self) -> None:
        """Kullanıcı aynı terminalde sürdürdüğünde yeniden kurulur (bayrak kalıcı kalmasın)."""
        self._tail, self.triggered, self.muted = "", False, False

    def feed(self, data: bytes) -> bool:
        if self.triggered or self.muted or not data:
            return False
        text = _ANSI_RE.sub("", data.decode("utf-8", errors="ignore"))
        if not text:
            return False
        self._tail = (self._tail + text)[-self._window:]
        if _LIMIT_RE.search(self._tail):
            self.triggered = True
            return True
        return False


def shell_command(command: str) -> str:
    """K4: `pwsh` (PowerShell 7) kurulu değilse Windows PowerShell'e (`powershell.exe`) düşer."""
    if command.lower() in ("pwsh", "pwsh.exe") and shutil.which(command) is None:
        return "powershell.exe"
    return command


def build_argv(profile: dict[str, Any]) -> list[str]:
    """masa.toml profilinden argv. PowerShell'de UTF-8 başlangıç satırı komutun önüne eklenir."""
    command = shell_command(str(profile["command"]))
    args = [str(a) for a in profile.get("args", [])]
    if Path(command).name.lower() in _PWSH:
        lowered = [a.lower() for a in args]
        if "-command" in lowered:
            i = lowered.index("-command") + 1
            if i < len(args):
                args[i] = f"{PS_INIT}; {args[i]}"
        else:
            if "-noexit" not in lowered:
                args.append("-NoExit")
            args += ["-Command", PS_INIT]
    return [command, *args]


def build_env(
    terminal_id: str,
    launch_id: str,
    project_id: str | None,
    hook_url: str,
    *,
    profile_env: Mapping[str, str] | None = None,
    account_env: Mapping[str, str] | None = None,
    account_id: str | None = None,
    home_tool: str | None = None,
    extra_env: Mapping[str, str] | None = None,
    tool: str | None = None,
) -> dict[str, str]:
    """`home_tool`: ortamsız hesabın aracı; o aracın dizin değişkeni miras ortamdan silinir (ev dizini kullanılsın).
    `extra_env`: daemon'un ürettiği MASA_* değerleri (ör. MASA_RESUME_ID); kullanıcı metni girmez.
    `tool`: terminalin ajan aracı (env_tool); ajan API anahtarları yalnız o araca geçer, None = düz kabuk."""
    env = dict(os.environ)
    daemon_python_izini_ayikla(env)  # daemon'un kendi daemon/src'si kullanıcı terminaline geçmez
    sirlari_ayikla(env, tool)  # madde 19: miras ortamdaki sırlar ajana geçmez (profil/hesap env'i sonra uygulanır)
    if home_tool in HOME_DIR_VARS:
        env.pop(HOME_DIR_VARS[home_tool], None)
    if home_tool == "agy":
        for k in AGY_HOME_VARS:
            env.pop(k, None)
    # OpenCode: tüm opencode terminallerinde (profil ya da hesap, ortamlı ya da ortamsız) daemon ortamından miras
    # kalan TÜM OPENCODE_* (OPENCODE_TEST_HOME, OPENCODE_PERMISSION, OPENCODE_MODEL, OPENCODE_DISABLE_*,
    # OPENCODE_SERVER_PASSWORD, OPENCODE_SESSION_ID, OPENCODE_API_KEY…) ve XDG ev değişkenleri temizlenir;
    # sonra profil ve hesap env'i bilinçli olarak uygulanır (açıkça verilen OPENCODE_* korunur).
    if tool == "opencode" or home_tool == "opencode":
        for k in [k for k in env if k.upper() in OPENCODE_HOME_VARS or k.upper().startswith("OPENCODE_")]:
            env.pop(k, None)
    if profile_env:
        env.update(expand_env(dict(profile_env)))
    if account_env:
        env.update(expand_env(dict(account_env)))
    env.update(MASA_TERMINAL_ID=terminal_id, MASA_LAUNCH_ID=launch_id, MASA_HOOK_URL=hook_url,
               PYTHONUTF8="1", TERM="xterm-256color")
    env.pop("MASA_PROJECT_ID", None)
    if project_id:
        env["MASA_PROJECT_ID"] = project_id
    env.pop("MASA_ACCOUNT_ID", None)
    if account_id:
        env["MASA_ACCOUNT_ID"] = account_id
    for k in ("MASA_RESUME_ID", "MASA_FIRST_PROMPT"):
        env.pop(k, None)
    if extra_env:
        env.update({k: v for k, v in extra_env.items() if k.startswith("MASA_")})
    return env


def cwd_allowed(path: Path | str, allowed: list[Path]) -> bool:
    """Yol, çözümlendikten sonra izinli köklerden birinin tam kendisi mi (alt klasör değil)."""
    real = real_path(path)
    return os.path.isdir(real) and any(real == real_path(a) for a in allowed)
