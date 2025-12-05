import cv2
import mediapipe as mp
import RPi.GPIO as GPIO
import time
import signal
import sys
import threading

# 电机控制引脚定义（BCM模式）
PWMA = 18   # 左轮PWM控制
AIN1 = 22   # 左轮方向控制1
AIN2 = 27   # 左轮方向控制2
PWMB = 23   # 右轮PWM控制
BIN1 = 25   # 右轮方向控制1
BIN2 = 24   # 右轮方向控制2

# 报警设备引脚定义
LED_D5 = 5      # LED灯D5
LED_D6 = 6      # LED灯D6
BUZZER_PIN = 17 # 蜂鸣器

# 速度设置
MOTOR_SPEED = 40
TURN_SPEED = 15  # 降低转向速度，从30改为15

# 全局变量定义
pwm_a = None
pwm_b = None
buzzer_pwm = None
patrol_thread = None
alarm_thread = None
patrol_mode = False
alarm_active = False
person_detected = False
stop_event = threading.Event()
adjustment_counter = 0
last_adjustment_time = 0

def setup_gpio():
    """初始化GPIO设置"""
    GPIO.setmode(GPIO.BCM)
    
    # 电机控制引脚设置
    GPIO.setup(PWMA, GPIO.OUT)
    GPIO.setup(AIN1, GPIO.OUT)
    GPIO.setup(AIN2, GPIO.OUT)
    GPIO.setup(PWMB, GPIO.OUT)
    GPIO.setup(BIN1, GPIO.OUT)
    GPIO.setup(BIN2, GPIO.OUT)
    
    # 报警设备引脚设置
    GPIO.setup(LED_D5, GPIO.OUT)
    GPIO.setup(LED_D6, GPIO.OUT)
    GPIO.setup(BUZZER_PIN, GPIO.OUT)
    
    # 初始化PWM
    global pwm_a, pwm_b, buzzer_pwm
    pwm_a = GPIO.PWM(PWMA, 1000)
    pwm_b = GPIO.PWM(PWMB, 1000)
    buzzer_pwm = GPIO.PWM(BUZZER_PIN, 1000)
    
    pwm_a.start(0)
    pwm_b.start(0)
    buzzer_pwm.start(0)
    
    # 初始状态
    GPIO.output(LED_D5, GPIO.LOW)
    GPIO.output(LED_D6, GPIO.LOW)

def forward():
    """控制小车向前"""
    GPIO.output(AIN1, GPIO.HIGH)
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.HIGH)
    GPIO.output(BIN2, GPIO.LOW)
    pwm_a.ChangeDutyCycle(MOTOR_SPEED)
    pwm_b.ChangeDutyCycle(MOTOR_SPEED)
    print("小车前进")

def backward():
    """控制小车向后"""
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.HIGH)
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(MOTOR_SPEED)
    pwm_b.ChangeDutyCycle(MOTOR_SPEED)
    print("小车后退")

def turn_left():
    """控制小车左转"""
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.HIGH)
    GPIO.output(BIN1, GPIO.HIGH)
    GPIO.output(BIN2, GPIO.LOW)
    pwm_a.ChangeDutyCycle(TURN_SPEED)
    pwm_b.ChangeDutyCycle(TURN_SPEED)
    print("小车左转")

def turn_right():
    """控制小车右转"""
    GPIO.output(AIN1, GPIO.HIGH)
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(TURN_SPEED)
    pwm_b.ChangeDutyCycle(TURN_SPEED)
    print("小车右转")

def stop_motors():
    """停止所有电机"""
    pwm_a.ChangeDutyCycle(0)
    pwm_b.ChangeDutyCycle(0)
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.LOW)
    print("小车停止")

def alarm_system():
    """报警系统：LED闪烁和蜂鸣器报警"""
    global alarm_active
    
    while alarm_active and not stop_event.is_set():
        # LED交替闪烁
        GPIO.output(LED_D5, GPIO.HIGH)
        GPIO.output(LED_D6, GPIO.LOW)
        # 蜂鸣器响
        buzzer_pwm.ChangeDutyCycle(50)
        time.sleep(0.3)
        
        if stop_event.is_set():
            break
            
        GPIO.output(LED_D5, GPIO.LOW)
        GPIO.output(LED_D6, GPIO.HIGH)
        # 蜂鸣器停
        buzzer_pwm.ChangeDutyCycle(0)
        time.sleep(0.3)
    
    # 确保报警设备关闭
    GPIO.output(LED_D5, GPIO.LOW)
    GPIO.output(LED_D6, GPIO.LOW)
    buzzer_pwm.ChangeDutyCycle(0)

def patrol_movement():
    """巡逻运动：前后移动"""
    global patrol_mode
    
    while patrol_mode and not stop_event.is_set():
        print("巡逻模式：前进")
        forward()
        
        # 检查是否需要停止巡逻
        for i in range(20):  # 2秒 = 20 * 0.1秒
            if stop_event.is_set() or not patrol_mode:
                stop_motors()
                return
            time.sleep(0.1)
        
        stop_motors()
        time.sleep(0.5)
        
        if stop_event.is_set() or not patrol_mode:
            return
            
        print("巡逻模式：后退")
        backward()
        
        # 检查是否需要停止巡逻
        for i in range(20):  # 2秒 = 20 * 0.1秒
            if stop_event.is_set() or not patrol_mode:
                stop_motors()
                return
            time.sleep(0.1)
        
        stop_motors()
        time.sleep(0.5)

