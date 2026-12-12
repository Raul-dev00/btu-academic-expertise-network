"""NetworkX ve Matplotlib ile graf çizimleri (yönerge 4.5)."""

import networkx as nx
from matplotlib.figure import Figure

from graph import academic_node_id, area_node_id, university_node_id

COLORS = {"academic": "tab:blue", "area": "tab:orange", "university": "tab:green"}

# Graf adı -> (networks içindeki adı, çizilecek en küçük kenar ağırlığı)
# Zayıf kenarlar çizilmezse resim okunabilir kalıyor.
OVERVIEWS = {
    "Üniversite-Alan": ("university_area", 2),
    "Alan": ("area_cooccurrence", 5),
    "Akademisyen-Alan": ("academic_area", 0),
    "Akademisyen benzerlik": ("academic_similarity", 0.6),
}


def draw(graph, positions, sizes, labelled, title, edge_labels=False):
    figure = Figure(figsize=(11, 7.5), layout="constrained")
    ax = figure.add_subplot()
    ax.set_title(title)
    ax.axis("off")
    ax.margins(0.1)
    colors = [COLORS[graph.nodes[node]["node_type"]] for node in graph]
    labels = {node: graph.nodes[node]["label"] for node in labelled}
    nx.draw_networkx_edges(graph, positions, ax=ax, edge_color="gray", alpha=0.25)
    nx.draw_networkx_nodes(graph, positions, ax=ax, node_color=colors, node_size=sizes)
    nx.draw_networkx_labels(graph, positions, labels, ax=ax, font_size=8)
    if edge_labels:
        weights = {(u, v): int(w) for u, v, w in graph.edges(data="weight")}
        nx.draw_networkx_edge_labels(graph, positions, weights, ax=ax, font_size=8)
    return figure


def draw_overview(service, name):
    """Ağın genel görünümü, düğüm boyutu dereceye göre."""
    graph_name, min_weight = OVERVIEWS[name]
    graph = service.networks.as_dict()[graph_name].to_networkx()
    degrees = dict(graph.degree())
    total_nodes, total_edges = len(graph), graph.number_of_edges()

    weak_edges = [(u, v) for u, v, w in graph.edges(data="weight") if w < min_weight]
    graph.remove_edges_from(weak_edges)
    graph.remove_nodes_from(list(nx.isolates(graph)))

    if len(graph) < 150:
        positions = nx.kamada_kawai_layout(graph, weight=None)
    else:
        positions = nx.spring_layout(graph, seed=42, weight=None)
    biggest = max(degrees.values())
    sizes = [10 + 500 * degrees[node] / biggest for node in graph]
    if len(graph) > 300:
        sizes = [size / 4 for size in sizes]
    labelled = sorted(graph, key=lambda node: degrees[node], reverse=True)[:6]
    title = (f"{name} ağı: {len(graph)}/{total_nodes} düğüm, "
             f"{graph.number_of_edges()}/{total_edges} kenar (ağırlık en az {min_weight})")
    return draw(graph, positions, sizes, labelled, title)


def draw_academic(service, academic):
    """Akademisyen, alanları ve en benzer 5 akademisyen."""
    center = academic_node_id(academic.id)
    graph = service.networks.academic_area.to_networkx()
    areas = list(graph.neighbors(center))
    similar = [academic_node_id(a.id) for a, _, _ in service.similar_academics(academic)]
    graph = graph.subgraph([center] + areas + similar)
    circles = [[center], areas, similar] if similar else [[center], areas]
    positions = nx.shell_layout(graph, circles)
    title = f"{academic.name}: alanları ve en benzer akademisyenler"
    return draw(graph, positions, 500, graph, title)


def draw_neighbors(service, graph_name, center, limit):
    """Bir düğüm ve ona en güçlü bağlı `limit` komşusu."""
    graph = service.networks.as_dict()[graph_name].to_networkx()
    neighbors = sorted(graph[center], key=lambda n: graph[center][n]["weight"], reverse=True)[:limit]
    small = nx.Graph()
    for node in [center] + neighbors:
        small.add_node(node, **graph.nodes[node])
    for node in neighbors:
        small.add_edge(center, node, weight=graph[center][node]["weight"])
    positions = nx.shell_layout(small, [[center], neighbors])
    title = f"{graph.nodes[center]['label']}: en güçlü {len(neighbors)} bağlantı"
    return draw(small, positions, 500, small, title, edge_labels=True)


def draw_area(service, area, limit):
    return draw_neighbors(service, "area_cooccurrence", area_node_id(area), limit)


def draw_university(service, university, limit):
    return draw_neighbors(service, "university_area", university_node_id(university), limit)
