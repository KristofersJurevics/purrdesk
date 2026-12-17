---
name: antigravity-fleet
description: "Büyük bağlamlı işleri (uzun site/PDF/kod tabanı taraması, ikinci görüş) ana ajanın bağlamını doldurmadan Antigravity (agy) CLI alt ajanına verir. Kullanıcı 'Antigravity'ye yaptır' deyince ya da iş bağlama sığmayacak kadar büyükse kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.5.0"
  source: personal
  sensitivity: E1
  network-access: bulut (yalnız açık istekle)
  status: approved
---
# antigravity-fleet

Araç: `agy` (Antigravity CLI). Ön koşul: `agy --version` çalışmalı; yoksa dur ve kullanıcıya söyle (kurulumu global paket yöneticisiyle yapma).

1. **Brief yaz:** tek başına anlaşılır (amaç, dosya yolları, çıktı biçimi, çıktının yazılacağı dosya; ör. `.runtime/fleet/<ad>.md`). Her brief'e şu iki satırı ekle: "Onay bekleme, plan dosyası yazma; doğrudan uygula ya da raporu yanıtın olarak ver." ve "`ozel/`, `.depolar/`, `.env` ve anahtar dosyalarını okuma."
2. **Çalıştır (arka planda):** `agy -p "<brief>" --add-dir "<klasör>" --mode plan --output-format text --print-timeout 90m`
   - `--print-timeout` ver: başsız `-p` uzun işte arka plan görevini bekleyip takılabilir; çıktıyı ara ara kontrol et.
   - Dosya yazması gerekiyorsa `--mode accept-edits`; yalnız okuma/analizde `--mode plan`. `--dangerously-skip-permissions` kullanma.
   - Modeli açıkça ver (`--model "<ad>"`); kurulu modelleri ve kotalarını Antigravity'nin kendi ekranından öğren, adı uydurma.
3. **Kota hatası** (`RESOURCE_EXHAUSTED` vb.): daha küçük bir modelle bir kez dene; o da doluysa dur, işi başka bir alt ajana ver ve kullanıcıya bildir.
4. **Kabul:** "bitti" beyanı kanıt değildir. Çıktı dosyasını oku; kod ise testi kendin çalıştır.
5. **Gizlilik:** kendi hesabınla kullanıyorsan iç ajandır (E0-E3); başsız kipte ajan klasördeki dosyaları geniş okuyabilir, bu yüzden tek savunma brief'tir: gizli yolları brief'e yazma (`sistem/ORKESTRASYON.md` §4).

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
