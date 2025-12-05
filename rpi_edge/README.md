# RPi Edge 设备控制平台

## 项目概述

RPi Edge 是一个基于 Raspberry Pi 的边缘设备控制平台，实现了远程控制、视频流传输、传感器数据采集和自动控制功能。该平台采用 MQTT 协议进行命令通信，WebSocket 协议进行视频流传输，支持多种控制模式和传感器集成。

## 功能特性

### 核心功能
- ✅ **MQTT 通信**：支持设备命令接收和遥测数据上报
- ✅ **WebSocket 视频流**：5 FPS 高清视频传输，支持实时监控
- ✅ **舵机控制**：摄像头云台（水平/垂直）和超声波扫描控制
- ✅ **电机控制**：支持前进、后退、转向等基本运动
- ✅ **传感器集成**：
  - 超声波测距
  - 红外循迹
  - 红外避障
- ✅ **自动控制模式**：
  - 自动循迹
  - 自动避障

### 系统特性
- 📱 **远程控制**：支持通过 MQTT 协议远程发送控制命令
- 📊 **实时监控**：视频流和传感器数据实时传输
- 🛡️ **故障恢复**：摄像头自动重连，网络异常处理
- ⚡ **高效运行**：多线程设计，资源占用低
- 📝 **详细日志**：完整的运行状态和错误日志

## 系统架构

### 硬件架构
```
Raspberry Pi
├── 电机驱动模块
├── 舵机控制板 (PCA9685)
│   ├── 摄像头云台（水平/垂直）
│   └── 超声波扫描舵机
├── 传感器模块
│   ├── 超声波测距模块
│   ├── 红外循迹模块
│   └── 红外避障模块
└── USB 摄像头
```

### 软件架构
```
├── main.py          # 主程序入口，包含 MQTT、WebSocket 等核心逻辑
├── hal.py           # 硬件抽象层，封装硬件控制接口
├── config.py        # 配置文件，包含硬件引脚和系统参数
├── requirements.txt # 依赖包列表
└── 通信协议.md       # 通信协议文档
```

### 线程设计
1. **主线程**：负责初始化和管理其他线程
2. **MQTT 线程**：处理命令接收和遥测上报
3. **视频流线程**：摄像头捕获、压缩和 WebSocket 传输
4. **自动控制线程**：执行自动循迹和避障逻辑
5. **遥测线程**：定期上报传感器数据

## 安装指南

### 环境要求
- Raspberry Pi 3B+ 及以上
- Python 3.7+ 
- 已安装 Git

### 安装步骤

1. **克隆仓库**
   ```bash
   git clone <repository-url>
   cd rpi_edge
   ```

2. **创建虚拟环境**
   ```bash
   python3 -m venv .venv
   ```

3. **激活环境**
   ```bash
   source .venv/bin/activate
   ```
   或使用提供的脚本：
   ```bash
   ./activate_env.sh
   ```

4. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

## 配置说明

### 配置文件 (`config.py`)

```python
# MQTT 配置
MQTT_BROKER = "192.168.71.191"  # MQTT 服务器IP
MQTT_PORT = 1883
CLIENT_ID = "rpi3_01"           # 设备唯一ID

# WebSocket 配置
WS_URL = f"ws://{MQTT_BROKER}:8000/ws/video/{CLIENT_ID}"

# 硬件引脚定义
# 电机引脚
PWMA = 18
AIN1 = 22
AIN2 = 27
PWMB = 23
BIN1 = 25
BIN2 = 24

# 舵机配置
PCA9685_ADDRESS = 0x40
CAM_PAN_CH = 12   # 摄像头水平
CAM_TILT_CH = 13  # 摄像头垂直
ULTRA_SCAN_CH = 14 # 超声波扫描
```

### 环境变量

可通过环境变量覆盖配置文件中的设置，主要用于生产环境部署。

## 通信协议

### MQTT 主题

- **命令主题**：`devices/{CLIENT_ID}/command`
- **遥测主题**：`devices/{CLIENT_ID}/telemetry`
- **群控主题**：`devices/group/all/command`

### 命令格式

#### 1. 控制命令

