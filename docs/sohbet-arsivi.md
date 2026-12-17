# Sohbet Arşivi (0.5.0)

Sağlayıcıdan bağımsız sohbet kaydı: kaynak dosya `data/archive/sessions/<sağlayıcı>/<kaynak>/<oturum>.jsonl|.json`
altında **değiştirilmeden** saklanır; SQLite (`archive_sessions`, `archive_messages`, `archive_messages_fts`)
normalize + maskeli görüntüyü ve tam metin aramayı tutar. Ham kopya izin/sır maskelemesinden geçmez; gizli
istek reddedilir (`sohbet.export` yalnız maskeli görüntüyü dışa aktarır).

## Sağlayıcılar ve keşfedilen depolar (15.12.2026)

| Sağlayıcı | Keşif | Durum |
| --- | --- | --- |
| `claude` | `claude_roots(cfg, home)` + `~/.claude*/projects/**/*.jsonl` | Destekli. Satır `type=user/assistant`, `thinking`, `tool_use`, `tool_result`, `custom-title`, `summary`, `usage`. |
| `codex` | Hesap `CODEX_HOME` + `~/.codex*/sessions/**/*.jsonl` + `archived_sessions/**` | Destekli (belgelenmiş Codex rollout JSONL: `session_meta`, `response_item`, `event_msg`/`token_count`; eski biçimde `event_msg` metinleri). Bu PC'de kurulu değil, fixture ile test edildi. |
| `opencode` | `~/.local/share/opencode/opencode.db` (+ `XDG_DATA_HOME`, hesap `OPENCODE_DATA_HOME`/`XDG_DATA_HOME`) | Destekli (v2.5.1 SQLite: `session_v2`, `session_message.data`, `session_part.data`; `part=reasoning/text/tool`, araç `state.input`/`state.content`). DB salt-okunur açılır; oturum başına ham JSON dökümü arşivlenir. |
| `masa` | Masa DB `sessions`/`turns` (dosya arşivinde karşılığı olmayan, `hidden=0` satırlar) | Kopyalanmadan özet (istem/araç adı/yanıt başı) olarak listelenir; Claude dosya oturumlarıyla çift kayıt oluşmaz. |
| `agy` | `~/.gemini/antigravity{,-cli}/conversations/*.db` (SQLite, `steps.step_payload` protobuf blob); `~/.gemini/antigravity-cli/history.jsonl` yalnız istem geçmişi (`display`, `timestamp`, `type`, `workspace` — tam oturum değil) | **Desteklenmiyor / keşfedilemedi**: tam konuşma protobuf blob içinde, güvenilir/belgelenmiş biçim yok; sahte adaptör yazılmadı. `sohbet.durum` bu sağlayıcıyı `supported: false` ve notla döner. |

## Gizlilik ve sırlar

- `ozel/` ve `.depolar/` altındaki cwd'ler (ve Claude'un kodlanmış klasör adları) ile `sessions.hidden=1`
  oturumlar arşive **alınmaz**; daha önce yazılmışsa silinir ve imleçte `skip=1` kalır.
- API anahtarı/token/parola desenleri (`sk-`, `ghp_`, `Bearer`, `X=` ortam değişkenleri, `password=`,
  JWT, özel anahtar bloğu, URL kimlik bilgisi) normalize metinden, başlıktan ve dışa aktarımdan maskelenir (`***`).
- `sohbet.sil`: SQLite oturum + mesaj + FTS + ham dosya silinir; tombstone (`archive_cursors`) sayesinde
  kaynak dosya/DB sonradan değişse bile oturum geri gelmez. Gizli terminal kancaları (`on_hidden_session`,
  `on_hidden_window`), E4/gizli proje kartı (`history_filter_snapshot`) ve `hidden_windows` karantinası da
  gizlenen oturumu DB + ham dosyadan anında siler. `sessions.hidden=1` / `hidden_marks` her taramada denetlenir.
  Kaynak dosya/üst dizinlerde symlink/junction/reparse/hardlink reddedilir; yalnız geçerli satırı olan dosya arşivlenir.
- Ayarlar (`settings.set`): `sohbet_arsiv_acik` (varsayılan `true`), `sohbet_saklama_gun` (0 = sınırsız),
  `sohbet_max_gb` (0 = sınırsız). Temizlik her tarama sonunda uygulanır; kullanıcı silmesinden farklı olarak
  tombstone yazmaz, `full=true` geri doldurma eski oturumları geri getirebilir. Boyut temizliği yalnız ham dosyası
  olan oturumları hedefler (masa_db korunur).

## İçe alma davranışı

- Dosya başına `(boyut, mtime, offset, head, prefix_sha)` imleci (`archive_cursors`); dosya başı + önceki kesim
  noktasına kadar sha256, dosya ortası değişikliğini yakalayıp baştan okur. Yarım son satır atlanır, bozuk JSON
  satırı sayılır (aşırı uzun satır `readline(MAX_LINE+1)` ile RAM şişirmeden atlanır), işi durdurmaz; dosya
  büyürse kaldığı yerden devam eder, ham kopyaya yalnız yeni baytlar 1 MB parçalarla eklenir.
- Multi-account Claude kopyasında daha uzun dosya sahipliği devralır: mesajlar baştan yazılır (duplike yok) ve
  eski ham kopya silinir.
- `sohbet.get` yanıt başına ~4 MB bütçe uygular (erken keser, `more=true`); `sohbet.export` sayfalı akışla yazar.
- Aynı oturumun iki hesaptaki Claude kopyasında daha uzun dosya sahiptir.
- Kaynağı silinen oturumlar hard-delete edilmez, `deleted=1` işaretlenir; arşiv kopyası okunabilir/aranabilir kalır (UI'da "kaynak dosya silinmiş" notu). `sohbet.sil` ise hard delete + tombstone'dur.
- Silinen OpenCode oturumları DB'deki canlı kimliklerle karşılaştırılıp `deleted=1` yapılır.
- Arka plan: daemon açılışında + 120 sn'de bir (düşük öncelik, `asyncio.to_thread`, dosyalar arası `pause`,
  durdurma bayrağı ve duraklatma olayı). Her yazıcı kendi WAL bağlantısında `BEGIN IMMEDIATE` kullanır;
  tombstone kontrolü yazma kilidi içinde yeniden yapılır; `stop()` çalışan taramayı bekler.
- `sohbet.ingest` çift çalıştırma kilidi (`_run_lock`, engellemesiz): ikinci istek `already_running=true` döner.

## Protokol komutları

`sohbet.durum`, `sohbet.list` (provider/proje/tarih/metin/sıralama/sayfalama), `sohbet.ara` (FTS5 + vurgulu
parça), `sohbet.get` (mesaj sayfalı), `sohbet.sil`, `sohbet.export` (JSON/Markdown; hedef klasör mutlak, vault /
`ozel` / `.depolar` / arşiv içi ve bağlantı yolları reddedilir), `sohbet.ingest` (`full=true` geri doldurma).
