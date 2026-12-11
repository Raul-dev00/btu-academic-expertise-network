"""Tüm scraper sınıflarının türediği soyut temel sınıf (OOP Abstract Base Class)."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod

import requests
import urllib3

from scraper.models import Academic, UniversityConfig

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """HTTP oturumu, bekleme süresi (rate-limiting) ve hata yönetimini sağlayan temel sınıf."""

    DEFAULT_HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
    }

    def __init__(self, delay_seconds: float = 0.5, timeout: int = 20) -> None:
        self.delay_seconds = delay_seconds
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(self.DEFAULT_HEADERS)

    def fetch_html(self, url: str) -> str:
        """Verilen URL'den HTML içeriğini güvenli biçimde çeker."""
        time.sleep(self.delay_seconds)
        response = self.session.get(url, timeout=self.timeout, verify=False)
        response.raise_for_status()
        if not response.encoding or response.encoding.lower() == "iso-8859-1":
            response.encoding = response.apparent_encoding or "utf-8"
        return response.text

    @abstractmethod
    def scrape(self, config: UniversityConfig) -> list[Academic]:
        """İlgili üniversitenin akademisyen listesini döndürür."""
        raise NotImplementedError
