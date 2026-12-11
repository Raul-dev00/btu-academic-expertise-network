"""Temizlenmiş akademisyen verisini JSON, CSV ve özet rapor formatlarında dışa aktarır."""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from scraper.models import Academic


class DataExporter:
    """Veri setini JSON, CSV ve raporlama metrikleri olarak kaydeder."""

    CSV_FIELDS = [
        "id",
        "name",
        "title",
        "university",
        "department",
        "research_areas",
        "source",
    ]

    def __init__(self, raw_dir: Path, processed_dir: Path) -> None:
        self.raw_dir = raw_dir
        self.processed_dir = processed_dir
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.processed_dir.mkdir(parents=True, exist_ok=True)

    def save_raw(self, academics: list[Academic]) -> Path:
        path = self.raw_dir / "raw_academics.json"
        payload = [ac.to_dict(include_raw=True) for ac in academics]
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def save_processed_json(self, academics: list[Academic]) -> Path:
        path = self.processed_dir / "academics.json"
        payload = [ac.to_dict(include_raw=False) for ac in academics]
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def save_processed_csv(self, academics: list[Academic]) -> Path:
        path = self.processed_dir / "academics.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.CSV_FIELDS)
            writer.writeheader()
            for ac in academics:
                writer.writerow(ac.to_csv_row())
        return path

    def save_report(
        self,
        academics: list[Academic],
        norm_stats: dict[str, Any],
        openalex_stats: dict[str, int],
        university_errors: dict[str, str],
    ) -> Path:
        uni_counts = Counter(ac.university for ac in academics)
        source_counts = Counter(ac.source for ac in academics)
        area_counts = Counter(area for ac in academics for area in ac.research_areas)
        avg_areas = (
            round(sum(len(ac.research_areas) for ac in academics) / len(academics), 2)
            if academics
            else 0.0
        )

        report = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "summary": {
                "total_universities": len(uni_counts),
                "total_academics": len(academics),
                "unique_research_areas": len(area_counts),
                "average_areas_per_academic": avg_areas,
            },
            "normalization_stats": norm_stats,
            "openalex_stats": openalex_stats,
            "source_breakdown": dict(source_counts.most_common()),
            "top_30_research_areas": [
                {"area": area, "count": count} for area, count in area_counts.most_common(30)
            ],
            "universities": [
                {"university": uni, "academic_count": cnt}
                for uni, cnt in uni_counts.most_common()
            ],
            "errors": university_errors,
        }

        path = self.processed_dir / "scraping_report.json"
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
