"""Sohbet arşivi sır maskeleme: normalize/arama/dışa aktarım metninden API anahtarı, token ve parola desenlerini gizler.

Ham kaynak dosya (data/archive/sessions) orijinaliyle korunur; bu işlev yalnız SQLite'a yazılan görüntü ve
dışa aktarımlar için kullanılır. Maskeleme kırpmadan (`_clamp`) ÖNCE çağrılmalıdır; böylece kesilme sınırında
kalan yarım PEM/token gövdesi açık kalmaz. Tüm desenler doğrusal (ReDoS'suz) tutulur.
"""

import re

MASK = "***"

_PEM_HEAD = r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----"
_PEM_TAIL = r"-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----"
# T3-2: küçük/karma harf + Türkçe (ŞİFRE/ŞIFRE/sifre/şifre) ve \uXXXX kaçışları desteklenir (?i) ile kullanılır.
_KEY_CHARS = r"ŞşİıĞğÜüÖöÇç"
_KEY_WORDS = ("passphrase", "password", "passwd", "authorization", "api_key", "api-key", "apikey",
              "parola", "şifre", "sifre", "secret", "token", "pwd")


def _u_choices(ch: str) -> str:
    """Anahtar karakterini düz hali ya da \\uXXXX kaçışıyla (büyük/küçük/Türkçe çiftleri) eşler."""
    cps = {ord(ch)}
    for v in (ch.upper(), ch.lower()):
        if len(v) == 1:
            cps.add(ord(v))
    if ch in "iIİı":
        cps.update({0x49, 0x69, 0x130, 0x131})
    if ch in "sSşŞ":
        cps.update({0x53, 0x73, 0x15E, 0x15F})
    return "(?:" + "|".join([re.escape(ch)] + [rf"\\u{cp:04X}" for cp in sorted(cps)]) + ")"


_KEY_WORD = "(?:" + "|".join("".join(_u_choices(ch) for ch in w) for w in _KEY_WORDS) + ")"
# Alt çizgi/tire ile önekli adlar (db_password, app_api_key, x-api-key) ve tam adlar.
# T3-1: başlangıç lookbehind'ı her belirteçte tek deneme sağlar; düz «sahiplenici olmayan» önek
# + sabit anahtar sözcük yalnız doğrusal geri izler (zincirde O(N^2) yok).
_KV_PREFIX = rf"A-Za-z0-9{_KEY_CHARS}_-"
_KV_KEYS = rf"(?<![{_KV_PREFIX}])[{_KV_PREFIX}]*{_KEY_WORD}"
_ENV_KEY = _KV_KEYS
# T3-1: kaçışlı JSON'daki tırnakları tam ters eğik çizgi dizisi + tırnak olarak eşler; geri izleme yok.
_QUOTED_DELIM = r"(?<!\\)(?P<envq>\\*[\"'])"
_ENV_VAL = (r"(?:" + _QUOTED_DELIM
            + r"(?:[^\\\"'\n]++|\\++(?![\"'])|(?!(?<!\\)(?P=envq))\\++[\"']"
            + r"|(?!(?<!\\)(?P=envq))[\"'])*+(?<!\\)(?P=envq)"
            r"|[^\s\"'\\]+)")

