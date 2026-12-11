"""Aynı akademisyen verisinden PDF Bölüm 3'teki dört yönsüz grafı oluşturur."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from graph.base_graph import Graph
from scraper.models import Academic


def academic_node_id(academic_id: str) -> str:
    return f"academic:{academic_id}"


def area_node_id(area: str) -> str:
    return f"area:{area}"


def university_node_id(university: str) -> str:
    return f"university:{university}"


@dataclass
class AcademicNetworks:
    """Proje yönergesindeki dört farklı graf yapısını bir arada tutar."""

    academic_area: Graph
    academic_similarity: Graph
    area_cooccurrence: Graph
    university_area: Graph

    def as_dict(self) -> dict[str, Graph]:
        return {
            "academic_area": self.academic_area,
            "academic_similarity": self.academic_similarity,
            "area_cooccurrence": self.area_cooccurrence,
            "university_area": self.university_area,
        }

    def summary(self) -> str:
        """Dört grafın düğüm ve kenar sayılarını özetleyen metin döndürür."""
        lines = ["Oluşturulan Graflar Özeti:"]
        for key, graph in self.as_dict().items():
            lines.append(
                f"  - {key:22s}: {graph.node_count():4d} düğüm, {graph.edge_count():6d} kenar"
            )
        return "\n".join(lines)


class AcademicNetworkBuilder:
    """Temizlenmiş Academic listesini kullanarak dört yönsüz grafı inşa eder."""

    def build_all(self, academics: list[Academic]) -> AcademicNetworks:
        """Dört grafın tamamını kurup AcademicNetworks nesnesi döndürür."""
        academic_area = self.build_academic_area(academics)
        academic_similarity = self.build_academic_similarity(academic_area)
        area_cooccurrence = self.build_area_cooccurrence(academics)
        university_area = self.build_university_area(academics)
        return AcademicNetworks(
            academic_area=academic_area,
            academic_similarity=academic_similarity,
            area_cooccurrence=area_cooccurrence,
            university_area=university_area,
        )

    def build_academic_area(self, academics: list[Academic]) -> Graph:
        """1. Graf: Akademisyen-Alan iki parçalı (ağırlıksız) grafını kurar."""
        graph = Graph(name="academic_area", weighted=False)

        for academic in academics:
            acad_id = academic_node_id(academic.id)
            unique_areas = list(dict.fromkeys(a.strip() for a in academic.research_areas if a.strip()))
            graph.add_node(
                node_id=acad_id,
                node_type="academic",
                label=academic.name,
                metadata={
                    "academic_id": academic.id,
                    "title": academic.title,
                    "university": academic.university,
                    "department": academic.department,
                    "source": academic.source,
                    "research_areas": unique_areas,
                },
            )
            for area in unique_areas:
                a_id = area_node_id(area)
                graph.add_node(node_id=a_id, node_type="area", label=area)
                graph.add_edge(acad_id, a_id)

        return graph

    def build_academic_similarity(self, academic_area_graph: Graph) -> Graph:
        """2. Graf: Jaccard benzerliğine dayalı Akademisyen Benzerlik grafını kurar.

        Akademisyen-Alan grafındaki her alan düğümünün komşuları üzerinden
        ortak alan sayıları toplanır ve Jaccard = ortak / (|A| + |B| - ortak) hesaplanır.
        """
        graph = Graph(name="academic_similarity", weighted=True)

        academic_nodes = academic_area_graph.nodes(node_type="academic")
        for node in academic_nodes:
            graph.add_node(
                node_id=node.node_id,
                node_type="academic",
                label=node.label,
                metadata=dict(node.metadata),
            )

        shared_counts: dict[tuple[str, str], int] = defaultdict(int)
        for area_node in academic_area_graph.nodes(node_type="area"):
            acad_neighbors = sorted(academic_area_graph.neighbors(area_node.node_id))
            for u, v in combinations(acad_neighbors, 2):
                shared_counts[(u, v)] += 1

        for (u, v), shared in shared_counts.items():
            deg_u = academic_area_graph.degree(u)
            deg_v = academic_area_graph.degree(v)
            union_size = deg_u + deg_v - shared
            if union_size > 0:
                jaccard = shared / union_size
                graph.add_edge(u, v, weight=jaccard)

        return graph

    def build_area_cooccurrence(self, academics: list[Academic]) -> Graph:
        """3. Graf: Aynı akademisyende birlikte görülen Alanlar grafını kurar."""
        graph = Graph(name="area_cooccurrence", weighted=True)

        for academic in academics:
            unique_areas = sorted({a.strip() for a in academic.research_areas if a.strip()})
            for area in unique_areas:
                graph.add_node(node_id=area_node_id(area), node_type="area", label=area)
            for area_u, area_v in combinations(unique_areas, 2):
                graph.increment_edge(area_node_id(area_u), area_node_id(area_v), delta=1.0)

        return graph

    def build_university_area(self, academics: list[Academic]) -> Graph:
        """4. Graf: Üniversite-Alan (çalışan akademisyen sayısı ağırlıklı) grafını kurar."""
        graph = Graph(name="university_area", weighted=True)

        for academic in academics:
            uni_name = academic.university.strip()
            if not uni_name:
                continue
            uni_id = university_node_id(uni_name)
            graph.add_node(node_id=uni_id, node_type="university", label=uni_name)

            unique_areas = dict.fromkeys(a.strip() for a in academic.research_areas if a.strip())
            for area in unique_areas:
                a_id = area_node_id(area)
                graph.add_node(node_id=a_id, node_type="area", label=area)
                graph.increment_edge(uni_id, a_id, delta=1.0)

        return graph
