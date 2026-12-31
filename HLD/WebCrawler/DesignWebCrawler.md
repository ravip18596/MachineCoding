# System Design Workspace

## Problem Prompt
Design a Distributed Web Crawler capable of crawling and indexing 1 billion web pages per month for a search engine.
The system must respect domain politeness (`robots.txt` and per-host rate limits),
handle URL and content deduplication, avoid spider traps, and prioritize fresh/important pages.

---

## Candidate Solution

### FR
1. Crawl and index 1 Billion web pages per month
2. We will extract only text from web pages
3. Assuming each web page contains at max 100 KB textual data.

### NFR
1. SLA = 99%
2. p99 = 500ms
3. Write-heavy system
4. high throughput over low latency
5. high availability over high consistency

### Capacity Estimation
> QPS
1. 30 days => 1 billion web pages
2. 1 day => 10^9/30 ~= 33 M web pages
3. 1 sec => 33*10^6/86400 ~= 347 webpages
4. qps = 347 web pages per sec

> Storage
1. 1 day = 33*10^6 * 1*10^5 B = 33 * 10^11 B = 3.3 TB
2. 1 year = 365 * 3.3 TB ~= 1.2 PB

> Network Bandwidth (Byte/sec)
1. Ingress => 347 webpage per sec * (100* 10^3) B = 34.7 MB/sec

### APIs and Data Models
> API
- POST /crawl_webpage?webpage={url}
- GET /extracted_webpage?webpage={url}

> Table
- crawled_webpage(base_url: PK, query_param: PK, crawl_finish_timestamp CK, crawl_start_timestamp,content)

### Data Flow
1. User submits request through /crawl_webpage API to web crawler service to crawl a given webpage
2. Web crawl service fires an event to kafka message broker through crawl topic.
3. Events are consumed by kafka consumers.
4. Consumers crawl the webpage and extract all sub_webpages by parsing all a href="{url}" links
5. Consumers stores the parsed content webpage wise in cassandra table crawled_webpage
6. Consumers again produce unseen URLs back to kafka for crawling.
7. Simultaneously consumers connect indexer service and it saves data in an elasticsearch index. (url, content)
8. web_crawler service fetches data from elasticsearch index based on asked url and send output to user.

### Architecture

![img](../assets/DesignWebCrawler.png)

### Deep Dives

> Deep Dive 1: URL Frontier — Priority + Domain Politeness (robots.txt & Per-Host Rate Limits)
How do you prioritize important/fresh pages while guaranteeing per-domain politeness (caching robots.txt + never hammering the same host concurrently)?

- We will add consistent delay between each crawl per distinct base_url to respect rate limits 
- We can maintain a pool of multiple servers so that we can crawl with different IPs.
- We can maintain a map of url and its recursive depth, and store it in min-heap(priority queue). This way high priority is provided to fresh or top page.
- Kafka topic will be partitioned by domain name, where a worker/consumer thread will own all URLs for a domain(like wikipedia.org)

>Deep Dive 2: URL Deduplication & Content Deduplication
How do you check whether a URL among 1B+ URLs was already seen with low memory/latency, and how do you detect exact or near-duplicate page content across different URLs?

- First normalise the URL - extract and lowercase hostname, strip #fragments, sort query_params and remove port.
- We can introduce Redis cache. We can cache the already seen url with TTL of 30 days. If the url is already seen it will not be crawled.
  - Also, a bloom filter could be used to save on Redis storage. (200 GB to 1-2 GB)
- To detect exact or near duplicate URLs, We can vectorize the webpage content and do cosine similarity. If the score is greater than 95% then it is exact or near duplicate webpage

>Deep Dive 3: Spider Traps, Failure Handling & Re-Crawl Scheduling
How do you guard against spider traps / infinite URL loops, handle slow/failing hosts, and schedule periodic re-crawls for frequently updated pages?

- To prevent infinite URL loops, We need to see cap crawl depth to 10 pages at max through min-heap.
- We can schedule periodic re-crawls for pages whose content is constantly changing, let's say within 5 - 10 mins interval. We can check content is constantly changing through hash of the webpage.
- To handle slow or failing hosts, we can introduce read timeout to free up crawler threads, exponential backoff on 429,5xx


