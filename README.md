# Akademik Uzmanlık Ağı — Web Scraping & OpenAlex Veri Toplama Modülü

2026–2027 BTÜ Bilgisayar Mühendisliği Python Programlama Dönem Projesi için Türkiye'deki **39 üniversitenin** (nihai temiz veri setinde **38 üniversite**, **670 akademisyen**) Bilgisayar Mühendisliği (CS/CENG) bölümlerindeki akademisyenlerin kamuya açık bilgilerini (ad, unvan, üniversite, birim, çalışma alanları) toplayan, OpenAlex ile zenginleştiren ve normalleştirerek JSON/CSV formatında dışa aktaran modüler Python uygulamasıdır.

## Klasör Yapısı

```text
PythonProje/
├── config/
│   └── universities.json               # 39 Türk üniversitesinin URL, scraper tipi ve OpenAlex ID ayarları
├── scraper/
│   ├── models.py                       # Academic ve UniversityConfig veri modelleri (OOP)
│   ├── base_scraper.py                 # Soyut temel sınıf (BaseScraper)
│   ├── avesis_scraper.py               # AVESİS portalları için ortak scraper (28 üniversite)
│   ├── html_scrapers.py                # BeautifulSoup (8 üniversite) ve tarayıcı tabanlı (3 üniversite) scraperlar
│   ├── openalex_enricher.py            # OpenAlex Authors API zenginleştirici (kurum bazlı toplu sorgu + önbellek)
│   ├── normalizer.py                   # Türkçe/İngilizce alan normalizasyonu (200+ kural), tekilleştirme, gizlilik filtresi
│   └── exporter.py                     # JSON, CSV ve özet rapor dışa aktarıcı
├── data/
│   ├── raw/                            # Ham veriler ve OpenAlex önbelleği
│   └── processed/
│       ├── academics.json              # Ekibin graf modüllerine verilecek temiz JSON (670 akademisyen)
│       ├── academics.csv               # Ekibin graf modüllerine verilecek temiz CSV (UTF-8)
│       └── scraping_report.json        # Raporda kullanılacak kapsam ve normalizasyon istatistikleri
├── install_requirements.py             # Tüm ekip için tek tıkla çalıştırılabilir kütüphane kurulum scripti
├── requirements.txt                    # install_requirements.py tarafından otomatik senkronize edilir
├── run_scraper.py                      # Ana veri toplama ve normalizasyon uygulaması (CLI)
└── rapor_notlari_web_scraping.txt      # Proje raporu ve ekip arkadaşları için adım adım teknik notlar
```

## Kurulum (Tüm Ekip İçin Ortak Script)

Projede gereken tüm Python kütüphaneleri doğrudan çalıştırılabilir **`install_requirements.py`** scripti üzerinden kurulur:

```bash
py install_requirements.py
```

Kurulu/eksik paketleri kurulum yapmadan kontrol etmek için:

```bash
py install_requirements.py --check
```

## Veri Toplama Pipeline'ını Çalıştırma

```bash
py run_scraper.py
```

### Faydalı Komut Seçenekleri

* **Sadece belirli üniversiteleri test etmek için:**
  ```bash
  py run_scraper.py --only btu bilkent itu odtu
  ```
* **Web sitelerini tekrar taramadan ham veriden normalizasyonu yeniden çalıştırmak için (~0.5 sn):**
  ```bash
  py run_scraper.py --from-raw
  ```
* **Ücretsiz OpenAlex API anahtarıyla ek zenginleştirme yapmak için:**
  ```bash
  py run_scraper.py --from-raw --openalex-api-key SENIN_ANAHTARIN
  ```
* **OpenAlex zenginleştirmeyi atlayıp yalnızca web scraping çalıştırmak için:**
  ```bash
  py run_scraper.py --skip-openalex
  ```

## Veri Gizliliği ve Dokümantasyon

* Proje kurallarına uygun olarak yalnızca kamuya açık **ad, unvan, üniversite, birim ve çalışma alanları** toplanır. E-posta, telefon ve fotoğraf gibi kişisel veriler ayrıştırma aşamasında alınmaz; ek olarak `DataNormalizer` içerisindeki gizlilik filtresiyle (regex denetimi) çıktıya sızması engellenir.
* Sürecin tüm teknik detayları, mimari kararlar (Scrapy karşılaştırması dahil), programın adım adım çalışma sırası ve rapor taslak notları için **`rapor_notlari_web_scraping.txt`** dosyasına bakabilirsiniz.
