# System Design Workspace

## Problem Prompt
Design a scalable URL Shortening Service (like TinyURL / bit.ly) supporting 100 million new shortened URLs per day with
a 100:1 read-to-write ratio, optional custom aliases and expiration TTLs, and low-latency redirection.
Outline the requirements, capacity estimations, APIs, short-code generation & collision handling, database schema,
caching, and architecture.
---

## Candidate Solution

### FR
1. given a long url, convert it into short url
2. given a short url, convert it into long url
3. calculate analytics of which short url is frequently accessed
4. DAU is 100 million


### NFR
1. Read heavy system (100:1 read-to-write ratio)
2. Choosing high availability and partition tolerance
3. p99 latency of 500ms
4. SLA = 99.99%

### Capacity Estimation
> Read QPS
1. Read DAU is 100 * 100 million which is 10 billion reads per day
2. QPS = 10^10 / 86400 = 115 * 10^3 = 115k reads per sec

> Write QPS
1. Write DAU is 100 million
2. QPS = 10^8/86400 = 1150 writes per sec

> Storage
1. per table row size is 10 KB. 
2. per day storage = 100 million * 10 KB = 10^12 B = 1 TB
3. per year storage = 365 * 1 TB = 365 TB

### APIs and Data Model
> APIs
1. POST /long_to_short_url
2. GET /short_url?url=<url>

> Tables
1. urls(short_url: PK, long_url, created_at, expires_at)
2. url_analytics(short_url, click_count)

### Data Flow
1. Client sends a long url to short URL Service.
2. short url service converts long url to short url using snowflake id generator
3. snowflake id generator generates 64 bit unique integer value which is then converted to base62 string of 7 characters
4. the service saves the generated short url in urls table and redis cache and send it back to client
5. When client sends a short url, the service checks corresponding long url first in redis cache.
6. in case of cache miss, it checks urls table and send it back to client with 302 temporary redirect so that we can capture click analytics.
7. client also trigger an event in analytics topic of kafka which is consumed by kafka consumers and click_count is incremented in url_analytics table


### Architecture Diagram
![img.png](../assets/DesignTinyURLv2.png)