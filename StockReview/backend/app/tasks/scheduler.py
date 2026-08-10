from apscheduler.schedulers.background import BackgroundScheduler
from app.database import SessionLocal
from app.services.price_sync import sync_stock_prices
from app.config import get_settings


def scheduled_sync():
    db = SessionLocal()
    try:
        result = sync_stock_prices(db)
        print(f"Scheduled sync completed: {result}")
    except Exception as e:
        print(f"Scheduled sync error: {e}")
    finally:
        db.close()


def scheduled_report():
    """每日复盘日报自动生成（收盘同步后）。"""
    from app.services.review_engine import generate_and_save
    db = SessionLocal()
    try:
        result = generate_and_save(db)
        print(f"[report] 日报已生成: {result['report']['report_date']}")
    except Exception as e:
        print(f"[report] 日报生成失败: {e}")
    finally:
        db.close()


def scheduled_intraday_node(node_label: str):
    """盘中 5 节点自动快照（09:45/10:30/13:30/14:30/14:55）。"""
    from app.services import intraday_service
    db = SessionLocal()
    try:
        result = intraday_service.capture_node(db, node_label)
        print(f"[intraday] 节点 {node_label} 快照: {result.get('mode', '')}")
    except intraday_service.IntradayError as e:
        print(f"[intraday] 节点 {node_label} 跳过: {e}")
    except Exception as e:
        print(f"[intraday] 节点 {node_label} 失败: {e}")
    finally:
        db.close()


def scheduled_screening():
    """14:00 策略自动筛选（S1 涨停隔夜）。"""
    from app.services import screener
    db = SessionLocal()
    try:
        results = screener.run_scheduled(db, "14:00")
        for r in results:
            if "error" in r:
                print(f"[screener] {r['strategy_name']} 失败: {r['error']}")
            else:
                print(f"[screener] {r['strategy_name']} 候选 {r['candidates']} 只（扫描 {r['total_scanned']}）")
    except Exception as e:
        print(f"[screener] 筛选任务失败: {e}")
    finally:
        db.close()


def start_scheduler():
    settings = get_settings()
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        scheduled_sync,
        "cron",
        hour=settings.sync_hour,
        minute=settings.sync_minute,
        day_of_week="mon-fri",
        id="daily_price_sync",
    )
    scheduler.add_job(
        scheduled_report,
        "cron",
        hour=settings.sync_hour,
        minute=settings.sync_minute + 5,
        day_of_week="mon-fri",
        id="daily_report",
    )
    # 盘中 5 节点自动快照
    for label, hour, minute in [("09:45", 9, 45), ("10:30", 10, 30),
                                ("13:30", 13, 30), ("14:30", 14, 30), ("14:55", 14, 55)]:
        scheduler.add_job(
            scheduled_intraday_node,
            "cron",
            hour=hour,
            minute=minute,
            day_of_week="mon-fri",
            args=[label],
            id=f"intraday_{label.replace(':', '')}",
            misfire_grace_time=300,
        )
    # 14:00 策略自动筛选（S1 涨停隔夜）
    scheduler.add_job(
        scheduled_screening,
        "cron",
        hour=14,
        minute=0,
        day_of_week="mon-fri",
        id="screening_1400",
        misfire_grace_time=600,
    )
    scheduler.start()
    return scheduler
