---
name: skill-bul
description: "Gereken iş için yüklü skill yoksa Purrdesk skill kataloğunda ve vault skill kasasında arar; SKILL.md'yi okur ya da projeye bağlamayı önerir."
license: MIT
metadata:
  author: Purrdesk
  version: "1.1.0"
  source: personal
  sensitivity: E1
  network-access: denied
  status: approved
---
# skill-bul

Yüklü skill'ler arasında olmayan bir iş (ör. belge biçimlendirme, güvenlik incelemesi, platforma özel derleme) gerektiğinde önce hazır skill ara; yoksa kendin yaz.

## Adımlar
1. **Ara:** Purrdesk kurulum klasöründeki `paket/skills/katalog.json` ve `paket/skills/IHRACAT.json` (ad, açıklama, lisans, kaynak) ile vault'taki `skills/personal/` ve `skills/LOCK.json`. Basit metin araması yeterli (`rg -i "<ihtiyaç>"`).
2. **Durumu kontrol et:** `review_status` değeri `blocked` ya da `review-required` olan skill'i **kullanma**. Katalogda yalnız kaynak bağlantısı olan (dağıtım `istege`) skill indirilmeden önce `skill-security-review` ister; indirme yalnız `skills/quarantine/<ad>/` altına yapılır.
3. **Tek seferlik ihtiyaç:** eşleşen skill'in `SKILL.md` dosyasını oku ve talimatını uygula (oturum ortasında bağlama gerekmez).
4. **Kalıcı proje ihtiyacı:** kullanıcıya bağlamayı öner: `python <Purrdesk klasörü>/tools/skill_bagla.py proje --hedef "<Purrdesk klasörü>" --proje "<kod deposu>" --profil <profil>`; ya da proje kartındaki `skill_profilleri` alanını güncelle.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
