# main.py
import time
import json
import struct
import threading
import cv2
import paho.mqtt.client as mqtt
import websocket
import socket
import os
from hal import HardwareLayer
import config

# --- 人体检测和跟踪配置 --- 
PERSON_DETECTED = False
PERSON_X = 0
PERSON_Y = 0
PERSON_WIDTH = 0
PERSON_HEIGHT = 0
ALARM_TRIGGERED = False
ALARM_COOLDOWN = 5.0  # 报警冷却时间（秒）
LAST_ALARM_TIME = 0

# 加载Haar级联分类器（人体检测）
# 注意：需要确保haarcascade_fullbody.xml文件存在于项目目录中
human_cascade = cv2.CascadeClassifier('haarcascade_fullbody.xml')
if human_cascade.empty():
    print("Error: Could not load human detection cascade!")
    print("Please download haarcascade_fullbody.xml from OpenCV repository.")

# --- 全局状态 ---
CURRENT_MODE = "MANUAL"  # MANUAL, AUTO_TRACK(红外循迹), AUTO_AVOID, BODY_TRACK(人体跟踪)
STREAM_ENABLED = True

# 人体跟踪相关全局变量
tracked_people = []  # 跟踪的人体列表 [(id, x, y, w, h, last_seen)]
next_person_id = 1  # 下一个人体ID
TRACK_TIMEOUT = 3  # 跟踪超时时间（秒）

# 侵入报警相关全局变量
ALARM_ENABLED = True
ALARM_REGION = (0, 0, 320, 240)  # 默认警戒区域 (x, y, width, height)
ALARM_TRIGGERED = False
ALARM_COOLDOWN = 5  # 报警冷却时间（秒）
last_alarm_time = 0

# --- 初始化硬件 ---
hal = HardwareLayer()

