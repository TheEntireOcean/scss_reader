import cv2
import time
import platform
from typing import Optional, Any
from config import CameraConfig

class CameraCapture:
    def __init__(self, config: CameraConfig):
        self.config = config
        self.capture = None
        self.fps_stats = {"frames": 0, "last_time": time.time(), "fps": 0.0}
        self.sequence_no = 0
        self._setup_capture()

    def _setup_capture(self):
        if self.config.camera_type == 'webcam':
            source = int(self.config.source) if self.config.source.isdigit() else self.config.source
            backend = cv2.CAP_DSHOW if platform.system() == 'Windows' else cv2.CAP_V4L2
            self.capture = cv2.VideoCapture(source, backend)
        elif self.config.camera_type == 'rtsp':
            self.capture = cv2.VideoCapture(self.config.source, cv2.CAP_FFMPEG)
        else:
            self.capture = cv2.VideoCapture(self.config.source)

        if self.capture and self.capture.isOpened():
            self.capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.resolution_width)
            self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.resolution_height)
            self.capture.set(cv2.CAP_PROP_FPS, self.config.fps)

    def read_frame(self) -> Optional[Any]:
        if not self.capture or not self.capture.isOpened():
            return None
        
        ret, frame = self.capture.read()
        if ret:
            self.sequence_no += 1
            self._update_fps()
            return frame
        return None

    def _update_fps(self):
        self.fps_stats["frames"] += 1
        now = time.time()
        elapsed = now - self.fps_stats["last_time"]
        if elapsed >= 1.0:
            self.fps_stats["fps"] = round(self.fps_stats["frames"] / elapsed, 2)
            self.fps_stats["frames"] = 0
            self.fps_stats["last_time"] = now

    def get_fps(self) -> float:
        return self.fps_stats["fps"]

    def get_sequence_no(self) -> int:
        return self.sequence_no

    def close(self):
        if self.capture:
            self.capture.release()