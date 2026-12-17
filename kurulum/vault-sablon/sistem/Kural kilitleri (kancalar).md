---
type: sistem
tags: [sistem, mimari, güvenlik]
status: canonical
sensitivity: E1
allow_external_ai: true
guncelleme: "{{TARIH}}"
ozet: İki kesin kuralı (ozel/ kilidi, yalnız origin'e push) metinden koda taşıyan isteğe bağlı kancalar; kurulum tek komut.
---
# Kural kilitleri (kancalar)

Neden: CLAUDE.md/AGENTS talimatları bağlamdır, zorlanmaz; kesin kurallar kancayla zorlanır. İsteğe bağlıdır; ilk hafta kurmak şart değil.

| Kilit | Ne yapar | Dosya |
|---|---|---|
| ozel/ kilidi | Claude Code'un Read/Edit/Write/Glob/Grep/Bash çağrısında vault'un `ozel/` yolu geçerse çağrıyı durdurur. Vault kökünde dar olmayan arama da durur (`glob: "!ozel/**"` ya da alt klasör ver). | `araclar/kancalar/ozel_koruma.py` |
| push kilidi | `git push` hedefi `origin` adlı bir github.com deposu değilse push'u iptal eder. | `araclar/kancalar/pre_push_origin.py` |

## Kurulum (kendi bilgisayarında)
1. Vault klasöründe `python araclar/kancalar/kur.py` → yalnız planı gösterir.
2. Uygunsa `python araclar/kancalar/kur.py --uygula` → `~/.claude/settings.json` yedeklenir (`~/.claude/yedek/`), kanca eklenir, `.git/hooks/pre-push` yazılır (vault'ta git yoksa önce `git init`).
3. Claude Code'u başka ayar klasörüyle kullanıyorsan aynı komutu `--ayar <o klasör>/settings.json` ile bir kez daha çalıştır.
4. Claude Code'u yeniden başlat; "ozel/ klasörünü listele" de, engellenmeli. `doktor.py` iki kilidi "hook" satırında gösterir.
Geri almak: `python araclar/kancalar/kur.py --kaldir`.

## Kilit kurulunca değişen
- `ozel/` gerekince kendi terminalinde `python araclar/kancalar/ozel_koruma.py --ac 30` yazarsın; 30 dakika açılır, `--kapat` hemen kapatır. Ajan bu komutu çalıştıramaz.
- İstisna: ingest adım 0 için `ozel/ham/` altına **yeni** dosya yazmak serbest; okumak ve var olanı değiştirmek kilitli.
- Sınırlar: Bash içinde dolaylı yol (değişkenle kurulan) yakalanmaz; Antigravity ve Codex'e kurulmaz. Asıl koruma yine kural; bu ikinci kilittir.

Bağlantılar: [[AGENTS]] · [[Dizin]]
