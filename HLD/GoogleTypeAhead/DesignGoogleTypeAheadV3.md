# System Design: Google Typeahead (Search Autocomplete)

Design a globally distributed search autocomplete (typeahead) system like Google Search that returns the top 5–10 most popular query suggestions as a user types each character, with ultra-low latency (< 100ms p99) at billions of daily queries. The system must continuously update suggestion rankings from live search traffic while handling hot prefixes, freshness/trending queries, and high availability across regions.

---

## Fixed MVP Design (Senior L5 Reference)

### 1. Functional Requirements (FR)
1. Return the **top 5–10** query suggestions as a user types a prefix (starting at `len(prefix) >= 3`, max prefix length capped at e.g. `20–50` chars).
2. Scope suggestions by **geography** (`country`, `city` — with fallback to `country` / `global` when city-level data is sparse).
3. Continuously update suggestion rankings from completed searches and suggestion clicks.
4. *(Out of scope for MVP, covered in Deep Dives)*: Personalization, typo tolerance, offensive query filtering, and trending time-decay.

### 2. Non-Functional Requirements (NFR)
1. **Ultra-Low Latency**: `< 100ms` p99 end-to-end (target `< 20ms` server-side).
2. **High Availability**: `99.99%` SLA (AP over CP — slightly stale rankings are completely acceptable; downtime is not).
3. **Read-Heavy**: ~5:1 to 10:1 read-to-write ratio (autocomplete keystrokes vs. submitted searches).
4. **High Scalability**: Billions of daily queries across global regions.

---

### 3. Capacity Estimation (Fixed)
- **Scale Assumptions**:
  - `200M` DAU × `5` completed searches/day = **`1B` completed searches/day** (write signals).
  - Average query length = `15` chars; autocomplete starts at char `3` with client-side **debouncing (100–150ms)** → ~**`5` autocomplete requests per completed search**.
- **Read QPS (Autocomplete)**:
  - Daily reads = `1B * 5 = 5B requests/day`
  - **Average Read QPS** = `5 * 10^9 / 86,400 ≈ 58,000 QPS`
  - **Peak Read QPS (3x)** ≈ **`175,000 QPS`**
- **Write QPS (Completed Search / Click Events)**:
  - **Average Write QPS** = `10^9 / 86,400 ≈ 11,600 QPS`
  - **Peak Write QPS (3x)** ≈ **`35,000 QPS`**
- **Prefix Storage (Bounded by Unique Prefixes, NOT Daily Read QPS)**:
  - Suppose `100M` unique popular queries globally, ~`10` useful prefixes per query → ~`500M` unique `(geo, prefix)` keys (many queries share prefixes like `"wea"`, `"how"`).
  - Each `(geo, prefix)` stores top 10 suggestions × ~`30 bytes` = **`300 bytes`** per key.
  - **Total Prefix Index Storage** = `500M * 300B ≈ 150 GB` (replicated 3x in Cassandra ≈ `450 GB` — easily fits in a small Cassandra cluster).
- **Redis Memory Estimation (Hot 20% Working Set)**:
  - `20%` of `150 GB` = `30 GB` raw data; with Redis ZSET overhead (~2.5x) ≈ **`75–100 GB` RAM** across a sharded Redis cluster (e.g., 4–6 nodes of 32 GB RAM each).
- **Raw Search Log Storage (Async Analytics)**:
  - `1B` submitted queries/day × `100 bytes` (user_id, query, geo, timestamp) = **`100 GB/day`** ≈ **`36.5 TB/year`** (archived to object storage / cold tier after retention window).

---

### 4. API Design (Clean Read/Write Separation)
1. **Read Path (Autocomplete)**:
   - `GET /v1/autocomplete?country=India&city=Delhi&prefix=wea`
   - Response (`200 OK`): `{ "prefix": "wea", "suggestions": ["weather delhi", "weather today", "weather tomorrow", "weather forecast", "weather radar"] }`
   - Client-side debouncing (`100–150ms`) + `Cache-Control` headers for edge/browser caching of ultra-hot prefixes.
2. **Write Path (Async Search/Click Analytics — Fired ONLY on Query Submit or Suggestion Click)**:
   - `POST /v1/analytics/search`
   - Body: `{ "user_id": "u123", "query": "weather delhi", "country": "India", "city": "Delhi", "timestamp": 1735140000 }`
   - Response: `202 Accepted` (fire-and-forget; never blocks user search).

