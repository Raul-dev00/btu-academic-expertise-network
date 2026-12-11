"""Veri modelleri (OOP sınıfları).

Yönerge gereği yalnızca kamuya açık bilgiler tutulur:
ad, unvan, üniversite, birim ve çalışma alanları.
E-posta, telefon ve fotoğraf gibi kişisel bilgiler kesinlikle saklanmaz.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Academic:
    """Bir akademisyeni temsil eden temel veri modeli."""

    id: str
    name: str
    title: str
    university: str
    department: str
    research_areas: list[str] = field(default_factory=list)
    raw_areas: list[str] = field(default_factory=list)
    source: str = "web_scraping"

    def to_dict(self, include_raw: bool = False) -> dict[str, Any]:
        """JSON/CSV dışa aktarımı için sözlük temsili üretir."""
        data: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "title": self.title,
            "university": self.university,
            "department": self.department,
            "research_areas": self.research_areas,
            "source": self.source,
        }
        if include_raw:
            data["raw_areas"] = self.raw_areas
        return data

    def to_csv_row(self) -> dict[str, str]:
        """CSV dışa aktarımı için düzleştirilmiş satır üretir.

        Birden fazla çalışma alanı noktalı virgül (';') ile ayrılır.
        """
        return {
            "id": self.id,
            "name": self.name,
            "title": self.title,
            "university": self.university,
            "department": self.department,
            "research_areas": "; ".join(self.research_areas),
            "source": self.source,
        }


@dataclass
class UniversityConfig:
    """config/universities.json dosyasındaki her üniversite girdisini temsil eder."""

    code: str
    university: str
    department: str
    url: str
    scraper_type: str  # "avesis" | "bs4_custom" | "browser_custom"
    openalex_id: str = ""
    avesis_departments: list[str] = field(default_factory=list)
    parser: str = ""
    notes: str = ""

    @classmethod
    def from_dict(cls, item: dict[str, Any]) -> "UniversityConfig":
        return cls(
            code=item["code"],
            university=item["university"],
            department=item.get("department", "Bilgisayar Mühendisliği"),
            url=item["url"],
            scraper_type=item["scraper_type"],
            openalex_id=item.get("openalex_id", ""),
            avesis_departments=item.get("avesis_departments", []),
            parser=item.get("parser", ""),
            notes=item.get("notes", ""),
        )
