from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn
import json
import logging
import time
import uuid

# 导入配置
from config.config import settings

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
# 设置特定模块的日志级别
logging.getLogger('app.core.mqtt').setLevel(logging.INFO)
logging.getLogger('app.core.device_manager').setLevel(logging.INFO)
logging.getLogger('app.core.websocket_manager').setLevel(logging.INFO)
logging.getLogger('uvicorn').setLevel(logging.WARNING)

# 创建FastAPI应用
app = FastAPI(title="IoT Edge Robot Server", version="1.0.0")

# 配置CORS中间件
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有来源，生产环境应该限制为特定域名
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有HTTP方法
    allow_headers=["*"],  # 允许所有HTTP头
)

# 挂载静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")

# 配置模板引擎
templates = Jinja2Templates(directory="templates")

# 导入MQTT客户端和WebSocket管理器
from app.core.mqtt import mqtt_client
from app.core.websocket_manager import websocket_manager
from app.core.device_manager import device_manager

# 首页路由
@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# WebSocket 路由 - 设备视频流上传
@app.websocket("/ws/video/{client_id}")
async def websocket_video_endpoint(websocket: WebSocket, client_id: str):
    try:
        # 直接接受WebSocket连接
        await websocket.accept()
        logger.info(f"Video WebSocket connection accepted for {client_id}")
        
        # 连接到WebSocket管理器
        await websocket_manager.connect(websocket, client_id, "video")
        
        while True:
            try:
                data = await websocket.receive_bytes()
                # 转发视频流到所有订阅该设备的客户端
                await websocket_manager.broadcast_video(client_id, data)
            except WebSocketDisconnect:
                logger.info(f"Video WebSocket disconnected for {client_id}")
                break
            except Exception as e:
                logger.error(f"WebSocket video error for client {client_id}: {e}")
                # 继续处理下一条消息，而不是断开连接
    except Exception as e:
        logger.error(f"WebSocket video connection error for client {client_id}: {e}")
    finally:
        await websocket_manager.disconnect(websocket, client_id)

# WebSocket 路由 - 客户端连接
@app.websocket("/ws/client/{client_id}")
async def websocket_client_endpoint(websocket: WebSocket, client_id: str):
    try:
        # 直接接受WebSocket连接
        await websocket.accept()
        logger.info(f"Client WebSocket connection accepted for {client_id}")
        
        # 连接到WebSocket管理器
        await websocket_manager.connect(websocket, client_id, "client")
        
        while True:
            try:
                # 只接收文本消息
                data = await websocket.receive_text()
                # 处理客户端消息
                await websocket_manager.handle_client_message(client_id, data)
            except WebSocketDisconnect:
                logger.info(f"Client WebSocket disconnected for {client_id}")
                break
            except Exception as e:
                logger.error(f"WebSocket message error for client {client_id}: {e}")
                # 继续处理下一条消息，而不是断开连接
    except Exception as e:
        logger.error(f"WebSocket connection error for client {client_id}: {e}")
    finally:
        await websocket_manager.disconnect(websocket, client_id)

# API路由 - 获取设备列表（版本控制）
@app.get("/api/v1/devices")
async def get_devices_v1():
    logger.info("API v1 Request: Get all devices")
    return {"devices": device_manager.get_all_devices()}

# API路由 - 获取设备详情
@app.get("/api/v1/devices/{client_id}")
async def get_device_details_v1(client_id: str):
    logger.info(f"API v1 Request: Get details for device {client_id}")
    device = device_manager.get_device_status(client_id)
    if "error" in device:
        return JSONResponse(
            status_code=404,
            content={
                "error_code": 404,
                "error_msg": device["error"],
                "timestamp": time.time(),
                "request_id": f"req_{uuid.uuid4()}"
            }
        )
    return device

# API路由 - 发送命令（版本控制）
@app.post("/api/v1/devices/{client_id}/command")
async def send_command_v1(client_id: str, command: dict):
    logger.info(f"API v1 Request: Send command to device {client_id}: {command}")
    result = mqtt_client.send_command(client_id, command)
    logger.info(f"API v1 Response: Command sent to device {client_id}, success: {result}")
    return {"cmd_id": command.get("cmd_id", f"CMD_{int(time.time())}"), "status": "success" if result else "failed"}

# API路由 - 获取设备历史数据
@app.get("/api/v1/devices/{client_id}/history")
async def get_device_history_v1(client_id: str, limit: int = 50):
    logger.info(f"API v1 Request: Get history for device {client_id}, limit: {limit}")
    history = device_manager.get_device_history(client_id, limit)
    return {"data": history}

# API路由 - 获取系统状态
@app.get("/api/v1/system/status")
async def get_system_status_v1():
    logger.info("API v1 Request: Get system status")
    return device_manager.get_system_status()

# API路由 - 获取视频流URL
@app.get("/api/v1/devices/{client_id}/video/url")
async def get_video_url_v1(client_id: str, request: Request):
    logger.info(f"API v1 Request: Get video URL for device {client_id}")
    protocol = "wss" if request.url.scheme == "https" else "ws"
    host = request.url.netloc
    url = f"{protocol}://{host}/ws/video/{client_id}"
    return {"url": url}

