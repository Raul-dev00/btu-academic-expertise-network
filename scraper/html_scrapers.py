"""Üniversitelerin doğrudan Bilgisayar Mühendisliği web sayfaları için HTML scraper sınıfları.

- Bs4DepartmentScraper: Statik HTML sayfalarını requests + BeautifulSoup ile tarar.
- BrowserDepartmentScraper: JavaScript ile dinamik yüklenen sayfaları headless Chrome
  (Selenium veya Playwright) ile işleyip BeautifulSoup ile ayrıştırır.

Not: E-posta, telefon ve fotoğraf gibi kişisel bilgiler ayrıştırma aşamasında
bilinçli olarak görmezden gelinir.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Callable

from bs4 import BeautifulSoup

from scraper.base_scraper import BaseScraper
from scraper.models import Academic, UniversityConfig

logger = logging.getLogger(__name__)

# Unvan ayırma için ortak regex deseni
TITLE_REGEX = re.compile(
    r"^(Assoc\.?\s*Prof\.?(?:\s*Dr\.?)?|Assist\.?\s*Prof\.?(?:\s*Dr\.?)?|"
    r"Asst\.?\s*Prof\.?(?:\s*Dr\.?)?|Associate\s+Professor|Assistant\s+Professor|"
    r"Dr\.?\s*Öğr\.?\s*Üyesi|Doktor\s+Öğretim\s+Üyesi|Yrd\.?\s*Doç\.?\s*Dr\.?|"
    r"Doç\.?\s*Dr\.?|Prof\.?\s*Dr\.?|Full\s+Professor|Professor|Prof\.?|"
    r"Öğr\.?\s*Gör\.?(?:\s*Dr\.?)?|Arş\.?\s*Gör\.?(?:\s*Dr\.?)?|"
    r"Profesör|Doçent|Araştırma\s+Görevlisi|Öğretim\s+Görevlisi|"
    r"Instructor|Lecturer|Dr\.?)\s+",
    re.IGNORECASE,
)


def split_title_and_name(text: str) -> tuple[str, str]:
    """'Prof. Dr. Haydar ÖZKAN' gibi bir metni (unvan, ad_soyad) şeklinde ayırır."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    match = TITLE_REGEX.match(cleaned)
    if match:
        title = match.group(1).strip()
        name = cleaned[match.end() :].strip(" ,-|")
        return title, name
    return "", cleaned


def split_areas_text(text: str) -> list[str]:
    """Virgül, noktalı virgül veya satır sonuyla ayrılmış araştırma alanlarını böler."""
    if not text:
        return []
    parts = re.split(r"[,;\n•|]+", text)
    results: list[str] = []
    for part in parts:
        item = re.sub(r"\s+", " ", part).strip(" .:-–—")
        if 2 <= len(item) <= 100:
            results.append(item)
    return results


