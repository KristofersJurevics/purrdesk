# Değişiklik günlüğü

## 0.6.4 — 2026-12-18 (preview)

Bug-fix release: 25 fixes from an outside bug sweep of 0.6.3, plus two privacy hardenings in the vault template.

- Release flow: `public_esitle.py` lists and removes files deleted upstream from the public clone; daemon dev extras include `httpx`; `LICENSE_SHA256` matches the MIT text; stale `skills/.gitkeep` is no longer treated as public-only.
- Usage meter: Codex `token_count` events rewritten in place or copied into a forked session are counted once.
- Vault template: the `ozel/` hook resolves relative and `..` paths; vault tools answer `--help`; a fresh vault passes its own doctor check; `graf.py` keeps E4 decision headings out of the graph; backup restore test, project names with `#`/`[]`, alias links in summaries and the English ORKESTRASYON link are fixed; the hook installer keeps an existing `pre-push` hook.
- Other fixes: `kur.cmd` error block parentheses, browser address bar treats `host:port` as a host, skill downloader User-Agent follows `VERSION`, malformed vault import file gives a readable error, `tasi` secret scan reads UTF-16 text.
- Windows: vault template scripts write UTF-8 stdout/stderr, so they no longer crash on cp1254 consoles.
- Privacy hardening: the `ozel/` hook also blocks shell forms such as `cd ozel; ls`, `cd ozel&&ls`, `cd ozel|x`; `gate.py`, `vault_denetim.py` and `devir_paketi.py` share one amount pattern that also catches `USD 300`, `TL 500`, `10k TL`, `500 try` and amounts in words (`elli dolar`).
- Public README is now English; bundled skill count corrected to 46.

## 0.6.3 — 2026-12-17 (preview)

Kurulum artık tam ikinci beyin vault'u, şef masası ve orkestrasyon kurallarıyla gelir; 17 skill, 17 araç betiği, kaynak listeleri.

- Açık lisanslı 29 üçüncü taraf skill kurulum paketine eklendi (LICENSE + KAYNAK.md ile); lisansı belirsiz/kısıtlı olanlar `tools/skill_indir.py` indiricisine ve `docs/ucuncu-taraf-skilller.md` listesine ayrıldı.
- `skill_disa_aktar.py`: iki `KAYNAK.md` biçimi, CC-BY-4.0 tanıma, üçüncü taraf e-postalarını nötrleme ve politikayla dosya atlama desteği.
- Şef masası şablonları vault `sistem/ORKESTRASYON.md`, `AJAN-TALIMATI.md` ve alt ajan talimat şablonuna bağlı.
