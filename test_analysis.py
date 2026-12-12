"""Testler: py -m unittest"""

import unittest

import networkx as nx

from analysis.algorithms import bfs_shortest_path, connected_components, cosine, jaccard
from analysis.performance import brute_force, inverted_index
from analysis.queries import AcademicQueryService, QueryError, load_service
from app.operations import OPERATIONS, convert
from scraper.models import Academic


def person(id_, name, title, university, areas):
    return Academic(id_, name, title, university, "Bilgisayar Mühendisliği", areas)


PEOPLE = [
    person("1", "Ayşe Yılmaz", "Prof. Dr.", "Bursa Teknik Üniversitesi", ["Machine Learning", "Computer Vision"]),
    person("2", "Can Demir", "Doç. Dr.", "Ankara Üniversitesi", ["Machine Learning", "Robotics"]),
    person("3", "Işık Öztürk", "Arş. Gör.", "Ankara Üniversitesi", ["Robotics"]),
    person("4", "Deniz Ak", "Prof. Dr.", "Ege Üniversitesi", ["Cryptography"]),
]


class SmallDataTest(unittest.TestCase):
    def setUp(self):
        self.service = AcademicQueryService(PEOPLE)

    def test_similarity(self):
        # Yönergedeki örnek: ortak 2, toplam 4
        self.assertEqual(jaccard({"ML", "CV", "NLP"}, {"ML", "NLP", "Robotics"}), 0.5)
        self.assertAlmostEqual(cosine({"a": 1, "b": 2}, {"a": 2, "b": 4}), 1)

    def test_shortest_path(self):
        path = self.service.shortest_path(PEOPLE[0], PEOPLE[2])
        self.assertEqual(path, ["Ayşe Yılmaz", "Machine Learning", "Can Demir", "Robotics", "Işık Öztürk"])
        with self.assertRaises(QueryError):
            self.service.shortest_path(PEOPLE[0], PEOPLE[3])

    def test_components(self):
        self.assertEqual([len(group) for group in self.service.components()], [3, 1])

    def test_advisors(self):
        result = self.service.recommend_advisors(["Robotics"])
        self.assertEqual([a.name for a, _, _ in result], ["Can Demir"])  # Arş. Gör. listelenmez
        self.assertEqual(len(self.service.recommend_advisors(["Robotics"], only_faculty=False)), 2)

    def test_search(self):
        self.assertEqual(self.service.find_academic("isik").id, "3")
        self.assertEqual(self.service.find_area("makine öğrenmesi"), "Machine Learning")
        self.assertEqual(self.service.find_university("btü"), "Bursa Teknik Üniversitesi")
        for kind, text in [("academic", "yok"), ("academic", ""), ("area", "c"), ("number", "abc"), ("number", "0")]:
            with self.assertRaises(QueryError):
                convert(self.service, kind, text)


class RealDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service, _ = load_service("data/processed/academics.json")

    def test_same_as_networkx(self):
        graph = self.service.networks.academic_area
        nx_graph = graph.to_networkx()
        self.assertEqual(len(connected_components(graph)), nx.number_connected_components(nx_graph))
        start = "academic:akdeniz_001"
        for node, length in nx.single_source_shortest_path_length(nx_graph, start).items():
            self.assertEqual(len(bfs_shortest_path(graph, start, node)) - 1, length)

    def test_two_methods_give_same_result(self):
        areas = {a.id: set(a.research_areas) for a in self.service.academics.values()}
        self.assertEqual(brute_force(areas), inverted_index(areas))

    def test_all_operations_run(self):
        examples = {"academic": "Alper Bilge", "area": "Robotics", "areas": "Robotics, Algorithms",
                    "university": "BTÜ"}
        for name, function, fields in OPERATIONS:
            with self.subTest(name):
                values = [convert(self.service, kind, default or examples.get(kind, ""))
                          for _, kind, default in fields]
                self.assertIsNotNone(function(self.service, *values))


if __name__ == "__main__":
    unittest.main()