class Bs4DepartmentScraper(BaseScraper):
    """Statik HTML bölüm sayfalarını BeautifulSoup ile ayrıştıran scraper."""

    def scrape(self, config: UniversityConfig) -> list[Academic]:
        html = self.fetch_html(config.url)
        return self.parse_html(html, config, source_label="web_scraping_bs4")

    def parse_html(
        self, html: str, config: UniversityConfig, source_label: str = "web_scraping_bs4"
    ) -> list[Academic]:
        soup = BeautifulSoup(html, "html.parser")
        parsers: dict[str, Callable[[BeautifulSoup, UniversityConfig, str], list[Academic]]] = {
            "btu": self._parse_btu,
            "bilkent": self._parse_bilkent,
            "koc": self._parse_koc,
            "deu": self._parse_deu,
            "boun": self._parse_boun,
            "tobb": self._parse_tobb,
            "iyte": self._parse_iyte,
            "ege": self._parse_ege,
            "itu": self._parse_itu,
            "sabanci": self._parse_sabanci,
            "ozyegin": self._parse_ozyegin,
        }
        parser_fn = parsers.get(config.parser)
        if not parser_fn:
            raise ValueError(f"Tanımsız parser: {config.parser}")

        academics = parser_fn(soup, config, source_label)
        logger.info("[%s] %s ile %d akademisyen çekildi.", config.code, source_label, len(academics))
        return academics

    # --- Üniversite bazlı temiz HTML ayrıştırıcılar ---

    def _parse_btu(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """BTÜ Bilgisayar Mühendisliği (mdbf.btu.edu.tr) kadro sayfası."""
        results: list[Academic] = []
        for row in soup.select("div.row"):
            col_name = row.select_one("div.col-md-3 b")
            if not col_name:
                continue
            raw_full = col_name.get_text(" ", strip=True)
            title, name = split_title_and_name(raw_full)
            if not name:
                continue

            col_areas = row.select_one("div.col-md-4")
            raw_areas: list[str] = []
            if col_areas:
                for sm in col_areas.select("small"):
                    raw_areas.extend(split_areas_text(sm.get_text(" ", strip=True)))

            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=list(raw_areas),
                    raw_areas=list(raw_areas),
                    source=source,
                )
            )
        return results

    def _parse_bilkent(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """Bilkent CS (w3.cs.bilkent.edu.tr/faculty-members/) kadro sayfası."""
        results: list[Academic] = []
        seen_names: set[str] = set()

        for grp in soup.select("div.wp-block-group.is-vertical"):
            paragraphs = grp.find_all("p", recursive=False)
            if not paragraphs:
                continue
            name_text = paragraphs[0].get_text(" ", strip=True)
            title, name = split_title_and_name(name_text)
            if not name or not title or name.lower() in seen_names:
                continue
            seen_names.add(name.lower())

            raw_areas: list[str] = []
            if len(paragraphs) >= 2:
                # Kişisel iletişim satırlarını (Email, Office, Phone, Homepage) atla
                lines = [
                    line.strip()
                    for line in paragraphs[1].get_text("\n").splitlines()
                    if line.strip()
                ]
                for line in lines:
                    low = line.lower()
                    if any(
                        low.startswith(prefix)
                        for prefix in (
                            "email", "e-mail", "e-posta", "eposta", "office",
                            "ofis", "phone", "tel", "homepage", "fax", "web",
                        )
                    ):
                        continue
                    if "@" in line or re.search(r"\(\d{3}\)", line):
                        continue
                    raw_areas.extend(split_areas_text(line))

            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=list(raw_areas),
                    raw_areas=list(raw_areas),
                    source=source,
                )
            )
        return results

    def _parse_koc(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """Koç Üniversitesi Bilgisayar Mühendisliği kadro sayfası."""
        results: list[Academic] = []
        for card in soup.select("div.card.mb-5"):
            name_el = card.select_one("h3.card-title")
            if not name_el:
                continue
            name = name_el.get_text(" ", strip=True)
            title_el = card.select_one("h5")
            title = title_el.get_text(" ", strip=True) if title_el else ""
            area_el = card.select_one("small.card-text")
            raw_areas = split_areas_text(area_el.get_text(" ", strip=True)) if area_el else []

            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=list(raw_areas),
                    raw_areas=list(raw_areas),
                    source=source,
                )
            )
        return results

    def _parse_deu(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """Dokuz Eylül Üniversitesi Bilgisayar Mühendisliği kadro sayfası."""
        results: list[Academic] = []
        for row in soup.select("div.su-row"):
            cols = row.select("div.su-column")
            if len(cols) < 4:
                continue
            name_col = cols[1]
            strong = name_col.find("strong")
            if not strong:
                continue
            name = strong.get_text(" ", strip=True)
            if not name or "iletişim" in name.lower() or "öğretim" in name.lower():
                continue
            em = name_col.find("em")
            title = em.get_text(" ", strip=True) if em else ""
            area_col = cols[3]
            raw_areas = split_areas_text(area_col.get_text(" ", strip=True))

            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=list(raw_areas),
                    raw_areas=list(raw_areas),
                    source=source,
                )
            )
        return results

    def _parse_boun(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """Boğaziçi Üniversitesi CMPE kadro sayfası."""
        results: list[Academic] = []
        for card in soup.select("div.boun-person"):
            name_el = card.select_one("p.boun-person-name")
            if not name_el:
                continue
            name = name_el.get_text(" ", strip=True)
            role_el = card.select_one("p.boun-person-role")
            title = role_el.get_text(" ", strip=True) if role_el else ""
            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=[],
                    raw_areas=[],
                    source=source,
                )
            )
        return results

    def _parse_tobb(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """TOBB ETÜ Bilgisayar Mühendisliği kadro sayfası."""
        results: list[Academic] = []
        for item in soup.select("div.user-list__item__content"):
            h3 = item.find("h3")
            if not h3:
                continue
            full_text = h3.get_text(" ", strip=True)
            if "," in full_text:
                name_part, title_part = full_text.split(",", 1)
                name = name_part.strip()
                title = title_part.strip()
            else:
                title, name = split_title_and_name(full_text)
            if not name:
                continue
            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=[],
                    raw_areas=[],
                    source=source,
                )
            )
        return results

    def _parse_iyte(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """İYTE Bilgisayar Mühendisliği kadro sayfası."""
        results: list[Academic] = []
        for card in soup.select("div.stm-teacher"):
            name_el = card.select_one("div.stm-teacher__name")
            if not name_el:
                continue
            name = name_el.get_text(" ", strip=True)
            role_el = card.select_one("div.stm-teacher-title-ad-role")
            title = role_el.get_text(" ", strip=True) if role_el else ""
            # İdari personeli ele
            if any(k in title.lower() for k in ("sekreter", "memur", "idari", "teknisyen", "şef")):
                continue
            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=[],
                    raw_areas=[],
                    source=source,
                )
            )
        return results

    def _parse_ege(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """Ege Üniversitesi Bilgisayar Mühendisliği kadro sayfası."""
        results: list[Academic] = []
        for tr in soup.find_all("tr"):
            if not tr.select_one("td.bm-img"):
                continue
            tds = tr.find_all("td")
            if len(tds) < 2:
                continue
            info_td = tds[1]
            strong = info_td.find("strong")
            if not strong:
                continue
            name = strong.get_text(" ", strip=True)
            # İlk satır genellikle "Hasan BULUT , Prof.Dr." biçimindedir
            first_line = info_td.get_text("\n").splitlines()[0] if info_td.get_text() else ""
            title = ""
            if "," in first_line:
                title = first_line.split(",", 1)[1].strip()
            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=[],
                    raw_areas=[],
                    source=source,
                )
            )
        return results

    def _parse_itu(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """İTÜ Bilgisayar Mühendisliği (JS ile yüklenen) kadro sayfası."""
        results: list[Academic] = []
        for card in soup.select("div.arastirmaci"):
            name_el = card.select_one("span.name")
            if not name_el:
                continue
            name = name_el.get_text(" ", strip=True)
            title_el = card.select_one("span.title")
            title = title_el.get_text(" ", strip=True) if title_el else ""
            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=[],
                    raw_areas=[],
                    source=source,
                )
            )
        return results

    def _parse_sabanci(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """Sabancı Üniversitesi CS (JS ile yüklenen) kadro + detay sayfası."""
        results: list[Academic] = []
        seen: set[str] = set()
        for card in soup.select("div.card-wrapper"):
            name_el = card.select_one("span.card-title")
            if not name_el:
                continue
            name = re.sub(r"\s+", " ", name_el.get_text(" ", strip=True))
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            job_el = card.select_one("span.card-job")
            title = job_el.get_text(" ", strip=True) if job_el else "Faculty Member"

            # Detay sayfasından 'Areas of Interest' bölümünü BeautifulSoup ile çek
            raw_areas: list[str] = []
            link_el = card.find("a", href=True)
            if link_el and "detail" in link_el["href"]:
                detail_url = link_el["href"]
                if detail_url.startswith("/"):
                    detail_url = f"https://cs.sabanciuniv.edu{detail_url}"
                try:
                    detail_html = self.fetch_html(detail_url)
                    detail_soup = BeautifulSoup(detail_html, "html.parser")
                    for h in detail_soup.find_all(["h2", "h3", "h4", "h5", "strong", "div", "span"]):
                        if h.get_text(" ", strip=True).lower() == "areas of interest":
                            nxt = h.find_next_sibling()
                            if nxt:
                                raw_areas.extend(split_areas_text(nxt.get_text(" ", strip=True)))
                            break
                except Exception as err:
                    logger.debug("Sabancı detay sayfası okunamadı (%s): %s", name, err)

            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=list(raw_areas),
                    raw_areas=list(raw_areas),
                    source=source,
                )
            )
        return results

    def _parse_ozyegin(
        self, soup: BeautifulSoup, config: UniversityConfig, source: str
    ) -> list[Academic]:
        """Özyeğin Üniversitesi CS (JS ile yüklenen) kadro sayfası."""
        results: list[Academic] = []
        seen: set[str] = set()
        for li in soup.select('li[itemtype="https://schema.org/Person"]'):
            given = li.select_one('[itemprop="givenName"]')
            family = li.select_one('[itemprop="familyName"]')
            if given or family:
                name = f"{given.get_text(strip=True) if given else ''} {family.get_text(strip=True) if family else ''}".strip()
            else:
                name_el = li.select_one('[itemprop="name"]')
                name = name_el.get_text(" ", strip=True) if name_el else ""
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            title_el = li.select_one('[itemprop="jobTitle"]') or li.select_one("p")
            title = title_el.get_text(" ", strip=True) if title_el else ""
            results.append(
                Academic(
                    id=f"{config.code}_{len(results) + 1:03d}",
                    name=name,
                    title=title,
                    university=config.university,
                    department=config.department,
                    research_areas=[],
                    raw_areas=[],
                    source=source,
                )
            )
        return results


