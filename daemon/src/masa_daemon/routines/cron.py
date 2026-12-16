"""Basit, bağımlılıksız 5 alanlı cron ayrıştırıcı (dakika saat ayın-günü ay haftanın-günü).

Destek: `*`, `*/adım`, `a-b`, `a-b/adım`, virgüllü listeler, sayılar. Haftanın günü 0/7 = Pazar.
"""

from __future__ import annotations

from datetime import datetime, timedelta, tzinfo

MAX_LOOKAHEAD_DAYS = 366 * 5


class CronError(ValueError):
    pass


def _number(raw: str, lo: int, hi: int, what: str) -> int:
    if not raw or not raw.isdigit():
        raise CronError(f"cron {what} alanı geçersiz: {raw!r}")
    value = int(raw)
    if value < lo or value > hi:
        raise CronError(f"cron {what} alanı {lo}-{hi} dışında")
    return value


def _parse_field(field: str, lo: int, hi: int, what: str, *, dow: bool = False) -> frozenset[int]:
    if not field:
        raise CronError(f"cron {what} alanı boş")
    values: set[int] = set()
    for part in field.split(","):
        if part == "":
            raise CronError(f"cron {what} alanı boş öğe içeriyor")
        base, _, step_raw = part.partition("/")
        if "/" in part:
            if not step_raw.isdigit():
                raise CronError(f"cron {what} adımı geçersiz")
            step = int(step_raw)
            if step < 1 or step > hi - lo or (what == "dakika" and step >= 60):
                raise CronError(f"cron {what} adımı geçersiz")
        else:
            step = 1
        if base == "*":
            start, end = lo, hi
        elif "-" in base:
            a_raw, b_raw = base.split("-", 1)
            start = _number(a_raw, lo, hi, what)
            end = _number(b_raw, lo, hi, what)
            if start > end:
                raise CronError(f"cron {what} aralığı ters")
        else:
            start = _number(base, lo, hi, what)
            end = hi if "/" in part else start
        for v in range(start, end + 1, step):
            if dow and v == 7:
                values.add(0)
            else:
                values.add(v)
    if not values:
        raise CronError(f"cron {what} alanı boş küme")
    return frozenset(values)


def parse_cron(expr: str) -> tuple[frozenset[int], frozenset[int], frozenset[int], frozenset[int], frozenset[int], bool, bool]:
    """(dakika, saat, ayın günü, ay, haftanın günü, dom_joker, dow_joker) döner; hatada CronError."""
    if not isinstance(expr, str) or not expr.strip():
        raise CronError("cron ifadesi boş olamaz")
    fields = expr.strip().split()
    if len(fields) != 5:
        raise CronError("cron ifadesi 5 alan olmalı (dakika saat gün ay hafta-günü)")
    minute, hour, dom, month, dow = fields
    mins = _parse_field(minute, 0, 59, "dakika")
    hours = _parse_field(hour, 0, 23, "saat")
    doms = _parse_field(dom, 1, 31, "ayın günü")
    months = _parse_field(month, 1, 12, "ay")
    dows = _parse_field(dow, 0, 7, "haftanın günü", dow=True)
    return mins, hours, doms, months, dows, dom == "*", dow == "*"


def validate_cron(expr: str) -> str:
    parse_cron(expr)
    return expr.strip()


def _candidate_ms(base: datetime, tz: tzinfo | None) -> list[int]:
    """Yerel `base` saatini olası iki kat (fold 0/1) için Unix ms'ye çevirir; var olmayan saatleri atlar."""
    out: list[int] = []
    for fold in (0, 1):
        try:
            if tz is None:
                cand = base.replace(fold=fold)
                ts = cand.timestamp()
                back = datetime.fromtimestamp(ts)
            else:
                cand = base.replace(tzinfo=tz, fold=fold)
                ts = cand.timestamp()
                back = datetime.fromtimestamp(ts, tz)
        except (OverflowError, OSError, ValueError):
            continue
        if back.replace(tzinfo=None) != base:
            continue
        out.append(int(round(ts * 1000)))
    return out


def next_cron_time(expr: str, after_ms: int, *, tz: tzinfo | None = None) -> int | None:
    """`after_ms` sonrasındaki ilk cron anı (Unix ms) ya da 5 yıl içinde yoksa None.

    Adaylar `after_ms`'e göre mutlak zamanda karşılaştırılır; böylece DST geri dönüşündeki
    belirsiz saatte `after_ms`'ten küçük bir değer dönmez.
    """
    mins, hours, doms, months, dows, dom_wild, dow_wild = parse_cron(expr)
    after_clamped = max(0, int(after_ms))
    after = (datetime.fromtimestamp(after_clamped / 1000.0, tz) if tz is not None
             else datetime.fromtimestamp(after_clamped / 1000.0))
    # Dakika sınırı: after_ms'in bulunduğu dakikadan sonraki ilk dakika başlangıcı.
    threshold = ((after_clamped // 60_000) + 1) * 60_000
    day = after.date()
    for _ in range(MAX_LOOKAHEAD_DAYS):
        if day.month in months:
            cron_dow = (day.weekday() + 1) % 7  # Python Pazartesi=0 → cron Pazar=0
            dom_ok = day.day in doms
            dow_ok = cron_dow in dows
            if dom_wild and dow_wild:
                day_ok = True
            elif dom_wild:
                day_ok = dow_ok
            elif dow_wild:
                day_ok = dom_ok
            else:
                day_ok = dom_ok or dow_ok
            if day_ok:
                best: int | None = None
                for h in sorted(hours):
                    for m in sorted(mins):
                        base = datetime(day.year, day.month, day.day, h, m)
                        for ms in _candidate_ms(base, tz):
                            if ms >= threshold and (best is None or ms < best):
                                best = ms
                if best is not None:
                    return best
        day += timedelta(days=1)
    return None
