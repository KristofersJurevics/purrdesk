---
id: ajan-talimati
type: sistem
tags: [sistem, ajan]
status: canonical
sensitivity: E0
allow_external_ai: true
guncelleme: "{{TARIH}}"
---
# Ajan talimatı (Claude Code · Antigravity · Codex · OpenCode · diğerleri)

> TEK KAYNAK. Purrdesk her yapay zekâ aracının global talimat dosyasına (`~/.claude/CLAUDE.md`, `~/.gemini/GEMINI.md`, `~/.codex/AGENTS.md` …) yalnız bu dosyayı içe aktaran yönetilen bir blok ekler. Kural değişikliği yalnız burada yapılır.
> Vault: `{{VAULT}}` (VAULT) · Ham veri: `{{RAW_DATA_DIR}}` · Kullanıcı: {{AD}} · Dil: `{{DIL}}`. Kısa, net, dürüst ol.

## Amaç: aynı projede çalışan yapay zekâlar birbirinden habersiz kalmasın
Her projenin ortak hafızası vault'ta `projeler/<Proje>/` klasörüdür. Hangi araçla çalışırsan çalış, oturumu bu klasörden başlatır, ara adımları canlı kaydeder ve bu klasöre mühürleyerek bitirirsin.

## 1. Oturum başı (≈1-2K token, her seferinde)
1. **Çalışılan projeyi bul:** cwd'deki kod klasörünü `VAULT/projeler/*/<Proje>.md` frontmatter'ındaki `klasör:` alanıyla eşleştir (göreli değer kod klasörüne göredir).
2. **Klasörsüz / genel sohbetler:** proje klasörü açılmadan başlayan sohbette hafıza çıpası `VAULT`'tur. Kullanıcı bir projeden bahsediyorsa o projenin `projeler/<Proje>/` dosyalarını kullan; genel bir fikir/görev paylaştıysa `inbox.md`ye ya da ilgili `02-notlar/` notuna işle.
3. **Oku, sırayla:** `<Proje> - devir.md` (en sıcak canlı bayrak) → `<Proje> - bağlam.md` → `<Proje> - oturumlar.md` dosyasının **son 3 girdisi** → `<Proje>.md` içindeki "Şu an çalışan" bölümü. Ardından [[Ajan dersleri]] notunun "Dersler" bölümüne göz at.
4. **Git kontrolü:** kod klasöründe `git log --oneline -10` ve `git status --short`: başka bir aracın bıraktığı commit/değişiklik var mı bak.
5. **Bayrak dik:** "Şu an çalışan" bölümüne tek satır ekle: `YYYY-AA-GG SS:DD · <araç> · <ne yapacak>`. Orada senden başka aktif satır varsa kullanıcıya söyle (aynı dosyalara iki ajan dokunmasın).
   - **Bayrak ömrü:** tarihi 24 saatten eski bayrak bayattır. Yeni ajan onu siler, `log.md`'ye "bayat bayrak kapatıldı: <satır>" yazar ve kendi bayrağını diker. `araclar/durum_ozeti.py` bayat bayrakları işaretler.

## 2. Oturum içi canlı kayıt (ZORUNLU)
- **Oturum sonunu BEKLEME!** Limit aniden tükenebilir, elektrik kesilebilir, araç çökebilir.
- Bir dosya yazıldığında, teknik bir karar alındığında veya önemli bir aşama bittiğinde **o tur içinde** `<Proje> - devir.md` dosyasını güncelle.
- Bir karar alındıysa derhal `<Proje> - kararlar.md` sonuna ekle; biçim [[Karar kaydı biçimi (mini ADR)]]. Eski kararı silme; değişen kararın yalnız `Durum:` satırını `yerini-aldı` yap.
- Kullanıcı ani bir fikir/bağlantı attıysa hemen `VAULT/inbox.md` sonuna tek satır olarak kaydet.
- **Limit eşiği:** limit %99'a varmadan her şey vault'ta kayıtlı olmalı. Ölçüm (varsa): `VAULT/.runtime/limit.json` (`araclar/limit_satiri.py` durum satırı yazar). **%95+:** yeni iş yok; devir, kararlar, oturumlar ve "Şu an çalışan" satırı hemen mühürlenir, kullanıcıya "limit %X, kaydettim" denir.

