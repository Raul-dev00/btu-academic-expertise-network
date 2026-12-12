"""Kendi Graph sınıfımız üzerinde çalışan algoritmalar."""

from collections import deque
from math import sqrt


def bfs_shortest_path(graph, start, goal):
    """İki düğüm arasındaki en kısa yolu BFS ile bulur, yol yoksa None döner."""
    previous = {start: None}  # düğüm -> hangi düğümden gelindi
    queue = deque([start])
    while queue:
        node = queue.popleft()
        if node == goal:
            path = []
            while node is not None:
                path.append(node)
                node = previous[node]
            return path[::-1]
        for neighbor in graph.neighbors(node):
            if neighbor not in previous:
                previous[neighbor] = node
                queue.append(neighbor)
    return None


def connected_components(graph):
    """Bağlantılı bileşenleri büyükten küçüğe sıralı döndürür."""
    visited = set()
    components = []
    for node in graph.nodes():
        if node.node_id in visited:
            continue
        component = []
        queue = deque([node.node_id])
        visited.add(node.node_id)
        while queue:
            current = queue.popleft()
            component.append(current)
            for neighbor in graph.neighbors(current):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        components.append(component)
    return sorted(components, key=len, reverse=True)


def jaccard(a, b):
    """Ortak eleman sayısı / toplam tekrarsız eleman sayısı."""
    return len(a & b) / len(a | b)


def cosine(a, b):
    """İki {alan: sayı} sözlüğü arasındaki kosinüs benzerliği."""
    dot = sum(a[key] * b[key] for key in a if key in b)
    length_a = sqrt(sum(value ** 2 for value in a.values()))
    length_b = sqrt(sum(value ** 2 for value in b.values()))
    return dot / (length_a * length_b)
