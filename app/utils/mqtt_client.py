import paho.mqtt.client as mqtt
import json
import logging
from typing import Callable, Any
from app.config import settings

logger = logging.getLogger(__name__)

class MQTTClient:
    def __init__(self):
        self.client = mqtt.Client(client_id=settings.MQTT_CLIENT_ID)
        if settings.MQTT_USERNAME and settings.MQTT_PASSWORD:
            self.client.username_pw_set(settings.MQTT_USERNAME, settings.MQTT_PASSWORD)
            
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message_default 
        
        self.is_connected = False

    def connect(self):
        """Connect to MQTT broker"""
        try:
            logger.info(f"Connecting to MQTT broker at {settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}")
            self.client.connect(settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT, 60)
            self.client.loop_start() 
        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")

    def disconnect(self):
        """Disconnect from MQTT broker"""
        self.client.loop_stop()
        self.client.disconnect()
        logger.info("Disconnected from MQTT broker")

    def register_handler(self, topic_pattern: str, handler: Callable[[str, Any], None]):
        """
        Đăng ký một handler cho một topic pattern cụ thể.
        Sử dụng tính năng message_callback_add của Paho MQTT.
        """
      
        def callback_wrapper(client, userdata, msg):
            try:
                topic = msg.topic
                payload_str = msg.payload.decode('utf-8')
                logger.debug(f"MQTT RX [{topic}]: {payload_str}")
                
                try:
                    payload = json.loads(payload_str)
                except json.JSONDecodeError:
                    payload = payload_str
                
                # Gọi hàm xử lý logic
                handler(topic, payload)
            except Exception as e:
                logger.error(f"Error in handler for {topic}: {e}", exc_info=True)

        self.client.message_callback_add(topic_pattern, callback_wrapper)
        self.client.subscribe(topic_pattern)
        logger.info(f"Registered handler & Subscribed to: {topic_pattern}")

    def publish(self, topic: str, payload: Any, qos: int = 1, retain: bool = False) -> bool:
        """Publish message to MQTT broker"""
        try:
            payload_str = json.dumps(payload) if isinstance(payload, (dict, list)) else str(payload)
            result = self.client.publish(topic, payload_str, qos=qos, retain=retain)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                # logger.debug(f"Published to {topic}") 
                return True
            else:
                logger.error(f"Failed to publish to {topic}. Return code: {result.rc}")
                return False
        except Exception as e:
            logger.error(f"Error publishing MQTT message: {e}")
            return False

    def subscribe(self, topic: str):
        self.client.subscribe(topic)

    def unsubscribe(self, topic: str):
        self.client.unsubscribe(topic)

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.is_connected = True
            logger.info("Connected to MQTT broker successfully")
        else:
            logger.error(f"Failed to connect to MQTT broker. Return code: {rc}")

    def _on_disconnect(self, client, userdata, rc):
        self.is_connected = False
        logger.warning(f"Disconnected from MQTT broker. RC: {rc}")

    def _on_message_default(self, client, userdata, msg):
        """Handler mặc định cho tin nhắn không được đăng ký"""
        logger.warning(f"Received unhandled message on {msg.topic}")

    def get_stats(self):
        return {"connected": self.is_connected}

# Khởi tạo instance duy nhất
mqtt_client = MQTTClient()