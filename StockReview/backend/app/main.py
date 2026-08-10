import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app import database
from app.database import Base
from app.api.router import api_router

settings = get_settings()

# 基于文件位置创建 data 目录，避免依赖启动工作目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(os.path.join(BASE_DIR, "data"), exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=database.engine)
    # 轻量列迁移（已有库补新列）+ 预设策略模板幂等落库
    from app.services.migrations import ensure_columns
    ensure_columns(database.engine)
    from app.database import SessionLocal
    from app.services.strategy import seed_presets
    db = SessionLocal()
    try:
        added = seed_presets(db)
        if added:
            print(f"[startup] 预设策略模板落库 {added} 条")
    finally:
        db.close()
    from app.tasks.scheduler import start_scheduler
    scheduler = start_scheduler()
    # inbox 对账单自动监听（失败不影响主服务）
    from app.services import watchdog_service
    watchdog_service.start_watchdog()
    yield
    watchdog_service.stop_watchdog()
    scheduler.shutdown()


app = FastAPI(title="StockReview", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
def health():
    return {"status": "ok"}
