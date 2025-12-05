from fastapi import WebSocket
import logging
import json
import time

# 配置日志
logger = logging.getLogger(__name__)

class WebSocketManager:
    def __init__(self):
        # 存储WebSocket连接
        # 结构：{client_id: websocket} - 客户端连接
        self.client_connections = {}
        # 结构：{device_id: websocket} - 设备视频连接
        self.video_connections = {}
        # 存储设备订阅关系
        # 结构：{device_id: [client_websocket1, client_websocket2, ...]}
        self.subscriptions = {}
    
    async def connect(self, websocket: WebSocket, client_id: str, connection_type: str):
        # 连接已经在处理函数中接受，这里只需要管理连接状态
        if connection_type == "video":
            # 设备视频流连接
            self.video_connections[client_id] = websocket
            logger.info(f"Video connection established for device {client_id}")
        else:
            # 客户端连接
            self.client_connections[client_id] = websocket
            logger.info(f"Client connection established for client {client_id}")
    
    async def subscribe(self, client_id: str, device_id: str):
        """客户端订阅设备"""
        if device_id not in self.subscriptions:
            self.subscriptions[device_id] = []
        
        websocket = self.client_connections.get(client_id)
        if websocket and websocket not in self.subscriptions[device_id]:
            self.subscriptions[device_id].append(websocket)
            logger.info(f"Client {client_id} subscribed to device {device_id}")
    
    async def unsubscribe(self, client_id: str, device_id: str):
        """客户端取消订阅设备"""
        if device_id in self.subscriptions:
            websocket = self.client_connections.get(client_id)
            if websocket and websocket in self.subscriptions[device_id]:
                self.subscriptions[device_id].remove(websocket)
                logger.info(f"Client {client_id} unsubscribed from device {device_id}")
                # 如果没有订阅者，清理订阅列表
                if not self.subscriptions[device_id]:
                    del self.subscriptions[device_id]
    
    async def disconnect(self, websocket: WebSocket, client_id: str):
        # 检查是否是视频连接
        if client_id in self.video_connections and self.video_connections[client_id] == websocket:
            del self.video_connections[client_id]
            logger.info(f"Video connection disconnected for device {client_id}")
            # 更新设备状态为离线
            from .device_manager import device_manager
            device_manager.set_device_offline(client_id)
        
        # 检查是否是客户端连接
        if client_id in self.client_connections and self.client_connections[client_id] == websocket:
            # 从所有订阅列表中移除该客户端
            for device_id in list(self.subscriptions.keys()):
                if websocket in self.subscriptions[device_id]:
                    self.subscriptions[device_id].remove(websocket)
                    # 如果没有订阅者，清理订阅列表
                    if not self.subscriptions[device_id]:
                        del self.subscriptions[device_id]
            
            del self.client_connections[client_id]
            logger.info(f"Client connection disconnected for client {client_id}")
    
    async def broadcast_video(self, client_id: str, data: bytes):
        # 将视频流转发给所有订阅该设备的客户端
        if client_id in self.subscriptions:
            # 复制订阅列表，避免并发修改问题
            clients = self.subscriptions[client_id].copy()
            for websocket in clients:
                # 使用asyncio.create_task将视频发送任务放入后台执行
                import asyncio
                asyncio.create_task(self.send_video_frame(websocket, client_id, data))
    
    async def send_video_frame(self, websocket: WebSocket, client_id: str, data: bytes):
        """在后台发送单个视频帧，符合协议规范"""
        try:
            # 直接发送原始视频帧数据，包含时间戳和JPEG数据
            await websocket.send_bytes(data)
        except Exception as e:
            logger.error(f"Error sending video frame to client: {e}")
            # 处理断开连接
            try:
                # 查找并断开对应的客户端连接
                for client_id, ws in self.client_connections.items():
                    if ws == websocket:
                        await self.disconnect(websocket, client_id)
                        break
            except Exception:
                # 忽略断开连接时的异常
                pass
    
    async def broadcast_device_update(self, client_id: str, data: dict):
        # 广播设备状态更新给所有订阅该设备的客户端
        message = {
            "type": "device_status",
            "timestamp": time.time(),
            "data": {
                "client_id": client_id,
                "status": "online",
                **data
            }
        }
        
        if client_id in self.subscriptions:
            for websocket in self.subscriptions[client_id]:
                try:
                    await websocket.send_text(json.dumps(message))
                except Exception as e:
                    logger.error(f"Error broadcasting device update: {e}")
                    # 查找并断开对应的客户端连接
                    try:
                        for client_id, ws in self.client_connections.items():
                            if ws == websocket:
                                await self.disconnect(websocket, client_id)
                                break
                    except Exception:
                        # 忽略断开连接时的异常
                        pass
    
    async def broadcast_message(self, client_id: str, message: dict):
        # 广播消息给所有订阅该设备的客户端
        if client_id in self.subscriptions:
            for websocket in self.subscriptions[client_id]:
                try:
                    await websocket.send_text(json.dumps(message))
                except Exception as e:
                    logger.error(f"Error broadcasting message: {e}")
                    # 查找并断开对应的客户端连接
                    try:
                        for client_id, ws in self.client_connections.items():
                            if ws == websocket:
                                await self.disconnect(websocket, client_id)
                                break
                    except Exception:
                        # 忽略断开连接时的异常
                        pass
    
    async def broadcast_event(self, client_id: str, data: dict):
        # 广播事件警报给所有订阅该设备的客户端
        message = {
            "type": "event",
            "timestamp": time.time(),
            "data": {
                "client_id": client_id,
                **data
            }
        }
        
        await self.broadcast_message(client_id, message)
    
    async def broadcast_command_result(self, client_id: str, data: dict):
        # 广播指令执行结果给所有订阅该设备的客户端
        message = {
            "type": "command_result",
            "timestamp": time.time(),
            "data": {
                "client_id": client_id,
                **data
            }
        }
        
        await self.broadcast_message(client_id, message)
    
    async def handle_client_message(self, websocket_client_id: str, message: str):
        try:
            # 解析客户端消息
            data = json.loads(message)
            logger.info(f"Received client message: {data}")
            
            # 根据消息类型处理
            if data["type"] == "command":
                # 客户端发送控制命令（包装格式）
                # 从命令中提取设备ID，默认为rpi3_01
                device_id = data.get("device_id", "rpi3_01")
                await self.handle_command(device_id, data["command"])
            elif data["type"] in ["control", "set_mode"]:
                # 客户端直接发送的命令（前端直接发送格式）
                # 从命令中提取设备ID，默认为rpi3_01
                device_id = data.get("device_id", "rpi3_01")
                await self.handle_command(device_id, data)
            elif data["type"] == "subscribe":
                # 客户端订阅设备
                device_id = data.get("device_id", "rpi3_01")
                await self.handle_subscribe(websocket_client_id, device_id)
            elif data["type"] == "unsubscribe":
                # 客户端取消订阅设备
                device_id = data.get("device_id", "rpi3_01")
                await self.handle_unsubscribe(websocket_client_id, device_id)
            elif data["type"] == "ping":
                # 处理心跳包
                websocket = self.client_connections.get(websocket_client_id)
                if websocket:
                    await websocket.send_text(json.dumps({"type": "pong", "timestamp": time.time()}))
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode client message: {e}")
            # 客户端消息必须是JSON格式，记录错误但不断开连接
        except Exception as e:
            logger.error(f"Error handling client message: {e}")
    
    async def handle_command(self, device_id: str, command: dict):
        logger.info(f"Received command for device {device_id}: {command}")
        # 发送命令到MQTT客户端
        from .mqtt import mqtt_client
        result = mqtt_client.send_command(device_id, command)
        
        logger.info(f"Command sent to MQTT broker for device {device_id}, success: {result}")
        
        # 发送命令结果回所有连接的客户端
        response = {
            "type": "command_result",
            "success": result,
            "message": "Command sent" if result else "Failed to send command"
        }
        
        # 遍历所有客户端连接，发送命令结果
        for client_id, websocket in self.client_connections.items():
            try:
                await websocket.send_text(json.dumps(response))
                logger.info(f"Command result sent to client {client_id}")
            except Exception as e:
                logger.error(f"Error sending command result to client {client_id}: {e}")
                await self.disconnect(websocket, client_id)
    
    async def handle_subscribe(self, client_id: str, device_id: str):
        # 实现设备订阅逻辑
        await self.subscribe(client_id, device_id)
    
    async def handle_unsubscribe(self, client_id: str, device_id: str):
        # 实现设备取消订阅逻辑
        await self.unsubscribe(client_id, device_id)
    
    async def initialize(self):
        # 初始化WebSocket管理器
        logger.info("WebSocket manager initialized")
    
    async def close(self):
        # 关闭所有视频连接
        for device_id, websocket in self.video_connections.items():
            try:
                await websocket.close()
            except Exception as e:
                logger.error(f"Error closing video connection for device {device_id}: {e}")
        
        # 关闭所有客户端连接
        for client_id, websocket in self.client_connections.items():
            try:
                await websocket.close()
            except Exception as e:
                logger.error(f"Error closing client connection for client {client_id}: {e}")
        
        # 清空连接和订阅列表
        self.video_connections.clear()
        self.client_connections.clear()
        self.subscriptions.clear()
        logger.info("WebSocket manager closed")


# 创建WebSocket管理器实例
websocket_manager = WebSocketManager()