---

### 5. Data Models (Fixed Cassandra + Bounded Redis)

#### Cassandra Tables (Designed Around Exact Access Patterns)
1. **Serving Table (Cache-Miss Fallback)**:
   - `prefix_top_suggestions (country TEXT, city TEXT, prefix TEXT, top_suggestions LIST<TEXT>, updated_at TIMESTAMP, PRIMARY KEY ((country, city, prefix)))`
   - **Why this works**: Single-partition O(1) lookup on `(country, city, prefix)` returning the precomputed top 10 suggestions directly—no mutable clustering keys, no overwrites, no scatter-gather.
2. **Raw Analytics Log (Async Append-Only)**:
   - `user_search_queries (user_id TEXT, event_date DATE, created_at TIMESTAMP, query TEXT, country TEXT, city TEXT, PRIMARY KEY ((user_id, event_date), created_at))`
   - Written asynchronously by Kafka consumers (never on the read path).

#### Redis Keys (Bounded Top-K Sorted Sets)
- **Key**: `prefix:{country}:{city}:{prefix}` (e.g., `prefix:India:Delhi:wea`)
- **Structure**: Redis Sorted Set (`ZSET`), `member = suggestion`, `score = aggregated_score` (weighted click/search count).
- **Read Command**: `ZREVRANGE prefix:India:Delhi:wea 0 4` (O(log K + 5), sub-millisecond).
- **Bounding Cardinality (Preventing Unbounded Growth)**:
  - Whenever the aggregator updates a ZSET (`ZINCRBY` / `ZADD`), immediately trim it to keep only the **top 10** members:
    `ZREMRANGEBYRANK prefix:India:Delhi:wea 0 -11`
  - Set a TTL (e.g., 24h) on cold keys so Redis memory stays bounded to the active working set.

---

### 6. Data Flow (Decoupled Read & Stream-Aggregated Write Paths)

#### Read Path (`< 100ms` p99, Zero DB Writes)
1. User types `"wea"` → client debounces (`100–150ms`) and calls `GET /v1/autocomplete?country=India&city=Delhi&prefix=wea`.
2. Load Balancer routes to stateless **Search Autocomplete Service**.
3. Service checks **Redis** (`ZREVRANGE prefix:India:Delhi:wea 0 4`).
   - *(Fallback chain if city-level key is empty/sparse)*: check `prefix:India:ALL:wea` → `prefix:GLOBAL:ALL:wea`.
4. On **Redis Cache Miss**, service reads precomputed `top_suggestions` from Cassandra (`prefix_top_suggestions`), populates Redis with a TTL, and returns top 5 to the user.

#### Write & Aggregation Path (Async, Micro-Batched / Windowed)
1. Only when the user **submits a search or clicks a suggestion**, client sends `POST /v1/analytics/search` to **Analytics Ingestion Service**.
2. Analytics Ingestion Service publishes the event to **Kafka** (`search-events` topic, partitioned by `hash(country, city, query)`).
3. **Consumer Group A (Raw Archival)**: Batch-writes raw events into Cassandra `user_search_queries` (or S3/GCS data lake).
4. **Consumer Group B (Stream Aggregator — Flink / Kafka Streams)**:
   - Aggregates counts in tumbling windows (e.g., every 1–5 minutes) per `(country, city, query)` to absorb write amplification and hot-key storms.
   - **Prefix Fan-Out**: For each aggregated query (e.g., `"weather delhi"`, `+500` clicks), generates prefixes from length `3` to `min(len(query), 20)` (`"wea"`, `"weat"`, `"weath"`, ...).
   - Updates top-10 rankings in **Cassandra** (`prefix_top_suggestions`) and updates **Redis** (`ZADD`/`ZINCRBY` + `ZREMRANGEBYRANK key 0 -11`).

---

### 7. Architecture Diagram
![img.png](img.png)

*(Note: Update diagram so `Search Autocomplete Service` only **reads** from Redis/Cassandra, and a separate `Analytics Ingestion Service` publishes submitted queries to Kafka → Stream Aggregator (Flink) → Cassandra + Redis.)*
