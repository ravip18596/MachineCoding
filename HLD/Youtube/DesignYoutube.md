# System Design: YouTube (Video Upload & Streaming Platform)

Design a globally distributed video sharing and streaming platform like YouTube that supports uploading large videos (up to several GBs),
processing them into multiple resolutions/formats, and streaming smoothly to hundreds of millions of daily viewers worldwide.
The system must deliver low-latency playback start with minimal rebuffering across varying network conditions while ensuring reliable,
resumable uploads and high availability.

## Your Design

### FR
1. User should be able to upload videos
2. User should be able to stream videos

### NFR
1. p99 latency: 500ms
2. SLA: 99.99%
3. choosing high availability over high consistency
4. max video size that can be uploaded is 200 GB
5. DAU is 200 million
6. Assuming per user upload at max 5 videos daily
7. Assuming per user watch at max 100 videos daily

### Capacity Estimations
> write qps
1. max_qps = DAU * max_videos_uploaded_daily / 86400
2. max_qps = 200 * 10^6 * 5 / 86400 ~= 11.57k

> read qps
1. max_read_qps = DAU * max_videos_watched_daily / 86400
2. max_read_qps = 2*10^8 * 100 / 86400 = 231.4k 

> storage
1. Since videos will be uploaded to blob storage, we can assume infinite storage for that
2. Video metadata will be stored in cassandra table where max size per row will be 1KB.
3. storage per day = max_write_qps * 1KB * 86400 = 1 TB
4. storage per year = 365 * 1 TB = 365 TB

### API and Data Models
> API
1. GET /video/{video_id}
2. PUT /presigned_urls -> {client side chunking of video and then upload video to s3}

> Data Models
Cassandra Table
1. video_meta_data(id: PK, name, description, status, fullS3Url, video_manifest)
   - video_manifest = {240p: [{s3_video_chunks_urls}], 360p: [{s3_video_chunks_urls}]....., 4k:[{s3_video_chunks_urls}]}
   - status can be pending | uploaded


### Data Flow
1. Client watch/stream video using GET /video/{video_id}.
2. When client wants to upload video. The video service generates presigned urls from S3 and passes it to client.
3. The client directly upload the video (internally it chunks into smaller 10-20 MB section and then convert into full video) to S3.
4. S3 then send notification to video service that upload has finished.
5. video service then updates the cassandra table video_meta_data. It updates status from pending to uploaded and saves the fullS3Url.
6. video service then send video to chunker. Chunker chunks video into several 2-10 secs clip
7. Chunker then sends video to several transcoders which then transcode video clips into different bitrate and resolution like 240p, 360p, 480p, 720p, 1080p, 4k, and save it into s3
8. Video service then saves all the transcoded chunks urls into video_manifest column in video_meta_data table.
9. This entire video manifest config can be cached into CDN to serve geographically closer client immediately.
10. When client wants to stream video then they can search in CDN and watch videos in desired resolution and bit rate
11. Clients can use adaptive bitrate to stream video clips based on network connection quality.

### Architecture
![img.png](../assets/DesignYoutube.png)