"""CI grader — analytics cache must stay bounded under unique timestamps."""

from __future__ import annotations

import pytest

from analytics_monitor import run_analytics_monitor
from analytics_service import (
    AnalyticsService,
    AnalyticsServiceBroken,
    db,
    simulate_workload,
)


@pytest.fixture(autouse=True)
def reset_db() -> None:
    db.reset()


def test_cache_stays_within_max_size():
    service = AnalyticsService()
    service.cache.clear()
    service.eviction_count = 0

    for index in range(5000):
        service.get_user_analytics("user_123", 1_000_000 + index)

    assert len(service.cache) <= service.MAX_CACHE_SIZE, (
        f"Cache size is {len(service.cache)}, which exceeds {service.MAX_CACHE_SIZE}. "
        "Implement eviction when the cache is full."
    )


def test_cache_reaches_limit_after_many_unique_requests():
    service = AnalyticsService()
    service.cache.clear()
    service.eviction_count = 0

    for index in range(5000):
        service.get_user_analytics("user_123", 1_000_000 + index)

    assert len(service.cache) == service.MAX_CACHE_SIZE, (
        f"Cache size is {len(service.cache)}. Expected exactly {service.MAX_CACHE_SIZE} "
        "after 5000 unique requests with eviction enabled."
    )


def test_oldest_entry_evicted():
    service = AnalyticsService()
    service.cache.clear()
    service.eviction_count = 0

    for index in range(5000):
        service.get_user_analytics("user_123", 1_000_000 + index)

    assert ("user_123", 1_000_000) not in service.cache, (
        "Oldest cache entry (user_123, 1000000) is still present. "
        "Eviction must remove the oldest inserted item."
    )


def test_cache_hit_avoids_db_query():
    service = AnalyticsService()
    service.cache.clear()
    service.eviction_count = 0

    first = service.get_user_analytics("user_123", 9_999_999)
    db_hits_after_first = db.query_count
    second = service.get_user_analytics("user_123", 9_999_999)

    assert first == second
    assert db.query_count == db_hits_after_first


def test_broken_service_grows_unbounded():
    broken = AnalyticsServiceBroken()
    summary = simulate_workload(broken, request_count=5000)

    assert summary["cache_size"] == 5000
    assert summary["bounded"] is False


def test_fixed_service_evicts_entries():
    service = AnalyticsService()
    summary = simulate_workload(service, request_count=5000)

    assert summary["bounded"] is True
    assert summary["cache_size"] == service.MAX_CACHE_SIZE
    assert summary["evictions"] > 0


def test_analytics_monitor_passes():
    report = run_analytics_monitor()
    assert "✅ MEMORY BOMB DEFUSED" in report
    assert "❌ Fix get_user_analytics()" not in report
