"""category + tags 기반 그룹핑 (Union-Find)."""

import logging

logger = logging.getLogger(__name__)

MAX_GROUP_SIZE = 20
MIN_GROUP_SIZE = 2
MIN_OVERLAP = 2  # tags + tools_mentioned 교집합 최소 개수


class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def _get_keywords(item: dict) -> set[str]:
    """항목에서 tags + tools_mentioned 합집합 추출."""
    summary = item.get("ai_summary") or {}
    tags = set(summary.get("tags", []))
    tools = set(summary.get("tools_mentioned", []))
    return tags | tools


def _get_category(item: dict) -> str:
    summary = item.get("ai_summary") or {}
    return summary.get("category", "기타")


def _split_large_group(items: list[dict]) -> list[list[dict]]:
    """MAX_GROUP_SIZE 초과 시 분할."""
    if len(items) <= MAX_GROUP_SIZE:
        return [items]
    chunks = []
    for i in range(0, len(items), MAX_GROUP_SIZE):
        chunks.append(items[i:i + MAX_GROUP_SIZE])
    return chunks


def build_groups(items: list[dict]) -> list[dict]:
    """
    1차: category 기준 분류
    2차: 같은 카테고리 내에서 tags+tools 교집합 >= MIN_OVERLAP이면 Union-Find로 클러스터
    3차: 클러스터 크기 < MIN_GROUP_SIZE → "기타 모음"에 합침
    4차: 그룹 > MAX_GROUP_SIZE → 분할

    반환: [{"category": str, "label": str, "items": [dict, ...]}]
    """
    # 1차 category 분류
    by_category: dict[str, list[dict]] = {}
    for item in items:
        cat = _get_category(item)
        by_category.setdefault(cat, []).append(item)

    groups = []

    for category, cat_items in by_category.items():
        n = len(cat_items)
        if n < MIN_GROUP_SIZE:
            # 카테고리 자체가 2개 미만이면 기타로
            groups.append({
                "category": category,
                "label": category,
                "items": cat_items,
                "is_misc": True,
            })
            continue

        # 2차 Union-Find 클러스터링
        keywords = [_get_keywords(item) for item in cat_items]
        uf = UnionFind(n)

        for i in range(n):
            for j in range(i + 1, n):
                overlap = keywords[i] & keywords[j]
                if len(overlap) >= MIN_OVERLAP:
                    uf.union(i, j)

        # 클러스터 수집
        clusters: dict[int, list[int]] = {}
        for i in range(n):
            root = uf.find(i)
            clusters.setdefault(root, []).append(i)

        misc_items = []
        for root, indices in clusters.items():
            cluster_items = [cat_items[i] for i in indices]
            if len(cluster_items) < MIN_GROUP_SIZE:
                misc_items.extend(cluster_items)
            else:
                # 공통 키워드로 라벨 생성
                common = set.intersection(*(keywords[i] for i in indices))
                label = f"{category} - {', '.join(sorted(common)[:3])}" if common else category
                for chunk in _split_large_group(cluster_items):
                    groups.append({
                        "category": category,
                        "label": label,
                        "items": chunk,
                        "is_misc": False,
                    })

        if misc_items:
            for chunk in _split_large_group(misc_items):
                groups.append({
                    "category": category,
                    "label": f"{category} - 기타 모음",
                    "items": chunk,
                    "is_misc": True,
                })

    # 카테고리 단독 기타 항목들을 하나로 합침
    misc_groups = [g for g in groups if g["is_misc"] and len(g["items"]) < MIN_GROUP_SIZE]
    non_misc = [g for g in groups if g not in misc_groups]

    if misc_groups:
        merged = []
        for g in misc_groups:
            merged.extend(g["items"])
        if merged:
            for chunk in _split_large_group(merged):
                non_misc.append({
                    "category": "기타",
                    "label": "기타 모음",
                    "items": chunk,
                    "is_misc": True,
                })

    # is_misc 키 제거 (내부용)
    result = []
    for g in non_misc:
        result.append({
            "category": g["category"],
            "label": g["label"],
            "items": g["items"],
        })

    logger.info("Built %d groups from %d items", len(result), len(items))
    return result
