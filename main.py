import asyncio
import os
import threading
import time
import json
import logging
from config import AppMode
from database import DatabaseManager
from discovery import CameraDiscovery
from capture import CameraCapture
from kafka_publisher import KafkaPublisher
from display import DisplayManager

logging.basicConfig(
    level=logging.INFO,
    format='{"timestamp":"%(asctime)s","level":"%(levelname)s","message":"%(message)s"}',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

class CameraReader:
    def __init__(self):
        self.mode = AppMode(os.getenv('APP_MODE', 'test'))
        self.max_cameras = int(os.getenv('MAX_CAMERAS', '50'))
        
        self.db_manager = DatabaseManager(self.mode)
        self.kafka_publisher = KafkaPublisher(self.mode)
        self.display_manager = DisplayManager() if self.mode == AppMode.TEST else None
        
        self.cameras: dict[int, CameraCapture] = {}
        self.running = False
        self.capture_thread = None

    async def initialize(self):
        logger.info(f"Starting Camera Reader in {self.mode.value} mode")
        
        if self.mode == AppMode.TEST:
            webcams = await CameraDiscovery.discover_webcams()
            await self.db_manager.save_camera_configs(webcams)
        
        configs = await self.db_manager.load_camera_configs()
        for config in configs[:self.max_cameras]:
            capture = CameraCapture(config)
            if capture.capture and capture.capture.isOpened():
                self.cameras[config.id] = capture
                if self.display_manager:
                    self.display_manager.add_camera(config.id, config.name)
                logger.info(f"Loaded camera {config.id} ({config.name})")
            else:
                logger.error(f"Failed to open camera {config.id}: {config.source}")

    def start(self):
        if not self.cameras:
            logger.error("No cameras available")
            return
        
        self.running = True
        self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.capture_thread.start()
        
        if self.display_manager:
            self.display_manager.start()
            print("Press 0-9 to switch cameras, 'q' to quit")

    def _capture_loop(self):
        while self.running:
            for cam_id, camera in self.cameras.items():
                frame = camera.read_frame()
                if frame is not None:
                    if self.display_manager:
                        self.display_manager.update_frame(cam_id, frame)
                    
                    if self.mode in [AppMode.DEV, AppMode.PROD]:
                        asyncio.create_task(self.kafka_publisher.publish_frame(
                            cam_id, frame, camera.get_fps(), camera.get_sequence_no()
                        ))
            
            time.sleep(0.001)

    async def run(self):
        await self.initialize()
        if not self.cameras:
            return
        
        self.start()
        
        try:
            while self.running:
                await asyncio.sleep(5)
                stats = {f"cam_{cam_id}": cam.get_fps() for cam_id, cam in self.cameras.items()}
                stats["mode"] = self.mode.value
                stats["active_cameras"] = len(self.cameras)
                logger.info(json.dumps(stats))
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            self.stop()

    def stop(self):
        self.running = False
        
        if self.capture_thread and self.capture_thread.is_alive():
            self.capture_thread.join()
        
        if self.display_manager:
            self.display_manager.stop()
        
        for camera in self.cameras.values():
            camera.close()
        
        self.kafka_publisher.close()
        self.db_manager.close()
        
        logger.info("Camera Reader stopped")

async def main():
    reader = CameraReader()
    try:
        await reader.run()
    except Exception as e:
        logger.error(f"Error: {e}")
    finally:
        reader.stop()

if __name__ == '__main__':
    asyncio.run(main())