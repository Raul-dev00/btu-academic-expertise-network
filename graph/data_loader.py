"""Veri katmanı: JSON ve CSV akademisyen verilerini okuma ve doğrulama.

PDF Bölüm 4.1 gereksinimi doğrultusunda JSON/CSV dosyalarını okur,
hatalı veya eksik satırları programı çökertmeden raporlar.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from scraper.models import Academic


@dataclass
class ValidationIssue:
    """Veri okuma sırasında tespit edilen tek bir hata veya uyarıyı tutar."""

    row_number: int
    severity: str  # "error" (kayıt atlandı) | "warning" (kayıt tutuldu)
    field: str
    message: str
    record_id: str = ""

    def format_line(self) -> str:
        prefix = "HATA" if self.severity == "error" else "UYARI"
        id_part = f" [id={self.record_id}]" if self.record_id else ""
        field_part = f" ({self.field})" if self.field else ""
        return f"[{prefix}] Satır {self.row_number}{id_part}{field_part}: {self.message}"


@dataclass
class LoadReport:
    """Veri yükleme ve doğrulama sürecinin özet raporunu tutar."""

    source_path: str
    file_format: str
    total_rows: int = 0
    valid_count: int = 0
    skipped_count: int = 0
    warning_count: int = 0
    is_file_valid: bool = True
    issues: list[ValidationIssue] = field(default_factory=list)

    def add_issue(self, issue: ValidationIssue) -> None:
        self.issues.append(issue)
        if issue.severity == "warning":
            self.warning_count += 1

    def format_report(self, max_issues: int = 20) -> str:
        """İnsan tarafından okunabilir doğrulama raporu döndürür."""
        lines = [
            f"Veri Yükleme Raporu ({self.file_format.upper()})",
            f"  Dosya          : {self.source_path}",
            f"  Toplam Satır   : {self.total_rows}",
            f"  Geçerli Kayıt  : {self.valid_count}",
            f"  Atlanan Kayıt  : {self.skipped_count}",
            f"  Uyarı Sayısı   : {self.warning_count}",
        ]
        if self.issues:
            lines.append("  Detaylar:")
            for issue in self.issues[:max_issues]:
                lines.append(f"    - {issue.format_line()}")
            remaining = len(self.issues) - max_issues
            if remaining > 0:
                lines.append(f"    ... ve {remaining} ek kayıt daha.")
        else:
            lines.append("  Detaylar       : Hata veya eksik satır bulunamadı.")
        return "\n".join(lines)


class AcademicDataLoader:
    """JSON ve CSV dosyalarından akademisyen kayıtlarını okur ve doğrular."""

    REQUIRED_FIELDS = ("id", "name", "university", "research_areas")

    def load(self, file_path: str | Path) -> tuple[list[Academic], LoadReport]:
        """Dosya uzantısına göre JSON veya CSV verisini yükler."""
        path = Path(file_path)
        suffix = path.suffix.lower()
        if suffix == ".json":
            return self.load_json(path)
        if suffix == ".csv":
            return self.load_csv(path)

        report = LoadReport(
            source_path=str(path),
            file_format=suffix.lstrip(".") or "unknown",
            is_file_valid=False,
        )
        report.add_issue(
            ValidationIssue(
                row_number=0,
                severity="error",
                field="file",
                message=f"Desteklenmeyen dosya uzantısı: '{path.suffix}'. Yalnızca .json veya .csv desteklenir.",
            )
        )
        return [], report

    def load_json(self, file_path: str | Path) -> tuple[list[Academic], LoadReport]:
        """JSON dosyasını okur, doğrular ve (kayıtlar, rapor) döndürür."""
        path = Path(file_path)
        report = LoadReport(source_path=str(path), file_format="json")

        if not path.exists():
            return self._fail_file(report, f"Dosya bulunamadı: {path}")

        try:
            raw_data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            return self._fail_file(report, f"JSON okuma/ayrıştırma hatası: {exc}")

        if not isinstance(raw_data, list):
            return self._fail_file(
                report,
                f"JSON kök yapısı liste (array) olmalıdır, gelen tip: {type(raw_data).__name__}",
            )

        indexed_rows = [(idx, item) for idx, item in enumerate(raw_data, start=1)]
        academics = self._validate_and_build(indexed_rows, report, is_csv=False)
        return academics, report

    def load_csv(self, file_path: str | Path) -> tuple[list[Academic], LoadReport]:
        """UTF-8 (BOM destekli) CSV dosyasını okur, doğrular ve (kayıtlar, rapor) döndürür."""
        path = Path(file_path)
        report = LoadReport(source_path=str(path), file_format="csv")

        if not path.exists():
            return self._fail_file(report, f"Dosya bulunamadı: {path}")

        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                if not reader.fieldnames:
                    return self._fail_file(report, "CSV dosyası boş veya başlık satırı eksik.")

                missing_cols = [col for col in self.REQUIRED_FIELDS if col not in reader.fieldnames]
                if missing_cols:
                    return self._fail_file(
                        report,
                        f"CSV dosyasında zorunlu sütunlar eksik: {', '.join(missing_cols)}",
                    )

                indexed_rows = [
                    (row_idx, row)
                    for row_idx, row in enumerate(reader, start=2)  # 1. satır başlık
                ]
        except (OSError, UnicodeDecodeError, csv.Error) as exc:
            return self._fail_file(report, f"CSV okuma/ayrıştırma hatası: {exc}")

        academics = self._validate_and_build(indexed_rows, report, is_csv=True)
        return academics, report

    def _fail_file(self, report: LoadReport, message: str) -> tuple[list[Academic], LoadReport]:
        report.is_file_valid = False
        report.add_issue(
            ValidationIssue(row_number=0, severity="error", field="file", message=message)
        )
        return [], report

    def _validate_and_build(
        self,
        indexed_rows: list[tuple[int, Any]],
        report: LoadReport,
        is_csv: bool,
    ) -> list[Academic]:
        report.total_rows = len(indexed_rows)
        academics: list[Academic] = []
        seen_ids: set[str] = set()

        for row_number, raw_item in indexed_rows:
            if not isinstance(raw_item, dict):
                report.skipped_count += 1
                report.add_issue(
                    ValidationIssue(
                        row_number=row_number,
                        severity="error",
                        field="record",
                        message=f"Kayıt sözlük (object) olmalıdır, gelen tip: {type(raw_item).__name__}",
                    )
                )
                continue

            record_id = self._clean_text(raw_item.get("id"))
            name = self._clean_text(raw_item.get("name"))
            university = self._clean_text(raw_item.get("university"))
            title = self._clean_text(raw_item.get("title"))
            department = self._clean_text(raw_item.get("department"))
            source = self._clean_text(raw_item.get("source")) or "unknown"

            # Zorunlu metin alanlarının kontrolü
            missing_text_fields = [
                field_name
                for field_name, val in (("id", record_id), ("name", name), ("university", university))
                if not val
            ]
            if missing_text_fields:
                report.skipped_count += 1
                report.add_issue(
                    ValidationIssue(
                        row_number=row_number,
                        severity="error",
                        field=", ".join(missing_text_fields),
                        record_id=record_id,
                        message=f"Zorunlu alan(lar) boş veya eksik: {', '.join(missing_text_fields)}",
                    )
                )
                continue

            # Tekrar eden ID kontrolü
            if record_id in seen_ids:
                report.skipped_count += 1
                report.add_issue(
                    ValidationIssue(
                        row_number=row_number,
                        severity="error",
                        field="id",
                        record_id=record_id,
                        message="Tekrar eden akademisyen ID'si bulundu; ikinci kayıt atlandı.",
                    )
                )
                continue

            # Çalışma alanlarının ayrıştırılması ve kontrolü
            areas = self._parse_research_areas(raw_item.get("research_areas"), is_csv=is_csv)
            if areas is None:
                report.skipped_count += 1
                report.add_issue(
                    ValidationIssue(
                        row_number=row_number,
                        severity="error",
                        field="research_areas",
                        record_id=record_id,
                        message="research_areas alanı beklenen formatta değil.",
                    )
                )
                continue

            if not areas:
                report.skipped_count += 1
                report.add_issue(
                    ValidationIssue(
                        row_number=row_number,
                        severity="error",
                        field="research_areas",
                        record_id=record_id,
                        message="Çalışma alanı boş olduğu için graf dışı bırakıldı.",
                    )
                )
                continue

            # Opsiyonel alanlar eksikse kayıt tutulur ama uyarı eklenir
            if not title:
                report.add_issue(
                    ValidationIssue(
                        row_number=row_number,
                        severity="warning",
                        field="title",
                        record_id=record_id,
                        message="Unvan (title) alanı boş.",
                    )
                )
            if not department:
                report.add_issue(
                    ValidationIssue(
                        row_number=row_number,
                        severity="warning",
                        field="department",
                        record_id=record_id,
                        message="Bölüm (department) alanı boş.",
                    )
                )

            seen_ids.add(record_id)
            academics.append(
                Academic(
                    id=record_id,
                    name=name,
                    title=title,
                    university=university,
                    department=department,
                    research_areas=areas,
                    source=source,
                )
            )

        report.valid_count = len(academics)
        return academics

    @staticmethod
    def _clean_text(value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @staticmethod
    def _parse_research_areas(raw_value: Any, is_csv: bool) -> list[str] | None:
        """Çalışma alanlarını tekilleştirilmiş temiz bir listeye dönüştürür."""
        if raw_value is None:
            return []

        if isinstance(raw_value, list):
            tokens = [str(item).strip() for item in raw_value]
        elif isinstance(raw_value, str):
            # CSV'de alanlar ';' ile ayrılır; JSON'da tek string geldiyse de destekler.
            delimiter = ";" if (is_csv or ";" in raw_value) else ","
            tokens = [part.strip() for part in raw_value.split(delimiter)]
        else:
            return None

        unique_areas: list[str] = []
        seen: set[str] = set()
        for token in tokens:
            if token and token not in seen:
                seen.add(token)
                unique_areas.append(token)
        return unique_areas
