"""Akademik Uzmanlık Ağı - Web Scraping & OpenAlex Veri Toplama Ana Pipeline'ı.

Kullanım örnekleri:
    py run_scraper.py                         # 35 üniversitenin tamamı + OpenAlex zenginleştirme
    py run_scraper.py --only btu bilkent koc  # Sadece belirli üniversiteleri test et
    py run_scraper.py --skip-openalex         # OpenAlex zenginleştirmeyi atla
    py run_scraper.py --keep-empty            # Çalışma alanı boş olan kayıtları silme
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

from scraper.avesis_scraper import AvesisScraper
from scraper.base_scraper import BaseScraper
from scraper.exporter import DataExporter
from scraper.html_scrapers import BrowserDepartmentScraper, Bs4DepartmentScraper
from scraper.models import Academic, UniversityConfig
from scraper.normalizer import DataNormalizer
from scraper.openalex_enricher import OpenAlexEnricher

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config" / "universities.json"
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"


def load_university_configs(
    config_path: Path, only_codes: list[str] | None = None
) -> list[UniversityConfig]:
    raw_items = json.loads(config_path.read_text(encoding="utf-8"))
    configs = [UniversityConfig.from_dict(item) for item in raw_items]
    if only_codes:
        wanted = {c.lower() for c in only_codes}
        configs = [cfg for cfg in configs if cfg.code.lower() in wanted]
    return configs


def build_scraper_registry() -> dict[str, BaseScraper]:
    """Her scraper tipi için ilgili OOP sınıf örneğini döndürür."""
    return {
        "avesis": AvesisScraper(delay_seconds=0.3),
        "bs4_custom": Bs4DepartmentScraper(delay_seconds=0.4),
        "browser_custom": BrowserDepartmentScraper(delay_seconds=0.5, wait_js_seconds=2.5),
    }


def run_pipeline(
    only_codes: list[str] | None = None,
    skip_openalex: bool = False,
    enrich_all: bool = False,
    keep_empty: bool = False,
    openalex_api_key: str | None = None,
    from_raw: bool = False,
) -> None:
    started_at = time.time()
    configs = load_university_configs(CONFIG_PATH, only_codes=only_codes)
    if not configs:
        logging.error("Çalıştırılacak üniversite bulunamadı. config/universities.json dosyasını kontrol edin.")
        return

    exporter = DataExporter(raw_dir=RAW_DIR, processed_dir=PROCESSED_DIR)
    raw_academics: list[Academic] = []
    uni_errors: dict[str, str] = {}
    uni_to_openalex: dict[str, str] = {cfg.university: cfg.openalex_id for cfg in configs}

    if from_raw:
        raw_file = RAW_DIR / "raw_academics.json"
        if not raw_file.exists():
            logging.error("Ham veri dosyası bulunamadı: %s", raw_file)
            return
        raw_items = json.loads(raw_file.read_text(encoding="utf-8"))
        for item in raw_items:
            raw_academics.append(
                Academic(
                    id=item["id"],
                    name=item["name"],
                    title=item["title"],
                    university=item["university"],
                    department=item["department"],
                    research_areas=list(item.get("research_areas", [])),
                    raw_areas=list(item.get("raw_areas", [])),
                    source=item.get("source", "web_scraping"),
                )
            )
        logging.info("Ham veriden %d kayıt yüklendi (--from-raw).", len(raw_academics))
    else:
        logging.info("Toplam %d üniversite için veri toplama başlıyor...", len(configs))
        registry = build_scraper_registry()

        for idx, cfg in enumerate(configs, start=1):
            scraper = registry.get(cfg.scraper_type)
            if not scraper:
                msg = f"Desteklenmeyen scraper_type: {cfg.scraper_type}"
                logging.error("[%d/%d] %s -> %s", idx, len(configs), cfg.university, msg)
                uni_errors[cfg.university] = msg
                continue

            try:
                logging.info("[%d/%d] Taranıyor: %s (%s)", idx, len(configs), cfg.university, cfg.scraper_type)
                items = scraper.scrape(cfg)
                raw_academics.extend(items)
            except Exception as err:
                logging.error("[%d/%d] HATA (%s): %s", idx, len(configs), cfg.university, err)
                uni_errors[cfg.university] = str(err)

        raw_path = exporter.save_raw(raw_academics)
        logging.info("Ham veri kaydedildi: %s (%d kayıt)", raw_path, len(raw_academics))

    openalex_stats = {"queried": 0, "enriched": 0}
    if not skip_openalex and raw_academics:
        enricher = OpenAlexEnricher(
            cache_path=RAW_DIR / "openalex_cache.json",
            api_key=openalex_api_key,
        )
        openalex_stats = enricher.enrich(
            raw_academics,
            uni_to_openalex=uni_to_openalex,
            enrich_all=enrich_all,
        )

    normalizer = DataNormalizer()
    clean_academics, norm_stats = normalizer.normalize(
        raw_academics,
        drop_empty_areas=not keep_empty,
    )

    json_path = exporter.save_processed_json(clean_academics)
    csv_path = exporter.save_processed_csv(clean_academics)
    report_path = exporter.save_report(
        academics=clean_academics,
        norm_stats=norm_stats,
        openalex_stats=openalex_stats,
        university_errors=uni_errors,
    )

    elapsed = time.time() - started_at
    uni_count = len({a.university for a in clean_academics})
    area_count = len({area for a in clean_academics for area in a.research_areas})

    print("\n" + "=" * 65)
    print("VERİ TOPLAMA VE NORMALİZASYON TAMAMLANDI")
    print("=" * 65)
    print(f"Geçen süre               : {elapsed:.1f} saniye")
    print(f"Kapsanan üniversite      : {uni_count} / {len(configs)}")
    print(f"Ham akademisyen kaydı    : {norm_stats['raw_records']}")
    print(f"Tekilleştirilen kayıt    : {norm_stats['duplicates_merged']}")
    print(f"Alanı boş elenen kayıt   : {norm_stats['dropped_no_areas']}")
    print(f"Gizlilik filtresi engeli : {norm_stats['privacy_filtered_tokens']}")
    print(f"OpenAlex zenginleştirme  : {openalex_stats['enriched']} / {openalex_stats['queried']}")
    print(f"Temiz akademisyen sayısı : {len(clean_academics)}")
    print(f"Benzersiz çalışma alanı  : {area_count}")
    print("-" * 65)
    print(f"JSON çıktısı             : {json_path}")
    print(f"CSV çıktısı              : {csv_path}")
    print(f"Rapor çıktısı            : {report_path}")
    if uni_errors:
        print(f"Hata alınan üniversite   : {len(uni_errors)} ({', '.join(uni_errors.keys())})")
    print("=" * 65)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Türkiye CS/CENG Akademisyen Veri Toplama ve Normalizasyon Aracı"
    )
    parser.add_argument(
        "--only",
        nargs="+",
        help="Sadece belirtilen üniversite kodlarını çalıştırır (örn: --only btu bilkent odtu).",
    )
    parser.add_argument(
        "--skip-openalex",
        action="store_true",
        help="OpenAlex API zenginleştirme adımını atlar.",
    )
    parser.add_argument(
        "--enrich-all",
        action="store_true",
        help="Çalışma alanı dolu olan akademisyenleri de OpenAlex ile ek olarak zenginleştirir.",
    )
    parser.add_argument(
        "--keep-empty",
        action="store_true",
        help="Hiç çalışma alanı bulunamayan akademisyenleri de çıktıya dahil eder.",
    )
    parser.add_argument(
        "--openalex-api-key",
        default=None,
        help="Ücretsiz OpenAlex API anahtarı (veya OPENALEX_API_KEY ortam değişkeni).",
    )
    parser.add_argument(
        "--from-raw",
        action="store_true",
        help="Web sitelerini tekrar taramadan data/raw/raw_academics.json üzerinden zenginleştirme ve normalizasyonu yeniden çalıştırır.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )
    args = parse_args()
    run_pipeline(
        only_codes=args.only,
        skip_openalex=args.skip_openalex,
        enrich_all=args.enrich_all,
        keep_empty=args.keep_empty,
        openalex_api_key=args.openalex_api_key,
        from_raw=args.from_raw,
    )