def start_patrol():
    """启动巡逻线程"""
    global patrol_thread, patrol_mode
    
    if patrol_thread and patrol_thread.is_alive():
        return  # 巡逻线程已经在运行
    
    patrol_mode = True
    stop_event.clear()
    patrol_thread = threading.Thread(target=patrol_movement)
    patrol_thread.daemon = True
    patrol_thread.start()
    print("巡逻模式已启动")

def stop_patrol():
    """停止巡逻"""
    global patrol_mode, patrol_thread
    
    patrol_mode = False
    stop_event.set()
    
    if patrol_thread and patrol_thread.is_alive():
        patrol_thread.join(timeout=1.0)  # 等待线程结束，最多1秒
    
    stop_motors()
    print("巡逻模式已停止")

def start_alarm():
    """启动报警系统"""
    global alarm_thread, alarm_active
    
    if alarm_thread and alarm_thread.is_alive():
        return  # 报警线程已经在运行
    
    alarm_active = True
    alarm_thread = threading.Thread(target=alarm_system)
    alarm_thread.daemon = True
    alarm_thread.start()
    print("报警系统已启动")

def stop_alarm():
    """停止报警系统"""
    global alarm_active, alarm_thread
    
    alarm_active = False
    
    if alarm_thread and alarm_thread.is_alive():
        alarm_thread.join(timeout=1.0)  # 等待线程结束，最多1秒
    
    # 确保报警设备关闭
    GPIO.output(LED_D5, GPIO.LOW)
    GPIO.output(LED_D6, GPIO.LOW)
    buzzer_pwm.ChangeDutyCycle(0)
    print("报警系统已停止")

def smooth_turn_left():
    """平滑左转 - 短时间转动后停止"""
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.HIGH)
    GPIO.output(BIN1, GPIO.HIGH)
    GPIO.output(BIN2, GPIO.LOW)
    pwm_a.ChangeDutyCycle(TURN_SPEED)
    pwm_b.ChangeDutyCycle(TURN_SPEED)
    time.sleep(0.1)  # 短暂转动
    stop_motors()
    print("小车平滑左转")

def smooth_turn_right():
    """平滑右转 - 短时间转动后停止"""
    GPIO.output(AIN1, GPIO.HIGH)
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(TURN_SPEED)
    pwm_b.ChangeDutyCycle(TURN_SPEED)
    time.sleep(0.1)  # 短暂转动
    stop_motors()
    print("小车平滑右转")

def smooth_forward():
    """平滑前进 - 短时间前进后停止"""
    GPIO.output(AIN1, GPIO.HIGH)
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.HIGH)
    GPIO.output(BIN2, GPIO.LOW)
    pwm_a.ChangeDutyCycle(MOTOR_SPEED)
    pwm_b.ChangeDutyCycle(MOTOR_SPEED)
    time.sleep(0.1)  # 短暂前进
    stop_motors()
    print("小车平滑前进")

def smooth_backward():
    """平滑后退 - 短时间后退后停止"""
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.HIGH)
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(MOTOR_SPEED)
    pwm_b.ChangeDutyCycle(MOTOR_SPEED)
    time.sleep(0.1)  # 短暂后退
    stop_motors()
    print("小车平滑后退")

