"""Curate and download licensed Commons photos for Kimim Ben; never used at runtime."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from html import unescape
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "identity_game"
AGE = ROOT / "assets" / "guess_age" / "catalog.json"
API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "ArelbotOpenSourceGame/1.0 (Wikimedia licensed asset curation)"}
OVERRIDES = {
    "Avukat": "File:Attorney meets with client for estate planning.jpg",
    "İnşaat İşçisi": "File:Helper on construction site.jpg",
    "Sporcu": "File:Man running track and field.jpg",
    "Mimar": "File:Mujer arquitecta en una obra.jpg",
    "Tren Makinisti": "File:81-553.3 cabin and driver.jpg",
    "Denizci": "File:HMS Rodney sailors scrubbing deck crop.jpg",
    "Rehber": "File:Tour guide addressing a group in China.JPG",
    "Muhasebeci": "File:Accounting in Japan, Taisho era - Man with an Abacus and an Account Book, beside Irori (1914 by Elstner Hilton).jpg",
    "Öğretmen": "File:A college professor teaching in a university classroom full of students in Tennessee, United States 01.jpg",
    "Hemşire": "File:Nurse takes a patient's blood pressure.jpg",
    "Doktor": "File:Doctor examines patient's ear.jpg",
    "İtfaiyeci": "File:Firefighter, Ashton Bay, March 2017.jpg",
    "Polis": "File:Two officers from the Bicycle Police Patrol and their cycles - geograph.org.uk - 6507518.jpg",
    "Pilot": "File:Maj Baldwin- C-130J Super Hercules pilot portrait (6141963).jpg",
    "Fırıncı": "File:Baker woman's hands kneading bread dough.jpg",
    "Ressam": "File:A painter at work.jpg",
    "Heykeltıraş": "File:A Sculptor working on a War Memorial to Women who lost their lives in the War - geograph.org.uk - 97720.jpg",
    "Dalgıç": "File:Scuba diver.jpg",
    "Postacı": "File:Postman George Searle delivering mail, Greymouth, 1986. CC310.jpg",
    "Bahçıvan": "File:Gardeners' hard-working for the beauties of Sissi Garden.jpg",
    "Kasap": "File:A butcher at work cutting meat in Borough Market, London.jpg",
    "Hakim": "File:Judge Robert A. Kirsch.jpg",
    "Yazılımcı": "File:African software developer at work, Nigeria.jpg",
    "Paramedik": "File:Paramedic at Work.JPG",
    "Garson": "File:Waiter.jpg",
    "Çevirmen": "File:Secretary Kerry, Laotian Prime Minister Thammavong Listen to Interpreter Translate Remarks at Outset of Bilateral Meeting in Vientiane (23969224723).jpg",
    "Dansçı": "File:Ballet dancer performing grand jeté on stage.jpg",
    "Gökbilimci": "File:Astronomers working at La Silla (ann12046a).jpg",
    "Çiçekçi": "File:Florist putting a bouquet together.jpg",
    "Grafik Tasarımcı": "File:Graphic Designer.jpg",
    "Psikolog": "File:Counselling session.jpg",
    "Çocuk Bakıcısı": "File:Caretaker reads with child.jpg",
}

# Name | Commons search | five manually written, progressively more concrete hints.
PROFESSIONS = """\
Çiftçi|farmer working field|Geçimim mevsimlere bağlı|Toprağa emek veririm|Ürün yetiştiririm|Tarlada uzun saatler geçiririm|Hasatta tırpan kullanabilirim
Aşçı|chef cooking kitchen|Kalabalıklar için hazırlık yaparım|Tat ve koku önemlidir|Tarifleri uygularım|Mutfakta çalışırım|Tencere ve bıçak elimden düşmez
Öğretmen|teacher classroom students|Günüm insanlara bir şey öğretmekle geçer|Sabır ve anlatım işimin parçasıdır|Ders planlarım|Sınıfta çalışırım|Öğrencilerime konuları açıklarım
Doktor|medical doctor hospital|İnsan sağlığıyla ilgilenirim|Belirtileri değerlendiririm|Hastanede çalışabilirim|Teşhis ve tedavi planlarım|Muayenede stetoskop kullanabilirim
Hemşire|nurse hospital patient|İnsan bakımında görev alırım|Vardiyalı çalışabilirim|Hastaları yakından izlerim|İlaç ve bakım uygulamalarını takip ederim|Hastanede hastaların yanında olurum
İtfaiyeci|firefighter fire truck|Tehlikeli anlarda yardıma koşarım|Koruyucu ekipman giyerim|Acil çağrılara çıkarım|Duman ve alevle mücadele ederim|Yangın söndürme aracına binerim
Polis|police officer patrol|Kamu güvenliği için çalışırım|Olay yerinde görev alabilirim|Devriye gezerim|İhbarları değerlendiririm|Rozet ve üniforma taşıyabilirim
Pilot|airline pilot cockpit|İşim sık sık seyahat gerektirir|Hava durumunu takip ederim|Kokpitte görev yaparım|Kalkış ve inişten sorumluyum|Uçağı kullanırım
Astronot|astronaut spacesuit|Yoğun bir eğitimden geçerim|Özel bir giysi kullanabilirim|Yerçekimsiz ortamı deneyimleyebilirim|Uzay görevine katılırım|Dünya dışına çıkan araçta çalışırım
Veteriner|veterinarian animal clinic|Hastalarım konuşarak derdini anlatamaz|Farklı türlerle karşılaşırım|Hayvanların sağlığını korurum|Klinikte patili hastalarım olur|Kedi ve köpekleri muayene ederim
Arkeolog|archaeologist excavation|Geçmişin izlerini araştırırım|Toprak altındaki buluntuları incelerim|Kazı alanında çalışabilirim|Eski uygarlıklara ait nesneleri belgelerim|Tarihi eserler peşindeyim
Mimar|architect building plans|Önce kâğıt üzerinde düşünürüm|Mekânların kullanımını planlarım|Çizim ve ölçülerle çalışırım|Bina tasarımları hazırlarım|Yapıların planını çizerim
Marangoz|carpenter woodworking|Ölçü almak işimin parçası|Atölyede çalışabilirim|Ağaç malzemeye şekil veririm|Mobilya üretebilirim|Testere ve rende kullanırım
Fırıncı|baker bread oven|Günüm çok erken başlayabilir|Hamurla çalışırım|Sıcak bir tezgâhım vardır|Ekmek ve çörek çıkarırım|Ürünleri fırında pişiririm
Balıkçı|fisherman fishing boat|Hava durumunu dikkatle izlerim|Suyla iç içe çalışırım|Ağ kullanabilirim|Tekneyle denize açılabilirim|Denizden av toplarım
Eczacı|pharmacist pharmacy|Sağlık alanında danışmanlık yaparım|İlaç bilgisi gerekir|Reçeteleri kontrol ederim|Raflarımda farklı ilaçlar bulunur|Hastaya ilacını teslim ederim
Diş Hekimi|dentist patient clinic|Sağlık alanında çalışırım|Küçük aletlerle hassas işlem yaparım|Ağız sağlığına bakarım|Dişleri muayene ederim|Çürük ve dolgu tedavisi yaparım
Gazeteci|journalist reporter microphone|Haber peşinde koşarım|Kaynakları doğrularım|Olayları kamuya aktarırım|Röportaj yapabilirim|Haber metni yazarım
Fotoğrafçı|photographer camera working|Işık ve kadraj benim için önemlidir|Anları kaydederim|Objektif seçerim|Çekim yaparım|Fotoğraf makinesi kullanırım
Ressam|artist painting canvas|Renklerle çalışırım|Atölyede üretim yapabilirim|Fırçayla yüzey oluştururum|Tuval kullanırım|Resim yaparım
Heykeltıraş|sculptor sculpture studio|Üç boyutlu düşünürüm|Malzemeye şekil veririm|Taş ya da kil kullanabilirim|Yontma işi yaparım|Heykel üretirim
Müzisyen|musician playing instrument|Sesler benim çalışma alanım|Prova yaparım|Sahnede bulunabilirim|Bir çalgı çalabilirim|Müzik icra ederim
Şoför|bus driver driving|Yol benim iş yerimdir|Trafik kurallarına uyarım|Yolcu taşıyabilirim|Direksiyon başında uzun saatler geçiririm|Araç kullanarak çalışırım
Tren Makinisti|train driver cab|Rayları izlerim|Sefer saatine uyarım|Lokomotifte çalışırım|Vagonları çeken aracı kullanırım|Treni sürerim
Dalgıç|diver underwater scuba|Özel donanım kullanırım|Nefesimi ekipmanla yönetirim|Suyun altına inerim|Derinde görev yapabilirim|Tüple dalış yaparım
Madenci|miner underground mining|Koruyucu baret kullanırım|Yer altında çalışabilirim|Cevher ararım|Tünellerde görev yaparım|Maden çıkarırım
Postacı|postal worker delivering mail|Adresleri iyi takip ederim|Gün boyu dağıtım yaparım|Zarf ve paket taşırım|Kapıları çalarım|Mektup teslim ederim
Bahçıvan|gardener gardening plants|Mevsimleri yakından izlerim|Bitki bakımını bilirim|Budama yaparım|Bahçede çalışırım|Çiçekleri ve ağaçları yetiştiririm
Kasap|butcher meat shop|Keskin aletler kullanırım|Gıda hijyenine dikkat ederim|Etleri hazırlarım|Tezgahta et satarım|Et kesimi yaparım
Terzi|tailor sewing clothes|Ölçü alırım|Kumaşla çalışırım|Dikiş makinesi kullanırım|Giysileri onarırım|Elbise dikerim
Avukat|lawyer courthouse|Dosyalarla çalışırım|Müvekkilimin haklarını savunurum|Mahkemede konuşabilirim|Hukuki danışmanlık veririm|Dava takibi yaparım
Hakim|judge courtroom|Karar verirken tarafsız olmam gerekir|Duruşma yönetirim|Hukuk kurallarını uygularım|Mahkeme salonunda görev yaparım|Hüküm kurarım
Yazılımcı|software developer coding computer|Sorunları adım adım çözerim|Bilgisayarda çok zaman geçiririm|Kod yazarım|Uygulama geliştiririm|Programlama dilleri kullanırım
Elektrikçi|electrician wiring work|Önce güvenliği kontrol ederim|Kablolarla çalışırım|Devreleri incelerim|Priz ve tesisatı onarırım|Elektrik arızasını gideririm
Tesisatçı|plumber fixing pipe|Alet çantamla gezerim|Bağlantı yerlerini kontrol ederim|Borularla çalışırım|Su kaçağını bulurum|Musluk ve su tesisatı onarırım
Kuaför|hairdresser salon haircut|İnsanlarla yakın çalışırım|Makas kullanırım|Saç şekillendiririm|Salonda hizmet veririm|Saç kesimi yaparım
Psikolog|psychologist counseling patient|İyi dinlemek gerekir|Davranışları anlamaya çalışırım|Görüşme yaparım|Ruh sağlığı alanında çalışırım|Danışanla terapi yürütebilirim
Paramedik|paramedic ambulance|Acil durumlara hazırlanırım|Hızlı karar veririm|Sağlık ekibiyle çalışırım|Ambulansla olay yerine giderim|İlk müdahaleyi yaparım
İnşaat İşçisi|construction worker building site|Koruyucu baret takarım|Şantiyede görev alırım|Yapıların yükselmesine katkı veririm|İskele kullanabilirim|Bina yapımında çalışırım
Temizlik Görevlisi|cleaner cleaning public building|Düzenli bir alan bırakırım|Hijyen kurallarını uygularım|Temizlik araçları kullanırım|Ortak alanları temizlerim|Süpürge ve paspasla çalışırım
Garson|waiter serving restaurant|Kalabalık saatlerde hızlı hareket ederim|Siparişleri takip ederim|Masalarla ilgilenirim|Yemek servisi yaparım|Restoranda müşterilere servis ederim
Çevirmen|translator interpreting meeting|İki dil arasında köprü kurarım|Anlamı korumam gerekir|Metinlerle çalışabilirim|Konuşmaları başka dile aktarırım|Dilleri çeviririm
Kütüphaneci|librarian library books|Sessiz bir ortamda çalışabilirim|Katalog düzenlerim|Okurlara yardımcı olurum|Kitapların yerini bilirim|Kütüphanede görev yaparım
Arıcı|beekeeper honey bees|Koruyucu kıyafet giyerim|Kovanlarla ilgilenirim|Küçük kanatlı canlılarla çalışırım|Bal üretimine katkı veririm|Arı kolonilerini yönetirim
Haritacı|cartographer map making|Konum bilgisi kullanırım|Ölçüm yaparım|Yeryüzünü çizimle anlatırım|Harita hazırlarım|Yolları ve sınırları işlerim
Denizci|sailor ship deck|Seyahatim günler sürebilir|Hava ve dalga önemlidir|Güvertede çalışırım|Gemide görev yaparım|Denizde sefer yaparım
Rehber|tour guide group travel|İnsanlara yerleri tanıtırım|Tarih bilgisi işe yarar|Gruplarla gezerim|Gezi rotası anlatırım|Turistik turları yönetirim
Dansçı|dancer performance stage|Ritimle çalışırım|Prova yaparım|Sahnede hareket ederim|Koreografi uygularım|Dans ederek performans sergilerim
Oyuncu|actor performing theater|Bir başkasının yerine geçebilirim|Metin çalışırım|Kamera veya sahnede yer alırım|Rol canlandırırım|Dizi film ya da tiyatroda oynarım
Sporcu|athlete training sport|Düzenli antrenman yaparım|Müsabakalara hazırlanırım|Performansım ölçülür|Bir branşta yarışırım|Sporu meslek olarak yaparım
Hakem|referee sport match|Tarafsız davranmalıyım|Kuralları uygularım|Maç sırasında karar veririm|Düdük çalabilirim|Spor karşılaşmasını yönetirim
Antrenör|coach training team|Başkalarının performansını geliştiririm|Çalışma programı hazırlarım|Takımı çalıştırabilirim|Taktik veririm|Sporculara idman yaptırırım
Bilim İnsanı|scientist laboratory research|Merak benim işimin temelidir|Deney veya gözlem yaparım|Bulguları yayımlarım|Araştırma yürütürüm|Bilimsel soruları incelerim
Gökbilimci|astronomer telescope observatory|Gece göğü ilgimi çeker|Veriler ve teleskop kullanırım|Gezegenleri incelerim|Yıldızları araştırırım|Uzay cisimlerini gözlemlerim
Seramikçi|potter pottery wheel|Kil ile çalışırım|Çark kullanabilirim|Ürünleri fırınlarım|Çanak ve vazo yapabilirim|Seramik biçimlendiririm
Çiçekçi|florist flower shop|Renkleri uyumlu seçerim|Bitkileri düzenlerim|Buket hazırlarım|Çiçek dükkânında çalışırım|Özel günler için çiçek satarım
Kurye|courier delivery bicycle|Adresler arasında dolaşırım|Teslimat süresine dikkat ederim|Paket taşırım|Motor veya bisiklet kullanabilirim|Siparişi kapıya getiririm
Çocuk Bakıcısı|childcare worker children|Sabır ve dikkat gerekir|Günlük bakım düzeni kurarım|Küçüklerle oyun oynarım|Çocukların güvenliğiyle ilgilenirim|Ailelere çocuk bakımında yardım ederim
Muhasebeci|accountant office paperwork|Rakamlarla çok çalışırım|Kayıtları düzenlerim|Gelir gider takip ederim|Vergi belgeleri hazırlarım|Mali hesapları tutarım
Grafik Tasarımcı|graphic designer computer design|Görsel iletişim kurarım|Renk ve düzen seçerim|Dijital araçlar kullanırım|Afiş veya logo tasarlarım|Grafik işler hazırlarım
"""


def clean_html(value: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]*>", "", str(value or ""))).split())


def table_cell(value: str) -> str:
    return " ".join(str(value or "").split()).replace("|", "/")


def field(meta: dict, key: str) -> str:
    return clean_html(meta.get(key, {}).get("value", ""))


def profession_rows() -> list[dict]:
    rows = []
    for line in PROFESSIONS.strip().splitlines():
        name, search, *clues = line.split("|")
        assert len(clues) == 5, name
        rows.append({"id": "job_" + re.sub(r"[^a-z0-9]+", "_", name.casefold().translate(
            str.maketrans("ıİğĞüÜşŞöÖçÇ", "iigguussoo cc".replace(" ", "")))).strip("_"),
                     "category": "profession", "name": name, "aliases": [name.casefold()],
                     "clues": clues, "search": search})
    assert len(rows) == 60, len(rows)
    return rows


def commons_image(session: requests.Session, search: str) -> dict:
    params = {"action": "query", "generator": "search",
        "gsrsearch": f"{search} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 20,
        "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 512,
        "format": "json"}
    for attempt in range(4):
        response = session.get(API, params=params, timeout=25)
        if response.status_code != 429:
            break
        time.sleep(min(30, int(response.headers.get("Retry-After", "5")) + attempt * 5))
    response.raise_for_status()
    pages = list(response.json().get("query", {}).get("pages", {}).values())
    blocked = ("painting", "drawing", "poster", "logo", "icon", "illustration", "statue", "ad", "banner")
    allowed = ("CC BY", "CC0", "Public domain")
    choices = []
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        title = page.get("title", "").casefold()
        license_name = field(meta, "LicenseShortName")
        if (any(term in title for term in blocked) or not license_name.startswith(allowed)
                or info.get("width", 0) < 500 or info.get("height", 0) < 320
                or not str(info.get("mime", "image/jpeg")).startswith("image/")):
            continue
        overlap = sum(word in title for word in search.casefold().split() if len(word) > 3)
        choices.append((overlap, page, info, meta, license_name))
    if not choices:
        raise ValueError(f"No licensed photo for {search}")
    _, page, info, meta, license_name = max(choices, key=lambda item: item[0])
    return {"download_url": info.get("thumburl") or info["url"],
            "source_url": info.get("descriptionurl") or
                "https://commons.wikimedia.org/wiki/" + quote(page["title"].replace(" ", "_")),
            "author": field(meta, "Artist")[:250] or "Wikimedia Commons contributor",
            "license": license_name,
            "license_url": (field(meta, "LicenseUrl") or
                            "https://creativecommons.org/publicdomain/mark/1.0/").replace(
                                "http://creativecommons.org/", "https://creativecommons.org/")}


def commons_title(session: requests.Session, title: str) -> dict:
    params = {"action": "query", "titles": title,
        "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 512,
        "format": "json"}
    for attempt in range(4):
        response = session.get(API, params=params, timeout=25)
        if response.status_code != 429:
            break
        time.sleep(min(30, int(response.headers.get("Retry-After", "10")) + attempt * 5))
    response.raise_for_status()
    page = next(iter(response.json().get("query", {}).get("pages", {}).values()))
    info = page["imageinfo"][0]
    meta = info.get("extmetadata") or {}
    license_name = field(meta, "LicenseShortName")
    if not license_name.startswith(("CC BY", "CC0", "Public domain")):
        raise ValueError("image license not accepted")
    return {"download_url": info.get("thumburl") or info["url"],
            "source_url": info["descriptionurl"],
            "author": field(meta, "Artist")[:250] or "Wikimedia Commons contributor",
            "license": license_name,
            "license_url": (field(meta, "LicenseUrl") or
                            "https://creativecommons.org/publicdomain/mark/1.0/").replace(
                                "http://creativecommons.org/", "https://creativecommons.org/")}


def build():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    age = {row["person_name"]: row for row in json.loads(AGE.read_text(encoding="utf-8"))["photos"]}
    existing = OUTPUT / "catalog.json"
    previous = {row["id"]: row for row in json.loads(existing.read_text(encoding="utf-8"))["cards"]} if existing.exists() else {}
    cards = []
    session = requests.Session()
    session.headers.update(HEADERS)
    refresh_arg = next((arg for arg in sys.argv if arg.startswith("--refresh-indexes=")), "")
    refresh_indexes = {int(item) for item in refresh_arg.partition("=")[2].split(",") if item.isdecimal()}
    for index, row in enumerate(profession_rows(), start=1):
        card_id = row["id"]
        cached = previous.get(card_id)
        refresh = ("--refresh-overrides" in sys.argv and row["name"] in OVERRIDES or
                   index in refresh_indexes)
        if cached and (ROOT / cached["image"]).is_file() and not refresh:
            cached["license_url"] = cached["license_url"].replace(
                "http://creativecommons.org/", "https://creativecommons.org/")
            cached["author"] = " ".join(str(cached["author"]).split())
            cards.append(cached)
            continue
        try:
            source = (commons_title(session, OVERRIDES[row["name"]])
                      if row["name"] in OVERRIDES else commons_image(session, row.pop("search")))
            url = source.pop("download_url")
            if not url.startswith(("https://upload.wikimedia.org/", "https://thumb.wikimedia.org/")):
                raise ValueError("unexpected image host")
            downloaded = session.get(url, timeout=30)
            downloaded.raise_for_status()
            if len(downloaded.content) > 12_000_000:
                raise ValueError("image too large")
            from io import BytesIO
            image = Image.open(BytesIO(downloaded.content)).convert("RGB")
            image.thumbnail((768, 768))
            filename = card_id + ".jpg"
            destination = OUTPUT / filename
            image.save(destination, format="JPEG", quality=83, optimize=True)
            row.update(source, image=f"assets/identity_game/{filename}",
                       sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),
                       modified="resized and EXIF removed")
            cards.append(row)
            print("profession", row["name"], source["source_url"], flush=True)
            time.sleep(2)
        except (requests.RequestException, OSError, ValueError, KeyError) as exc:
            print("SKIP", row["name"], type(exc).__name__, str(exc)[:100], flush=True)
            if cached and (ROOT / cached["image"]).is_file():
                cards.append(cached)
    # Celebrity rows are curated separately and reuse the age catalog's vetted local files.
    for name, clues in CELEBRITY_CLUES.items():
        photo = age.get(name)
        if not photo:
            raise ValueError(f"Missing local celebrity portrait: {name}")
        credit = photo["credit"].split(" · ", 1)
        cards.append({"id": "celeb_" + photo["person_id"].casefold(),
            "category": "celebrity", "name": name, "aliases": [name.casefold()],
            "clues": clues, "image": "assets/guess_age/" + photo["filename"],
            "sha256": photo["sha256"], "source_url": photo["source_url"],
            "author": " ".join(credit[0].split()), "license": credit[-1], "license_url": photo["license_url"]})
    payload = {"schema_version": 1, "cards": cards}
    existing.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Kimim Ben görselleri", "", "Kaynaklar ve fotoğrafçılar bot mesajlarında gösterilmez; her dosyanın lisansı aşağıdadır.",
             "Meslek görselleri görüntü boyutu küçültülüp EXIF bilgileri çıkarılarak değiştirilmiştir; ünlü görselleri yaş tahmini arşivinden aynen kullanılmıştır.", "",
             "| Kart | Fotoğrafçı | Lisans | Kaynak |", "| --- | --- | --- | --- |"]
    for card in cards:
        lines.append(f"| {table_cell(card['name'])} | {table_cell(card['author'])} | "
                     f"[{table_cell(card['license'])}]({card['license_url']}) | "
                     f"[Commons]({card['source_url']}) |")
    (OUTPUT / "ATTRIBUTION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("TOTAL", len(cards), "profession", sum(r["category"] == "profession" for r in cards),
          "celebrity", sum(r["category"] == "celebrity" for r in cards), flush=True)


CELEBRITIES = """\
Ayla Algan|Sahneyle de kamera önünde de çalıştım|Oyunculuk ve müzikle ilgilendim|Türk tiyatrosunda uzun yıllar yer aldım|Yeşilçam döneminde filmlerde oynadım|Adım A harfiyle başlar
Gülse Birsel|Öykülerimi mizahla anlatırım|Hem yazar hem oyuncuyum|Dizi senaryoları hazırladım|Avrupa Yakası ve Jet Sosyete ile tanınırım|Soyadım B harfiyle başlar
Aytaç Şaşmaz|Kamera önünde rol alırım|Türk televizyon dizilerinde oynadım|Romantik komedi türünde göründüm|Baht Oyunu dizisinde yer aldım|Soyadım Ş harfiyle başlar
Selahattin Paşalı|Oyunculuk yapıyorum|Dijital platform dizilerinde de rol aldım|Tarih ve dönem hikâyelerinde göründüm|Pera Palas'ta Gece Yarısı dizisinde oynadım|Soyadım P harfiyle başlar
Kubilay Aka|Televizyon oyuncusuyum|Gençlik ve dram yapımlarında yer aldım|Vatanım Sensin dizisinde göründüm|Çukur dizisindeki rolle tanınırım|Soyadım üç harflidir
Caner Cindoruk|Dram dizilerinde rol alırım|Sinemada ve televizyonda oynadım|Kadın dizisinde yer aldım|Sadakatsiz dizisinde Volkan'ı canlandırdım|Soyadım C harfiyle başlar
Talât Bulut|Uzun yıllardır kamera önündeyim|Türk sinemasında yer aldım|Televizyon dizilerinde baba rolleri de oynadım|Yasak Elma dizisinde Halit'i canlandırdım|Soyadım B harfiyle başlar
Merve Boluğur|Televizyon dizilerinde oynadım|Gençlik yapımlarıyla tanındım|Kuzey Güney dizisinde göründüm|Acemi Cadı'da başroldeydim|Soyadım B harfiyle başlar
Hilmi Cem İntepe|Önce yarışmayla geniş kitlelere ulaştım|Dans ve sporla da ilgilendim|Daha sonra oyunculuk yaptım|Survivor yarışmasını kazandım|Adım iki kelimelidir
Berkay Ateş|Tiyatro ve ekranda rol aldım|Dram türünde yapımlarda göründüm|Anne dizisinde oynadım|Çukur dizisinde Mahsun'u canlandırdım|Soyadım A harfiyle başlar
Feyyaz Duman|Oyunculuk yapıyorum|Türk televizyon dramlarında rol aldım|Baraj dizisinde oynadım|Kadın dizisinde Arif'i canlandırdım|Soyadım D harfiyle başlar
Şener Şen|Türk sinemasında uzun bir kariyerim var|Hem komedi hem dram rollerinde oynadım|Tosun Paşa filminde göründüm|Züğürt Ağa filminde başroldeydim|Soyadım üç harflidir
Acun Ilıcalı|Medya dünyasında çalışıyorum|Kariyerime spor muhabirliğiyle başladım|Televizyon yarışmaları hazırladım|TV8 ve Survivor ile anılırım|Acun Firarda'yı sundum
İlhan Şeşen|Şarkı söyler ve bestelerim|Bir müzik grubunun kurucularındandım|Oyunculuk da yaptım|Grup Gündoğarken ile tanınırım|Soyadım Ş harfiyle başlar
Azra Akın|Moda ve ekran dünyasında yer aldım|Uluslararası bir güzellik yarışmasına katıldım|Türkiye'yi temsil ettim|2002 Miss World seçildim|Soyadım A harfiyle başlar
Halit Akçatepe|Yeşilçam filmlerinde oynadım|Komedi rollerimle tanınırım|Bir okul sınıfının unutulmaz kadrosundaydım|Hababam Sınıfı'nda Güdük Necmi'ydim|Soyadım A harfiyle başlar
Levent Kırca|Tiyatro ve televizyonda komedi yaptım|Toplumsal konuları mizahla anlattım|Skeçlerde pek çok karakter oynadım|Olacak O Kadar programını hazırladım|Soyadım K harfiyle başlar
Gonca Vuslateri|Tiyatro ve dizilerde oynadım|Komedi yapımlarında rol aldım|Türkiye'de televizyonla tanındım|Yalan Dünya dizisinde Eylem'i canlandırdım|Soyadım V harfiyle başlar
İclâl Aydın|Hem kitap yazar hem oyunculuk yaparım|Romanlarım okurla buluştu|Ekranda aile hikâyelerinde yer aldım|Üç Kız Kardeş dizisinde oynadım|Adım İ harfiyle başlar
Ayşen Gruda|Yeşilçam komedileriyle tanındım|Tiyatro sahnesinde de çalıştım|Bir güzellik yarışması lakabım olmuştu|Domates Güzeli diye anıldım|Soyadım G harfiyle başlar
Elçin Sangu|Televizyon dizilerinde oyuncuyum|Romantik komediyle öne çıktım|Çarpışma dizisinde rol aldım|Kiralık Aşk'ta Defne'yi canlandırdım|Soyadım S harfiyle başlar
Kartal Tibet|Yeşilçam'da hem oynadım hem yönettim|Tarihi kahraman filmlerinde göründüm|Komedi filmleri yönettim|Tarkan filmlerinde başroldeydim|Soyadım T harfiyle başlar
Zeki Alasya|Türk komedisinde uzun yıllar çalıştım|Yönetmenlik de yaptım|Metin Akpınar ile sık sık beraber oynadım|Gülen Gözler filminde yer aldım|Soyadım A harfiyle başlar
Özkan Uğur|Müzik ve oyunculuk yaptım|Bas gitar çaldım|Üç kişilik bir grupla tanındım|MFÖ grubunun üyesiydim|Soyadım U harfiyle başlar
Ozan Güven|Sinemada ve dizilerde oynadım|Tarihi bir dizide rol aldım|Fi dizisinde başroldeydim|Muhteşem Yüzyıl'da Rüstem Paşa'yı oynadım|Soyadım G harfiyle başlar
Filiz Akın|Yeşilçam kuşağındanım|Türk sinemasında başroller oynadım|Zarif ve modern karakterlerle tanındım|Dört yapraklı yonca diye anılan yıldızlardanım|Soyadım A harfiyle başlar
Kerem Alışık|Tiyatro ve televizyon oyuncusuyum|Sanatçı bir aileden geliyorum|Dram dizilerinde rol aldım|Bir Zamanlar Çukurova'da Fekeli'yi canlandırdım|Soyadım A harfiyle başlar
Furkan Andıç|Televizyon dizilerinde oynuyorum|Romantik komedi rollerim var|Tatlı İntikam dizisinde rol aldım|Her Yerde Sen'de Demir'i canlandırdım|Soyadım A harfiyle başlar
Ezel Akay|Kamera arkasında çalışırım|Sinemada yönetmenlik yaparım|Neredesin Firuze filmini yönettim|Hacivat Karagöz Neden Öldürüldü filmini çektim|Soyadım A harfiyle başlar
İlker Ayrık|Oyunculuk ve sunuculuk yaptım|Komedi projelerinde yer aldım|Yarışma programı sundum|Ben Bilmem Eşim Bilir'i sundum|Soyadım A harfiyle başlar
Turabi Çamkıran|Spor ve yarışma dünyasında tanındım|Dövüş sporlarıyla ilgilendim|Bir ada yarışmasına katıldım|Survivor'ı birden fazla kez kazandım|Soyadım Ç harfiyle başlar
Nazan Eckes|Televizyon sunucusuyum|Almanya'da ekranlarda yer aldım|Eğlence programları sundum|RTL ekranlarıyla tanınırım|Soyadım E harfiyle başlar
Şoray Uzun|Oyunculuk ve sunuculuk yaptım|Aile komedilerinde oynadım|Seksenler dizisinde yer aldım|Seksenler'de Ahmet'i canlandırdım|Soyadım U harfiyle başlar
Barış Falay|Tiyatro ve televizyonda oynadım|Dram dizileriyle tanındım|Ezel dizisinde rol aldım|Medcezir'de Selim'i canlandırdım|Soyadım F harfiyle başlar
Rowan Atkinson|İngiliz komedi oyuncusuyum|Az konuşan bir karakter yarattım|Blackadder dizisinde oynadım|Mr Bean karakteriyle tanınırım|Soyadım A harfiyle başlar
Jason Derülo|Amerikalı pop şarkıcısıyım|Dans da yaparım|2000'lerin sonunda yükseldim|Whatcha Say adlı şarkıyla tanındım|Soyadım D harfiyle başlar
Paula Abdul|Şarkı ve dans kariyerim var|Koreografi de yaptım|Bir müzik yarışmasında jüriydim|American Idol jürisinde yer aldım|Soyadım A harfiyle başlar
Jason Alexander|Amerikalı oyuncuyum|Komedi dizisinde uzun yıllar oynadım|Bir karakterim Jerry'nin arkadaşıydı|Seinfeld'de George Costanza'ydım|Soyadım A harfiyle başlar
Lily Allen|İngiliz şarkıcıyım|Pop müzikte tanındım|2000'lerde çıkış yaptım|Smile adlı şarkıyı söyledim|Soyadım A harfiyle başlar
Christina Aguilera|Güçlü sesiyle tanınan şarkıcıyım|Bir yetenek yarışmasında koçluk yaptım|2000'ler pop müziğinde öne çıktım|Genie in a Bottle şarkısını söyledim|Soyadım A harfiyle başlar
Drew Barrymore|Çocuk yaşta sinemaya başladım|Amerikalı oyuncu ve sunucuyum|Bir uzaylı filminde küçükken oynadım|E.T. filminde rol aldım|Soyadım B harfiyle başlar
Charlie Puth|Amerikalı müzisyenim|Şarkı yazıp piyano çalarım|Film müziğiyle geniş kitlelere ulaştım|See You Again şarkısını seslendirdim|Soyadım P harfiyle başlar
Stephen Colbert|Amerikan televizyonunda sunucuyum|Siyasi hiciv yaparım|Gece programı hazırladım|The Late Show'u sundum|Soyadım C harfiyle başlar
Bill Burr|Stand-up komedyeniyim|Amerikalı oyuncu ve yazarım|Sahne gösterilerimle tanınırım|The Mandalorian dizisinde oynadım|Soyadım B harfiyle başlar
Hannibal Buress|Amerikalı komedyenim|Stand-up gösterileri yaparım|Televizyon skeçlerinde yer aldım|The Eric Andre Show'da göründüm|Soyadım B harfiyle başlar
Emily Blunt|İngiliz oyuncuyum|Drama ve komedide rol aldım|The Devil Wears Prada'da oynadım|Oppenheimer filminde rol aldım|Soyadım B harfiyle başlar
Bruno Mars|Amerikalı şarkıcı ve prodüktörüm|Funk ve pop tarzında çalışırım|Bir ikili projede Silk Sonic adı vardı|24K Magic şarkısını söyledim|Sahne adım iki kelimelidir
Lana Del Rey|Amerikalı şarkıcıyım|Melankolik pop tarzıyla tanınırım|Sinema estetiğini müziğe taşırım|Summertime Sadness şarkısını söyledim|Sahne adım üç kelimelidir
Billie Jean King|Tenis dünyasında tanınırım|Grand Slam şampiyonluklarım var|Kadın sporunda eşitlik için çalıştım|Battle of the Sexes maçında oynadım|Soyadım K harfiyle başlar
Russell Brand|İngiliz komedyen ve oyuncuyum|Stand-up sahnesine çıktım|Radyo ve televizyon yaptım|Get Him to the Greek filminde oynadım|Soyadım B harfiyle başlar
Hayley Atwell|İngiliz oyuncuyum|Sinema ve dizilerde rol aldım|Bir süper kahraman evreninde göründüm|Peggy Carter'ı canlandırdım|Soyadım A harfiyle başlar
Sally Field|Amerikalı oyuncuyum|Birden fazla Oscar kazandım|Forrest Gump filminde oynadım|Mrs Doubtfire filminde de rol aldım|Soyadım F harfiyle başlar
Isla Fisher|Avustralyalı oyuncuyum|Komedi filmlerinde rol aldım|Bir alışveriş filmiyle tanındım|Confessions of a Shopaholic'te oynadım|Soyadım F harfiyle başlar
Emma Bunton|İngiliz şarkıcıyım|Bir kız grubunda yer aldım|Grubum 1990'larda çok ünlüydü|Spice Girls'te Baby Spice'tım|Soyadım B harfiyle başlar
James Acaster|İngiliz komedyenim|Stand-up gösterileri yaparım|Panel programlarında görünürüm|Taskmaster yarışmasına katıldım|Soyadım A harfiyle başlar
Sean Kingston|Jamaika kökenli Amerikalı şarkıcıyım|Reggae ve pop etkileri taşırım|2000'lerde hit çıkardım|Beautiful Girls şarkısını söyledim|Sahne adım iki kelimelidir
John Bradley-West|İngiliz oyuncuyum|Fantastik bir dizide uzun süre oynadım|Kuzeyde geçen hikâyede yer aldım|Game of Thrones'ta Samwell Tarly'ydim|Soyadım iki parçalıdır
Lindsay Davenport|Amerikalı tenisçiyim|Grand Slam kazandım|Teklerde dünya bir numarası oldum|1990'larda ve 2000'lerde zirvedeydim|Soyadım D harfiyle başlar
Jason Bonham|İngiliz davulcuyum|Babam da çok ünlü bir davulcuydu|Rock müzikle tanınırım|Led Zeppelin ailesiyle bağlantım var|Soyadım B harfiyle başlar
Jidenna|Amerikalı rapçi ve şarkıcıyım|Sahne adım tek kelimedir|2010'larda çıkış yaptım|Classic Man şarkısıyla tanındım|Adım J harfiyle başlar
"""


def celebrity_rows() -> dict[str, list[str]]:
    rows = {}
    for line in CELEBRITIES.strip().splitlines():
        name, *clues = line.split("|")
        assert len(clues) == 5, name
        rows[name] = clues
    assert len(rows) == 60, len(rows)
    return rows


CELEBRITY_CLUES = celebrity_rows()


if __name__ == "__main__":
    build()
