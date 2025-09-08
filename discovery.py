import cv2
import glob
import platform
from typing import List, Dict

class CameraDiscovery:
    @staticmethod
    async def discover_webcams() -> List[Dict]:
        webcams = []
        if platform.system() == 'Linux':
            devices = glob.glob('/dev/video*')
            for device in devices:
                cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
                if cap.isOpened() and cap.read()[0]:
                    webcams.append({
                        'source': device, 
                        'camera_type': 'webcam', 
                        'name': f'Webcam_{device[-1]}'
                    })
                cap.release()
        elif platform.system() == 'Windows':
            for i in range(10):
                cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
                if cap.isOpened() and cap.read()[0]:
                    webcams.append({
                        'source': str(i), 
                        'camera_type': 'webcam', 
                        'name': f'Webcam_{i}'
                    })
                cap.release()
        return webcams