from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import Column, Integer, String, Boolean, JSON, TIMESTAMP
from datetime import datetime
from config import AppMode, CameraConfig

Base = declarative_base()

class Camera(Base):
    __tablename__ = 'cameras'
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    source = Column(String(500), nullable=False)
    camera_type = Column(String(50), nullable=False)
    status = Column(String(50), default='inactive')
    resolution_width = Column(Integer, default=640)
    resolution_height = Column(Integer, default=480)
    fps = Column(Integer, default=30)
    settings = Column(JSON, default={})
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow)

class DatabaseManager:
    def __init__(self, mode: AppMode):
        self.mode = mode
        if mode == AppMode.TEST:
            self.engine = create_engine('sqlite:///cameras.db')
            Base.metadata.create_all(self.engine)
        else:
            db_url = os.getenv('DATABASE_URL')
            if not db_url:
                raise ValueError("DATABASE_URL required for dev/prod modes")
            self.engine = create_engine(db_url)
        
        self.Session = sessionmaker(bind=self.engine)

    async def save_camera_configs(self, webcams: list[dict]):
        with self.Session() as session:
            if self.mode == AppMode.TEST:
                session.execute(text('DELETE FROM cameras'))
            
            for webcam in webcams:
                camera = Camera(
                    name=webcam['name'],
                    source=webcam['source'],
                    camera_type=webcam['camera_type'],
                    status='active',
                    is_active=True
                )
                session.add(camera)
            session.commit()

    async def load_camera_configs(self) -> list[CameraConfig]:
        with self.Session() as session:
            cameras = session.execute(
                select(Camera).filter_by(is_active=True)
            ).scalars().all()
            
            return [
                CameraConfig(
                    id=cam.id,
                    name=cam.name,
                    source=cam.source,
                    camera_type=cam.camera_type,
                    resolution_width=cam.resolution_width,
                    resolution_height=cam.resolution_height,
                    fps=cam.fps,
                    settings=cam.settings or {}
                ) for cam in cameras
            ]

    def close(self):
        self.engine.dispose()