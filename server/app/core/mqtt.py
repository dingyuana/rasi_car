import paho.mqtt.client as mqtt
import json
import logging
import time

# 配置日志
logger = logging.getLogger(__name__)

# 导入配置
from config.config import settings

class MQTTClient:
    def __init__(self):
        self.client = mqtt.Client()
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        
        # MQTT 服务器配置
        self.broker_host = settings.MQTT_BROKER_HOST
        self.broker_port = settings.MQTT_BROKER_PORT
        self.keepalive = settings.MQTT_KEEPALIVE
        self.qos = settings.MQTT_QOS
        
        # 设置MQTT用户名和密码（如果配置了）
        if settings.MQTT_USERNAME and settings.MQTT_PASSWORD:
            self.client.username_pw_set(settings.MQTT_USERNAME, settings.MQTT_PASSWORD)
        
        self.connected = False
        self.subscribed_topics = set()
        
        # 导入设备管理器
        from .device_manager import device_manager
        self.device_manager = device_manager
    
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logger.info(f"Connected to MQTT broker at {self.broker_host}:{self.broker_port}")
            self.connected = True
            # 订阅所有需要的主题
            self.subscribe_to_topics()
        else:
            logger.error(f"Failed to connect to MQTT broker with code {rc}")
    
    def on_disconnect(self, client, userdata, rc):
        logger.warning(f"Disconnected from MQTT broker with code {rc}")
        self.connected = False
    
    def on_message(self, client, userdata, msg):
        logger.debug(f"Received message on topic {msg.topic}: {msg.payload}")
        # 处理接收到的消息
        self.handle_message(msg.topic, msg.payload)
    
    def subscribe_to_topics(self):
        # 订阅设备遥测主题
        self.client.subscribe("devices/+/telemetry", qos=self.qos)
        self.subscribed_topics.add("devices/+/telemetry")
        logger.info("Subscribed to devices/+/telemetry")
        
        # 订阅设备事件主题
        self.client.subscribe("devices/+/event", qos=self.qos)
        self.subscribed_topics.add("devices/+/event")
        logger.info("Subscribed to devices/+/event")
        
        # 订阅设备指令响应主题
        self.client.subscribe("devices/+/response", qos=self.qos)
        self.subscribed_topics.add("devices/+/response")
        logger.info("Subscribed to devices/+/response")
    
    def handle_message(self, topic, payload):
        try:
            # 解析消息
            message = json.loads(payload.decode())
            
            # 从主题中提取设备ID
            client_id = topic.split("/")[1]
            
            # 根据主题处理不同类型的消息
            if "telemetry" in topic:
                self.handle_telemetry_message(client_id, message)
            elif "event" in topic:
                self.handle_event_message(client_id, message)
            elif "response" in topic:
                self.handle_response_message(client_id, message)
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode MQTT message: {e}")
        except Exception as e:
            logger.error(f"Error handling MQTT message: {e}")
    
    def handle_telemetry_message(self, client_id, message):
        logger.info(f"Received telemetry from {client_id}: {message}")
        # 更新设备状态
        self.device_manager.update_device_status(client_id, message)
        # 广播设备状态更新将在WebSocket管理器中异步处理
        # 这里只更新设备状态，WebSocket广播由设备管理器触发
    
    def handle_event_message(self, client_id, message):
        logger.info(f"Received event from {client_id}: {message}")
        # 处理设备事件
        # 更新设备事件状态
        self.device_manager.update_device_status(client_id, {"event": message})
        
        # 广播事件到WebSocket客户端将由device_manager.update_device_status处理
    
    def handle_response_message(self, client_id, message):
        logger.info(f"Received response from {client_id}: {message}")
        # 处理设备指令响应
        # 更新设备状态
        self.device_manager.update_device_status(client_id, {"response": message})
        
        # 广播指令响应到WebSocket客户端
        try:
            from .websocket_manager import websocket_manager
            import asyncio
            # 使用新的消息格式
            response_message = {
                "type": "command_result",
                "timestamp": time.time(),
                "data": {
                    "client_id": client_id,
                    **message
                }
            }
            # 使用asyncio.run_coroutine_threadsafe在后台线程中执行异步函数
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            asyncio.run_coroutine_threadsafe(
                websocket_manager.broadcast_message(client_id, response_message),
                loop
            )
        except Exception as e:
            logger.error(f"Failed to broadcast response: {e}")
    
    def publish(self, topic, message, qos=None):
        if not self.connected:
            logger.error("Cannot publish message: MQTT client not connected")
            return False
        
        qos = qos or self.qos
        try:
            result = self.client.publish(topic, json.dumps(message), qos=qos)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"Published message to {topic}: {message}")
                return True
            else:
                logger.error(f"Failed to publish message to {topic}: {result.rc}")
                return False
        except Exception as e:
            logger.error(f"Error publishing message to {topic}: {e}")
            return False
    
    def send_command(self, client_id, command):
        topic = f"devices/{client_id}/command"
        return self.publish(topic, command)
    
    def send_group_command(self, group_id, command):
        topic = f"devices/group/{group_id}/command"
        return self.publish(topic, command)
    
    def start(self):
        try:
            self.client.connect(self.broker_host, self.broker_port, self.keepalive)
            self.client.loop_start()
            logger.info("MQTT client loop started")
        except Exception as e:
            logger.error(f"Error starting MQTT client: {e}")
            # 添加重连逻辑
            logger.info("Attempting to reconnect to MQTT broker in 5 seconds...")
            time.sleep(5)
            self.start()
    
    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()
        logger.info("MQTT client stopped")


# 创建MQTT客户端实例
mqtt_client = MQTTClient()
