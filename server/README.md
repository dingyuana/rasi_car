# IoT边缘协同机器人系统 - 服务器端

## 项目概述

这是一个基于FastAPI开发的IoT边缘协同机器人系统服务器端，用于管理和控制物联网边缘机器人设备。系统采用混合控制架构，通过MQTT与EMQX服务器通信，使用WebSocket实现实时数据传输和控制。

## 技术栈

- **开发语言**: Python 3.9+
- **Web框架**: FastAPI 0.100+
- **MQTT客户端**: paho-mqtt 1.6+
- **WebSocket**: FastAPI WebSocket
- **模板引擎**: Jinja2
- **前端框架**: HTML5 + CSS3 + JavaScript
- **样式库**: Bootstrap 5
- **图表库**: Chart.js
- **版本控制**: Git

## 核心功能

### 1. 设备管理
- 设备列表展示
- 设备状态实时更新
- 设备在线状态监控

### 2. 视频流功能
- 实时视频接收和显示
- 视频流缓冲和帧率控制
- 视频流通信状态提示

### 3. 数据可视化
- 超声波距离实时图表
- 电机速度实时图表
- 传感器数据展示

### 4. 设备控制
- 模式切换（手动、自动跟踪、自动避障）
- 电机控制（前进、后退、左转、右转、停止）
- 速度调节
- 舵机角度控制

### 5. 通信协议
- MQTT 用于控制信令和设备遥测
- WebSocket 用于视频流传输和实时控制

## 项目结构

```
server/
├── app/
│   ├── api/                # API路由
│   │   └── v1/             # API版本1
│   ├── core/               # 核心功能模块
│   │   ├── device_manager.py  # 设备管理
│   │   ├── mqtt.py            # MQTT客户端实现
│   │   └── websocket_manager.py # WebSocket连接管理
│   ├── models/             # 数据模型
│   ├── schemas/            # 数据验证模式
│   └── utils/              # 工具函数
├── config/                 # 配置文件
│   └── config.py           # 主配置文件
├── static/
│   ├── css/
│   │   └── style.css       # 自定义样式
│   ├── images/             # 图片资源
│   └── js/
│       └── main.js         # 前端交互逻辑
├── templates/
│   └── index.html          # 主页面模板
├── tests/                  # 测试文件
├── .gitignore              # Git忽略文件
├── main.py                 # 应用入口
├── requirements.txt        # 依赖列表
└── README.md               # 项目文档
```

## 快速开始

### 1. 环境准备

- Python 3.9+
- EMQX MQTT服务器

### 2. 安装依赖

```bash
# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Windows
venv\Scripts\Activate.ps1
# Linux/Mac
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 启动服务器

```bash
python main.py
```

服务器将在 http://0.0.0.0:8000 启动

### 4. 访问界面

在浏览器中访问 http://localhost:8000

## API 文档

### 设备管理

- `GET /api/devices` - 获取所有设备列表
- `GET /api/devices/{client_id}/status` - 获取设备状态
- `POST /api/devices/{client_id}/command` - 发送命令到设备

### WebSocket 接口

- `ws://localhost:8000/ws/client/{client_id}` - 客户端连接
- `ws://localhost:8000/ws/video/{client_id}` - 设备视频流上传

## MQTT 主题

### 下行主题（服务器 -> 设备）

- `devices/{client_id}/command` - 单机命令
- `devices/group/all/command` - 群组控制

### 上行主题（设备 -> 服务器）

- `devices/{client_id}/telemetry` - 状态遥测
- `devices/{client_id}/event` - 事件警报

## 通信协议

### 命令消息格式

```json
{
  "cmd_id": "C_CMD_001",
  "timestamp": 1715000001.5,
  "type": "set_mode",
  "params": {
    "mode": "MANUAL"
  }
}
```

### 遥测消息格式

```json
{
  "client_id": "rpi3_01",
  "timestamp": 1715000005.0,
  "system": {
    "current_mode": "MANUAL",
    "ip": "192.168.71.201",
    "cpu_temp": 50.1
  },
  "sensors": {
    "ultrasonic": {
      "distance": 120.5,
      "servo_angle": 90
    },
    "ir_obstacle": {
      "left": 0,
      "right": 0
    },
    "ir_track": {
      "l": 0,
      "m": 1,
      "r": 0
    }
  },
  "actuators": {
    "cam_pan": 90,
    "cam_tilt": 45,
    "motor_l": 80,
    "motor_r": 80
  }
}
```

## 前端界面

### 设备概览
- 总设备数
- 在线设备数
- 活跃设备数
- 数据更新时间

### 设备列表
- 设备名称
- 设备状态（在线/离线）
- 设备类型

### 设备详情
- 系统信息（IP、CPU温度、当前模式）
- 传感器数据（超声波距离、红外障碍、红外循迹）
- 执行器状态（摄像头角度、电机速度）

### 视频显示
- 实时视频流播放
- 视频流状态提示
- 设备名称显示

### 设备控制
- 模式切换
- 电机控制
- 速度调节
- 舵机角度控制

### 数据可视化
- 超声波距离实时图表
- 电机速度实时图表

## 部署说明

### 开发环境

1. 安装依赖
2. 启动EMQX MQTT服务器
3. 运行 `python main.py`

### 生产环境

建议使用Docker进行容器化部署，配合Nginx进行反向代理。

## 配置说明

### MQTT配置

在 `app/core/mqtt.py` 中可以配置MQTT服务器地址和端口：

```python
self.broker_host = "localhost"  # EMQX服务器地址
self.broker_port = 1883  # EMQX服务器端口
```

### 服务器配置

在 `main.py` 中可以配置服务器地址和端口：

```python
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

## 开发指南

### 目录结构

- `app/core/` - 核心功能模块
- `static/` - 静态文件（CSS、JS、图片）
- `templates/` - HTML模板
- `main.py` - 应用入口

### 代码规范

- 遵循PEP 8代码规范
- 使用类型注解
- 编写清晰的文档字符串

### 测试

- 运行 `pytest` 进行单元测试
- 手动测试前端界面和设备控制功能

## 故障排查

### MQTT连接问题

1. 检查EMQX服务器是否正在运行
2. 检查MQTT服务器地址和端口是否正确
3. 检查网络连接是否正常

### WebSocket连接问题

1. 检查服务器是否正在运行
2. 检查WebSocket URL是否正确
3. 检查浏览器控制台是否有错误信息

### 设备控制问题

1. 检查设备是否在线
2. 检查MQTT连接是否正常
3. 检查命令格式是否正确

## 后续扩展

1. 添加用户认证和权限管理
2. 添加历史数据存储和查询
3. 实现告警和通知功能
4. 支持移动端适配
5. 实现多设备同时监控
6. 添加视频录制和回放功能
7. 实现AI视觉分析功能

## 许可证

MIT License

## 作者

IoT边缘协同机器人系统开发团队

## 联系方式

如有问题或建议，请联系开发团队。
