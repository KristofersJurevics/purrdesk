---
name: start-project-session
description: "Proje oturumunu temiz başlatır: durum, son devir, açık işler, test taban çizgisi. 'Şu projeye devam edelim' denince kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.0.0"
  source: personal
  sensitivity: E1
  network-access: denied
  status: approved
---
# start-project-session

1. `git status --short --branch` ve cwd'yi kontrol et.
2. `sistem/AJAN-TALIMATI.md` §1 sırasıyla oku: `<Proje> - devir` → `- bağlam` → `- oturumlar` son 3 girdi → kartın "Şu an çalışan" bölümü. Son devri 5 satırda özetle; bayrak dik.
3. Test/derleme taban çizgisini çalıştır, kırmızı varsa söyle.
4. İlk adım olarak tek, küçük, doğrulanabilir hedef öner; neyi erteleyeceğini de söyle.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
