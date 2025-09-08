# Camera Reader Service — Technical Architecture Document

> Version: 0.1  
> Based on `camera_reader.py` and architecture notes.

---

# 1. Executive Summary
The **Camera Reader Service** reads video from webcams and RTSP cameras, publishes frames (and per-camera FPS) to Kafka in dev and prod, and provides a test-mode display for local debugging. It uses SQLite in dev and PostgreSQL in prod for camera configuration. The service will run in three modes (`test`, `dev`, `prod`) toggled via environment variable. Discovery and on-screen display are **only available in test mode**.

---

# 2. Modes & How to Toggle
The mode is controlled with the environment variable:

```

APP\_MODE=test|dev|prod

````

- **test**  
  - Uses local SQLite (file `cameras.db`).  
  - Discovers webcams (and RTSP when test fixtures are present).  
  - Shows OpenCV display window (press 0–9 to switch; `q` to quit). Display thread enabled.  
  - **No Kafka publishing**.  

- **dev**  
  - Uses SQLite (same schema as prod).  
  - No display window.  
  - Loads camera configurations from DB.  
  - Publishes frames & metrics to Kafka (dev Kafka).  

- **prod**  
  - Uses PostgreSQL (`DATABASE_URL` required).  
  - No display window.  
  - Publishes frames & metrics to production Kafka.  

---

# 3. Camera Configuration & Schema
- DB schema follows the `Camera` model in `camera_reader.py`:
  - `id, name, source, camera_type, status, resolution_width, resolution_height, fps, settings (JSON), is_active, created_at, updated_at`.
- Dev DB: SQLite file.  
- Prod DB: PostgreSQL (`DATABASE_URL` env var).  
- Config reload:
  - Poll DB every `POLL_INTERVAL` seconds (default: 10s).  
  - In prod, optionally use Postgres `LISTEN/NOTIFY`.  

---

# 4. Discovery
- Discovery is **only available in test mode**.  
- Webcams: scanned via `/dev/video*` (Linux) or indices (Windows).  
- RTSP: optional helper in test mode for scanning test streams or ONVIF.  
- Discovered cameras are written into the SQLite DB when in `test` mode.  

---

# 5. Camera Loading & Capture Settings
- Supported camera types: `webcam`, `rtsp`, `usb`.  
- Backends:
  - `webcam` → `cv2.CAP_DSHOW` (Windows) or `cv2.CAP_V4L2` (Linux).  
  - `rtsp` → `cv2.CAP_FFMPEG`.  
- Default resolution: **640×480** (configurable in DB).  
- FPS: publish **measured FPS** from the loop, not configured FPS.  
- Buffer: `CAP_PROP_BUFFERSIZE = 1` for low latency.  

---

# 6. Loop, Sharding & Pod Layout
- Each **single-threaded loop** handles max **5 cameras**.  
- Each pod runs up to **20 cameras** → 4 loops × 5 cams each.  
- Shards assigned from DB; dynamic rebalancing on config reload.  

---

# 7. Kafka (Dev & Prod Only)
- **Topic**: single topic, e.g., `camera-frames`.  
- **Message key**: `camera_id`.  
- **Envelope JSON metadata** (example):
  ```json
  {
    "camera_id": 42,
    "timestamp_ns": 1690000000,
    "timestamp_iso": "2025-09-08T11:22:33Z",
    "sequence_no": 12345,
    "format": "jpeg" | "raw",
    "width": 640,
    "height": 480,
    "measured_fps": 15.23,
    "encoding_quality": 80
  }
````

* **Payload**:

  * JPEG bytes (default, quality configurable).
  * Raw frame (optional, high bandwidth).
* Dev Kafka: PLAINTEXT on `localhost:9092`.
* Prod Kafka: TLS/SASL via env vars.

---

# 8. Metrics & Observability

* **Measured FPS** published with frames.
* Prometheus endpoint `/metrics`:

  * `camera_capture_fps{camera_id}`
  * `camera_frames_published_total`
  * `reader_loop_cycle_ms`
* Health endpoints:

  * `/healthz` (basic service health).
  * `/readyz` (ready once cameras initialized).
* Structured JSON logs for ingestion into ELK/EFK.

---

# 9. Failure Handling

* On read failure:

  * Exponential backoff retries.
  * After N failures, mark camera inactive in DB and send event.
* On shutdown: drain queues, close captures, mark cameras stopped.
* Queue size per camera: 2 (drop frames if full to reduce latency).

---

# 10. Configuration & Secrets

* Key env vars:

  * `APP_MODE` = `test|dev|prod`
  * `DATABASE_URL` (for prod)
  * `KAFKA_BROKERS`
  * `KAFKA_TOPIC` (default: `camera-frames`)
  * `KAFKA_SECURITY_PROTOCOL`, `KAFKA_SASL_*` (for prod)
  * `SHARD_SIZE=5`, `SHARDS_PER_POD=4`
  * `POLL_INTERVAL=10`
  * `JPEG_QUALITY=80`, `FRAME_FORMAT=jpeg|raw`
* Dev: `.env` file (dotenv).
* Prod: Kubernetes Secrets or Vault.

---

# 11. Scaling & Deployment

* Max 20 cameras per pod.
* Horizontal scaling for more cameras.
* HPA scaling possible (based on CPU or custom metrics).
* Helm chart will define resources, DB URL, Kafka brokers, shard counts.

---

# 12. Security & Privacy

* Prod: TLS for Kafka and DB connections.
* Sensitive frames → consider encryption, retention policies, and access control.

---

# 13. Phased Rollout Plan

### Phase A — Modes & DB

* Implement `APP_MODE` logic.
* Acceptance test: run in `test` mode, verify discovery, display, DB save.

### Phase B — Kafka Integration (Dev/Prod)

* Add Kafka publishing (frames + metadata).
* Acceptance test: run in `dev` mode, consume messages with `kafka-console-consumer`.

### Phase C — DB Reload

* Implement polling & Postgres notify for dynamic camera reloads.

### Phase D — Sharding & Scaling

* Support up to 20 cams per pod, expose Prometheus metrics.

### Phase E — Production Hardening

* Secure Kafka & DB connections.
* Deploy via Kubernetes (Helm chart).

---

# 14. Test Commands

### Start in Test Mode

```bash
export APP_MODE=test
python camera_reader.py
```

### Start in Dev Mode with Kafka

```bash
export APP_MODE=dev
export KAFKA_BROKERS=localhost:9092
python camera_reader.py
```

### Consume Frames

```bash
kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic camera-frames \
  --from-beginning \
  --property print.key=true \
  --max-messages 5
```

### Health Check

```bash
curl http://localhost:5000/healthz
curl http://localhost:5000/metrics
```
