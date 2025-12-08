from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.config import settings
from app.database import Base, engine
from app.api import api_router
from app.utils.mqtt_client import mqtt_client
from app.services import mqtt_service, background_task_manager

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    print("Starting Smart Home Backend...")
    # Base.metadata.create_all(bind=engine)
    # print("Database tables created")

    # Khởi động MQTT
    try:
        mqtt_client.connect()
        mqtt_service.initialize() # Đăng ký các handler
        print("MQTT Service started")
    except Exception as e:
        print(f"Failed to start MQTT: {e}")
    
    # Chay background task
    # await background_task_manager.start()
    # print("Background Task started")

    print("Backend started successfully")
    
    yield
    
    # Shutdown
    print("Shutting down...")

    mqtt_client.disconnect()
    print("MQTT disconnected")

    # await background_task_manager.stop()
    # print("Background Tasks finnished")

    print("Shutdown complete")

app = FastAPI(
    title="Smart Home API",
    description="Backend cho hệ thống nhà thông minh",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")

@app.get("/")
def root():
    return {
        "message": "Smart Home API",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/health")
def health():
    return {"status": "healthy", "mqtt": mqtt_client.get_stats()}

