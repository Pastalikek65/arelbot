![Arel — sohbet, oyun ve topluluk araçları](docs/images/arel-header.svg)

<div align="center">

**Sohbet et · Birlikte oyna · Gününü düzenle · Grubunu yönet**

**96 kayıtlı özellik · 48 oyun · 12 AI sağlayıcı desteği · 3.553 otomatik test**

[Özellikler](docs/FEATURES.md) · [48 oyun](docs/GAMES.md) · [Mimari](#mimari) · [Kurulum](#kurulum) · [Operasyon](docs/OPERATIONS.md)

</div>

Arel, özel sohbetler ve Telegram grupları için Python 3.12 ile geliştirilen, asenkron (`bot` / `worker` ayrımlı), yüksek test kapsamlı ve üretim odaklı bir Telegram botudur. **96 kayıtlı özellik** ve **48 çoklu/tekli oyun**; yapay zekâ sohbeti, RAG belge hafızası, Türkiye güncel bilgi araçları, medya işleme ve topluluk moderasyonu ile tek çatı altında sunulur.

---

## Öne Çıkan Özellik Kategorileri

| Alan | Neler Sunar? |
|---|---|
| **Yapay Zekâ & Çok Modlu** | Bağlamlı Türkçe sohbet, kullanıcı/konu hedefli grup yanıtları, açık seçimli **Normal** ve **Roast** modları, çoklu sağlayıcı failover rotasyonu (`River AI`, `OpenAI Codex CLI`, `HRMN`, `Cloudflare`, `Evren`, `NVIDIA NIM` Vision vb.), görsel analizi / soru çözümü / OCR, ses çözümleme, metinden sese (TTS), görsel üretimi, web araması (`/ara`) ve sayfa okuma |
| **Kalıcı Hafıza & Belgeler (RAG)** | ChromaDB tabanlı PDF/DOCX/TXT belge yükleme ve semantik arama; izinli ve sohbet izolasyonlu kalıcı grup hafızası (gizli bilgi/secret filtrelemeli) |
| **Türkiye Bilgi Araçları & Mutfak** | Yemek tarifleri (`/tarif` — arama, günün tarifi, rastgele tarif), AFAD son depremler, Open-Meteo hava durumu ve hava kalitesi, TRT Haber RSS & günlük özet, Döviz.com kur ve altın, EPDK akaryakıt fiyatları, nöbetçi eczaneler, BİM aktüel, şehir/plaka/telefon/ilçe rehberi, uçuş arama bağlantıları |
| **48 Oyun, Ekonomi & Miniapp** | 6 kategoride 48 oyun (`/oyun`), inline görselli kart elleri, lobiler, idempotent bakiye/günlük ödül/mağaza/envanter ekonomisi, crash-recovery destekli `GameRuntime` ve Telegram Miniapp (Okey 101, Satranç, Tavla) |
| **Medya, Alıntı & Sticker** | Redis kuyruklu ayrı `worker` hattında medya indirme ve dönüştürme (`yt-dlp` / FFmpeg), `/q` görsel mesaj alıntıları ve tema/arşiv yönetimi, `/sticker` ile statik/video sticker üretimi ve AI etiketleme |
| **Topluluk Yönetimi & Moderasyon** | Yetkili moderasyonu, uyarı/susturma/yasaklama, flood/link/kelime/medya koruması, captcha ve raid savunması, karşılama/veda, grup notları, filtreler, duyurular ve grup analizleri |
| **Üretkenlik & Bildirimler** | Kişisel notlar, görev listeleri, günlük/haftalık plan, Türkçe doğal tarihli tekrarlı hatırlatıcılar, günlük özet, sessiz saatler ve takip/eşik alarmları |
| **Güvenilirlik & İşletim** | Inline arama, kapsamlı rol tabanlı komut menüleri, özellik anahtarları (`FEATURE_FLAGS`), MongoDB + Redis kalıcı kuyruklar, sağlık kontrolü, metrikler, yedekleme ve geri dönüş araçları |

[Tüm komutlar ve kullanım koşulları →](docs/FEATURES.md) · [96 özellik için teknik kayıt →](docs/FEATURE_CATALOG.md)

---

## Yapay Zekâ ve Çok Modlu Yetenekler

- **Kişilik & Bağlam Motoru:** Normal modda samimi, doğal ve esprili Türkçe konuşur; ciddi konularda üslubunu otomatik dengeler. Roast modu ayrı ve açık seçimli olarak çalışır. Grup sohbetlerinde yanıt verilen mesajı, konuşma önceliğini ve hedef kullanıcıyı ayırt eder.
- **12 Sağlayıcı Destekli Akıllı Yönlendirme (`AIProviderRouter`):** Görev tipine (`chat`, `fast`, `analysis`, `vision`, `summary`, `sticker_tagging`, `embedding`, `transcribe`) göre ayrı rota ve gecikme/hata failover zinciri uygular. Desteklenen sağlayıcılar: `river`, `openai` (Codex CLI / Plan), `hrmn`, `cloudflare`, `evren`, `nvidia`, `groq`, `gemini`, `cerebras`, `freemodel`, `iamhc`, `ninerouter`.
- **Görsel Çözümleme & OCR:** NVIDIA NIM Vision (`meta/llama-3.2-11b-vision-instruct`) ve diğer görsel modeller üzerinden fotoğraf/soru çözümü, okunaklı Türkçe matematik gösterimi ve cevaplanan fotoğrafı soru metniyle birleştirme.
- **Ses & Görsel Üretimi:** Sesli mesajları metne dönüştürme, metinden ses sentezleme (`TTS`) ve `/image` ile görsel üretimi (HRMN çoklu model sırası + Cloudflare yedek hattı).

---

## Kalıcı Hafıza ve Belgeler (RAG)

- **Belge İndeksleme (`DocumentIngestionService`):** PDF, DOCX ve TXT dosyalarını arka plan Redis kuyruğu üzerinden indirip parçalara ayırır, ChromaDB vektör deposuna kaydeder ve kişisel belge aramasıyla yanıt üretir.
- **İzinli Grup Hafızası (`persistent_group_memory`):** Yalnızca açıkça etkinleştirilen gruplarda sohbet bağlamını izole şekilde saklar, token/anahtar benzeri hassas verileri filtreler, TTL olmaksızın kalıcı bağlam sağlar ve kullanıcı talebiyle temizlenebilir.

---

## Türkiye Bilgi Araçları ve Mutfak (`/tarif`)

- **Mutfak & Yemek Tarifleri (`/tarif`):** Lezzet ve Arda'nın Mutfağı kaynaklarından tarif arama, günün tarifi ve rastgele tarif getirme; MongoDB destekli akıllı önbellek.
- **Canlı Veri Sağlayıcıları (`FeatureExecutor`):** Tüm dış kaynaklar tipli sözleşme, devre kesici (circuit breaker), bayat veri (`stale`) bildirimi ve kaynak önbelleğiyle yönetilir:
  - `/hava` & hava kalitesi (Open-Meteo / wttr.in)
  - `/deprem` (AFAD API)
  - `/haber` & günlük özet (TRT Haber RSS)
  - `/kur` (Döviz.com), `/yakit` (EPDK / Güncel Akaryakıt), `/eczane` (Nöbetçi Eczaneler), `/bim` (BİM Aktüel)
  - `/sehir`, `/plaka`, `/telefon`, `/ilce` (yerel Türkiye şehir rehberi)

---

## 48 Oyun, Ekonomi ve Telegram Miniapp

`/oyun` komutu kategorilere ayrılmış oyun salonunu açar. Finansal/puanlı oyunlar `GameActionLedger` (sahiplik kilidi / lease), idempotent `event_id` ve `GameRuntime` otomatik kurtarma döngüsüyle korunur.

| Kategori | Oyunlar |
|---|---|
| **Kelime (10)** | Kelime Oyunu, Anlatmaca, Adam Asmaca, Kelime Zinciri, Türkçe Wordle, Karşı Kelime, Anagram, Harf Maratonu, Sözcük Avı, Yasak Harf |
| **Tahta ve bulmaca (10)** | Connect Four, Gomoku / Beşli, Satranç, XOX, Hafıza Eşleştirme, Mayın Tarlası, Sudoku, Fark Bulmaca, Amiral Battı, 2048 |
| **Bilgi ve tahmin (11)** | Akinatör, Yaş Tahmini, Bilgi Yarışması, Sayı Tahmini, Şifre Tahmin, Kör Sıralama, Kronoloji, Doğru–Yanlış, Dedektif, Beş İpucu, Emoji Bilmece |
| **Kart (5)** | UNO, Batak, Blackjack, Pişti, Papaz Kimde |
| **Grup oyunları (11)** | Takım Tabu, Casus, Vampir Köylü / Kurt Adam (45 rol), Refleks, Ortak Hikâye, Bomba, İki Doğru Bir Yalan, Kimim Ben, Çiz Bil, Takım Bilgi Ligi, Zehirli Kadeh |
| **Sosyal (1)** | Şişe Çevirme |

- **Ekonomi Sistemi:** Sohbet bazlı bakiye, `/gunluk` seri ödülleri, `/magaza` & `/envanter` kozmetik eşyaları, atomik MongoDB BSON makbuzları (`EconomyStore`).
- **Telegram Miniapp:** FastAPI + WebSocket + React/Vite tabanlı web arayüzü ile **Okey 101**, **Satranç** ve **Tavla** masaları (`initData` HMAC doğrulaması ile).

[Kurt Adam rehberi](docs/WEREWOLF_GAME_GUIDE.md) · [Oyun rehberi](docs/GAMES.md)

---

## Medya, Alıntı ve Sticker İşleme

- **Asenkron Worker Kuyrukları:** `MediaJobQueue` ve `DocumentJobQueue`, Redis `BRPOP` ve MongoDB kalıcı durum takibiyle çalışır; geçici hatalarda üstel bekleme (exponential backoff) ve dead-letter kaydı tutar.
- **Medya & Dönüştürme:** Desteklenen bağlantılardan video/ses indirme, FFmpeg/FFprobe ile boyut ve format uyarlama, tekilleştirme (dedup) ve iş iptali.
- **Alıntılar (`/q`) & Stickerlar (`/sticker`):** Telegram mesajlarından özel temalı görsel alıntı kartları oluşturma; fotoğraf/video/GIF yanıtlarından Telegram sticker'a dönüştürme ve AI tabanlı sticker etiketleme.

---

## Hızlı Kullanım

```text
/start
/menu
/hava İstanbul
/deprem
/tarif menemen
/not Toplantı gündemini hazırla
/remind yarın 10:00 Toplantı
/oyun
/uno
/blackjack 100
/image Mavi seramik çaydanlık
```

Bir mesaja `/q` ile yanıt vererek görsel alıntı, uygun medyaya `/sticker` ile yanıt vererek sticker oluşturabilir; `/ayar` ile sohbet/kişilik tercihlerini, `/bildirim` ile takip ve alarm merkezini açabilirsiniz.

---

## Mimari

Bot (`APP_ROLE=bot`) ve ağır iş kuyruğu (`APP_ROLE=worker`) ayrı süreç/konteyner olarak çalışacak şekilde ayrıştırılmıştır.

```mermaid
flowchart LR
    T[Telegram] --> B[main.py / Orchestrator]
    B --> H[Handler katmanı]
    H --> S[Domain servisleri]
    S --> F[FeatureRegistry / FeatureExecutor]
    F --> P[Veri ve AI adaptörleri]
    S --> Q[Redis İş Kuyrukları]
    Q --> W[Worker Süreci]
    W --> T
    S --> D[(MongoDB / ChromaDB)]
    W --> D
```

| Dizin | Sorumluluk |
|---|---|
| `src/handlers` | Telegram komutları, mesajlar, medya, tarifler ve `GameRuntime` |
| `src/features` | Özellik sözleşmeleri, registry, erişim politikası, yönetişim ve veri sağlayıcıları |
| `src/ai`, `src/tools` | AI yönlendirmesi, model adaptörleri, kişilik politikası ve araç çağrıları |
| `src/services` | Kişisel düzen, bildirim, grup hafızası, oyun, ekonomi, sunum ve miniapp servisleri |
| `src/media`, `src/attachments`, `src/documents`, `src/quotes`, `src/stickers` | Redis/Mongo destekli medya, ek dosya, RAG belge, alıntı ve sticker işleme hatları |
| `src/games` | 48 oyunun saf kural motorları ve `GameActionLedger` |
| `src/storage`, `src/database.py`, `src/security` | Atomik MongoDB depoları, log maskeleme, HTML/URL sanitizasyonu ve güvenlik kapıları |
| `deploy`, `scripts`, `src/tests` | Docker/Nginx/monitoring konfigürasyonları, mimari denetleyiciler ve 349 test dosyası |

Ayrıntılar için [ARCHITECTURE.md](docs/ARCHITECTURE.md) ve katkı kuralları için [AGENTS.md](AGENTS.md) dosyalarına bakabilirsiniz.

---

## Güvenlik ve Üretim Sertleştirmesi

- **Kimlik ve Veri Güvenliği:** Üretimde kimlik doğrulamalı MongoDB (`SCRAM-SHA-256`) ve parolalı Redis zorunludur (`Config.validate()`). Tüm loglar `log_redaction.py` ile token/anahtar sızıntısına karşı filtrelenir, Telegram çıktıları `output_sanitizer.py` ile temizlenir.
- **Sağlayıcı Yönetişimi:** Dış kaynak kullanan özellikler `provider_governance.py` onay manifesti ve `FeatureExecutor` devre kesicisi ile denetlenir.
- **Dayanıklı Kuyruk & Oyun Kurtarma:** Eksik ekonomi hesabında hatalı çakışma üretmeyen atomik bakiye kontrolü, `GameRuntime` üstel hata ertelemesi ve Redis `brpop` boş bekleme zaman aşımlarına dayanıklı worker döngüsü içerir.
- **Konteyner Log Rotasyonu:** Üretim Compose katmanında `json-file` log boyutu sınırlandırması (`max-size`, `max-file`) desteklenir.

---

## Kurulum

### Gereksinimler

- Python 3.12+ (`akipy` Akinator istemcisi için gereklidir) ve Docker / Docker Compose.
- Telegram bot tokenı (`TELEGRAM_TOKEN`), sayısal sahip kimliği (`OWNER_ID`) ve en az bir yapılandırılmış AI sağlayıcısı.
- Kalıcı çalışma için MongoDB 8.0+ ve Redis 7.4+ (Geliştirme Compose profili ikisini de başlatır).
- Medya/ses işlemleri için `ffmpeg` ve `ffprobe` (Docker imajında hazırdır).

### Geliştirme Ortamı (Docker Compose)

```powershell
Copy-Item .env.example .env
```

`.env` içinde `TELEGRAM_TOKEN`, `OWNER_ID` ve kullanacağınız AI sağlayıcı anahtarlarını doldurun (`TELEGRAM_MODE=polling`, `APP_ENV=development`, `APP_ROLE=combined`). Gerçek sırları kesinlikle Git'e eklemeyin.

```powershell
docker compose --profile dev up --build
```

### Docker Olmadan Yerel Çalıştırma

MongoDB ve Redis erişilebilir olmalı; `.env` bağlantı adresleri yerel ortama göre ayarlanmalıdır.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -c constraints.txt -r requirements.txt
python main.py
```

Linux/macOS ortamında sanal ortamı `source .venv/bin/activate` ile etkinleştirin. Opsiyonel MCP bağımlılıkları için `requirements-optional.txt` kullanılabilir.

### Üretime Dağıtım

Üretim Compose profili `bot` ve `worker` konteynerlerini ayırır, `MONGODB_REQUIRED=true` ve `MEDIA_REDIS_REQUIRED=true` sıkılaştırmalarını uygular. Webhook modu için HTTPS ters vekil, `WEBHOOK_SECRET` ve port eşlemesi gerekir. Ayrıntılar: [DEPLOYMENT.md](DEPLOYMENT.md) ve [OPERATIONS.md](docs/OPERATIONS.md).

---

## Kalite ve Doğrulama

```powershell
python -m compileall -q main.py src config.py
python scripts/architecture_check.py --strict
python -m pytest src/tests -q --tb=short
python scripts/feature_catalog_audit.py
python scripts/phase_audit.py
```

Son doğrulama sonuçları (`2026-11-26`):
- `python scripts/architecture_check.py --strict`: **0 sorun**
- `python -m pytest src/tests -q --tb=short`: **3.553 geçti, 19 atlandı, 0 hata**

---

## Dokümantasyon

| Rehber | İçerik |
|---|---|
| [Özellikler ve komutlar](docs/FEATURES.md) | Kullanıcı yetenekleri, komut örnekleri ve kullanım koşulları |
| [48 Oyun Rehberi](docs/GAMES.md) | Oyun kuralları, oyuncu sayıları ve komutlar |
| [Kurt Adam Rehberi](docs/WEREWOLF_GAME_GUIDE.md) | 45 rollü Kurt Adam / Vampir Köylü detayları |
| [Teknik özellik kataloğu](docs/FEATURE_CATALOG.md) | Registry anahtarları ve teknik sözleşmeler |
| [Mimari](docs/ARCHITECTURE.md) | Bileşen sınırları ve katman kuralları |
| [Dağıtım](DEPLOYMENT.md) · [Operasyon](docs/OPERATIONS.md) | Kurulum, bakım, yedekleme ve izleme |
| [Veri kaynakları](docs/DATA_SOURCES.md) · [Lisans kayıtları](LICENSES.md) | Dış kaynaklar, atıf ve kullanım koşulları |

---

## Katkı ve Lisans

[Katkı rehberi](CONTRIBUTING.md) yerel kontrolleri ve değişiklik sınırlarını açıklar. Özgün Arel dosyaları MIT bildirimi taşır; UNO entegrasyonu **AGPL-3.0-or-later**, diğer bağımlılıklar kendi lisansları kapsamındadır. Birleşik dağıtım tümüyle MIT olarak sunulmaz. Ayrıntılar: [LICENSES.md](LICENSES.md), [lisans envanteri](licenses.json), [AGPL metni](COPYING.AGPL-3.0).