class BrowserDepartmentScraper(Bs4DepartmentScraper):
    """JavaScript ile dinamik yüklenen sayfalar için headless tarayıcı tabanlı scraper.

    Öncelikle Selenium (Chrome WebDriver) kullanmayı dener; sürücü erişilemezse
    otomatik olarak Playwright (yerel Chrome kanalı) ile sorunsuz devam eder.
    """

    def __init__(self, delay_seconds: float = 0.5, timeout: int = 25, wait_js_seconds: float = 3.0) -> None:
        super().__init__(delay_seconds=delay_seconds, timeout=timeout)
        self.wait_js_seconds = wait_js_seconds

    def fetch_rendered_html(self, url: str) -> tuple[str, str]:
        """Sayfayı gerçek tarayıcıda açar ve (html, engine_name) döndürür."""
        # 1. Selenium dene (yerel chromedriver mevcutsa veya erişilebiliyorsa)
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options

            opts = Options()
            opts.add_argument("--headless=new")
            opts.add_argument("--no-sandbox")
            opts.add_argument("--disable-gpu")
            opts.add_argument("--ignore-certificate-errors")
            opts.add_argument("--window-size=1920,1080")
            driver = webdriver.Chrome(options=opts)
            driver.set_page_load_timeout(self.timeout)
            try:
                driver.get(url)
                time.sleep(self.wait_js_seconds)
                return driver.page_source, "web_scraping_selenium"
            finally:
                driver.quit()
        except Exception as sel_err:
            logger.info("Selenium kullanılamadı (%s), Playwright (Chrome) ile devam ediliyor.", type(sel_err).__name__)

        # 2. Playwright (yerel Chrome kanalı - sürücü indirmeye gerek duymaz)
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            context = browser.new_context(ignore_https_errors=True)
            page = context.new_page()
            try:
                page.goto(url, wait_until="networkidle", timeout=self.timeout * 1000)
                page.wait_for_timeout(int(self.wait_js_seconds * 1000))
                return page.content(), "web_scraping_playwright"
            finally:
                browser.close()

    def scrape(self, config: UniversityConfig) -> list[Academic]:
        html, engine_label = self.fetch_rendered_html(config.url)
        return self.parse_html(html, config, source_label=engine_label)
