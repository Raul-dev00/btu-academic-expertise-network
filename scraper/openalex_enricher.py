"""OpenAlex REST API üzerinden akademisyen çalışma alanlarını zenginleştiren istemci.

Verimli kullanım için iki aşamalı strateji uygular:
1. Kurum bazlı toplu sorgu (Batch Institution Fetch): Her üniversite için tek bir
   API isteğiyle Bilgisayar Bilimleri (field.id=17) yazarlarını çeker ve yerel isim
   eşleştirmesi yapar. Böylece yüzlerce tekil istek yerine üniversite başına 1 istek harcar.
2. İsteğe bağlı tekil yazar sorgusu + yerel JSON önbellek (cache).
   HTTP 429 (rate-limit) veya ağ hatası durumunda önbelleğe boş kayıt yazmaz ve
   süreyi boşa harcamadan nazikçe durur.

Ücretsiz OpenAlex API anahtarı için: https://openalex.org/settings/api
Ortam değişkeni olarak `OPENALEX_API_KEY` veya CLI'da `--openalex-api-key` verilebilir.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import requests

from scraper.models import Academic

logger = logging.getLogger(__name__)

TURKISH_FOLD = str.maketrans(
    {
        "ç": "c", "Ç": "c",
        "ğ": "g", "Ğ": "g",
        "ı": "i", "I": "i", "İ": "i",
        "ö": "o", "Ö": "o",
        "ş": "s", "Ş": "s",
        "ü": "u", "Ü": "u",
        "â": "a", "Â": "a",
        "î": "i", "Î": "i",
        "û": "u", "Û": "u",
    }
)


def fold_turkish(text: str) -> str:
    """Türkçe karakterleri ASCII karşılıklarına indirgeyerek eşleştirmeyi kolaylaştırır."""
    folded = text.translate(TURKISH_FOLD).lower()
    return re.sub(r"[^a-z\s]", " ", folded).strip()


def names_match(query_name: str, candidate_name: str) -> bool:
    """İki akademisyen adının (Türkçe karakter farklarına toleranslı) aynı kişi olup olmadığını denetler."""
    q_tokens = [t for t in fold_turkish(query_name).split() if len(t) > 1]
    c_tokens = [t for t in fold_turkish(candidate_name).split() if len(t) > 1]
    if not q_tokens or not c_tokens:
        return False
    if q_tokens[-1] != c_tokens[-1]:
        return False
    q_firsts = set(q_tokens[:-1])
    c_firsts = set(c_tokens[:-1])
    if q_firsts & c_firsts:
        return True
    if any(qf[0] == cf[0] for qf in q_firsts for cf in c_firsts):
        return True
    return False


class OpenAlexEnricher:
    """OpenAlex Authors API istemcisi (kurum bazlı toplu sorgu + önbellekli)."""

    API_URL = "https://api.openalex.org/authors"

    def __init__(
        self,
        cache_path: Path,
        api_key: str | None = None,
        max_workers: int = 4,
        min_areas_threshold: int = 3,
        max_topics_per_author: int = 6,
        timeout: int = 15,
    ) -> None:
        self.cache_path = cache_path
        self.api_key = api_key or os.environ.get("OPENALEX_API_KEY", "").strip()
        self.max_workers = max_workers
        self.min_areas_threshold = min_areas_threshold
        self.max_topics_per_author = max_topics_per_author
        self.timeout = timeout
        self._lock = threading.Lock()
        self._rate_limited = False
        self._cache: dict[str, list[str]] = self._load_cache()
        self._session = requests.Session()
        headers = {
            "User-Agent": "BTU-Academic-Network-Project/1.0 (mailto:student-project@btu.edu.tr)",
            "Accept": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        self._session.headers.update(headers)

    def _load_cache(self) -> dict[str, list[str]]:
        if self.cache_path.exists():
            try:
                data = json.loads(self.cache_path.read_text(encoding="utf-8"))
                # Daha önce 429 nedeniyle boş kaydedilmiş olabilecek kayıtları temiz tut
                return {k: v for k, v in data.items() if isinstance(v, list) and len(v) > 0}
            except Exception:
                return {}
        return {}

    def _save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            self.cache_path.write_text(
                json.dumps(self._cache, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def _request_json(self, params: dict[str, Any]) -> dict[str, Any] | None:
        if self._rate_limited:
            return None
        try:
            time.sleep(0.15)
            resp = self._session.get(self.API_URL, params=params, timeout=self.timeout)
            if resp.status_code == 429:
                logger.warning(
                    "OpenAlex günlük ücretsiz kota sınırına ulaşıldı (HTTP 429). "
                    "Mevcut önbellek kullanılacak; daha fazla sorgu için --openalex-api-key verebilirsiniz."
                )
                self._rate_limited = True
                return None
            if resp.status_code != 200:
                return None
            return resp.json()
        except Exception as err:
            logger.debug("OpenAlex istek hatası: %s", err)
            return None

    def _fetch_institution_cs_authors(self, openalex_inst_id: str) -> list[dict[str, Any]]:
        """Tek API çağrısıyla kurumun en üretken CS yazarlarını çeker."""
        if not openalex_inst_id or self._rate_limited:
            return []
        params = {
            "filter": f"affiliations.institution.id:{openalex_inst_id},topics.field.id:17",
            "sort": "works_count:desc",
            "per-page": 200,
            "select": "id,display_name,topics,x_concepts,works_count",
        }
        data = self._request_json(params)
        if not data:
            return []
        return data.get("results") or []

    def _lookup_author_topics(self, name: str, openalex_inst_id: str) -> list[str]:
        cache_key = f"{openalex_inst_id}|{fold_turkish(name)}"
        with self._lock:
            if cache_key in self._cache:
                return list(self._cache[cache_key])

        if self._rate_limited:
            return []

        params = {
            "filter": (
                f"affiliations.institution.id:{openalex_inst_id}"
                if openalex_inst_id
                else "last_known_institutions.country_code:TR"
            ),
            "search": fold_turkish(name),
            "per-page": 5,
            "select": "id,display_name,topics,x_concepts,works_count",
        }
        data = self._request_json(params)
        if not data:
            return []

        results = data.get("results") or []
        matched = self._pick_best_author(name, results)
        topics = self._extract_cs_topics(matched) if matched else []
        if topics:
            with self._lock:
                self._cache[cache_key] = topics
        return topics

    @staticmethod
    def _pick_best_author(query_name: str, results: list[dict[str, Any]]) -> dict[str, Any] | None:
        candidates = [
            author
            for author in results
            if names_match(query_name, author.get("display_name", ""))
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda a: a.get("works_count", 0), reverse=True)
        return candidates[0]

    def _extract_cs_topics(self, author: dict[str, Any]) -> list[str]:
        """OpenAlex author kaydından en belirgin CS/mühendislik araştırma alanlarını ayıklar."""
        collected: list[str] = []
        seen: set[str] = set()

        def add_topic(label: str) -> None:
            clean = label.strip()
            key = clean.lower()
            if clean and key not in seen:
                seen.add(key)
                collected.append(clean)

        for c in author.get("x_concepts") or []:
            level = c.get("level", 0)
            score = c.get("score", 0)
            label = (c.get("display_name") or "").strip()
            if level in (1, 2, 3) and score >= 35 and label:
                add_topic(label)
            if len(collected) >= self.max_topics_per_author:
                break

        if len(collected) < self.max_topics_per_author:
            for t in (author.get("topics") or [])[:6]:
                subfield = ((t.get("subfield") or {}).get("display_name") or "").strip()
                if subfield:
                    add_topic(subfield)
                if len(collected) >= self.max_topics_per_author:
                    break

        return collected[: self.max_topics_per_author]

    def enrich(
        self,
        academics: list[Academic],
        uni_to_openalex: dict[str, str],
        enrich_all: bool = False,
    ) -> dict[str, int]:
        """Önce önbellek ve kurum-bazlı toplu sorgu, ardından kalanlar için tekil sorgu uygular."""
        targets = [
            ac
            for ac in academics
            if enrich_all or len(ac.research_areas) < self.min_areas_threshold
        ]
        if not targets:
            return {"queried": 0, "enriched": 0}

        enriched_count = 0
        remaining: list[Academic] = []

        # 1. Önce yerel önbellekten anında doldur
        for ac in targets:
            inst_id = uni_to_openalex.get(ac.university, "")
            cache_key = f"{inst_id}|{fold_turkish(ac.name)}"
            cached = self._cache.get(cache_key)
            if cached:
                self._apply_topics(ac, cached)
                enriched_count += 1
            else:
                remaining.append(ac)

        # 2. Kurum bazlı toplu sorgu (üniversite başına yalnızca 1 istek)
        by_uni: dict[str, list[Academic]] = {}
        for ac in remaining:
            by_uni.setdefault(ac.university, []).append(ac)

        still_remaining: list[Academic] = []
        for uni, uni_academics in by_uni.items():
            inst_id = uni_to_openalex.get(uni, "")
            batch_authors = self._fetch_institution_cs_authors(inst_id) if inst_id else []
            for ac in uni_academics:
                matched = self._pick_best_author(ac.name, batch_authors) if batch_authors else None
                topics = self._extract_cs_topics(matched) if matched else []
                if topics:
                    self._apply_topics(ac, topics)
                    self._cache[f"{inst_id}|{fold_turkish(ac.name)}"] = topics
                    enriched_count += 1
                else:
                    still_remaining.append(ac)

        # 3. Kota müsaitse kalanlar için tekil yazar sorgusu yap
        if still_remaining and not self._rate_limited:
            logger.info("OpenAlex tekil sorgu: %d kalan akademisyen kontrol ediliyor...", len(still_remaining))
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = {
                    executor.submit(
                        self._lookup_author_topics,
                        ac.name,
                        uni_to_openalex.get(ac.university, ""),
                    ): ac
                    for ac in still_remaining
                }
                for fut in as_completed(futures):
                    ac = futures[fut]
                    oa_topics = fut.result()
                    if oa_topics:
                        self._apply_topics(ac, oa_topics)
                        enriched_count += 1

        self._save_cache()
        logger.info(
            "OpenAlex zenginleştirme tamamlandı: %d / %d akademisyen zenginleştirildi.",
            enriched_count,
            len(targets),
        )
        return {"queried": len(targets), "enriched": enriched_count}

    @staticmethod
    def _apply_topics(ac: Academic, topics: list[str]) -> None:
        ac.raw_areas.extend(topics)
        ac.research_areas.extend(topics)
        if "openalex" not in ac.source:
            ac.source = f"{ac.source}+openalex"
