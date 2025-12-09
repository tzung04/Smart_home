import asyncio
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.board import Board, BoardLog
from app.models.device import Device

logger = logging.getLogger(__name__)

class BackgroundTaskManager:
    def __init__(self, heartbeat_timeout: int = 300, check_interval: int = 30):
        """
        Quản lý các tác vụ chạy ngầm của hệ thống.
        
        :param heartbeat_timeout: Thời gian (giây). Nếu last_seen cũ hơn thời gian này -> Offline.
        :param check_interval: Chu kỳ (giây) hệ thống quét database một lần.
        """
        self.is_running = False
        self.heartbeat_timeout = heartbeat_timeout
        self.check_interval = check_interval
        self.task = None

    async def start(self):
        if self.is_running:
            return
        
        self.is_running = True

        self.task = asyncio.create_task(self._monitor_zombies_loop())
        logger.info(f"Background Task Manager started. (Timeout: {self.heartbeat_timeout}s, Interval: {self.check_interval}s)")

    async def stop(self):
        self.is_running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        logger.info("Background Task Manager stopped.")

    async def _monitor_zombies_loop(self):
        while self.is_running:
            try:
                await self._check_and_update_boards()
            except Exception as e:
                logger.error(f"Error in background task loop: {e}")
            
            await asyncio.sleep(self.check_interval)

    async def _check_and_update_boards(self):
        db: Session = SessionLocal()
        try:
            threshold_time = datetime.now(timezone.utc) - timedelta(seconds=self.heartbeat_timeout)
            
            zombie_boards = db.query(Board).filter(
                Board.is_online == True,
                Board.last_seen < threshold_time
            ).all()

            if zombie_boards:
                
                count = 0
                for board in zombie_boards:
                     # Mark board offline
                    board.is_online = False
                    board.last_disconnect = datetime.now(timezone.utc)
                    
                    # Mark all devices offline
                    devices = db.query(Device).filter(Device.board_id == board.id).all()
                    for device in devices:
                        device.is_online = False
                    
                    log = BoardLog(
                        board_id=board.id,
                        event="disconnected",
                        details="Zoombie detected!"
                    )
                    db.add(log)
                    count += 1
                    logger.warning(f"Zombie Board detected: ID {board.id} (MAC: {board.mac_address}) -> Set OFFLINE")
                
                db.commit()
                if count > 0:
                    logger.info(f"Đã dọn dẹp {count} board bị mất kết nối.")
        
        except Exception as e:
            logger.error(f"Database Error during zombie check: {e}")
            db.rollback()
        finally:
            db.close()


background_task_manager = BackgroundTaskManager()