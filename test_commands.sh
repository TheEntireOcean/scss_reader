#!/bin/bash

# Phase A Test - Test Mode with Discovery and Display
echo "=== Phase A: Test Mode ==="
export APP_MODE=test
python camera_reader.py

# Phase B Test - Dev Mode with Kafka
echo "=== Phase B: Dev Mode with Kafka ==="
export APP_MODE=dev
export DATABASE_URL=sqlite:///cameras_dev.db
export KAFKA_BROKERS=localhost:9092
python camera_reader.py &

# Wait a bit for frames to be published
sleep 10

# Consume frames from Kafka
echo "=== Consuming Kafka Messages ==="
kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic camera-frames \
  --from-beginning \
  --property print.key=true \
  --max-messages 5

# Kill the camera reader
pkill -f camera_reader.py

# Health check test
echo "=== Health Check Test ==="
curl -f http://localhost:5000/healthz || echo "Health endpoint not implemented yet"