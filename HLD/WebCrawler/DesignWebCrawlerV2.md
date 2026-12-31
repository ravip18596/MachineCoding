# System Design: Distributed Web Crawler

Design a large-scale distributed web crawler capable of crawling and
indexing billions of web pages per month starting from a set of seed URLs to keep a search engine's corpus fresh.
The system must enforce per-domain politeness, avoid duplicate URLs and near-duplicate content, handle spider traps
and failing/slow hosts, and scale horizontally with high reliability.


## Your Design

### FR
1. We should be able to crawl upto 1 billion web pages every 30 days.
2. System should be able to handle per domain politeness.
3. System should be able to avoid duplicate URLs and content.
4. System should be able to handle spider trap or infinite URLs.
5. We will crawl and store text only.

### NFR
1. SLA: 99%
2. p99: 500ms
3. high throughput over low latency
4. high availability over high consistency
5. Assuming each website crawled will contain at max 100 Kb text content.

### Capacity estimations
> QPS
1. write qps = 10^9 webpages per 30 day
2. 1 day = 10^9/30 = 3.33*10^7 = 33.3 * 10^6= 33.3M webpages
3. qps = 10^9/30*86400 = 385.28 ~= 385 webpages

> Storage
1. 1 day = qps * 86400 * (100 * 10^3)= 10^14/30 = 3.33 * 10^12 ~= 3 TB 
2. 1 year = 365 * 3.33 TB = 1215 TB ~= 1.21 PB

### API and Data Model
> API
1. POST /crawl_webpage?webpage=
2. GET /fetch_crawl_webpage?webpage=

>Table
1.  crawled_meta_data(domain: PK, base_url:PK, query_param: PK, crawl_start_timestamp, crawl_end_timestamp)

### Data Flow
> Write Path
1. User send POST API /crawl_webpage request through API Gateway to Web crawler service.
2. Web crawler service produce crawl webpage event to Kafka.
3. Kafka consumers consume crawl event.
4. After crawling is started, a row is created in cassandra table crawled_meta_data.
5. When crawling is finished, row is updated and content is added to the table row.
6. webpage's HTML content is parsed and sublinks are fetched and reproduced into kafka topic crawl for crawling.
7. Kafka consumers also send crawled webpage and its content to indexer service.
8. Indexer service indexes webpage and its content in an ElasticSearch index.

>Read Path
1. User send GET /fetch_crawl_webpage request through API Gateway to Web Crawler Service.
2. Web crawler service fetches data for a given webpage from elasticSearch index

> Others
1. We should maintain a map of all links and its recursive depth. We will create a minheap of (recursive_depth, link).
2. While crawling will give priority to top/fresh webpages.
3. To prevent spider traps or infinite URLs, we will cap crawling to recursive depth of at max 10.
4. To prevent URL deduplication, we can maintain a bloom filter of already seen webpages.
5. To prevent crawling similar webpage, we can vectorize the content and do cosine similarity. 
6. If score is greater than 95%, then it is similar webpage which can be skipped.
7. We will introduce gap between each crawl to respect domain politeness and consumers can hit DNS cache to save on time.
8. Kafka topic will be partitioned by domain to scale crawling.
9. First URL is normalised, extract and lower case domain, strip fragments, sort query_params, remove port.
10. Exponential backoff on HTTP status code 429 Rate limiting.


### Architecture Diagram

![img.png](../assets/DesignWebCrawlerV2.png)