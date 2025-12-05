# config.py
# 硬件引脚定义 (BCM 编码) & 系统参数

# --- MQTT 配置 ---
MQTT_BROKER = "192.168.71.191"  # 请修改为您的服务器IP
MQTT_PORT = 1883
CLIENT_ID = "rpi3_01"           # 设备唯一ID

# --- WebSocket 配置 ---
WS_URL = f"ws://{MQTT_BROKER}:8000/ws/video/{CLIENT_ID}"

# --- 电机引脚 (参考 driver.py) ---
PWMA = 18
AIN1 = 22
AIN2 = 27
PWMB = 23
BIN1 = 25
BIN2 = 24

# --- 舵机配置 (参考 p9685.py) ---
PCA9685_ADDRESS = 0x40
CAM_PAN_CH = 12   # 摄像头水平 (原代码 CH12)
CAM_TILT_CH = 13  # 摄像头垂直 (原代码 CH13)
ULTRA_SCAN_CH = 14 # 超声波扫描 (原代码 CH14)

# --- 红外循迹 (参考 ir_line_tracking.py) ---
IR_TRACK_L = 13
IR_TRACK_M = 19
IR_TRACK_R = 26

# --- 红外避障 (参考 hwbz.py) ---
IR_OBSTACLE_L = 12
IR_OBSTACLE_R = 16

# --- 超声波 (参考 csb.py) ---
TRIG_PIN = 20
ECHO_PIN = 21

# --- 蜂鸣器 (参考 buzz.py) ---
BUZZER_PIN = 17