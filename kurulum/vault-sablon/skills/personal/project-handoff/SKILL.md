---
name: project-handoff
description: "Oturum sonunda ≤1000 token devir paketi üretir: durum, kararlar, açık işler, sıradaki adım. 'devir', 'handoff' veya yeni sohbete geçerken kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.0.0"
  source: personal
  sensitivity: E1
  network-access: denied
  status: approved
---
# project-handoff

Çıktı (en fazla ~1000 token, sır/şifre/IP yok):
- **Durum:** 2-3 cümle, doğrulanmış olan ile olmayan ayrı.
- **Kararlar:** madde madde, neden ile.
- **Açık işler:** sıralı, her biri bir sonraki somut adım.
- **Dosyalar/yollar** ve çalıştırılan komutlar yalnız yol olarak.
Aynı içeriği `projeler/<Proje>/<Proje> - devir.md` dosyasına yaz. Proje vault dışındaysa özeti `inbox.md`'ye tek satır olarak da ekle.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