# --- 辅助函数 --- 
def get_ip_address():
    """获取设备的IP地址"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip_address = s.getsockname()[0]
        s.close()
        return ip_address
    except Exception as e:
        return "127.0.0.1"

def get_cpu_temperature():
    """获取CPU温度"""
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            temp = float(f.read()) / 1000.0
            return round(temp, 1)
    except Exception as e:
        return 0.0

def get_cpu_usage():
    """获取CPU使用率"""
    try:
        # 简单实现，读取/proc/stat文件
        with open("/proc/stat", "r") as f:
            line = f.readline()
        if line.startswith("cpu "):
            parts = line.split()
            idle = int(parts[4])
            total = sum(map(int, parts[1:]))
            return round(100.0 - (idle / total) * 100.0, 1)
        return 0.0
    except Exception as e:
        return 0.0

def get_memory_usage():
    """获取内存使用率"""
    try:
        with open("/proc/meminfo", "r") as f:
            lines = f.readlines()
        mem_total = 0
        mem_free = 0
        for line in lines:
            if line.startswith("MemTotal:"):
                mem_total = int(line.split()[1])
            elif line.startswith("MemFree:"):
                mem_free = int(line.split()[1])
            elif line.startswith("Buffers:"):
                mem_free += int(line.split()[1])
            elif line.startswith("Cached:"):
                mem_free += int(line.split()[1])
        if mem_total > 0:
            used = mem_total - mem_free
            return round((used / mem_total) * 100.0, 1)
        return 0.0
    except Exception as e:
        return 0.0

def publish_event(mqtt_client, event_type, level, message, details=None):
    """发布事件警报"""
    if details is None:
        details = {}
    
    event = {
        "client_id": config.CLIENT_ID,
        "timestamp": time.time(),
        "event_type": event_type,
        "level": level,
        "message": message,
        "details": details
    }
    
    try:
        mqtt_client.publish(f"devices/{config.CLIENT_ID}/event", json.dumps(event))
    except Exception as e:
        print(f"Failed to publish event: {e}")

# ================= 人体检测与跟踪 =================
def detect_people(frame):
    """使用HOG+SVM检测图像中的人体"""
    # 初始化HOG+SVM人体检测器（只初始化一次）
    if not hasattr(detect_people, "hog"):
        detect_people.hog = cv2.HOGDescriptor()
        detect_people.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    
    # 缩放图像以提高检测速度
    scale = 0.5
    resized = cv2.resize(frame, (0, 0), fx=scale, fy=scale)
    
    # 检测人体
    boxes, weights = detect_people.hog.detectMultiScale(
        resized,
        winStride=(8, 8),
        padding=(4, 4),
        scale=1.05,
        useMeanshiftGrouping=False
    )
    
    # 调整检测框大小（恢复原始尺寸）
    boxes = [(int(x/scale), int(y/scale), int(w/scale), int(h/scale)) for (x, y, w, h) in boxes]
    
    # 过滤低置信度检测
    filtered_boxes = []
    for i, box in enumerate(boxes):
        if weights[i] > 0.5:  # 置信度阈值
            filtered_boxes.append(box)
    
    return filtered_boxes

def track_people(detected_boxes, current_time):
    """跟踪检测到的人体，返回跟踪结果"""
    global tracked_people, next_person_id
    
    # 1. 清除超时的跟踪目标
    tracked_people = [person for person in tracked_people 
                     if current_time - person[5] < TRACK_TIMEOUT]
    
    # 2. 匹配新检测到的人体与现有跟踪目标
    matched = [False] * len(detected_boxes)
    new_tracked = []
    
    for person in tracked_people:
        pid, px, py, pw, ph, last_seen = person
        best_match = None
        best_dist = float('inf')
        match_idx = -1
        
        # 寻找最近的检测框
        for i, (bx, by, bw, bh) in enumerate(detected_boxes):
            if matched[i]:
                continue
            
            # 计算中心点距离
            person_center = (px + pw//2, py + ph//2)
            det_center = (bx + bw//2, by + bh//2)
            dist = ((person_center[0] - det_center[0])**2 + 
                   (person_center[1] - det_center[1])**2)**0.5
            
            if dist < best_dist and dist < 50:  # 距离阈值
                best_dist = dist
                best_match = (bx, by, bw, bh)
                match_idx = i
        
        if best_match:
            # 更新现有跟踪目标
            bx, by, bw, bh = best_match
            new_tracked.append((pid, bx, by, bw, bh, current_time))
            matched[match_idx] = True
        else:
            # 保留现有跟踪目标
            new_tracked.append(person)
    
    # 3. 添加新的跟踪目标
    for i, (bx, by, bw, bh) in enumerate(detected_boxes):
        if not matched[i]:
            new_tracked.append((next_person_id, bx, by, bw, bh, current_time))
            next_person_id += 1
    
    tracked_people = new_tracked
    return tracked_people

def check_intrusion(tracked_people, alarm_region):
    """检查是否有人员侵入警戒区域"""
    ax, ay, aw, ah = alarm_region
    for person in tracked_people:
        pid, px, py, pw, ph, last_seen = person
        # 计算人体中心点
        cx, cy = px + pw//2, py + ph//2
        # 检查中心点是否在警戒区域内
        if ax <= cx <= ax + aw and ay <= cy <= ay + ah:
            return True
    return False

def trigger_alarm():
    """触发报警"""
    global ALARM_TRIGGERED, last_alarm_time
    current_time = time.time()
    if not ALARM_TRIGGERED and current_time - last_alarm_time > ALARM_COOLDOWN:
        ALARM_TRIGGERED = True
        last_alarm_time = current_time
        print("ALARM: Intrusion detected!")
        # 触发蜂鸣器
        hal.beep(0.5)
        # 可以添加其他报警动作，如发送MQTT消息
        return True
    return False

def reset_alarm():
    """重置报警状态"""
    global ALARM_TRIGGERED
    ALARM_TRIGGERED = False
    print("ALARM: Reset")

def draw_detections(frame, tracked_people, alarm_region, alarm_triggered):
    """在图像上绘制检测结果"""
    # 绘制警戒区域
    ax, ay, aw, ah = alarm_region
    color = (0, 0, 255) if alarm_triggered else (0, 255, 0)
    cv2.rectangle(frame, (ax, ay), (ax + aw, ay + ah), color, 2)
    cv2.putText(frame, "Alarm Region", (ax, ay - 10), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
    
    # 绘制跟踪的人体
    for person in tracked_people:
        pid, px, py, pw, ph, last_seen = person
        # 绘制矩形框
        cv2.rectangle(frame, (px, py), (px + pw, py + ph), (255, 0, 0), 2)
        # 绘制ID
        cv2.putText(frame, f"Person {pid}", (px, py - 10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
    
    return frame

# ================= MQTT 回调函数 =================
def on_connect(client, userdata, flags, rc):
    # 订阅单机指令和群控指令
    client.subscribe(f"devices/{config.CLIENT_ID}/command")
    client.subscribe("devices/group/all/command")
    # 上线遗嘱复位
    client.publish(f"devices/{config.CLIENT_ID}/telemetry", json.dumps({"status": "online"}))

def on_message(client, userdata, msg):
    global CURRENT_MODE, STREAM_ENABLED
    # 构造响应消息
    response = {
        "cmd_id": "",
        "timestamp": time.time(),
        "status": "success",
        "error_code": 0,
        "error_msg": "",
        "result": {}
    }
    
    try:
        payload = json.loads(msg.payload.decode())
        cmd_type = payload.get('type')
        params = payload.get('params', {})
        cmd_id = payload.get('cmd_id', '')
        
        # 设置响应的cmd_id
        response["cmd_id"] = cmd_id
        
        # 1. 模式切换
        if cmd_type == 'set_mode':
            new_mode = params.get('mode')
            if new_mode in ["MANUAL", "AUTO_TRACK", "AUTO_AVOID", "BODY_TRACK"]:
                old_mode = CURRENT_MODE
                CURRENT_MODE = new_mode
                hal.motor_stop() # 切换模式先停车
                hal.beep(0.2)
                response["result"] = {"current_mode": CURRENT_MODE}
                
                # 发布模式切换事件
                try:
                    event = {
                        "client_id": config.CLIENT_ID,
                        "timestamp": time.time(),
                        "event_type": "mode_changed",
                        "level": "info",
                        "message": f"Mode changed from {old_mode} to {new_mode}",
                        "details": {
                            "old_mode": old_mode,
                            "new_mode": new_mode
                        }
                    }
                    client.publish(f"devices/{config.CLIENT_ID}/event", json.dumps(event))
                except Exception as e:
                    pass
            else:
                response["status"] = "failed"
                response["error_code"] = 200
                response["error_msg"] = f"Invalid mode: {new_mode}"

        # 2. 手动控制 (仅 MANUAL 模式生效)
        elif cmd_type == 'control':
            if CURRENT_MODE == 'MANUAL':
                # 初始化result字典
                response["result"] = {}
                
                # 电机控制
                if 'motor' in params:
                    m = params['motor']
                    left_speed = m.get('left', 0)
                    right_speed = m.get('right', 0)
                    hal.motor_run(left_speed, right_speed)
                    response["result"]["motor"] = {"left": left_speed, "right": right_speed}
                
                # 舵机控制 (独立于模式，允许随时观察，也可限制)
                # Handle new format: servo_id and angle directly in params
                if 'servo_id' in params and 'angle' in params:
                    servo_id = params['servo_id']
                    angle = params['angle']
                    # Map servo_id to channel
                    id_to_channel = {
                        1: config.CAM_PAN_CH,
                        2: config.CAM_TILT_CH,
                        3: config.ULTRA_SCAN_CH
                    }
                    if servo_id in id_to_channel:
                        hal.set_servo(id_to_channel[servo_id], angle)
                        response["result"]["servo"] = {"servo_id": servo_id, "angle": angle}
                    else:
                        response["status"] = "failed"
                        response["error_code"] = 200
                        response["error_msg"] = f"Invalid servo_id: {servo_id}"
                
                # Handle old format: servo object with specific keys
                elif 'servo' in params:
                    s = params['servo']
                    servo_result = {}
                    if 'cam_pan' in s:
                        hal.set_servo(config.CAM_PAN_CH, s['cam_pan'])
                        servo_result['cam_pan'] = s['cam_pan']
                    if 'cam_tilt' in s:
                        hal.set_servo(config.CAM_TILT_CH, s['cam_tilt'])
                        servo_result['cam_tilt'] = s['cam_tilt']
                    if 'ultra_scan' in s:
                        hal.set_servo(config.ULTRA_SCAN_CH, s['ultra_scan'])
                        servo_result['ultra_scan'] = s['ultra_scan']
                    response["result"]["servo"] = servo_result
            else:
                response["status"] = "failed"
                response["error_code"] = 300
                response["error_msg"] = "Device not in manual mode"

        # 3. 视频流控制
        elif cmd_type == 'stream_ctrl':
            action = params.get('action')
            if action == 'start':
                STREAM_ENABLED = True
                response["result"] = {"stream_enabled": STREAM_ENABLED}
            elif action == 'stop':
                STREAM_ENABLED = False
                response["result"] = {"stream_enabled": STREAM_ENABLED}
            else:
                response["status"] = "failed"
                response["error_code"] = 200
                response["error_msg"] = f"Invalid action: {action}"
        else:
            response["status"] = "failed"
            response["error_code"] = 200
            response["error_msg"] = f"Invalid command type: {cmd_type}"
    
    except Exception as e:
        response["status"] = "failed"
        response["error_code"] = 400
        response["error_msg"] = str(e)
    
    # 发布指令响应
    client.publish(f"devices/{config.CLIENT_ID}/response", json.dumps(response))

# ================= 视频流线程 (WebSocket) =================
def video_stream_thread():
    ws = None
    cap = None
    camera_connected = False

    def init_camera():
        """初始化摄像头，优先尝试索引0 (/dev/video0)"""
        nonlocal cap, camera_connected
        
        # 释放之前的摄像头资源
        if cap is not None:
            cap.release()
            cap = None
            camera_connected = False
        
        # 优先尝试已知可用的摄像头索引 0 (/dev/video0)
        preferred_index = 0
        
        try:
            cap = cv2.VideoCapture(preferred_index)
            
            # 检查摄像头是否成功打开
            if cap.isOpened():
                # 设置摄像头属性
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)  # 320x240分辨率
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
                cap.set(cv2.CAP_PROP_FPS, 5)  # 5 FPS
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # 减少缓冲区，降低延迟
                cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)  # 关闭自动对焦
                cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0)  # 关闭自动曝光
                cap.set(cv2.CAP_PROP_BRIGHTNESS, 128)  # 设置固定亮度
                
                # 测试读取一帧
                ret, frame = cap.read()
                if ret:
                    camera_connected = True
                    print(f"Camera initialized successfully: /dev/video{preferred_index}")
                    return True
                else:
                    cap.release()
            else:
                cap.release()
        except Exception as e:
            if cap is not None:
                cap.release()
                cap = None
        
        # 如果首选索引失败，尝试其他常见索引
        backup_indices = [1, 2]
        for i in backup_indices:
            try:
                cap = cv2.VideoCapture(i)
                
                if cap.isOpened():
                    # 设置相同的摄像头属性
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
                    cap.set(cv2.CAP_PROP_FPS, 5)
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    
                    ret, frame = cap.read()
                    if ret:
                        camera_connected = True
                        print(f"Camera initialized successfully: /dev/video{i}")
                        return True
                    else:
                        cap.release()
                else:
                    cap.release()
            except Exception as e:
                if cap is not None:
                    cap.release()
                    cap = None
        
        print("Failed to initialize any camera!")
        camera_connected = False
        return False

    while True:
        if STREAM_ENABLED:
            try:
                # 检查并初始化摄像头
                if not camera_connected:
                    if not init_camera():
                        time.sleep(2)
                        continue
                
                # Step 2: 捕获图片
                ret, frame = cap.read()
                if ret:
                    global PERSON_DETECTED, PERSON_X, PERSON_Y, PERSON_WIDTH, PERSON_HEIGHT
                    global ALARM_TRIGGERED, ALARM_ENABLED
                    
                    # 只有在BODY_TRACK模式下才执行人体检测
                    if CURRENT_MODE == "BODY_TRACK":
                        # 使用HOG+SVM检测人体
                        detected_boxes = detect_people(frame)
                        current_time = time.time()
                        
                        if len(detected_boxes) > 0:
                            # 检测到人，进行跟踪
                            tracked_people_result = track_people(detected_boxes, current_time)
                            PERSON_DETECTED = True
                            
                            # 取第一个跟踪的人体作为主要目标
                            pid, x, y, w, h, last_seen = tracked_people_result[0]
                            PERSON_X = x + w // 2  # 中心点X坐标
                            PERSON_Y = y + h // 2  # 中心点Y坐标
                            PERSON_WIDTH = w
                            PERSON_HEIGHT = h
                            print("Human detected")
                            
                            # 发布人体检测事件
                            # 注意：这里需要mqtt_client实例，后续需要调整代码结构来传递
                            # 暂时注释，后续统一处理
                            # publish_event(mqtt_client, "human_detected", "info", "Human detected", {
                            #     "person_id": pid,
                            #     "position": {"x": PERSON_X, "y": PERSON_Y},
                            #     "size": {"width": PERSON_WIDTH, "height": PERSON_HEIGHT}
                            # })
                            
                            # 检查是否侵入警戒区域
                            if ALARM_ENABLED:
                                if check_intrusion(tracked_people_result, ALARM_REGION):
                                    if trigger_alarm():
                                        print("ALARM: Intrusion detected")
                                        # 发布侵入报警事件
                                        # publish_event(mqtt_client, "intrusion_detected", "warning", "Intrusion detected in warning zone", {
                                        #     "person_id": pid,
                                        #     "position": {"x": PERSON_X, "y": PERSON_Y}
                                        # })
                                else:
                                    reset_alarm()
                            
                            # 绘制检测和跟踪结果
                            frame = draw_detections(frame, tracked_people_result, ALARM_REGION, ALARM_TRIGGERED)
                        else:
                            # 未检测到人
                            PERSON_DETECTED = False
                            reset_alarm()
                            # 绘制空的警戒区域
                            frame = draw_detections(frame, [], ALARM_REGION, ALARM_TRIGGERED)
                            print("No human detected")
                    else:
                        # 非BODY_TRACK模式，不执行人体检测
                        PERSON_DETECTED = False
                        ALARM_TRIGGERED = False
                        # 不绘制检测结果，直接使用原始帧
                        pass
                    
                    # Step 3: 压缩图片
                    _, img_encoded = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                    
                    # Step 4: 准备数据包
                    timestamp = time.time()
                    header = struct.pack('!d', timestamp)
                    packet = header + img_encoded.tobytes()
                    
                    # Step 1: 建立WebSocket连接并上传图片
                    if ws is None or not ws.connected:
                        ws = websocket.WebSocket()
                        try:
                            ws.connect(config.WS_URL, timeout=5)  # 添加5秒超时
                        except Exception as e:
                            ws = None
                            # 不中断，继续下一次循环
                    
                    # Step 5: 上传图片
                    if ws is not None and ws.connected:
                        try:
                            ws.send_binary(packet)
                            print(f"Image uploaded successfully: {len(packet)} bytes")
                        except Exception as e:
                            print(f"Image upload failed: {e}")
                            ws = None
                    
                else:
                    print("Failed to capture frame! Reinitializing camera...")
                    camera_connected = False
                    continue
                
                # 5 FPS = 200ms interval
                time.sleep(0.1) # 约 5 FPS
                
            except Exception as e:
                print(f"Video Stream Error: {e}")
                import traceback
                traceback.print_exc()
                if ws: ws.close()
                ws = None
                # 发生异常时重新初始化摄像头
                camera_connected = False
                print("Waiting for 2 seconds before retrying...")
                time.sleep(2) # 出错后等待重连
        else:
            # 关闭WebSocket连接
            if ws: 
                ws.close()
                ws = None
            # 释放摄像头资源
            if cap is not None:
                cap.release()
                cap = None
                camera_connected = False
            time.sleep(1)

# ================= 自动控制逻辑线程 =================
def auto_control_loop():
    # 摄像头初始角度
    cam_pan = 90  # 水平初始角度（0-180）
    cam_tilt = 90  # 垂直初始角度（0-180）
    
    while True:
        if CURRENT_MODE == "AUTO_TRACK":
            # 红外循迹模式（恢复原有功能）
            sensors = hal.get_ir_track() # [L, M, R] (1=黑, 0=白)
            L, M, R = sensors[0], sensors[1], sensors[2]
            
            speed = 40
            turn = 30
            
            if M == 1: # 中间压线 -> 直行
                hal.motor_run(speed, speed)
            elif L == 1: # 左边压线 -> 左转
                hal.motor_run(turn, speed)
            elif R == 1: # 右边压线 -> 右转
                hal.motor_run(speed, turn)
            elif L==0 and M==0 and R==0: # 丢失 -> 停止或直行
                hal.motor_stop()
            elif L==1 and M==1 and R==1: # 终点
                hal.motor_stop()
                
        elif CURRENT_MODE == "BODY_TRACK":
            # 人体跟踪模式
            if PERSON_DETECTED:
                # 计算图像中心点
                img_center_x = 160  # 320/2
                img_center_y = 120  # 240/2
                
                # 计算偏差
                x_diff = PERSON_X - img_center_x
                y_diff = PERSON_Y - img_center_y
                
                # 云台控制参数
                pan_speed = 0.5  # 水平跟踪速度
                tilt_speed = 0.5  # 垂直跟踪速度
                
                # 调整水平角度
                if abs(x_diff) > 20:  # 只有偏差超过阈值才调整
                    cam_pan += int(-x_diff * pan_speed)
                    # 限制角度范围
                    cam_pan = max(0, min(180, cam_pan))
                    hal.set_servo(config.CAM_PAN_CH, cam_pan)
                
                # 调整垂直角度
                if abs(y_diff) > 20:  # 只有偏差超过阈值才调整
                    cam_tilt += int(-y_diff * tilt_speed)
                    # 限制角度范围
                    cam_tilt = max(0, min(180, cam_tilt))
                    hal.set_servo(config.CAM_TILT_CH, cam_tilt)
                
                # 机器人移动跟踪逻辑
                if x_diff < -50:  # 人体在画面左侧
                    hal.motor_run(30, 40)  # 左转
                elif x_diff > 50:  # 人体在画面右侧
                    hal.motor_run(40, 30)  # 右转
                else:  # 人体在画面中央
                    hal.motor_run(40, 40)  # 直行
                
            else:
                # 未检测到人，停止移动
                hal.motor_stop()
                
        elif CURRENT_MODE == "AUTO_AVOID":
            # 移植 hwbz.py 和 csb.py 逻辑
            dist = hal.get_ultrasonic_distance()
            obs = hal.get_ir_obstacle() # [L, R] 1=有障碍
            
            # 简单的避障逻辑
            if (dist > 0 and dist < 20) or obs[0] or obs[1]:
                # 有障碍 -> 后退并转向
                hal.motor_run(-40, -40)
                time.sleep(0.3)
                hal.motor_run(-40, 40) # 原地旋转
                time.sleep(0.3)
            else:
                # 无障碍 -> 慢速前进
                hal.motor_run(40, 40)
        
        time.sleep(0.05) # 20Hz 控制频率

# ================= 遥测上报线程 =================
def telemetry_loop(mqtt_client):
    while True:
        try:
            # 收集所有数据
            # 格式化跟踪的人体数据
            tracked_people_data = []
            for person in tracked_people:
                pid, px, py, pw, ph, last_seen = person
                tracked_people_data.append({
                    "id": pid,
                    "x": px,
                    "y": py,
                    "width": pw,
                    "height": ph,
                    "last_seen": last_seen
                })
            
            # 获取系统信息
            ip_address = get_ip_address()
            cpu_temp = get_cpu_temperature()
            cpu_usage = get_cpu_usage()
            memory_usage = get_memory_usage()
            
            telemetry = {
                "client_id": config.CLIENT_ID,
                "timestamp": time.time(),
                "system": {
                    "current_mode": CURRENT_MODE,
                    "ip": ip_address,
                    "cpu_temp": cpu_temp,
                    "cpu_usage": cpu_usage,
                    "memory_usage": memory_usage
                },
                "sensors": {
                    "ultrasonic": {
                        "distance": hal.get_ultrasonic_distance(),
                        "servo_angle": 90 # 假设雷达未动
                    },
                    "ir_track": hal.get_ir_track(),
                    "ir_obstacle": hal.get_ir_obstacle(),
                    "human_detection": {
                        "detected": PERSON_DETECTED,
                        "x": PERSON_X,
                        "y": PERSON_Y,
                        "width": PERSON_WIDTH,
                        "height": PERSON_HEIGHT,
                        "alarm_triggered": ALARM_TRIGGERED,
                        "alarm_enabled": ALARM_ENABLED,
                        "tracked_people_count": len(tracked_people),
                        "tracked_people": tracked_people_data
                    }
                },
                "actuators": {
                    # 这里简单返回固定值，实际可从 hal 记录当前值
                    "stream_active": STREAM_ENABLED
                }
            }
            
            mqtt_client.publish(f"devices/{config.CLIENT_ID}/telemetry", json.dumps(telemetry))
            time.sleep(0.5) # 2Hz 上报频率
            
        except Exception as e:
            time.sleep(1)

# ================= 主程序入口 =================
if __name__ == "__main__":
    try:
        print("Initializing Edge Device...")
        
        # 1. 启动 MQTT
        client = mqtt.Client(client_id=config.CLIENT_ID)
        client.on_connect = on_connect
        client.on_message = on_message
        
        # 设置最后遗嘱
        client.will_set(f"devices/{config.CLIENT_ID}/telemetry", 
                        json.dumps({"status": "offline"}), retain=True)
        
        client.connect(config.MQTT_BROKER, config.MQTT_PORT, 60)
        client.loop_start() # 启动 MQTT 后台线程
        
        # 2. 启动各功能线程
        t_video = threading.Thread(target=video_stream_thread, daemon=True)
        t_auto = threading.Thread(target=auto_control_loop, daemon=True)
        t_telemetry = threading.Thread(target=telemetry_loop, args=(client,), daemon=True)
        
        t_video.start()
        t_auto.start()
        t_telemetry.start()
        
        print(f"Device {config.CLIENT_ID} Ready. Waiting for commands...")
        
        # 主线程保持运行
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\nStopping...")
        hal.cleanup()
        client.loop_stop()