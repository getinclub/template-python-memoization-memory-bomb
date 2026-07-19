# Challenge: The Memoization Memory Bomb

Welcome to your GetIn Club Sandbox!

## P0 INCIDENT — analytics-service OOM killed (Exit 137)

**SRE:** Pod memory crept to 8GB over 4 hours, then the kernel killed it. Junior dev memoized `get_user_analytics()` with a plain `{}` dict — but every request passes a unique `timestamp_ms`. Zero cache hits, infinite growth.

**Root cause:** Unbounded memoization on high-cardinality keys = memory bomb.

---

## The trap

```python
# ❌ Dict grows forever when cache keys are always unique
self.cache[cache_key] = result  # 50M entries → OOM
```

**Memoization = caching. Unbounded caches always OOM.**

---

## Your task

Fix **`get_user_analytics()`** in **`AnalyticsService`** inside **`analytics_service.py`**:

1. Check cache before querying DB
2. Before inserting, if `len(self.cache) >= MAX_CACHE_SIZE`, evict the **oldest** entry (FIFO)
3. Increment `self.eviction_count` on each eviction
4. Store and return the new result

Do **not** modify `MockDB` or `AnalyticsServiceBroken`.

**Hint:**

```python
if len(self.cache) >= self.MAX_CACHE_SIZE:
    oldest_key = next(iter(self.cache))
    del self.cache[oldest_key]
    self.eviction_count += 1

self.cache[cache_key] = result
```

---

## Expected monitor output (after fix)

```text
🟢 FIXED (bounded memoization with eviction):
   Cache size: 1,000
   Evictions: 4,000
   Memory: ~11.7 MB

✅ MEMORY BOMB DEFUSED:
   Cache capped at 1,000 entries · oldest evicted · footprint stable
```

---

## Local setup

```bash
pip install -r requirements.txt
pytest -v
python analytics_monitor.py
```

---

## Workflow

1. Fix `get_user_analytics()` in `analytics_service.py`.
2. Run `pytest -v`.
3. Commit, push, open a PR against `main`.

## Push as GitHub template

Repo name: **`template-python-memoization-memory-bomb`**

Enable **Settings → Template repository** after pushing to your org.

---

## Book vs Prod

| Book | Prod |
|------|------|
| Memoize with a dict | Unique keys = 0% hit rate |
| Faster = good | Unbounded cache = OOM |
| O(1) lookup | RAM is finite — bound the cache |

---

## Interview Tip

When asked about memoization or caching, say: *"Memoization is just caching with a fancy name. The trap is applying it to functions with high-cardinality arguments like timestamps, UUIDs, or pagination cursors — you never get cache hits, only cache misses that grow the dictionary forever. I debugged an analytics service that OOM'd after four hours because someone memoized on timestamp_ms. The fix wasn't removing memoization — it was bounding the cache with FIFO or LRU eviction. In production, every cache needs a max size or TTL. An unbounded cache is a memory leak with extra steps."*

---

## Key concepts

1. **Memoization = caching** — same infrastructure rules apply
2. **High-cardinality keys** — unique args mean zero hit rate
3. **Unbounded dict = OOM** — bound size or expire entries
4. **FIFO/LRU eviction** — make room for new entries
5. **Analyze key cardinality** before memoizing
