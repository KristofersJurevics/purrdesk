---
name: codex-fleet
description: "Kod yazımı, ikinci görüş/mimari karşılaştırma ya da görsel üretimini OpenAI Codex CLI alt ajanına arka planda yaptırır. Kullanıcı 'Codex'e yaptır' deyince kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.1.0"
  source: personal
  sensitivity: E1
  network-access: bulut (yalnız açık istekle)
  status: approved
---
# codex-fleet

1. **Ön koşul:** `codex --version` çalışmalı. Yoksa dur, kullanıcıya söyle (kurulum global değil, kullanıcının seçtiği yerel klasörde; giriş `codex login`).
2. **Yalıtım:** kod işi aynı dosyalara dokunacaksa ayrı worktree'de çalıştır (`git worktree add <yol> -b <dal>`); ana çalışma ağacında iki ajan aynı anda yazmaz.
3. **Başlat (arka planda):**
   - Kod: `codex exec --cd <klasör> "<tek başına anlaşılır brief; dokunulacak dosyalar; bitince çalıştırılacak test>"`
   - İkinci görüş: `codex exec --sandbox read-only "<soru ve ilgili dosya yolları>"`
   - Görsel (hesabında görsel model varsa): `codex exec "<istem>; sonucu <yol>.png olarak kaydet"`
4. **Gizlilik:** `ozel/`, `.env`, anahtar ve E4 içerik brief'e girmez; her brief'e "`ozel/`, `.env` ve anahtar dosyalarını okuma" satırı eklenir.
5. **Kabul:** "bitti" beyanı kanıt değildir. `git diff` incele, testi kendin çalıştır; yeşilse birleştir.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
