from fastapi import APIRouter
from app.api import stock_pool, holding, dashboard, review_note, sync, settings, kline, strategy, import_api, report_api, intraday, assistant, screener

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(stock_pool.router, prefix="/pool", tags=["Stock Pool"])
api_router.include_router(holding.router, prefix="/holding", tags=["Holding"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
api_router.include_router(review_note.router, prefix="/review", tags=["Review Notes"])
api_router.include_router(sync.router, prefix="/sync", tags=["Data Sync"])
api_router.include_router(settings.router, prefix="/settings", tags=["Settings"])
api_router.include_router(kline.router, prefix="/kline", tags=["KLine"])
api_router.include_router(strategy.router, prefix="/strategy", tags=["Strategy"])
api_router.include_router(import_api.router, prefix="/import", tags=["Import"])
api_router.include_router(report_api.router, prefix="/reports", tags=["Reports"])
api_router.include_router(intraday.router, prefix="/intraday", tags=["Intraday"])
api_router.include_router(assistant.router, prefix="/assistant", tags=["AI Assistant"])
api_router.include_router(screener.router, prefix="/screener", tags=["Screener"])
