"""Sıfırdan OOP tabanlı yönsüz graf veri yapısı.

PDF Bölüm 1.2 ve 1.3 gereği ("Problemi sınıflarla modellemek",
"Kendi graf yapınızı kurmak") standart Python sözlükleri (komşuluk listesi)
kullanılarak tasarlanmıştır. Görselleştirme ve topluluk tespiti için
isteğe bağlı `to_networkx()` dönüştürücüsü içerir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import networkx as nx


def _fold_turkish(text: str) -> str:
    """Türkçe karakterleri koruyarak büyük/küçük harf duyarsız arama anahtarı üretir."""
    return text.replace("İ", "i").replace("I", "ı").casefold().strip()


@dataclass
class Node:
    """Graf içindeki bir düğümü (akademisyen, alan veya üniversite) temsil eder."""

    node_id: str
    node_type: str  # "academic" | "area" | "university"
    label: str
    metadata: dict[str, Any] = field(default_factory=dict)


class Graph:
    """Komşuluk sözlüğü (adjacency dict) tabanlı yönsüz graf sınıfı."""

    def __init__(self, name: str, weighted: bool = True) -> None:
        self.name = name
        self.weighted = weighted
        self._nodes: dict[str, Node] = {}
        self._adj: dict[str, dict[str, float]] = {}

    def add_node(
        self,
        node_id: str,
        node_type: str,
        label: str,
        metadata: dict[str, Any] | None = None,
    ) -> Node:
        """Grafa yeni bir düğüm ekler; düğüm zaten varsa mevcut düğümü döndürür."""
        if node_id in self._nodes:
            existing = self._nodes[node_id]
            if metadata:
                existing.metadata.update(metadata)
            return existing

        node = Node(
            node_id=node_id,
            node_type=node_type,
            label=label,
            metadata=dict(metadata) if metadata else {},
        )
        self._nodes[node_id] = node
        self._adj[node_id] = {}
        return node

    def _validate_endpoints(self, u: str, v: str) -> None:
        if u not in self._nodes:
            raise KeyError(f"Graf '{self.name}' içinde düğüm bulunamadı: {u}")
        if v not in self._nodes:
            raise KeyError(f"Graf '{self.name}' içinde düğüm bulunamadı: {v}")
        if u == v:
            raise ValueError(f"Kendi kendine kenar (self-loop) eklenemez: {u}")

    def add_edge(self, u: str, v: str, weight: float = 1.0) -> None:
        """İki düğüm arasına yönsüz (simetrik) kenar ekler veya ağırlığını günceller."""
        self._validate_endpoints(u, v)
        w = float(weight) if self.weighted else 1.0
        self._adj[u][v] = w
        self._adj[v][u] = w

    def increment_edge(self, u: str, v: str, delta: float = 1.0) -> float:
        """İki düğüm arasındaki kenar ağırlığını `delta` kadar artırır; kenar yoksa oluşturur."""
        self._validate_endpoints(u, v)
        new_weight = self._adj[u].get(v, 0.0) + float(delta)
        self._adj[u][v] = new_weight
        self._adj[v][u] = new_weight
        return new_weight

    def has_node(self, node_id: str) -> bool:
        return node_id in self._nodes

    def has_edge(self, u: str, v: str) -> bool:
        return u in self._adj and v in self._adj[u]

    def get_node(self, node_id: str) -> Node | None:
        return self._nodes.get(node_id)

    def get_weight(self, u: str, v: str) -> float | None:
        """İki düğüm arasındaki kenar ağırlığını döndürür; kenar yoksa None döner."""
        if u not in self._adj:
            return None
        return self._adj[u].get(v)

    def neighbors(self, node_id: str) -> list[str]:
        """Verilen düğümün komşu düğüm ID'lerini listeler."""
        if node_id not in self._adj:
            raise KeyError(f"Graf '{self.name}' içinde düğüm bulunamadı: {node_id}")
        return list(self._adj[node_id].keys())

    def neighbor_weights(self, node_id: str) -> dict[str, float]:
        """Verilen düğümün komşularını {komşu_id: ağırlık} sözlüğü olarak döndürür."""
        if node_id not in self._adj:
            raise KeyError(f"Graf '{self.name}' içinde düğüm bulunamadı: {node_id}")
        return dict(self._adj[node_id])

    def degree(self, node_id: str) -> int:
        """Düğümün komşu sayısını (derecesini) döndürür."""
        if node_id not in self._adj:
            raise KeyError(f"Graf '{self.name}' içinde düğüm bulunamadı: {node_id}")
        return len(self._adj[node_id])

    def weighted_degree(self, node_id: str) -> float:
        """Düğümün tüm kenar ağırlıklarının toplamını (ağırlıklı derece) döndürür."""
        if node_id not in self._adj:
            raise KeyError(f"Graf '{self.name}' içinde düğüm bulunamadı: {node_id}")
        return sum(self._adj[node_id].values())

    def nodes(self, node_type: str | None = None) -> list[Node]:
        """Tüm düğümleri veya belirli bir tipteki düğümleri döndürür."""
        if node_type is None:
            return list(self._nodes.values())
        return [node for node in self._nodes.values() if node.node_type == node_type]

    def edges(self) -> list[tuple[str, str, float]]:
        """Tüm yönsüz kenarları tekrarsız (u, v, weight) üçlüleri halinde döndürür."""
        result: list[tuple[str, str, float]] = []
        for u, nbrs in self._adj.items():
            for v, weight in nbrs.items():
                if u < v:
                    result.append((u, v, weight))
        return result

    def node_count(self, node_type: str | None = None) -> int:
        if node_type is None:
            return len(self._nodes)
        return sum(1 for node in self._nodes.values() if node.node_type == node_type)

    def edge_count(self) -> int:
        return sum(len(nbrs) for nbrs in self._adj.values()) // 2

    def find_nodes_by_label(
        self,
        query: str,
        node_type: str | None = None,
        exact: bool = False,
    ) -> list[Node]:
        """Etikete (label) göre büyük/küçük harf duyarsız düğüm arar."""
        needle = _fold_turkish(query)
        if not needle:
            return []

        matches: list[Node] = []
        for node in self.nodes(node_type=node_type):
            haystack = _fold_turkish(node.label)
            if (exact and haystack == needle) or (not exact and needle in haystack):
                matches.append(node)
        return matches

    def to_networkx(self) -> "nx.Graph":
        """Görselleştirme ve topluluk tespiti için NetworkX Graph nesnesine dönüştürür."""
        import networkx as nx

        nx_graph = nx.Graph(name=self.name)
        for node in self._nodes.values():
            nx_graph.add_node(
                node.node_id,
                node_type=node.node_type,
                label=node.label,
                **node.metadata,
            )
        for u, v, weight in self.edges():
            nx_graph.add_edge(u, v, weight=weight)
        return nx_graph

    def __repr__(self) -> str:
        return (
            f"Graph(name={self.name!r}, weighted={self.weighted}, "
            f"nodes={self.node_count()}, edges={self.edge_count()})"
        )
