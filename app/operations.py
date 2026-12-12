"""İki arayüzün de kullandığı işlem listesi.

Her işlem ya (başlık, sütunlar, satırlar) ya da bir çizim döndürür.
"""

from analysis.performance import run_benchmark
from analysis.queries import QueryError
from analysis.visualization import (
    OVERVIEWS,
    draw_academic,
    draw_area,
    draw_overview,
    draw_university,
)

CHOICES = {"graph": list(OVERVIEWS), "yesno": ["Evet", "Hayır"]}


def convert(service, kind, text):
    """Kullanıcının yazdığı metni sorgunun istediği değere çevirir."""
    text = text.strip()
    if kind == "academic":
        return service.find_academic(text)
    if kind == "area":
        return service.find_area(text)
    if kind == "areas":
        return [service.find_area(part) for part in text.split(",") if part.strip()]
    if kind == "university":
        return service.find_university(text)
    if kind == "university_or_all":
        return service.find_university(text) if text else None
    if kind == "number":
        if not text.isdecimal() or int(text) == 0:
            raise QueryError("Lütfen pozitif bir tam sayı girin.")
        return int(text)
    if text not in CHOICES[kind]:
        raise QueryError("Seçenekler: " + ", ".join(CHOICES[kind]))
    return text == "Evet" if kind == "yesno" else text


def area_academics(service, area):
    rows = [(a.title, a.name, a.university) for a in service.academics_in_area(area)]
    return f"{area}: {len(rows)} akademisyen", ("Unvan", "Ad", "Üniversite"), rows


def academic_areas(service, academic):
    rows = [(area,) for area in sorted(service.areas_of(academic))]
    return f"{academic.title} {academic.name}, {academic.university}", ("Çalışma alanı",), rows


def university_academics(service, university):
    rows = [(a.title, a.name, ", ".join(a.research_areas))
            for a in service.academics_in_university(university)]
    return f"{university}: {len(rows)} akademisyen", ("Unvan", "Ad", "Alanlar"), rows


def shortest_path(service, first, second):
    path = service.shortest_path(first, second)
    return " → ".join(path), ("Adım", "Düğüm"), list(enumerate(path, start=1))


def top_academics(service, limit):
    rows = service.top_nodes("academic", limit)
    return "En çok alanda çalışan akademisyenler", ("Ad", "Alan sayısı"), rows


def top_areas(service, limit):
    rows = service.top_nodes("area", limit)
    return "En çok akademisyenin çalıştığı alanlar", ("Alan", "Akademisyen sayısı"), rows


def components(service):
    groups = service.components()
    rows = []
    for number, group in enumerate(groups, start=1):
        names = ", ".join(a.name for a in group[:3])
        rows.append((number, len(group), names + (", ..." if len(group) > 3 else "")))
    title = f"{len(groups)} bileşen var, en büyüğü {len(groups[0])} kişi"
    return title, ("No", "Kişi", "Üyeler"), rows


def score_rows(result):
    return [(a.title, a.name, a.university, f"{score:.2f}", ", ".join(sorted(common)))
            for a, score, common in result]


SCORE_COLUMNS = ("Unvan", "Ad", "Üniversite", "Jaccard", "Ortak alanlar")


def similar_academics(service, academic, limit):
    rows = score_rows(service.similar_academics(academic, limit))
    return f"{academic.name} ile en benzer akademisyenler", SCORE_COLUMNS, rows


def strong_areas(service, university, limit):
    universities = [university] if university else service.universities
    rows = [(name, area, count)
            for name in universities for area, count in service.strong_areas(name, limit)]
    return "Üniversitelerin güçlü alanları", ("Üniversite", "Alan", "Akademisyen"), rows


def similar_universities(service, limit):
    rows = [(a, b, f"{score:.2f}") for a, b, score in service.similar_universities(limit)]
    return "Alan profili en benzer üniversiteler", ("Üniversite 1", "Üniversite 2", "Kosinüs"), rows