# (desen, değiştirici, zorunlu ipuçları): ipucu yoksa (küçük harfe çevrilmiş metinde aranır) desen atlanır.
_PATTERNS: tuple[tuple[re.Pattern[str], str, tuple[str, ...]], ...] = (
    (re.compile(_PEM_HEAD + r"[\s\S]*?" + _PEM_TAIL), "[özel anahtar maskelendi]", ("-----begin",)),
    # Kapanmamış / kesilmiş PEM bloğu: belge sonuna kadar maskele
    (re.compile(_PEM_HEAD + r"[\s\S]*$"), "[özel anahtar maskelendi]", ("-----begin",)),
    (re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{8,}"), "sk-" + MASK, ("sk-",)),
    (re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{8,}"), "sk_" + MASK, ("sk_", "rk_")),
    (re.compile(r"\bhf_[A-Za-z0-9]{10,}"), "hf_" + MASK, ("hf_",)),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{10,}"), "glpat-" + MASK, ("glpat-",)),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{12,}"), "gh" + MASK,
     ("ghp_", "gho_", "ghu_", "ghs_", "ghr_")),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}"), "github_pat_" + MASK, ("github_pat_",)),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"), "xox-" + MASK, ("xox",)),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), r"AKIA" + MASK, ("akia",)),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{25,}"), r"AIza" + MASK, ("aiza",)),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{6,}"), "jwt." + MASK, ("eyj",)),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{6,}"), "Bearer " + MASK, ("bearer",)),
    # Authorization: Digest username="u", response="..." / Token / Basic / ApiKey → satır sonuna kadar maskele
    (re.compile(r"(?i)\bAuthorization\s*[:=]\s*[^\r\n]*"), "Authorization: " + MASK, ("authorization",)),
    (re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)([^\s/:@]*):([^\s@/]+)@"), r"\1\2:" + MASK + "@", ("://",)),
    (re.compile(r"(?i)\b(" + _ENV_KEY + r")(\s*[:=]\s*)" + _ENV_VAL), r"\1\2" + MASK, ("=", ":")),
)

# T3-1: ikinci dal ters eğik çizgiyi dışlar; gövde sahiplenici (++) → geri izleme O(N) değil doğrusal.
_KV_QUOTED = re.compile(
    r"(?i)([\"']?)\b(" + _KV_KEYS + r")\b\1(\s*[:=]\s*)([\"'])((?:\\.|(?!\4)[^\\\n])++)\4"
)
_KV = re.compile(
    r"(?i)([\"']?)\b(" + _KV_KEYS + r")\b\1(\s*[:=]\s*)([\"']?)([^\s\"',;&]{3,}+)\4"
)
# T3-1/T3-3: açılış/kapanış sınırı tam ters eğik çizgi dizisidir (önceki karakter \ değil);
# değer içindeki daha derin kaçışlı tırnak (\\\") erken kapanış sayılmaz, sonraki alanlar korunur.
_ESC_KV = re.compile(
    r"(?i)(?<!\\)(?P<q1>\\++\")(?P<key>" + _KV_KEYS + r")"
    r"(?<!\\)(?P<q2>(?P=q1)\s*:\s*)(?<!\\)(?P<q3>\\++\")"
    r"(?P<val>(?:(?!(?<!\\)(?P=q3))[^\n])+?)(?<!\\)(?P=q3)"
)
_ESC_Q3 = _ESC_KV


def _kv_quoted_repl(m: re.Match[str]) -> str:
    return f"{m.group(1)}{m.group(2)}{m.group(1)}{m.group(3)}{m.group(4)}{MASK}{m.group(4)}"


def _kv_repl(m: re.Match[str]) -> str:
    return f"{m.group(1)}{m.group(2)}{m.group(1)}{m.group(3)}{m.group(4)}{MASK}{m.group(4)}"


def _esc_repl(m: re.Match[str]) -> str:
    return f"{m.group('q1')}{m.group('key')}{m.group('q2')}{m.group('q3')}{MASK}{m.group('q3')}"


def mask_secrets(text: str) -> str:
    """Metindeki bilinen sır desenlerini `***` ile maskeler; boş/None güvenli."""
    if not isinstance(text, str) or not text:
        return text
    out = text
    low = out.lower()
    for pattern, repl, hints in _PATTERNS:
        if hints and not any(h in low for h in hints):
            continue
        new = pattern.sub(repl, out)
        if new != out:
            out = new
            low = out.lower()
    # Üç KV deseni de ayırıcı (':' veya '=') zorunlu tutar; yoksa hiç çalıştırma (hızlı ipucu).
    if ":" not in out and "=" not in out:
        return out
    out = _ESC_KV.sub(_esc_repl, out)
    out = _KV_QUOTED.sub(_kv_quoted_repl, out)
    return _KV.sub(_kv_repl, out)
