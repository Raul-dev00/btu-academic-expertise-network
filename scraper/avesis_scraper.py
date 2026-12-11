"""AVESİS (Akademik Veri Yönetim Sistemi) portalları için ortak scraper sınıfı.

Türkiye'deki 20'den fazla üniversite aynı AVESİS altyapısını kullandığı için
tek bir sınıf üzerinden yapılandırma dosyasıyla (universities.json) tüm
Bilgisayar Mühendisliği akademisyenleri ve WoS/Scopus/AVESİS araştırma alanları
toplanabilmektedir.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from scraper.base_scraper import BaseScraper
from scraper.models import Academic, UniversityConfig

logger = logging.getLogger(__name__)


class AvesisScraper(BaseScraper):
    """AVESİS araştırma bilgi sistemlerinden bölüm bazlı akademisyen çeker."""

    PAGE_SIZE = 50  # AVESİS proxy tek istekte en fazla 50 kayıt döndürür

    def scrape(self, config: UniversityConfig) -> list[Academic]:
        endpoint = f"{config.url.rstrip('/')}/proxy/search/search_user/_search"
        query = self._build_query(config.avesis_departments)

        academics: list[Academic] = []
        offset = 0
        total_hits = None

        while True:
            payload = {
                "from": offset,
                "size": self.PAGE_SIZE,
                "query": query,
            }
            time.sleep(self.delay_seconds)
            resp = None
            for attempt in range(2):
                try:
                    resp = self.session.post(
                        endpoint,
                        json=payload,
                        headers={"Content-Type": "application/json"},
                        timeout=max(self.timeout, 30),
                        verify=False,
                    )
                    resp.raise_for_status()
                    break
                except Exception:
                    if attempt == 1:
                        raise
                    time.sleep(1.5)
            data = resp.json()

            hits_obj = data.get("hits", {})
            if total_hits is None:
                raw_total = hits_obj.get("total", 0)
                total_hits = raw_total.get("value", 0) if isinstance(raw_total, dict) else int(raw_total)

            hits = hits_obj.get("hits", [])
            if not hits:
                break

            for idx, hit in enumerate(hits, start=offset + 1):
                src = hit.get("_source", {})
                academic = self._parse_hit(src, config, idx)
                if academic:
                    academics.append(academic)

            offset += len(hits)
            if offset >= (total_hits or 0):
                break

        logger.info("[%s] AVESİS üzerinden %d akademisyen çekildi.", config.code, len(academics))
        return academics

    @staticmethod
    def _build_query(departments: list[str]) -> dict[str, Any]:
        if departments:
            return {
                "bool": {
                    "should": [
                        {"term": {"departmentname_primary.keyword": dept}}
                        for dept in departments
                    ],
                    "minimum_should_match": 1,
                }
            }
        return {
            "bool": {
                "should": [
                    {"match_phrase": {"departmentname_primary": "Bilgisayar Mühendisliği"}},
                    {"match_phrase": {"departmentname_secondary": "Computer Engineering"}},
                ],
                "minimum_should_match": 1,
            }
        }

    @staticmethod
    def _extract_topics(src: dict[str, Any]) -> list[str]:
        """AVESİS, Scopus ve WoS alan listelerinden İngilizce/Türkçe konuları ayıklar."""
        topics: list[str] = []
        for field_name in ("avesistopic", "scopustopic", "wostopic"):
            entries = src.get(field_name) or []
            if not isinstance(entries, list):
                continue
            for item in entries:
                if not isinstance(item, dict):
                    continue
                name_obj = item.get("Name") or item.get("name") or {}
                if isinstance(name_obj, dict):
                    # Tercih sırası: İngilizce (Secondary) -> Current -> Primary
                    val = (
                        name_obj.get("Secondary")
                        or name_obj.get("Current")
                        or name_obj.get("Primary")
                        or ""
                    )
                else:
                    val = str(name_obj)
                val = val.strip()
                if val:
                    topics.append(val)
        return topics

    def _parse_hit(
        self, src: dict[str, Any], config: UniversityConfig, idx: int
    ) -> Academic | None:
        first_name = (src.get("name") or "").strip()
        surname = (src.get("surname") or "").strip()
        full_name = f"{first_name} {surname}".strip()
        if not full_name:
            return None

        title = (src.get("title_primary") or src.get("title_secondary") or "").strip()
        raw_areas = self._extract_topics(src)

        return Academic(
            id=f"{config.code}_{idx:03d}",
            name=full_name,
            title=title,
            university=config.university,
            department=config.department,
            research_areas=list(raw_areas),
            raw_areas=list(raw_areas),
            source="avesis",
        )