def collaborations(service, limit, min_common):
    rows = [(a.name, a.university, b.name, b.university, f"{score:.2f}", ", ".join(sorted(common)))
            for a, b, score, common in service.collaborations(limit, min_common)]
    columns = ("Akademisyen 1", "Üniversite 1", "Akademisyen 2", "Üniversite 2", "Jaccard",
               "Ortak alanlar")
    return "İşbirliği önerileri", columns, rows


def rare_areas(service, max_universities):
    rows = [(area, ", ".join(names)) for area, names in service.rare_areas(max_universities)]
    return f"{len(rows)} nadir alan", ("Alan", "Üniversiteler"), rows


def advisors(service, interests, university, only_faculty, limit):
    if not interests:
        raise QueryError("En az bir ilgi alanı girin.")
    rows = score_rows(service.recommend_advisors(interests, university, only_faculty, limit))
    return "Danışman önerisi: " + ", ".join(interests), SCORE_COLUMNS, rows


def benchmark(service):
    rows = [(name, size, pairs, shared, f"{a:.2f}", f"{b:.2f}", f"{a / b:.2f}x")
            for name, size, pairs, shared, a, b in run_benchmark(service.academics.values())]
    columns = ("Veri", "Kişi", "Tüm çiftler", "Ortak alanlı", "Tüm çiftler (ms)",
               "Inverted index (ms)", "Hızlanma")
    return "İki yöntemin süresi", columns, rows


# (menüdeki ad, fonksiyon, [(soru, tür, varsayılan değer)])
OPERATIONS = [
    ("Bir alanda çalışan akademisyenler", area_academics, [("Çalışma alanı", "area", "")]),
    ("Bir akademisyenin alanları", academic_areas, [("Akademisyen", "academic", "")]),
    ("Bir üniversitedeki akademisyenler", university_academics, [("Üniversite", "university", "")]),
    ("En kısa bağlantı yolu (BFS)", shortest_path,
     [("Birinci akademisyen", "academic", ""), ("İkinci akademisyen", "academic", "")]),
    ("En çok alanda çalışan akademisyenler", top_academics, [("Sonuç sayısı", "number", "10")]),
    ("En çok çalışılan alanlar", top_areas, [("Sonuç sayısı", "number", "10")]),
    ("Bağlantılı bileşenler", components, []),
    ("Benzer akademisyenler", similar_academics,
     [("Akademisyen", "academic", ""), ("Sonuç sayısı", "number", "5")]),
    ("Üniversitelerin güçlü alanları", strong_areas,
     [("Üniversite (boş: hepsi)", "university_or_all", ""), ("Alan sayısı", "number", "5")]),
    ("Benzer üniversiteler", similar_universities, [("Sonuç sayısı", "number", "10")]),
    ("İşbirliği önerisi", collaborations,
     [("Sonuç sayısı", "number", "10"), ("En az ortak alan", "number", "3")]),
    ("Nadir alanlar", rare_areas, [("En fazla üniversite sayısı", "number", "2")]),
    ("Danışman önerisi", advisors,
     [("İlgi alanları (virgülle ayırın)", "areas", ""),
      ("Üniversite (boş: hepsi)", "university_or_all", ""),
      ("Yalnızca öğretim üyeleri", "yesno", "Evet"), ("Sonuç sayısı", "number", "10")]),
    ("Performans karşılaştırması", benchmark, []),
    ("Çizim: ağın genel görünümü", draw_overview, [("Graf", "graph", "Üniversite-Alan")]),
    ("Çizim: akademisyenin çevresi", draw_academic, [("Akademisyen", "academic", "")]),
    ("Çizim: alanın çevresi", draw_area, [("Çalışma alanı", "area", ""), ("Komşu sayısı", "number", "15")]),
    ("Çizim: üniversitenin çevresi", draw_university,
     [("Üniversite", "university", ""), ("Komşu sayısı", "number", "15")]),
]
