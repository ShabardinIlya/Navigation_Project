"""Оценка места по согласованным GPS-координатам кандидатов."""

from itertools import combinations
from math import sqrt

from metadata import haversine

DEFAULT_MAX_DISTANCE_M = 35.0
AMBIGUITY_RATIO = 0.8


def estimate_location(candidate_coords, max_distance_m=DEFAULT_MAX_DISTANCE_M):
    """Возвращает точку, номера кандидатов (с единицы) и причину отказа."""
    located = [(rank, coords) for rank, coords in enumerate(candidate_coords, start=1)
               if coords is not None]
    if len(located) < 2:
        return None, (), "Для оценки нужны хотя бы два снимка с GPS."

    # Места в выдаче влияют на вес, но первый результат не решает всё один.
    weights = {rank: 1 / sqrt(rank) for rank, _ in located}
    groups = []
    for size in (2, 3):
        for group in combinations(located, size):
            if all(haversine(*first, *second) <= max_distance_m
                   for (_, first), (_, second) in combinations(group, 2)):
                ranks = tuple(rank for rank, _ in group)
                support = sum(weights[rank] for rank in ranks)
                groups.append((support, ranks, group))
    if not groups:
        return None, (), f"Ни одна пара кандидатов не укладывается в {max_distance_m:g} м."

    support, ranks, group = max(groups)
    if any(other_support >= support * AMBIGUITY_RATIO and set(ranks).isdisjoint(other_ranks)
           for other_support, other_ranks, _ in groups):
        return None, (), "В выдаче есть две близкие по весу группы в разных местах."

    # Считаем среднее только внутри согласованной группы. Долготы
    # отсчитываем от первой точки на случай перехода через ±180°.
    origin_lon = group[0][1][1]
    lat = sum(weights[rank] * coords[0] for rank, coords in group) / support
    lon_offset = sum(weights[rank] * ((coords[1] - origin_lon + 180) % 360 - 180)
                     for rank, coords in group) / support
    lon = (origin_lon + lon_offset + 180) % 360 - 180
    return (lat, lon), ranks, ""
