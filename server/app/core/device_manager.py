import logging
import time

# 配置日志
logger = logging.getLogger(__name__)

class DeviceManager:
    def __init__(self):
        # 存储设备信息
        # 结构：{client_id: {"info": device_info, "status": device_status, "last_update": timestamp}}
        self.devices = {}
        # 存储设备连接状态
        self.device_connections = {}
        # 设备超时时间（秒）
        self.device_timeout = 10
        # 存储设备历史数据
        # 结构：{client_id: [{"timestamp": timestamp, "status": device_status}, ...]}
        self.device_history = {}
        # 历史数据最大条目数
        self.max_history_entries = 100
        # 系统状态
        self.system_status = {
            "cpu_usage": 0.0,
            "memory_usage": 0.0,
            "disk_usage": 0.0,
            "uptime": 0.0,
            "timestamp": time.time()
        }
    
    def update_device_status(self, client_id: str, status_data: dict):
        """更新设备状态，符合通信协议规范"""
        was_offline = False
        
        if client_id not in self.devices:
            # 如果设备不存在，创建设备记录
            self.devices[client_id] = {
                "info": {
                    "client_id": client_id,
                    "name": f"Device {client_id}",
                    "type": "robot_car",
                    "created_at": time.time()
                },
                "status": {
                    "system": {
                        "current_mode": "MANUAL",
                        "ip": "",
                        "cpu_temp": 0.0
                    },
                    "sensors": {
                        "ultrasonic": {
                            "distance": 0.0,
                            "servo_angle": 90
                        },
                        "ir_obstacle": {
                            "left": 0,
                            "right": 0
                        },
                        "ir_track": {
                            "l": 0,
                            "m": 0,
                            "r": 0
                        }
                    },
                    "actuators": {
                        "cam_pan": 90,
                        "cam_tilt": 45,
                        "motor_l": 0,
                        "motor_r": 0
                    }
                },
                "last_update": 0,
                "response": None
            }
            was_offline = True
        else:
            # 检查设备之前是否离线
            was_offline = not self.device_connections.get(client_id, False)
        
        # 合并设备状态，保留原有字段，只更新提供的字段
        # 确保状态数据符合通信协议规范
        if "system" in status_data and isinstance(status_data["system"], dict):
            self.devices[client_id]["status"]["system"].update(status_data["system"])
        
        if "sensors" in status_data and isinstance(status_data["sensors"], dict):
            sensors = status_data["sensors"]
            
            if "ultrasonic" in sensors and isinstance(sensors["ultrasonic"], dict):
                self.devices[client_id]["status"]["sensors"]["ultrasonic"].update(sensors["ultrasonic"])
            
            # 处理红外障碍物传感器数据，支持列表和字典格式
            if "ir_obstacle" in sensors:
                ir_obstacle = sensors["ir_obstacle"]
                if isinstance(ir_obstacle, list):
                    # 转换列表格式 [left, right] 为字典格式
                    self.devices[client_id]["status"]["sensors"]["ir_obstacle"] = {
                        "left": ir_obstacle[0] if len(ir_obstacle) > 0 else 0,
                        "right": ir_obstacle[1] if len(ir_obstacle) > 1 else 0
                    }
                elif isinstance(ir_obstacle, dict):
                    self.devices[client_id]["status"]["sensors"]["ir_obstacle"].update(ir_obstacle)
            
            # 处理红外循迹传感器数据，支持列表和字典格式
            if "ir_track" in sensors:
                ir_track = sensors["ir_track"]
                if isinstance(ir_track, list):
                    # 转换列表格式 [left, middle, right] 为字典格式
                    self.devices[client_id]["status"]["sensors"]["ir_track"] = {
                        "l": ir_track[0] if len(ir_track) > 0 else 0,
                        "m": ir_track[1] if len(ir_track) > 1 else 0,
                        "r": ir_track[2] if len(ir_track) > 2 else 0
                    }
                elif isinstance(ir_track, dict):
                    self.devices[client_id]["status"]["sensors"]["ir_track"].update(ir_track)
            
            # 添加人类检测传感器数据支持
            if "human_detection" in sensors and isinstance(sensors["human_detection"], dict):
                if "human_detection" not in self.devices[client_id]["status"]["sensors"]:
                    self.devices[client_id]["status"]["sensors"]["human_detection"] = {}
                self.devices[client_id]["status"]["sensors"]["human_detection"].update(sensors["human_detection"])
        
        if "actuators" in status_data and isinstance(status_data["actuators"], dict):
            self.devices[client_id]["status"]["actuators"].update(status_data["actuators"])
        
        if "event" in status_data:
            self.devices[client_id]["status"]["event"] = status_data["event"]
        
        # 处理指令响应
        if "response" in status_data:
            self.devices[client_id]["response"] = status_data["response"]
            logger.info(f"Updated response for device {client_id}: {status_data['response']}")
        
        # 如果是完整的遥测数据，直接更新
        if all(key in status_data for key in ["system", "sensors", "actuators"]):
            self.devices[client_id]["status"] = status_data
        
        self.devices[client_id]["last_update"] = time.time()
        
        # 更新设备连接状态
        self.device_connections[client_id] = True
        
        # 记录历史数据
        if client_id not in self.device_history:
            self.device_history[client_id] = []
        
        # 保存当前状态到历史数据
        self.device_history[client_id].append({
            "timestamp": self.devices[client_id]["last_update"],
            "status": self.devices[client_id]["status"].copy()
        })
        
        # 限制历史数据条目数
        if len(self.device_history[client_id]) > self.max_history_entries:
            self.device_history[client_id] = self.device_history[client_id][-self.max_history_entries:]
        
        logger.debug(f"Updated status for device {client_id}")
        
        # 广播状态更新
        # 注意：由于MQTT回调在单独线程中运行，不能直接使用asyncio.create_task()
        # WebSocket广播将由WebSocket管理器的其他机制处理
    
    def check_device_timeout(self, client_id: str):
        """检查设备是否超时"""
        if client_id in self.devices:
            last_update = self.devices[client_id]["last_update"]
            current_time = time.time()
            if current_time - last_update > self.device_timeout:
                # 设备超时，标记为离线
                if self.device_connections.get(client_id, False):
                    logger.info(f"Device {client_id} timed out, marking as offline")
                    self.device_connections[client_id] = False
                    
                    # 通过WebSocket广播设备离线状态
                    # 注意：由于MQTT回调在单独线程中运行，不能直接使用asyncio.create_task()
                    # WebSocket广播将由WebSocket管理器的其他机制处理
                return False
            return True
        return False
    
    def update_all_devices_status(self):
        """更新所有设备的在线状态（检查超时）"""
        for client_id in list(self.devices.keys()):
            self.check_device_timeout(client_id)
    
    def get_all_devices(self):
        """获取所有设备列表"""
        # 先检查所有设备的超时状态
        self.update_all_devices_status()
        
        device_list = []
        for client_id, device_data in self.devices.items():
            device_info = device_data["info"].copy()
            device_info["status"] = device_data["status"]
            device_info["last_update"] = device_data["last_update"]
            device_info["online"] = self.device_connections.get(client_id, False)
            device_list.append(device_info)
        
        return device_list
    
    def get_device_status(self, client_id: str):
        """获取设备状态"""
        if client_id in self.devices:
            device_info = self.devices[client_id]["info"].copy()
            device_info["status"] = self.devices[client_id]["status"]
            device_info["last_update"] = self.devices[client_id]["last_update"]
            device_info["online"] = self.device_connections.get(client_id, False)
            return device_info
        else:
            return {"error": "Device not found"}
    
    def set_device_offline(self, client_id: str):
        """设置设备离线"""
        # 只有当设备状态从在线变为离线时才更新
        if self.device_connections.get(client_id, False):
            self.device_connections[client_id] = False
            logger.info(f"Device {client_id} set to offline")
            
            # 通过WebSocket广播设备离线状态
            # 注意：由于MQTT回调在单独线程中运行，不能直接使用asyncio.create_task()
            # WebSocket广播将由WebSocket管理器的其他机制处理
    
    def add_device(self, client_id: str, device_info: dict):
        """添加设备"""
        if client_id not in self.devices:
            self.devices[client_id] = {
                "info": {
                    "client_id": client_id,
                    "name": device_info.get("name", f"Device {client_id}"),
                    "type": device_info.get("type", "robot_car"),
                    "created_at": time.time()
                },
                "status": {},
                "last_update": time.time()
            }
            self.device_connections[client_id] = True
            logger.info(f"Added new device: {client_id}")
            return True
        else:
            logger.warning(f"Device {client_id} already exists")
            return False
    
    def remove_device(self, client_id: str):
        """移除设备"""
        if client_id in self.devices:
            del self.devices[client_id]
            if client_id in self.device_connections:
                del self.device_connections[client_id]
            logger.info(f"Removed device: {client_id}")
            return True
        else:
            logger.warning(f"Device {client_id} not found")
            return False
    
    def update_device_info(self, client_id: str, device_info: dict):
        """更新设备信息"""
        if client_id in self.devices:
            self.devices[client_id]["info"].update(device_info)
            logger.info(f"Updated info for device: {client_id}")
            return True
        else:
            logger.warning(f"Device {client_id} not found")
            return False
    
    def get_online_devices_count(self):
        """获取在线设备数量"""
        return sum(1 for status in self.device_connections.values() if status)
    
    def get_total_devices_count(self):
        """获取总设备数量"""
        return len(self.devices)
    
    def get_device_history(self, client_id: str, limit: int = 50):
        """获取设备历史数据"""
        if client_id in self.device_history:
            # 限制返回的历史数据条目数
            return self.device_history[client_id][-limit:]
        else:
            return []
    
    def get_system_status(self):
        """获取系统状态"""
        # 更新系统状态的时间戳
        self.system_status["timestamp"] = time.time()
        return self.system_status
    
    def update_system_status(self, status_data: dict):
        """更新系统状态"""
        self.system_status.update(status_data)
        self.system_status["timestamp"] = time.time()
        logger.info(f"Updated system status: {self.system_status}")
        return self.system_status


# 创建设备管理器实例
device_manager = DeviceManager()
