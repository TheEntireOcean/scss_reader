import cv2
import threading
from typing import Dict

class DisplayManager:
    def __init__(self):
        self.running = False
        self.current_display = 0
        self.cameras: Dict[int, str] = {}
        self.latest_frames: Dict[int, any] = {}
        self.display_thread = None

    def add_camera(self, camera_id: int, camera_name: str):
        self.cameras[camera_id] = camera_name
        self.latest_frames[camera_id] = None

    def update_frame(self, camera_id: int, frame):
        self.latest_frames[camera_id] = frame.copy()

    def start(self):
        if not self.cameras:
            return
        self.running = True
        self.display_thread = threading.Thread(target=self._display_loop, daemon=True)
        self.display_thread.start()

    def _display_loop(self):
        cv2.namedWindow('Camera Display', cv2.WINDOW_AUTOSIZE)
        camera_ids = list(self.cameras.keys())
        
        while self.running:
            if camera_ids and self.current_display < len(camera_ids):
                cam_id = camera_ids[self.current_display]
                cam_name = self.cameras[cam_id]
                
                frame = self.latest_frames.get(cam_id)
                if frame is not None:
                    display_frame = frame.copy()
                    cv2.putText(display_frame, f"{cam_name} (ID: {cam_id})", 
                               (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    cv2.imshow('Camera Display', display_frame)
                
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                elif key >= ord('0') and key <= ord('9'):
                    new_display = key - ord('0')
                    if new_display < len(camera_ids):
                        self.current_display = new_display
            else:
                cv2.waitKey(30)
        
        cv2.destroyAllWindows()

    def stop(self):
        self.running = False
        if self.display_thread and self.display_thread.is_alive():
            self.display_thread.join()