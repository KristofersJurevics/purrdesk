---
id: ajan-talimati-ayrinti
type: sistem
tags: [sistem]
status: canonical
sensitivity: E1
allow_external_ai: true
guncelleme: "{{TARIH}}"
ozet: AJAN-TALIMATI'nın her oturumda yüklenmesi gerekmeyen ayrıntıları (plan/veri çıktılarının yeri, skill bağlama ve adaylar).
---
# AJAN-TALIMATI (ayrıntı)

> [[AJAN-TALIMATI]] her ajan oturumunda yüklendiği için küçük tutulur (bütçe 8 KB, [[Kural denetimi]]). Her oturumda gerekmeyen ayrıntılar burada.

## A. Plan, rapor ve veri çıktıları
- **Plan ve raporlar:** kullanıcı bir plan, analiz, mimari öneri veya araştırma raporu istediğinde çıktıyı yalnız geçici klasörde bırakma; proje özeliyse `VAULT/projeler/<Proje>/` altına, genel/sistem/çoklu-proje ise `VAULT/planlar/` klasörüne `.md` notu olarak kaydet ve bağlantısını ver.
- **Veri ve döküm çıktıları:** liste, envanter, karşılaştırma, belge özeti gibi veri tarzı bir sonucu sohbette bırakma; vault'a `.md` notu olarak kaydet: proje özeliyse `projeler/<Proje>/`, genel ise `02-notlar/` (aynı konuda not varsa onu güncelle, tarih ekle). Kayıt kısa olur: ham çıktı değil özet tablo. Uzun veya otomasyon gerektiren işler hemen yapılmaz; `inbox.md`'ye tek satır yazılır, sonra yapılır.

## B. Skill'ler
- Kaynak: `VAULT/skills/` (`personal/` + `LOCK.json`). Ajan araçlarına bağlama Purrdesk'in işidir: kurulumda seçilen profil (`minimal` · `yazilim` · `web` · `oyun`) araçların global skill klasörlerine bağlanır; opsiyonel CLI skill'leri (Antigravity, Codex, OpenCode) yalnız o araç kuruluysa gelir.
- Proje kapsamı: proje kartındaki `skill_profilleri: [...]` (+ `skills_ek`, `skills_haric`) hangi skill'lerin o depoda kullanılacağını söyler. Bağlamak: `python <Purrdesk klasörü>/tools/skill_bagla.py proje --hedef "<Purrdesk klasörü>" --proje "<kod deposu>" --profil <ad>` (`<repo>/.claude/skills` ve `<repo>/.agents/skills`). Kaldırma Purrdesk kaldırılırken kendiliğinden yapılır.
- **Dış skill indiren araç/ajan:** yalnız `skills/quarantine/<ad>/` altına koyar, yanına `KAYNAK.md` yazar (depo adresi, commit, tarih, lisans). Aktif etmez; inceleme `skill-security-review` ile yapılır, onaylanınca `skills/LOCK.json`'a kayıt düşülür. Lisansı belirsiz skill dağıtılmaz.
- **Kendi skill'lerin:** oturum sonunda tekrar edilebilir bir prosedür varsa `skills/proposals/<Proje>/<ad>.md` aday dosyası yazılır (şablon `proposals/_ADAY-SABLON.md`). Aday kendiliğinden skill olmaz; aynı aday 2 ayrı günde görülünce olgunlaşır, terfi bakımda: `personal/<ad>/SKILL.md` + `LOCK.json` kaydı.
- `review_status` blocked/review-required olan skill kullanılmaz (`skills/LOCK.json`).

Bağlantılar: [[AJAN-TALIMATI]] · [[AGENTS]]
