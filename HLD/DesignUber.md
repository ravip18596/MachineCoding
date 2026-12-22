# System Design Workspace

## Problem Prompt
Design the High-Level Architecture (HLD) for a global ride-hailing platform like Uber serving 20 million Daily Active Riders
and 5 million Daily Active Drivers. The system must ingest high-frequency live driver GPS updates,
show nearby drivers/ETAs, and match ride requests to available nearby drivers in real time without double-dispatching
the same driver.
---

## Candidate Solution

### FR
1. Riders should be able to book ride from one destination to another
2. Drivers and Riders should have different apps/interface
3. Riders should be able to view live location of drivers
4. System should ingest high freq (every 5 sec) live location of drivers
5. Assuming 20 million DAU riders
6. Assuming 5 million DAU drivers
7. Assuming every rider book at max 5 rides daily
8. Assuming location freq data will be of 100 bytes
9. Assuming concurrent drivers to be 10% of drivers DAU

### NFR
1. SLA = 99.99%
2. p99 latency = 500ms
3. high availability over high consistency
4. high throughput over low latency

### Capacity Estimation
> GPS Write QPS
QPS = concurrent drivers / 5
= (5*10^6) / 5 * 10 = 10^5 = 100 thousand qps

> ride request QPS
QPS = DAU riders * max_rides_daily / 86400
= (20*10^6) * 5 / 86400 = 1157

> Storage 
Live location ingestion 
Daily = DAU drivers * location freq data size * 12 * 60 * 24
= (5 * 10^6) * 100 B * 17280 = 8640 * 10^9 B ~= 8.6 TB
Yearly = 365 * 8.6 TB = 3139 TB ~= 3.1 PB

### APIs and Data Models
> Rider APIs
1. POST /user/book_ride
2. GET /user/rides?user_id=
3. GET /user/current_location?user_id=
4. POST /user/register
5. POST /user/register_rating
6. GET /user/nearby_drivers


>Driver APIs
1. POST /driver/register
2. GET /driver/rides?driver_id=<id>
3. POST /driver/ride_request
4. POST /driver/accept_ride
5. PUT /driver/location

> Tables
1. user(id: PK, name, home_address, phone_number, unique_code)
2. driver(id: PK, name, phone_number)
3. vehicle(driver_id: PK, vehicle_no: PK, make, model, year)
4. ride(ride_id: PK, user_id, driver_id, status, fare, src, dest, start_timestamp, end_timestamp)
5. redis geoadd <key> <lon> <lat> <driver_id> (global key=drivers:active)

### Data Flow
1. Location service ingests driver location pings and start storing in redis cluster using geoadd
2. Rider service handles rider/user interface/app
3. User registration and booking rides for user are handled by rider service when src and dest are provided.
4. When user is looking for rides, driver service shows nearby drivers in rider app.
5. When ride request is sent, nearby drivers starts receiving ride request.
6. When a driver accepts ride, request is routed through driver service.
7. And then the rider service books ride and user is notified through user app.

### Architecture Diagram

![DesignUber](assets/DesignUber.png)

### Deep Dives

>Deep Dive 1
Deep Dive 1: Scaling Redis Geo (100K Writes/sec)
Evolve your MVP drivers:active global key into geographically sharded keys, explain how moving drivers transition
between cells, how border queries work, and how stale/offline drivers are evicted.

- instead of using global key, we can use geographically sharded/partitioned key as drivers:[city]
- better will be using redis geohash command to generate geohash of the driver location and store the redis key as drivers:<geohash>
- We can use redis georadius command to know if a driver is inside user's circle having radius of 3km and center as user's lat,lon.
- when a driver transition from cell A to cell B, zrem drivers:[cell A] driver_id then geoadd drivers:[cell B] adds the driver to new cell.
- store a lightweight new key as driver_status:[driver_id] --> {current_cell, status} with a TTL of 15sec in redis
- Stale/offline drivers can be checked, if driver_status:[driver_id] key exists or not. if not then silently
  evict drivers using zrem
- border_queries -> pick the rider's cell and upto its 8 neighbouring cells within 3 KM radius. merge the results of 
  geosearch from each cell.

> Deep Dive 2
Deep Dive 2: Real-Time Dispatch & Zero Double-Dispatching
Walk through POST /user/book_ride: ranking nearby available drivers, pushing offers in real time (WebSockets/Push)
with an accept/decline timeout (e.g., 15s), and the atomic lock/claim that guarantees zero double-dispatching

- Zero Double-Dispatching
1. Before pushing ride request to the driver, we can check through a short-lived distributed lock on driver having TTL of 15sec
2. SET lock:driver:<driver_id> <ride_id> NX EX 15

- Real-Time Push
1. We can use a persistent websocket connection (with push notification fallback) to send real-time ride request.
2. If driver declines or 15s lock TTL expires, we can send request to other nearby drivers

- Atomic Ride status update
1. In POST /driver/accept_ride API, make sure to atomically update ride status from REQUESTED to ACCEPTED in ride table.
2. Mark the ride status to IN_RIDE and remove the driver_id from available Redis Geo set.

> Deep Dive 3
- ETA
1. pre-partition road network into a graph with edge weights as driver speed and calculate shortest path to find ETA

- Live In-Ride Tracking
1. We can use a kafka/redis to publish driver pings and display it in rider app using websockets