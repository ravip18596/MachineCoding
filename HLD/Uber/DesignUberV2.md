# System Design Workspace

## Problem Prompt
Design the High-Level Architecture (HLD) for a global ride-hailing platform like Uber serving 20 million Daily Active Riders
and 5 million Daily Active Drivers. The system must ingest high-frequency live driver GPS updates, 
show nearby drivers/ETAs, and match ride requests to available nearby drivers in real time without double-dispatching the same driver.

---

## Candidate Solution

### FR
1. Riders should be able to book ride from one destination to another
2. System should ingest high frequency location data of driver's GPS every 5 sec
3. Drivers and riders will be different interfaces/app to interact with
4. Riders should be able to view nearby drivers.
5. Drivers and Riders should be able to view their past rides
6. Assuming 20 million active riders
7. Assuming 5 million active drivers
8. Assuming each user take at max 5 rides daily
9. Assuming 10% of Driver's DAU as concurrent drivers
10. Assuming driver's each location data to be of 100 B

### NFR
1. SLA: 99.99%
2. p99 latency: 500 ms
3. high availability over high consistency
4. high throughput over low latency

### Capacity Estimation
>GPS location write QPS
1. write qps = concurrent driver's DAU / 5 = (5 * 10^6)/ 5 * 10 = 100k qps

> ride request read qps
1. read qps = user's DAU * max_rides_daily / 86400 = (20*10^6) * 5 / 86400 = 1157 qps

> storage of driver's location data
1. per day = (concurrent drivers * 100B * 86400)/ 5 = (10^5 * 100 * 86400/5) = 172.8 GB ~= 173 GB
2. per year = 365 * 173 GB = 63145 GB ~= 63.145 TB

### API and Data Models
>Rider APIs
1. POST /user/{user_id}/register
2. DELETE /driver/{user_id}
3. POST /user/{user_id}/book_ride
4. GET /user/{user_id}/nearby_drivers
5. POST /user/{user_id}/rating
6. GET /user/{user_id}/rides

>Driver APIs
1. POST /driver/{driver_id}/register
2. DELETE /driver/{driver_id}
3. PUT /driver/{driver_id}/location
4. POST /driver/{driver_id}/rating
5. WS /driver/{driver_id}/ride_request
6. WS /driver/{driver_id}/accept_ride
7. GET /driver/{driver_id}/rides

> Tables
1. users(id:PK, name, home_address, phone_number)
2. drivers(id: PK, name, phone_number)
3. vehicle(driver_id: PK, vehicle_no: PK, make,model,year)
4. ride(ride_id: PK, user_id, driver_id, src, dest, status, fare, started_at, end_at)

> Redis Keys
1. GEOADD drivers:[geohash key of driver location data] lon lat {driver_id}
2. SET driver_status:[driver_id] -> {current_cell_geo_hash, status}
3. SET lock:driver:[driver_id] [ride_id] NX EX 15

### Data Flow
1. Location service ingest driver location pings and stores it in redis `drivers:[geohash]` key which is geographically partitioned
2. Rider service register, update, delete users, take and process ride request from user, collect ride rating from riders.
3. Rider service show ride rating, driver's rating, past user rides and show nearby drivers in user app
4. Drivers service register, update, delete drivers data, show past rides, show user's rating.
5. When a user books ride, request is first send to rider_service.
6. rider service updates the ride table in cassandra with status RIDE_REQUESTED.
7. rider service uses redis geosearch to find nearby driver within 3 km radius of user's lat lon.
8. request is then send to the driver_service, which then send request to each nearby drivers one by one through persistent websocket connection in real time 
9. driver service also check if there is no lock existing on the driver then attains lock and then only send ride request
10. when a driver accepts the ride, driver service releases the lock on the driver to prevent double dispatch.
11. then the driver service atomically updates the ride table in cassandra with status RIDE_ACCEPTED.
12. when driver enters the pass code provided by the user, then the rider service atomically updates the ride table with status RIDE_IN_PROGRESS
13. when the ride commences, rider service collects fare.

### Architecture
![img.png](../assets/DesignUberV2.png)


### Deep Dives

1. Geohash cell transition
- when driver moves from cell A to cell B then zrem drivers:[cell A] and geoadd drivers:[cell B]

2. Border Queries
- along with user's cell and find its 8 neighbouring cells to find nearby drivers using geosearch within 3 kms and merge the results 

3. Road network ETA
- Pre-partition road network into a graph and mark edges weights as driver speed and calculate shortest path between src and dest to calculate ETA