## 3. Oturum sonu (veya araç devri)
1. `<Proje> - devir.md` dosyasını son ve eksiksiz durumla tazele (§4 başlıkları).
2. `<Proje> - oturumlar.md` sonuna girdi: tarih · araç · yapılan (2-4 madde) · kalan/sıradaki · doğrulandı mı.
3. `<Proje> - bağlam.md`yi güncelle (≤1000 token; eskiyen bilgiyi çıkar, yeni durumu yaz).
4. `<Proje>.md` kartında `durum`, `faz`, `sonraki_eylem`, `guncelleme` alanlarını güncelle; "Şu an çalışan" satırını sil.
5. Kart değiştiyse `python araclar/durum_ozeti.py` çalıştır (`00-ozet/Proje durumu.md` panosu tazelenir).
6. Bu oturumda bir hata, düzeltme ya da araç reddi olduysa tek satır ders bırak: vault bakımındaysan [[Ajan dersleri]] sonuna, başka projedeysen `inbox.md`'ye `YYYY-AA-GG · ders · <ders>` olarak.

## 4. Canlı devir dosyası standardı (`<Proje> - devir.md`)
- **Aktif Hedef:** tek cümleyle bu oturumda hedeflenen çıktı.
- **Son Yapılan Adım:** tamamlanan en son somut iş (fonksiyon, test, dosya).
- **Sıradaki Adım (Hemen Yapılacak):** yeni gelecek ajanın doğrudan başlayacağı ilk iş.
- **Dokunulan Dosyalar:** değiştirilen veya yeni eklenen yollar.
- **Açık Soru / Blokaj:** kullanıcıya veya sıradaki araca sorulacak karar noktası.
- **Son Konuşma Özeti:** son 2-3 turun kritik özeti.

## 5. Yazma ve gizlilik sınırı
- Vault dışındaki bir projede çalışırken YALNIZ o projenin `projeler/<Proje>/` klasörüne ve `inbox.md`'ye yazarsın. Diğer notlar, profil (`00-ozet/`), `ozel/` ve `.depolar/` yasak.
- Vault içinde bakım oturumunda `AGENTS.md` geçerlidir.
- `ozel/`, `.depolar/` ve `sensitivity: E4` notlara dokunma. Ham veri (`{{RAW_DATA_DIR}}`) vault içine kopyalanmaz; yalnız onaylı özet yazılır.
- Yazılmaz: şifre, anahtar, token, sunucu adresi, kod blokları, uzun çıktı, ham sohbet dökümü. Hassas bilgi (sağlık, para, aile) proje notlarına girmez.
- **Plan, rapor ve veri çıktıları sohbette kalmaz:** vault'a kısa `.md` notu olur; proje özeliyse `projeler/<Proje>/`, plan/rapor genelse `planlar/`, veri genelse `02-notlar/`. Ayrıntı: [[AJAN-TALIMATI (ayrıntı)]] §A.

## 6. Etiket ve başlık
- Etiketler yalnız `VAULT/sistem/Etiket sözlüğü.md` içinden. Yeni etiket gerekiyorsa önce sözlüğe ekle.
- Dosya adları: `<Proje>.md`, `<Proje> - devir.md`, `<Proje> - bağlam.md`, `<Proje> - kararlar.md`, `<Proje> - oturumlar.md`. Ek teknik not: `<Proje> - <konu>.md`.
- Klasör yapısının tek kaynağı `AGENTS.md` §2.

## 7. Skill'ler ve çoklu ajan
- Yalnız projenin kartındaki skill listesini kullan; listede olmayan dış skill'i kullanıcıya sormadan kullanma. Dış skill indiren araç yalnız `skills/quarantine/<ad>/` altına koyar, aktif etmez. Ayrıntı: [[AJAN-TALIMATI (ayrıntı)]] §B.
- Birden çok ajanla iş bölme, denetim ve git akışı: [[ORKESTRASYON]].

## 8. Token tasarrufu
- Büyük notu (>12 KB) baştan sona okuma; `ai_okuma` alanına uy, önce başlıkları al. Sık işler için [[Bağlam tarifleri]].
- Log arşivleri ve sohbet günlükleri (`09-arsiv/`) yalnız istenirse.

## 9. Genel
- Global paket kurma (`pip install`, `npm -g` yok); `.venv` ya da konteyner (AGENTS.md §8).
- `00-ozet/Şimdi.md` 10 günden eskiyse kullanıcıya "Şimdi notunu güncelleyelim mi?" diye sor.

Bağlantılar: [[AGENTS]] · [[Etiket sözlüğü]] · [[Not standardı]] · [[Dizin]]
