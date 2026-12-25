# System Design: Google Typeahead (Search Autocomplete)

Design a globally distributed search autocomplete (typeahead) system like Google Search that returns the top 5–10 most popular
query suggestions as a user types each character, with ultra-low latency (< 100ms p99) at billions of daily queries. 
The system must continuously update suggestion rankings from live search traffic while handling hot prefixes, 
freshness/trending queries, and high availability across regions.

## Your Design

### FR
1. When user types a search query, we should generate top 5 recommendations
2. Assuming per user at max 5 queries per day
3. We will generate prefix suggestion when prefix length is at least 3 chars
4. Assuming DAU is 200 million (1B completed queries/day)
5. Assuming 1 byte for 1 char. 3 bytes for 3 chars. Assuming 30 bytes per suggestion (300 bytes for top 10 suggestions per prefix)

### NFR
1. p99 latency: 100ms
2. SLA: 99.99%
3. choosing High availability over high consistency
4. choosing low latency over high throughput

### Capacity Estimation
> Read QPS (with ~5 debounced autocomplete requests per 15-char query)
1. avg_read_qps = (2 * 10^8 * 5 * 5) / 86400 ~= 58K QPS
2. peak_read_qps (3x) ~= 175K QPS

> Write QPS (completed searches / clicks)
1. avg_write_qps = (2 * 10^8 * 5) / 86400 ~= 11.6K QPS
2. peak_write_qps (3x) ~= 35K QPS

> Storage of prefix (based on unique prefixes, not raw read QPS)
1. Assuming 500M unique (country, city, prefix) keys globally, 300B per key (top 10 suggestions)
2. Total prefix storage = 500M * 300B = 150 GB (450 GB with 3x replication)
3. Redis RAM (hot 20% prefixes with ~2.5x ZSET overhead) = 30 GB * 2.5 ~= 75 GB

### API and Data Models
> API
1. GET /search?country=India&city=Delhi&query=[query] -> returns top 5 recommendations
2. POST /store_analytics (fired only on query submit / suggestion click; contains user_id, query, country, city, timestamp)

> Tables
1. prefix_top_suggestions(country:PK, city:PK, prefix:PK, top_suggestions:list<text>, updated_at)
2. user_search_queries(user_id:PK, event_date:PK, timestamp:CK, query, country, city)

> Redis Keys
1. Use redis sorted sets for caching top 5 recommendations per prefix
2. key is prefix_{country}_{city}_{prefix}.
3. score is click_count and member is suggestion
4. command to get top 5 recommendation = zrevrange prefix_{country}_{city}_{prefix} 0 4
5. keep ZSET bounded to top 10 on update: zremrangebyrank prefix_{country}_{city}_{prefix} 0 -11 (plus TTL on cold keys)

### Data Flow
1. Read Path: When users type a search query (debounced), GET /search routes to Search completion service, which fetches top 5 suggestions from Redis (`zrevrange`). On cache miss, it fetches `top_suggestions` from Cassandra (`prefix_top_suggestions`) and backfills Redis. No DB writes happen on the read path.
2. Write Path: When a user submits a query or clicks a suggestion, client calls POST /store_analytics, which produces the event to Kafka.
3. Kafka consumers (group 1) asynchronously store raw query logs in Cassandra table `user_search_queries`.
4. Kafka consumers (group 2, windowed aggregator) aggregate click counts per query, fan out each query into prefixes (length 3..20), update `prefix_top_suggestions` in Cassandra, and update + trim the Redis sorted set (`zremrangebyrank ... 0 -11`).

### Architecture Diagram
![img.png](../assets/GoogleTypeAheadV3.png)
