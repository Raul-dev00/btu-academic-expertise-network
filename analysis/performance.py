"""Benzerlik hesabının iki yöntemle süre karşılaştırması (yönerge 4.4)."""

import random
import time
from collections import Counter, defaultdict
from itertools import combinations


def brute_force(area_sets):
    """(a) Bütün akademisyen çiftlerini karşılaştırır."""
    result = {}
    for u, v in combinations(sorted(area_sets), 2):
        shared = len(area_sets[u] & area_sets[v])
        if shared > 0:
            result[(u, v)] = shared / (len(area_sets[u]) + len(area_sets[v]) - shared)
    return result


def inverted_index(area_sets):
    """(b) Alan -> akademisyenler sözlüğü ile yalnızca ortak alanı olan çiftlere bakar."""
    index = defaultdict(list)
    for academic in sorted(area_sets):
        for area in area_sets[academic]:
            index[area].append(academic)

    shared_counts = defaultdict(int)
    for academics in index.values():
        for pair in combinations(academics, 2):
            shared_counts[pair] += 1

    result = {}
    for (u, v), shared in shared_counts.items():
        result[(u, v)] = shared / (len(area_sets[u]) + len(area_sets[v]) - shared)
    return result


def measure(function, area_sets):
    """Fonksiyonu 3 kez çalıştırır, en kısa süreyi (ms) ve sonucu döndürür."""
    times = []
    for _ in range(3):
        start = time.perf_counter()
        result = function(area_sets)
        times.append(time.perf_counter() - start)
    return min(times) * 1000, result


def run_benchmark(academics, sizes=(100, 200, 400, 670)):
    """(veri, kişi, tüm çift, ortak alanlı çift, a süresi, b süresi) satırları."""
    all_areas = {a.id: set(a.research_areas) for a in academics}
    counts = Counter(area for areas in all_areas.values() for area in areas)
    common = {area for area, _ in counts.most_common(15)}
    without_common = {id_: areas - common for id_, areas in all_areas.items()}

    ids = sorted(all_areas)
    random.seed(42)  # her çalıştırmada aynı kişiler seçilsin
    random.shuffle(ids)

    rows = []
    for name, data in [("Gerçek veri", all_areas), ("En yaygın 15 alan hariç", without_common)]:
        for size in sizes:
            sample = {id_: data[id_] for id_ in ids[:size]}
            brute_time, brute_result = measure(brute_force, sample)
            index_time, index_result = measure(inverted_index, sample)
            assert brute_result == index_result
            pairs = len(sample) * (len(sample) - 1) // 2
            rows.append((name, len(sample), pairs, len(index_result), brute_time, index_time))
    return rows
