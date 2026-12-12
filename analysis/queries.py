"""Yönergenin 4.2 maddesindeki sorgular."""

import unicodedata
from itertools import combinations

from analysis.algorithms import bfs_shortest_path, connected_components, cosine, jaccard
from graph import (
    AcademicDataLoader,
    AcademicNetworkBuilder,
    academic_node_id,
    area_node_id,
    university_node_id,
)
from scraper.normalizer import normalize_area_token

ADVISOR_TITLES = ["Prof. Dr.", "Doç. Dr.", "Dr. Öğr. Üyesi", "Öğretim Üyesi"]


class QueryError(Exception):
    """Kullanıcıya gösterilecek hata mesajı."""


def search_key(text):
    """Aramada büyük/küçük harf ve Türkçe karakter farkını kaldırır (IŞIK -> isik)."""
    text = text.replace("ı", "i").replace("İ", "i").lower().strip()
    text = unicodedata.normalize("NFKD", text)
    return "".join(char for char in text if not unicodedata.combining(char))


class AcademicQueryService:
    def __init__(self, academics):
        self.networks = AcademicNetworkBuilder().build_all(academics)
        self.academics = {academic_node_id(a.id): a for a in academics}
        self.by_label = {f"{a.name} - {a.university}": a for a in academics}
        self.areas = sorted(node.label for node in self.networks.academic_area.nodes("area"))
        self.universities = sorted({a.university for a in academics}, key=search_key)

    # --- Kullanıcının yazdığı metni veri setinde bulma ---

    def find(self, text, names):
        """Metne uyan tek ismi döndürür; hiç yoksa veya birden fazlaysa hata verir."""
        key = search_key(text)
        if not key:
            raise QueryError("Bu alan boş bırakılamaz.")
        for name in names:
            if search_key(name) == key:
                return name
        matches = [name for name in names if key in search_key(name)]
        if not matches:
            raise QueryError(f"'{text}' bulunamadı.")
        if len(matches) > 1:
            raise QueryError(f"'{text}' için {len(matches)} sonuç var, daha açık yazın:\n  "
                             + "\n  ".join(matches[:10]))
        return matches[0]

    def find_academic(self, text):
        return self.by_label[self.find(text, self.by_label)]

    def find_area(self, text):
        # "yapay zeka" gibi Türkçe adları normalizer İngilizceye çevirir.
        for area in normalize_area_token(text):
            if area in self.areas:
                return area
        return self.find(text, self.areas)

    def find_university(self, text):
        # Kısaltma kontrolü: BTÜ -> Bursa Teknik Üniversitesi
        matches = [name for name in self.universities
                   if search_key("".join(word[0] for word in name.split())) == search_key(text)]
        if len(matches) == 1:
            return matches[0]
        return self.find(text, self.universities)

    # --- 1. Temel sorgular ---

    def academics_in_area(self, area):
        neighbors = self.networks.academic_area.neighbors(area_node_id(area))
        return sorted((self.academics[n] for n in neighbors), key=lambda a: search_key(a.name))

    def areas_of(self, academic):
        neighbors = self.networks.academic_area.neighbors(academic_node_id(academic.id))
        return {n.removeprefix("area:") for n in neighbors}

    def academics_in_university(self, university):
        result = [a for a in self.academics.values() if a.university == university]
        return sorted(result, key=lambda a: search_key(a.name))

    # --- 2. En kısa bağlantı yolu ---

    def shortest_path(self, first, second):
        graph = self.networks.academic_area
        path = bfs_shortest_path(graph, academic_node_id(first.id), academic_node_id(second.id))
        if path is None:
            raise QueryError("Bu iki akademisyen arasında bağlantı yok.")
        return [graph.get_node(node).label for node in path]

    # --- 3. Merkezi düğümler ---

    def top_nodes(self, node_type, limit):
        """Derecesi en yüksek düğümler; node_type 'academic' veya 'area' olur."""
        graph = self.networks.academic_area
        nodes = sorted(graph.nodes(node_type), key=lambda n: graph.degree(n.node_id), reverse=True)
        return [(node.label, graph.degree(node.node_id)) for node in nodes[:limit]]

    # --- 4. Bağlantılı bileşenler ---

    def components(self):
        components = connected_components(self.networks.academic_similarity)
        return [[self.academics[node] for node in component] for component in components]

    # --- 5. Benzer akademisyenler ---

    def similar_academics(self, academic, limit=5):
        """(akademisyen, Jaccard, ortak alanlar) listesi."""
        areas = self.areas_of(academic)
        weights = self.networks.academic_similarity.neighbor_weights(academic_node_id(academic.id))
        result = []
        for node, score in weights.items():
            other = self.academics[node]
            result.append((other, score, areas & self.areas_of(other)))
        return self._best(result, limit)

    # --- 6. Üniversitelerin güçlü olduğu alanlar ---

    def strong_areas(self, university, limit=5):
        weights = self.networks.university_area.neighbor_weights(university_node_id(university))
        ranked = sorted(weights.items(), key=lambda item: (-item[1], item[0]))
        return [(node.removeprefix("area:"), int(count)) for node, count in ranked[:limit]]

    # --- 7. Benzer üniversiteler ---

    def similar_universities(self, limit=10, min_academics=5):
        """Üniversitelerin {alan: kişi sayısı} profillerini karşılaştırır."""
        profiles = {}
        for name in self.universities:
            # Az kişili bölümlerin profili yanıltıcı olduğu için atlanır.
            if len(self.academics_in_university(name)) >= min_academics:
                node = university_node_id(name)
                profiles[name] = self.networks.university_area.neighbor_weights(node)
        pairs = [(a, b, cosine(profiles[a], profiles[b])) for a, b in combinations(profiles, 2)]
        pairs.sort(key=lambda pair: pair[2], reverse=True)
        return pairs[:limit]

    # --- 8. Üniversiteler arası işbirliği önerisi ---

    def collaborations(self, limit=10, min_common=3):
        """Farklı üniversitelerdeki en benzer akademisyen çiftleri."""
        areas = {node: self.areas_of(a) for node, a in self.academics.items()}
        pairs = []
        for u, v, score in self.networks.academic_similarity.edges():
            first, second = self.academics[u], self.academics[v]
            common = areas[u] & areas[v]
            # Aynı isim iki üniversitede varsa büyük ihtimalle aynı kişidir.
            if first.university == second.university or first.name == second.name:
                continue
            if len(common) >= min_common:
                pairs.append((first, second, score, common))
        pairs.sort(key=lambda p: (-p[2], -len(p[3]), p[0].id, p[1].id))
        return pairs[:limit]

    # --- 9. Nadir alanlar ---

    def rare_areas(self, max_universities=2):
        """(alan, üniversiteler) listesi."""
        graph = self.networks.university_area
        result = []
        for area in self.areas:
            universities = [n.removeprefix("university:") for n in graph.neighbors(area_node_id(area))]
            if len(universities) <= max_universities:
                result.append((area, universities))
        return result

    # --- 10. Danışman önerisi ---

    def recommend_advisors(self, interests, university=None, only_faculty=True, limit=10):
        """İlgi alanlarına Jaccard benzerliği en yüksek akademisyenler."""
        interests = set(interests)
        result = []
        for academic in self.academics.values():
            if university and academic.university != university:
                continue
            if only_faculty and academic.title not in ADVISOR_TITLES:
                continue
            areas = self.areas_of(academic)
            if interests & areas:
                result.append((academic, jaccard(interests, areas), interests & areas))
        return self._best(result, limit)

    def _best(self, result, limit):
        """Puana göre sıralar; eşitlikte ortak alanı çok olan öne geçer."""
        result.sort(key=lambda r: (-r[1], -len(r[2]), search_key(r[0].name)))
        return result[:limit]


def load_service(path):
    """Veriyi okur, (sorgu servisi, yükleme raporu) döndürür."""
    academics, report = AcademicDataLoader().load(path)
    if not academics:
        raise QueryError("Veri yüklenemedi.\n" + report.format_report())
    return AcademicQueryService(academics), report
