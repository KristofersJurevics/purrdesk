---
type: sistem
tags: [sistem, skill]
status: canonical
sensitivity: E1
allow_external_ai: true
guncelleme: "{{TARIH}}"
---
# skills: kendi skill kasan

Bu klasör vault'taki skill kaynağıdır: okunur, düzenlenir, yeni skill burada yazılır. Ajan araçlarına (Claude Code, Antigravity, Codex, OpenCode) **bağlama işini Purrdesk yapar**: kurulumda seçtiğin profile göre Purrdesk'in kendi skill paketini araçların skill klasörlerine bağlar. Bir kod deposuna proje kapsamında bağlamak için: `python <Purrdesk klasörü>/tools/skill_bagla.py proje --hedef "<Purrdesk klasörü>" --proje "<kod deposu>" --profil <minimal|yazilim|web|oyun>`.

- `personal/` genel skill'ler (Purrdesk ile gelen başlangıç seti; MIT). Kendi değişikliğini burada yap.
- `LOCK.json` her skill'in yolu ve inceleme durumu (`review_status`: approved · reviewed · review-required · blocked). `blocked`/`review-required` skill kullanılmaz.
- `proposals/` skill adayları (`_ADAY-SABLON.md`); aynı aday iki ayrı günde görülünce olgunlaşır, terfi bakımda yapılır.
- Dış skill: **önce `quarantine/<ad>/`** (yanına `KAYNAK.md`: depo adresi, commit, tarih, lisans) → `skill-security-review` → onaylanırsa `LOCK.json` kaydı. Lisansı belirsiz skill dağıtılmaz.
- Sağlık: `python skills/scripts/skill_doctor.py` (0 temiz, 1 uyarı, 2 hata) · adaylar: `python skills/scripts/skill_adaylari.py`.
- Kurallar: mutlak yol yok (`${VAULT_ROOT}`), şifre/anahtar yok, ikili dosya yok. Ayrıntı: `POLICIES.md`.

Bağlantılar: [[AGENTS]] · [[AJAN-TALIMATI (ayrıntı)]]
