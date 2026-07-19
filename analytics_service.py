"""
Bounded memoization — unbounded caches OOM the pod.

Fix AnalyticsService.get_user_analytics() to evict when cache is full.
"""

from __future__ import annotations

import random
from typing import Any

# ── Mock infrastructure (DO NOT MODIFY) ─────────────────────────────────────────

BYTES_PER_ENTRY = 12_000  # Approximate memory footprint per cached analytics row


class MockDB:
    """Simulates an expensive analytics database query."""

    def __init__(self) -> None:
        self.query_count = 0

    def query_analytics(self, user_id: str, timestamp_ms: int) -> dict[str, Any]:
        self.query_count += 1
        return {
            "user": user_id,
            "time": timestamp_ms,
            "metric": random.randint(1, 100),
        }

    def reset(self) -> None:
        self.query_count = 0


db = MockDB()


# ── Broken reference (DO NOT MODIFY) ────────────────────────────────────────────

class AnalyticsServiceBroken:
    """Unbounded dictionary — grows forever on unique timestamp keys."""

    MAX_CACHE_SIZE = 1000

    def __init__(self) -> None:
        self.cache: dict[tuple[str, int], dict[str, Any]] = {}

    def get_user_analytics(self, user_id: str, timestamp_ms: int) -> dict[str, Any]:
        cache_key = (user_id, timestamp_ms)

        if cache_key in self.cache:
            return self.cache[cache_key]

        result = db.query_analytics(user_id, timestamp_ms)
        self.cache[cache_key] = result
        return result


# ── YOUR FIX ──────────────────────────────────────────────────────────────────

class AnalyticsService:
    def __init__(self) -> None:
        # BUG: unbounded dict — unique timestamps cause infinite growth
        self.cache: dict[tuple[str, int], dict[str, Any]] = {}
        self.MAX_CACHE_SIZE = 1000
        self.eviction_count = 0

    def get_user_analytics(self, user_id: str, timestamp_ms: int) -> dict[str, Any]:
        """
        Fetch analytics with bounded memoization.

        TODO: Implement FIFO/LRU eviction when cache reaches MAX_CACHE_SIZE.
        """
        cache_key = (user_id, timestamp_ms)

        if cache_key in self.cache:
            return self.cache[cache_key]

        result = db.query_analytics(user_id, timestamp_ms)

        # BUG: appends forever — no eviction
        self.cache[cache_key] = result
        return result


# ── Simulation helpers ────────────────────────────────────────────────────────

def simulate_workload(
    service: AnalyticsService | AnalyticsServiceBroken,
    *,
    request_count: int = 5000,
    user_id: str = "user_123",
    start_timestamp: int = 1_000_000,
) -> dict[str, Any]:
    db.reset()

    for index in range(request_count):
        service.get_user_analytics(user_id, start_timestamp + index)

    cache_size = len(service.cache)
    evictions = getattr(service, "eviction_count", 0)
    memory_mb = cache_size * BYTES_PER_ENTRY / (1024 * 1024)

    return {
        "request_count": request_count,
        "cache_size": cache_size,
        "max_cache_size": service.MAX_CACHE_SIZE,
        "db_hits": db.query_count,
        "evictions": evictions,
        "memory_mb": round(memory_mb, 1),
        "bounded": cache_size <= service.MAX_CACHE_SIZE,
    }


def run_analytics_monitor(*, request_count: int = 5000) -> str:
    lines = [
        "🔍 Memory & Cache Monitor",
        "",
        "🔴 BROKEN (unbounded dict — unique timestamps):",
    ]

    broken = simulate_workload(AnalyticsServiceBroken(), request_count=request_count)
    lines.append(f"   Requests: {broken['request_count']:,}")
    lines.append(f"   Cache size: {broken['cache_size']:,}")
    lines.append(f"   Memory: ~{broken['memory_mb']} MB")

    if not broken["bounded"]:
        lines.append("   ❌ Cache grew without limit — OOM trajectory")

    lines.extend(["", "🟢 FIXED (bounded memoization with eviction):"])

    fixed = simulate_workload(AnalyticsService(), request_count=request_count)
    lines.append(f"   Requests: {fixed['request_count']:,}")
    lines.append(f"   Cache size: {fixed['cache_size']:,}")
    lines.append(f"   Evictions: {fixed['evictions']:,}")
    lines.append(f"   Memory: ~{fixed['memory_mb']} MB")

    if (
        fixed["bounded"]
        and fixed["cache_size"] == fixed["max_cache_size"]
        and fixed["evictions"] > 0
    ):
        lines.extend([
            "",
            "✅ MEMORY BOMB DEFUSED:",
            "   Cache capped at 1,000 entries · oldest evicted · footprint stable",
        ])
    else:
        lines.extend([
            "",
            "❌ Fix get_user_analytics() in analytics_service.py",
        ])

    return "\n".join(lines)
