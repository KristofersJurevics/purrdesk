"""P29: dizinleyici ayrı süreçte (düşük öncelik). Daemon'un olay döngüsüyle GIL paylaşmaz; GB'lık dökümler
terminal akışını yavaşlatmaz.

Girdi stdin'den JSON: {"db": yol, "roots": [[config_dir, hesap|null], ...], "folders": {proje: klasör}}.
Çıktı stdout'a tek satır JSON istatistik.
"""

import json
import logging
import sys
from pathlib import Path

import psutil

from ..loglama import _Redact
from .ingest import Indexer, Root
from .service import project_matcher

LOG = logging.getLogger("masa.history.worker")


def parent_gone(pid: int | None, ctime: float | None) -> bool:
    """Daemon (ebeveyn) sert kapandıysa yetim kalma: pid yok ya da başka süreç yeniden kullanmış."""
    if pid is None:
        return False
    try:
        started = psutil.Process(pid).create_time()
        return ctime is not None and abs(started - ctime) > 1.0
    except psutil.Error:
        return True


def main() -> int:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    flt = _Redact("")  # sır desenleri ve ozel/ yolları maskelenir (temizlemeden satır yazılmaz)
    for h in logging.getLogger().handlers:
        h.addFilter(flt)
    LOG.addFilter(flt)
    try:
        job = json.loads(sys.stdin.read())
        pid, ctime = job.get("parent_pid"), job.get("parent_ctime")
        folders = {k: Path(v) for k, v in job.get("folders", {}).items()}
        roots: list[Root] = []
        for item in job.get("roots", []):
            if len(item) >= 3:
                roots.append(Root(Path(item[0]), item[1], item[2] or "claude"))
            else:
                roots.append(Root(Path(item[0]), item[1]))
        LOG.info("geçmiş dizinleyici başladı: %d kök", len(roots))
        idx = Indexer(job["db"], project_matcher(lambda: folders), vault_name=job.get("vault_name", ""))
        try:
            st = idx.run(roots, should_stop=lambda: parent_gone(pid, ctime), pause=0.001)
        finally:
            idx.close()
        LOG.info("geçmiş dizinleyici bitti: %d dosya, %d satır, %d bozuk, %d özel atlandı",
                 st.files, st.lines, st.bad, st.skipped_private)
    except Exception:  # noqa: BLE001 - hata stderr'e (maskeli) yazılır, çıkış kodu bozulmaz
        LOG.exception("geçmiş dizinleyici başarısız")
        raise
    print(json.dumps({"files": st.files, "lines": st.lines, "bad": st.bad, "unknown": st.unknown,
                      "skipped_private": st.skipped_private}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