# 兼容旧版API - 获取设备列表
@app.get("/api/devices")
async def get_devices():
    logger.info("API Request: Get all devices (legacy)")
    return device_manager.get_all_devices()

# 兼容旧版API - 获取设备状态
@app.get("/api/devices/{client_id}/status")
async def get_device_status(client_id: str):
    logger.info(f"API Request: Get status for device {client_id} (legacy)")
    return device_manager.get_device_status(client_id)

# 兼容旧版API - 发送命令
@app.post("/api/devices/{client_id}/command")
async def send_command(client_id: str, command: dict):
    logger.info(f"API Request: Send command to device {client_id}: {command} (legacy)")
    result = mqtt_client.send_command(client_id, command)
    logger.info(f"API Response: Command sent to device {client_id}, success: {result} (legacy)")
    return {"success": result, "message": "Command sent" if result else "Failed to send command"}

# API路由 - 发送模式切换指令
@app.post("/api/devices/{client_id}/mode")
async def set_device_mode(client_id: str, mode: str):
    """设置设备模式"""
    logger.info(f"API Request: Set mode for device {client_id} to {mode}")
    command = {
        "cmd_id": f"M_CMD_{int(time.time())}",
        "timestamp": time.time(),
        "type": "set_mode",
        "params": {
            "mode": mode
        }
    }
    result = mqtt_client.send_command(client_id, command)
    logger.info(f"API Response: Mode set for device {client_id}, success: {result}")
    return {"success": result, "message": "Mode set" if result else "Failed to set mode"}

# API路由 - 发送动作控制指令
@app.post("/api/devices/{client_id}/control")
async def control_device(client_id: str, params: dict):
    """控制设备动作"""
    logger.info(f"API Request: Control device {client_id} with params: {params}")
    command = {
        "cmd_id": f"C_CMD_{int(time.time())}",
        "timestamp": time.time(),
        "type": "control",
        "params": params
    }
    result = mqtt_client.send_command(client_id, command)
    logger.info(f"API Response: Control command sent to device {client_id}, success: {result}")
    return {"success": result, "message": "Control command sent" if result else "Failed to send control command"}

# API路由 - 发送视频流控制指令
@app.post("/api/devices/{client_id}/stream")
async def control_stream(client_id: str, action: str, resolution: str = "320x240", fps: int = 15):
    """控制设备视频流"""
    logger.info(f"API Request: Control stream for device {client_id}, action: {action}, resolution: {resolution}, fps: {fps}")
    command = {
        "cmd_id": f"S_CMD_{int(time.time())}",
        "timestamp": time.time(),
        "type": "stream_ctrl",
        "params": {
            "action": action,
            "resolution": resolution,
            "fps": fps
        }
    }
    result = mqtt_client.send_command(client_id, command)
    logger.info(f"API Response: Stream command sent to device {client_id}, success: {result}")
    return {"success": result, "message": "Stream command sent" if result else "Failed to send stream command"}

# API路由 - 发送群组命令
@app.post("/api/groups/{group_id}/command")
async def send_group_command(group_id: str, command: dict):
    """发送群组命令"""
    logger.info(f"API Request: Send group command to {group_id}: {command}")
    result = mqtt_client.send_group_command(group_id, command)
    logger.info(f"API Response: Group command sent to {group_id}, success: {result}")
    return {"success": result, "message": "Group command sent" if result else "Failed to send group command"}

# API路由 - 获取设备历史数据
@app.get("/api/v1/devices/{client_id}/history")
async def get_device_history(client_id: str):
    """获取设备历史数据"""
    logger.info(f"API Request: Get history for device {client_id}")
    # 暂时返回空列表，需要实现历史数据存储
    return {"data": []}

# API路由 - 获取视频流URL
@app.get("/api/v1/devices/{client_id}/video/url")
async def get_video_url(client_id: str):
    """获取视频流URL"""
    logger.info(f"API Request: Get video URL for device {client_id}")
    url = f"ws://localhost:{settings.PORT}/ws/video/{client_id}"
    return {"url": url}

# API路由 - 获取系统状态
@app.get("/api/v1/system/status")
async def get_system_status():
    """获取系统状态"""
    logger.info("API Request: Get system status")
    # 暂时返回模拟数据，需要实现真实的系统状态获取
    return {
        "cpu_usage": 25.5,
        "memory_usage": 45.2,
        "disk_usage": 60.1,
        "device_count": len(device_manager.devices),
        "online_device_count": device_manager.get_online_devices_count()
    }

# 全局异常处理器
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器，返回统一的错误响应格式"""
    request_id = str(uuid.uuid4())
    logger.error(f"Request ID: {request_id} - {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error_code": 500,
            "error_msg": str(exc),
            "timestamp": time.time(),
            "request_id": request_id
        }
    )

# 启动事件
@app.on_event("startup")
async def startup_event():
    logger.info("Starting up IoT Edge Robot Server...")
    # 启动MQTT客户端
    mqtt_client.start()
    logger.info("MQTT client started")

# 关闭事件
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down IoT Edge Robot Server...")
    # 停止MQTT客户端
    mqtt_client.stop()
    logger.info("MQTT client stopped")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