**舵机控制（新格式）**
```json
{
  "type": "control",
  "params": {
    "servo_id": 2,
    "angle": 180
  }
}
```

**舵机控制（旧格式）**
```json
{
  "type": "control",
  "params": {
    "servo": {
      "cam_pan": 90,
      "cam_tilt": 45
    }
  }
}
```

**电机控制**
```json
{
  "type": "control",
  "params": {
    "motor": {
      "left": 50,
      "right": 50
    }
  }
}
```

#### 2. 模式切换

```json
{
  "type": "set_mode",
  "params": {
    "mode": "AUTO_TRACK"
  }
}
```

#### 3. 视频流控制

```json
{
  "type": "stream_ctrl",
  "params": {
    "action": "start"
  }
}
```

### 遥测数据格式

```json
{
  "client_id": "rpi3_01",
  "timestamp": 1764221303.065,
  "system": {
    "current_mode": "MANUAL",
    "cpu_temp": 0
  },
  "sensors": {
    "ultrasonic": {
      "distance": 15.5,
      "servo_angle": 90
    },
    "ir_track": [0, 1, 0],
    "ir_obstacle": [0, 0]
  },
  "actuators": {
    "stream_active": true
  }
}
```

### 视频流协议

采用 WebSocket 二进制传输，数据包格式：
- **前 8 字节**：时间戳（大端 double 格式）
- **剩余部分**：JPEG 压缩图像数据

## 使用指南

### 启动设备

```bash
python main.py
```

### 控制设备

1. **通过 MQTT 客户端发送命令**
   - 使用 MQTTX、Mosquitto 等客户端工具
   - 连接到配置的 MQTT 服务器
   - 向对应主题发送命令

2. **自动模式切换**
   - 发送 `set_mode` 命令切换到自动模式
   - 支持 `AUTO_TRACK`（自动循迹）和 `AUTO_AVOID`（自动避障）

### 监控视频流

- 设备启动后自动开始视频流传输
- 连接到配置的 WebSocket 服务器查看实时视频
- 视频流地址：`ws://{MQTT_BROKER}:8000/ws/video/{CLIENT_ID}`

## 开发指南

### 代码结构

```
├── main.py          # 主程序，包含通信和控制逻辑
├── hal.py           # 硬件抽象层，封装硬件操作
├── config.py        # 配置文件
├── requirements.txt # 依赖列表
└── 通信协议.md       # 通信协议文档
```

### 硬件抽象层

`hal.py` 封装了所有硬件操作，提供统一的接口：
- `motor_run(left_speed, right_speed)`：电机控制
- `set_servo(channel, angle)`：舵机控制
- `get_ultrasonic_distance()`：获取超声波距离
- `get_ir_track()`：获取红外循迹数据
- `get_ir_obstacle()`：获取红外避障数据

### 调试

- 查看控制台输出获取详细日志
- 检查 MQTT 服务器连接状态
- 验证 WebSocket 连接和视频流传输

## 故障排除

### 常见问题

1. **摄像头无法初始化**
   - 检查摄像头连接
   - 确认摄像头设备路径（默认 `/dev/video1`）
   - 查看系统日志：`dmesg | grep video`

2. **MQTT 连接失败**
   - 检查 MQTT 服务器地址和端口
   - 验证网络连接
   - 检查防火墙设置

3. **视频流卡顿**
   - 检查网络带宽
   - 调整视频分辨率（默认 320x240）
   - 降低帧率（默认 5 FPS）

### 日志查看

```bash
# 实时查看日志
python main.py | tee -a rpi_edge.log

# 查看历史日志
cat rpi_edge.log
```

## 版本历史

### v1.0.0 (2024-11-27)
- ✅ 初始版本发布
- ✅ MQTT 通信实现
- ✅ WebSocket 视频流（5 FPS）
- ✅ 舵机和电机控制
- ✅ 传感器集成
- ✅ 自动控制模式

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！

## 联系方式

如有问题或建议，请通过以下方式联系：
- 项目地址：<repository-url>
- 文档：README.md 和 通信协议.md

---

**RPi Edge 设备控制平台** - 让 Raspberry Pi 边缘设备控制更简单！
