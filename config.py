import os
from enum import Enum
from typing import Dict
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

class AppMode(Enum):
    TEST = "test"
    DEV = "dev"
    PROD = "prod"

@dataclass
class CameraConfig:
    id: int
    name: str
    source: str
    camera_type: str
    resolution_width: int = 640
    resolution_height: int = 480
    fps: int = 30
    settings: Dict = None

    def __post_init__(self):
        if self.settings is None:
            self.settings = {}