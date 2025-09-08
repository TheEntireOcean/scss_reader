import os
import json
import cv2
import base64
import time
from datetime import datetime
from config import AppMode

try:
    from kafka import KafkaProducer
    KAFKA_AVAILABLE = True
except ImportError:
    KAFKA_AVAILABLE = False

class KafkaPublisher:
    def __init__(self, mode: AppMode):
        self.mode = mode
        self.producer = None
        self.topic = os.getenv('KAFKA_TOPIC', 'camera-frames')
        
        if mode in [AppMode.DEV, AppMode.PROD] and KAFKA_AVAILABLE:
            self._setup_producer()

    def _setup_producer(self):
        brokers = os.getenv('KAFKA_BROKERS', 'localhost:9092')
        config = {
            'bootstrap_servers': brokers.split(','),
            'value_serializer': lambda v: json.dumps(v).encode('utf-8'),
            'key_serializer': lambda k: str(k).encode('utf-8')
        }
        
        if self.mode == AppMode.PROD:
            config.update({
                'security_protocol': os.getenv('KAFKA_SECURITY_PROTOCOL', 'SASL_SSL'),
                'sasl_mechanism': os.getenv('KAFKA_SASL_MECHANISM', 'PLAIN'),
                'sasl_plain_username': os.getenv('KAFKA_SASL_USERNAME'),
                'sasl_plain_password': os.getenv('KAFKA_SASL_PASSWORD')
            })
        
        self.producer = KafkaProducer(**config)

    async def publish_frame(self, camera_id: int, frame, fps: float, sequence_no: int):
        if not self.producer:
            return

        quality = int(os.getenv('JPEG_QUALITY', '80'))
        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
        frame_data = base64.b64encode(buffer).decode('utf-8')

        envelope = {
            "camera_id": camera_id,
            "timestamp_ns": time.time_ns(),
            "timestamp_iso": datetime.utcnow().isoformat() + "Z",
            "sequence_no": sequence_no,
            "format": "jpeg",
            "width": frame.shape[1],
            "height": frame.shape[0],
            "measured_fps": fps,
            "encoding_quality": quality,
            "frame_data": frame_data
        }

        self.producer.send(self.topic, key=camera_id, value=envelope)

    def close(self):
        if self.producer:
            self.producer.flush()
            self.producer.close()