def detect_person_and_control(pose_results, frame_width, frame_height):
    """检测人体位置并控制小车 - 平滑调整版本"""
    global person_detected, adjustment_counter, last_adjustment_time
    
    current_time = time.time()
    
    if pose_results.pose_landmarks:
        # 获取人体中心点（使用髋部中心作为参考）
        left_hip = pose_results.pose_landmarks.landmark[mp.solutions.pose.PoseLandmark.LEFT_HIP]
        right_hip = pose_results.pose_landmarks.landmark[mp.solutions.pose.PoseLandmark.RIGHT_HIP]
        
        # 计算人体中心点X坐标
        center_x = (left_hip.x + right_hip.x) / 2
        center_y = (left_hip.y + right_hip.y) / 2
        
        # 转换为像素坐标
        pixel_x = int(center_x * frame_width)
        pixel_y = int(center_y * frame_height)
        
        # 计算偏离中心的位置
        center_offset_x = pixel_x - frame_width // 2
        center_offset_y = pixel_y - frame_height // 2
        
        # 第一次检测到人体
        if not person_detected:
            person_detected = True
            print("检测到人体！停止巡逻，开始跟踪")
            
            # 立即停止巡逻
            stop_patrol()
            
            # 启动报警系统
            start_alarm()
            
            # 重置调整计数器
            adjustment_counter = 0
        
        # 限制调整频率 - 每0.3秒才能调整一次
        if current_time - last_adjustment_time < 0.3:
            return True, (pixel_x, pixel_y)
        
        # 根据人体位置控制小车 - 平滑调整
        # 水平方向控制（左右调整）
        if abs(center_offset_x) > 30:  # 降低触发阈值，从50改为30
            if center_offset_x > 0:
                # 人体在图像右侧，小车右转
                smooth_turn_right()
                print(f"人体偏右，平滑右转调整 (偏移量: {center_offset_x})")
            else:
                # 人体在图像左侧，小车左转
                smooth_turn_left()
                print(f"人体偏左，平滑左转调整 (偏移量: {center_offset_x})")
            
            last_adjustment_time = current_time
            adjustment_counter += 1
        
        # 垂直方向控制（前后调整）
        elif abs(center_offset_y) > 30:  # 降低触发阈值，从50改为30
            if center_offset_y > 0:
                # 人体在下方，小车后退
                smooth_backward()
                print(f"人体偏下，平滑后退调整 (偏移量: {center_offset_y})")
            else:
                # 人体在上方，小车前进
                smooth_forward()
                print(f"人体偏上，平滑前进调整 (偏移量: {center_offset_y})")
            
            last_adjustment_time = current_time
            adjustment_counter += 1
        else:
            # 人体在中心位置，停止移动
            stop_motors()
            print("人体在中心位置，小车停止")
            adjustment_counter = 0
        
        return True, (pixel_x, pixel_y)
    else:
        # 没有检测到人体
        if person_detected:
            person_detected = False
            print("丢失人体，重新开始巡逻")
            
            # 停止报警系统
            stop_alarm()
            
            # 重新启动巡逻
            start_patrol()
            
            # 重置调整计数器
            adjustment_counter = 0
        
        return False, None

def main():
    try:
        # 初始化GPIO
        setup_gpio()
        
        # 注册信号处理
        signal.signal(signal.SIGINT, handle_signal)
        
        # 初始化MediaPipe人体姿态检测
        mp_pose = mp.solutions.pose
        pose = mp_pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # 初始化摄像头
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        print("人体控制小车程序启动")
        print("功能说明：")
        print("1. 无人体时：小车前后巡逻")
        print("2. 检测到人体：停止并跟踪，保持人体在图像中央")
        print("3. 报警系统：LED闪烁+蜂鸣器")
        print("按Ctrl+C退出程序")
        
        # 启动巡逻
        start_patrol()
        
        while True:
            ret, frame = cap.read()
            if not ret:
                print("无法读取摄像头")
                break
            
            # 水平翻转图像（镜像效果）
            frame = cv2.flip(frame, 1)
            
            # 转换为RGB格式
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # 检测人体姿态
            pose_results = pose.process(rgb_frame)
            
            # 检测人体并控制小车
            detected, person_pos = detect_person_and_control(pose_results, frame.shape[1], frame.shape[0])
            
            # 绘制检测结果
            if detected and person_pos:
                # 绘制人体中心点
                cv2.circle(frame, person_pos, 10, (0, 255, 0), -1)
                
                # 绘制中心十字线
                center_x = frame.shape[1] // 2
                center_y = frame.shape[0] // 2
                cv2.line(frame, (center_x - 30, center_y), (center_x + 30, center_y), (0, 0, 255), 2)
                cv2.line(frame, (center_x, center_y - 30), (center_x, center_y + 30), (0, 0, 255), 2)
                
                # 绘制状态文本
                cv2.putText(frame, "Person Detected", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                cv2.putText(frame, "Tracking Mode", (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            else:
                cv2.putText(frame, "No Person - Patrol Mode", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            
            # 绘制人体骨架
            if pose_results.pose_landmarks:
                mp.solutions.drawing_utils.draw_landmarks(
                    frame, pose_results.pose_landmarks, mp_pose.POSE_CONNECTIONS)
            
            # 显示图像
            cv2.imshow('Body Control Car', frame)
            
            # 按'q'键退出
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"发生错误：{e}")
    finally:
        # 清理资源
        cleanup_resources()

def cleanup_resources():
    """清理所有资源"""
    global alarm_active, patrol_mode
    
    # 停止所有线程
    alarm_active = False
    patrol_mode = False
    stop_event.set()
    
    # 停止电机
    stop_motors()
    
    # 等待线程结束
    if 'patrol_thread' in globals() and patrol_thread and patrol_thread.is_alive():
        patrol_thread.join(timeout=1.0)
    
    if 'alarm_thread' in globals() and alarm_thread and alarm_thread.is_alive():
        alarm_thread.join(timeout=1.0)
    
    # 释放摄像头和窗口
    if 'cap' in globals() and cap:
        cap.release()
    cv2.destroyAllWindows()
    
    # 停止PWM
    if pwm_a:
        pwm_a.stop()
        
    if pwm_b:
        pwm_b.stop()
    if buzzer_pwm:
        buzzer_pwm.stop()
        
    # 清理GPIO
    GPIO.cleanup()
    print("程序结束")

def handle_signal(signo, frame):
    """信号处理函数"""
    print("\n程序已停止")
    cleanup_resources()
    sys.exit(0)

if __name__ == "__main__":
    main()