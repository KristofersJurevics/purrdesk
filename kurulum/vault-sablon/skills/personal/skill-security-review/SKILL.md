---
name: skill-security-review
description: "Dışarıdan gelen bir skill'in betik, bağımlılık, izin ve riskini inceler; onay kartı çıkarır. Herhangi bir üçüncü taraf skill kurulmadan önce ZORUNLU."
license: MIT
metadata:
  author: Purrdesk
  version: "1.0.0"
  source: personal
  sensitivity: E1
  network-access: denied
  status: approved
---
# skill-security-review

1. Skill `skills/quarantine/` altında olmalı; çalıştırma, yalnız oku (SKILL.md, scripts/, references/).
2. Kontrol: ağ erişimi, shell, dosya kapsamı, anahtar/vault okuma, `curl|sh`, checksum'sız bağımlılık, kendini güncelleme (`POLICIES.md` madde 3).
3. Kart: skill · kaynak repo+commit · lisans · bulgular · karar (approved/rejected) · tarih.
4. Yalnız `approved` ise `curated/`a taşınmasını ve `LOCK.json`'a kayıt yazılmasını öner; taşımadan önce kullanıcıya sor.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
