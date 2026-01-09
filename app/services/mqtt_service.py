"""
MQTT Service - Complete Implementation
Xử lý business logic cho MQTT messages và board/device operations
"""
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List
from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.board import Board, BoardLog
from app.models.device import Device, DeviceLog
from app.models.home import Home, HomeMembership
from app.utils.mqtt_client import mqtt_client
import secrets

logger = logging.getLogger(__name__)


class MQTTService:
    """Service xử lý MQTT messages và business logic"""
    
    def __init__(self):
        self.startup_time = datetime.now(timezone.utc)
    
    def initialize(self):
        """Khởi tạo handlers và subscriptions"""
        logger.info("Initializing MQTT Service Handlers...")
        
        # System topics
        mqtt_client.register_handler("/system/pairing/request", self.handle_pairing_request)
        mqtt_client.register_handler("/system/+/status", self.handle_board_status)
        mqtt_client.register_handler("/system/+/lwt", self.handle_board_lwt)
        
        # Device topics
        mqtt_client.register_handler("/devices/+/+/status", self.handle_device_status)
        # mqtt_client.register_handler("/devices/+/+/data", self.handle_device_data) 
        mqtt_client.register_handler("/user/+/motion/config", self.handle_user_motion_config)
        
        logger.info("MQTT Service initialized")

    def get_db(self) -> Session:
        return SessionLocal()
    
    # ========================================================================
    # PAIRING HANDLERS
    # ========================================================================
    
    def handle_pairing_request(self, topic: str, payload: Dict):
        """
        Xử lý pairing request từ ESP32
        
        Topic: /system/pairing/request
        Payload: {
            "mac": "AA:BB:CC:DD:EE:FF",
            "board_type": "ESP32-4CH",
            "firmware_version": "1.0.0",
            "ip": "192.168.1.100"
        }
        """
        db = None
        try:
            db = self.get_db()
            
            mac_address = payload.get("mac")
            board_type = payload.get("board_type")
            firmware_version = payload.get("firmware_version")
            ip_address = payload.get("ip")
            
            if not all([mac_address, board_type, firmware_version, ip_address]):
                logger.error("Invalid pairing request: missing required fields")
                return
            
            logger.info(f"Pairing request from {mac_address} ({board_type})")
            
            # Check if board exists
            existing_board = db.query(Board).filter(
                Board.mac_address == mac_address
            ).first()
            
            if existing_board:
                if existing_board.is_paired:
                    logger.warning(
                        f"Board {mac_address} already paired to home {existing_board.home_id}"
                    )
                    self._send_pairing_response(
                        mac_address,
                        status="already_paired",
                        message="Board is already paired"
                    )
                    return
                
                # Update existing unpaired board
                existing_board.ip_address = ip_address
                existing_board.firmware_version = firmware_version
                existing_board.is_online = True
                existing_board.last_connect = datetime.now(timezone.utc)
                existing_board.last_seen = datetime.now(timezone.utc)
                
                self._create_board_log(
                    db,
                    existing_board.id,
                    "pairing_retry",
                    f"Board re-entered pairing mode. IP: {ip_address}"
                )
                
                db.commit()
                logger.info(f"Updated existing board {existing_board.id}")
                
                self._send_pairing_response(
                    mac_address,
                    status="waiting",
                    message="Board is in pairing mode"
                )
                return
            
            # Create new board
            board = Board(
                mac_address=mac_address,
                board_type=board_type,
                firmware_version=firmware_version,
                ip_address=ip_address,
                mqtt_lwt_topic=f"/system/{mac_address}/lwt",
                pairing_token=secrets.token_hex(3).upper(),
                is_paired=False,
                is_online=True,
                last_connect=datetime.now(timezone.utc),
                last_seen=datetime.now(timezone.utc),
                name=f"{board_type}"
            )
            
            db.add(board)
            db.commit()
            db.refresh(board)
            
            self._create_board_log(
                db,
                board.id,
                "pairing_request",
                f"Board entered pairing mode. IP: {ip_address}, FW: {firmware_version}"
            )
            
            db.commit()
            
            logger.info(f"Created new board {board.id} - {mac_address}")
            
            # Send response to ESP32
            self._send_pairing_response(
                mac_address,
                status="waiting",
                message="Board registered. Waiting for user to claim.",
                board_id=board.id
            )
            
            # Subscribe to board-specific topics
            mqtt_client.subscribe(f"/system/{mac_address}/status")
            mqtt_client.subscribe(f"/system/{mac_address}/lwt")
            
        except Exception as e:
            logger.error(f"Error handling pairing request: {e}", exc_info=True)
            if db:
                db.rollback()
        finally:
            if db:
                db.close()
    
    def send_pairing_confirmation(
        self,
        mac_address: str,
        board_id: int,
        home_id: int,
        devices: List[Dict]
    ):
        """
        Gửi xác nhận pairing thành công đến ESP32
        
        Args:
            mac_address: Board MAC
            board_id: Board ID
            home_id: Home ID
            devices: List of devices created
        """
        topic = f"/system/{mac_address}/pairing/response"
        payload = {
            "status": "paired",
            "board_id": board_id,
            "home_id": home_id,
            "devices": devices,
            "timestamp": int(datetime.now(timezone.utc).timestamp())
        }
        
        success = mqtt_client.publish(topic, payload, qos=1, retain=False)
        if success:
            logger.info(f"Sent pairing confirmation to {mac_address}")
        else:
            logger.error(f"Failed to send pairing confirmation to {mac_address}")
    
    def _send_pairing_response(
        self,
        mac_address: str,
        status: str,
        message: str,
        board_id: int = None
    ):
        """Gửi pairing response đến ESP32"""
        topic = f"/system/{mac_address}/pairing/response"
        payload = {
            "status": status,
            "message": message,
            "timestamp": int(datetime.now(timezone.utc).timestamp())
        }
        
        if board_id:
            payload["board_id"] = board_id
        
        mqtt_client.publish(topic, payload, qos=1)
    
    # ========================================================================
    # BOARD STATUS HANDLERS
    # ========================================================================
    
    def handle_board_status(self, topic: str, payload: Dict):
        """
        Xử lý board status update (heartbeat)
        
        Topic: /system/{mac}/status
        Payload: {
            "uptime": 12345,
            "free_heap": 50000,
            "rssi": -65,
            "ip": "192.168.1.100"
        }
        """
        db = None
        try:
            # Extract MAC from topic: /system/{mac}/status
            mac_address = topic.split('/')[2]
            
            db = self.get_db()
            board = db.query(Board).filter(Board.mac_address == mac_address).first()
            
            if not board:
                logger.warning(f"Board {mac_address} not found in database")
                return
            
            # Update board status
            current_time = datetime.now(timezone.utc)
            board.is_online = True
            board.last_seen = current_time
            
            if payload.get("ip"):
                board.ip_address = payload["ip"]

            devices = db.query(Device).filter(Device.board_id == board.id).all()
            for device in devices:
                device.is_online = True
                device.last_seen = current_time
            
            db.commit()
            logger.debug(f"Board {mac_address} status updated (heartbeat)")
            
        except Exception as e:
            logger.error(f"Error handling board status: {e}")
        finally:
            if db:
                db.close()
    
    def handle_board_lwt(self, topic: str, payload: Any):
        """
        Xử lý board Last Will and Testament (offline notification)
        
        Topic: /system/{mac}/lwt
        Payload: "offline" or {"status": "offline"}
        """
        db = None
        try:
            # Extract MAC from topic
            mac_address = topic.split('/')[2]

            # Parse timestamp từ payload
            lwt_timestamp = None
            try:
                if isinstance(payload, dict):
                    lwt_timestamp = payload.get('timestamp')
                elif isinstance(payload, str):
                    data = json.loads(payload)
                    lwt_timestamp = data.get('timestamp')
            except:
                pass
            
            # Nếu có timestamp, check xem LWT có cũ không
            if lwt_timestamp:
                lwt_time = datetime.fromtimestamp(lwt_timestamp, tz=timezone.utc)
                lwt_age = datetime.now(timezone.utc) - lwt_time
                print(lwt_time)
                print(lwt_age)
                print(lwt_timestamp)
                # Ignore LWT cũ hơn 5 phút
                if lwt_age.total_seconds() > 300:
                    logger.info(f"Ignoring old LWT from {mac_address} (age: {lwt_age.total_seconds():.0f}s)")
                    return
            
            # Ignore LWT trong 10 giây đầu sau khi backend khởi động
            time_since_startup = datetime.now(timezone.utc) - self.startup_time
            if time_since_startup.total_seconds() < 10:
                logger.info(f"Ignoring LWT from {mac_address} during startup")
                return
            
            db = self.get_db()
            board = db.query(Board).filter(Board.mac_address == mac_address).first()
            
            if not board:
                logger.warning(f"Board {mac_address} not found for LWT")
                return
            
            # Mark board offline
            board.is_online = False
            board.last_disconnect = datetime.now(timezone.utc)
            
            # Mark all devices offline
            devices = db.query(Device).filter(Device.board_id == board.id).all()
            for device in devices:
                device.is_online = False
            
            self._create_board_log(
                db,
                board.id,
                "disconnected",
                "Board went offline (LWT)"
            )
            
            db.commit()
            logger.warning(f"Board {mac_address} went offline")
            
        except Exception as e:
            logger.error(f"Error handling board LWT: {e}")
        finally:
            if db:
                db.close()


    def handle_user_motion_config(self, topic: str, payload: Dict):
        db = None
        try:
            parts = topic.split('/')
            user_id = int(parts[2])
            
            db = self.get_db()
            
            boards = db.query(Board).join(Home).outerjoin(HomeMembership).filter(
                or_(
                    Home.owner_id == user_id,           # Trường hợp là Chủ nhà
                    HomeMembership.user_id == user_id   # Trường hợp là Thành viên
                )
            ).distinct().all()
            
            if not boards:
                logger.warning(f"No boards found for user {user_id}")
                return

            forward_payload = {
                "enabled": payload.get("enabled", False),
                "timeout": payload.get("timeout", 300)
            }

            sent_count = 0
            for board in boards:
                # Topic cho board: /devices/{mac}/motion/config
                target_topic = f"/devices/{board.mac_address}/motion/config"
                
                success = mqtt_client.publish(target_topic, forward_payload, qos=1)
                if success:
                    sent_count += 1
                    self._create_board_log(
                        db, 
                        board.id, 
                        "motion_config_sent", 
                        f"Motion config updated: {forward_payload['enabled']}"
                    )
            
            db.commit()
            logger.info(f"Forwarded motion config to {sent_count} boards for user {user_id}")

        except Exception as e:
            logger.error(f"Error handling user motion config: {e}", exc_info=True)
            if db:
                db.rollback()
        finally:
            if db:
                db.close()
    
    # ========================================================================
    # DEVICE HANDLERS
    # ========================================================================
    
    def handle_device_status(self, topic: str, payload: Dict):
        """
        Xử lý device status update (feedback từ ESP32)
        
        Topic: /devices/{mac}/{relay_index}/status
        Payload: {
            "state": "on",
            "timeout": 300,
            "timestamp": 1234567890
        }
        """
        db = None
        try:
            # Parse topic: /devices/{mac}/{relay_index}/status
            parts = topic.split('/')
            mac_address = parts[2]
            relay_index = int(parts[3])
            
            db = self.get_db()
            
            # Find board
            board = db.query(Board).filter(Board.mac_address == mac_address).first()
            if not board:
                logger.warning(f"Board {mac_address} not found")
                return
            
            # Find device (relay)
            device = db.query(Device).filter(
                Device.board_id == board.id,
                Device.capability_index == relay_index
            ).first()
            
            if not device:
                logger.warning(
                    f"Relay {relay_index} not found on board {mac_address}"
                )
                return
            
            # Save previous status
            previous_status = device.status.copy() if device.status else {}
            
            # Update device status
            new_status = {
                "state": payload.get("state"),
                "timeout": payload.get("timeout"),
                "timestamp": payload.get("timestamp", int(datetime.now(timezone.utc).timestamp()))
            }
            
            device.status = new_status
            device.is_online = True
            device.last_seen = datetime.now(timezone.utc)
            
            # Create log
            self._create_device_log(
                db,
                device.id,
                f"status_update: {new_status['state']}",
                previous_status,
                new_status
            )
            
            db.commit()
            logger.info(f"Device {device.name} status updated: {new_status['state']}")
            
        except Exception as e:
            logger.error(f"Error handling device status: {e}", exc_info=True)
        finally:
            if db:
                db.close()
    
    # ========================================================================
    # CONTROL METHODS (Backend → ESP32)
    # ========================================================================
    
    def send_device_command(
        self,
        mac_address: str,
        relay_index: int,
        command: str,
        value: Any
    ) -> bool:
        """
        Gửi lệnh điều khiển relay
        
        Args:
            mac_address: Board MAC
            relay_index: Relay index
            command: "turn_on" | "turn_off" | "set_timeout"
            value: Command value (seconds for set_timeout, None for turn_on/turn_off)
        
        Returns:
            True if sent successfully
        """
        topic = f"/devices/{mac_address}/{relay_index}/control"
        payload = {
            "command": command,
            "value": value,
            "timestamp": int(datetime.now(timezone.utc).timestamp())
        }
        
        success = mqtt_client.publish(topic, payload, qos=1)
        
        if success:
            logger.info(f"Sent command to {mac_address}/{relay_index}: {command}={value}")
        else:
            logger.error(f"Failed to send command to {mac_address}/{relay_index}")
        
        return success
    
    def send_board_restart(self, mac_address: str) -> bool:
        """
        Gửi lệnh restart board
        
        Args:
            mac_address: Board MAC
        
        Returns:
            True if sent successfully
        """
        topic = f"/system/{mac_address}/command"
        payload = {
            "command": "restart",
            "params": {},
            "timestamp": int(datetime.now(timezone.utc).timestamp())
        }
        
        success = mqtt_client.publish(topic, payload, qos=1)
        
        if success:
            logger.info(f"Sent restart command to {mac_address}")
        else:
            logger.error(f"Failed to send restart to {mac_address}")
        
        return success
    
    def send_board_command(
        self,
        mac_address: str,
        command: str,
        params: Dict = None
    ) -> bool:
        """
        Gửi board-level command
        
        Args:
            mac_address: Board MAC
            command: Command name
            params: Additional parameters
        
        Returns:
            True if sent successfully
        """
        topic = f"/system/{mac_address}/command"
        payload = {
            "command": command,
            "params": params or {},
            "timestamp": int(datetime.now(timezone.utc).timestamp())
        }
        
        success = mqtt_client.publish(topic, payload, qos=1)
        
        if success:
            logger.info(f"Sent board command to {mac_address}: {command}")
        else:
            logger.error(f"Failed to send board command to {mac_address}")
        
        return success
    
    def send_ota_update(
        self,
        mac_address: str,
        firmware_url: str,
        firmware_version: str
    ) -> bool:
        """
        Gửi lệnh OTA update
        
        Args:
            mac_address: Board MAC
            firmware_url: URL to download firmware
            firmware_version: New firmware version
        
        Returns:
            True if sent successfully
        """
        return self.send_board_command(
            mac_address,
            "ota_update",
            {
                "url": firmware_url,
                "version": firmware_version
            }
        )
    
    # ========================================================================
    # HELPER METHODS
    # ========================================================================
    
    def _create_board_log(
        self,
        db: Session,
        board_id: int,
        event: str,
        details: str
    ):
        """Tạo board log"""
        log = BoardLog(
            board_id=board_id,
            event=event,
            details=details
        )
        db.add(log)
    
    def _create_device_log(
        self,
        db: Session,
        device_id: int,
        action: str,
        previous_status: Optional[Dict],
        new_status: Dict
    ):
        """Tạo device log"""
        log = DeviceLog(
            device_id=device_id,
            action=action,
            previous_status=previous_status,
            new_status=new_status
        )
        db.add(log)
    
    def get_mqtt_stats(self) -> Dict:
        """Lấy MQTT statistics"""
        return mqtt_client.get_stats()
    
    # ========================================================================
    # DEVICE MANAGEMENT
    # ========================================================================
    
    def subscribe_device_topics(self, mac_address: str, device_count: int):
        """
        Subscribe device control topics sau khi pair board
        
        Args:
            mac_address: Board MAC
            device_count: Số lượng devices (relays)
        """
        for i in range(device_count):
            topic = f"/devices/{mac_address}/{i}/control"
            mqtt_client.subscribe(topic)
        
        logger.info(f"Subscribed to {device_count} device control topics for {mac_address}")
    
    def unsubscribe_device_topics(self, mac_address: str, device_count: int):
        """
        Unsubscribe device topics khi unpair board
        
        Args:
            mac_address: Board MAC
            device_count: Số lượng devices
        """
        for i in range(device_count):
            topic = f"/devices/{mac_address}/{i}/control"
            mqtt_client.unsubscribe(topic)
        
        logger.info(f"Unsubscribed from device topics for {mac_address}")
    

# Singleton instance
mqtt_service = MQTTService()