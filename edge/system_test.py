#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import RPi.GPIO as GPIO
import time
import signal
import sys
import Adafruit_PCA9685  # 用于控制PCA9685 PWM模块

# LED引脚定义（BCM模式）
LED_D5 = 5
LED_D6 = 6

# 蜂鸣器引脚定义
BUZZ_PIN = 17

# 超声波传感器引脚定义（BCM模式）
TRIG = 20  # 触发引脚
ECHO = 21  # 回声引脚
OBSTACLE_THRESHOLD = 30  # 障碍物检测阈值（厘米）

# 红外探头引脚定义（BCM模式）
# 侧方红外
LEFT_IR = 12    # 左红外探头
RIGHT_IR = 16   # 右红外探头
# 新增：下方红外（左右）- 移除了中间红外以释放GPIO19
BOTTOM_LEFT_IR = 13     # 下方左红外
BOTTOM_RIGHT_IR = 26    # 下方右红外

# 按键引脚定义
BUTTON_PIN = 19  # GPIO19作为按键输入

# 电机控制引脚定义（BCM模式）
# 左轮控制引脚
PWMA = 18   # 左轮PWM控制
AIN1 = 22   # 左轮方向控制1
AIN2 = 27   # 左轮方向控制2

# 右轮控制引脚
PWMB = 23   # 右轮PWM控制
BIN1 = 25   # 右轮方向控制1
BIN2 = 24   # 右轮方向控制2

# 电机速度（0-100）
MOTOR_SPEED = 50

# PCA9685舵机相关定义
PWM_CHANNEL_12 = 12  # PWM12端口（180度测试）
PWM_CHANNEL_13 = 13  # PWM13端口（180度测试）
PWM_CHANNEL_14 = 14  # PWM14端口（90度测试）
PULSE_MIN = 150      # 0°对应的脉冲值
PULSE_MAX = 600      # 180°对应的脉冲值
PULSE_MAX_90 = int(PULSE_MIN + (PULSE_MAX - PULSE_MIN) * 0.5)  # 90°对应的脉冲值

# 舵机初始位置角度定义
INIT_ANGLE_12 = 90   # PWM12初始位置（中间）
INIT_ANGLE_13 = 90   # PWM13初始位置（中间）
INIT_ANGLE_14 = 45   # PWM14初始位置（中间）

# 全局变量
buzzer_pwm = None
pca9685 = None
pwm_a = None
pwm_b = None
sensors_running = False  # 传感器测试运行状态标志
button_pressed = False   # 按键状态标志
led_state = False        # LED状态标志
button_press_count = 0  # 按键按下次数计数

def handle_signal(signo, frame):
    """信号处理函数，用于优雅退出"""
    print("\n程序已停止")
    # 关闭LED
    GPIO.output(LED_D5, GPIO.LOW)
    GPIO.output(LED_D6, GPIO.LOW)
    # 关闭蜂鸣器
    if buzzer_pwm:
        buzzer_pwm.stop()
    # 舵机回初始位置后停止
    if pca9685:
        reset_servos_to_initial()
        for ch in [PWM_CHANNEL_12, PWM_CHANNEL_13, PWM_CHANNEL_14]:
            pca9685.set_pwm(ch, 0, 0)
    # 清理GPIO
    GPIO.cleanup()
    sys.exit(0)

def init_gpio():
    """初始化GPIO设置"""
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    
    # 设置LED引脚为输出
    GPIO.setup(LED_D5, GPIO.OUT)
    GPIO.setup(LED_D6, GPIO.OUT)
    
    # 设置蜂鸣器引脚为输出并初始化PWM
    GPIO.setup(BUZZ_PIN, GPIO.OUT)
    global buzzer_pwm
    buzzer_pwm = GPIO.PWM(BUZZ_PIN, 1000)  # 1000Hz频率
    buzzer_pwm.start(0)
    
    # 初始化超声波传感器引脚
    GPIO.setup(TRIG, GPIO.OUT)
    GPIO.setup(ECHO, GPIO.IN)
    
    # 初始化红外探头引脚（侧方+下方）- 移除了中间红外
    GPIO.setup(LEFT_IR, GPIO.IN)
    GPIO.setup(RIGHT_IR, GPIO.IN)
    GPIO.setup(BOTTOM_LEFT_IR, GPIO.IN)
    GPIO.setup(BOTTOM_RIGHT_IR, GPIO.IN)
    
    # 初始化按键引脚（GPIO19）
    GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    
    # 初始化电机控制引脚
    GPIO.setup(PWMA, GPIO.OUT)
    GPIO.setup(AIN1, GPIO.OUT)
    GPIO.setup(AIN2, GPIO.OUT)
    GPIO.setup(PWMB, GPIO.OUT)
    GPIO.setup(BIN1, GPIO.OUT)
    GPIO.setup(BIN2, GPIO.OUT)
    
    # 初始化电机PWM
    global pwm_a, pwm_b
    pwm_a = GPIO.PWM(PWMA, 1000)
    pwm_b = GPIO.PWM(PWMB, 1000)
    pwm_a.start(0)
    pwm_b.start(0)
    
    # 初始关闭所有LED和蜂鸣器
    GPIO.output(LED_D5, GPIO.LOW)
    GPIO.output(LED_D6, GPIO.LOW)
    
    # 初始化PCA9685
    global pca9685
    pca9685 = Adafruit_PCA9685.PCA9685(address=0x40)
    pca9685.set_pwm_freq(50)  # 舵机常用频率50Hz
    
    # 添加按键中断检测
    GPIO.add_event_detect(BUTTON_PIN, GPIO.FALLING, callback=button_callback, bouncetime=300)

def beep(times, duration_ms):
    """控制蜂鸣器响指定次数"""
    for _ in range(times):
        buzzer_pwm.ChangeDutyCycle(50)  # 开启蜂鸣器
        time.sleep(duration_ms / 1000)
        buzzer_pwm.ChangeDutyCycle(0)   # 关闭蜂鸣器
        if _ < times - 1:
            time.sleep(0.2)  # 两次鸣叫间隔

def short_beep():
    """蜂鸣器短鸣一声（300毫秒）"""
    buzzer_pwm.ChangeDutyCycle(50)
    time.sleep(0.3)
    buzzer_pwm.ChangeDutyCycle(0)

def long_beep():
    """蜂鸣器长鸣一声（1秒）"""
    print("蜂鸣器长鸣提示...")
    buzzer_pwm.ChangeDutyCycle(50)
    time.sleep(1)
    buzzer_pwm.ChangeDutyCycle(0)

def forward():
    """控制所有轮子向前转动"""
    # 左轮向前：AIN1高，AIN2低
    GPIO.output(AIN1, GPIO.HIGH)
    GPIO.output(AIN2, GPIO.LOW)
    
    # 右轮向前：BIN1高，BIN2低
    GPIO.output(BIN1, GPIO.HIGH)
    GPIO.output(BIN2, GPIO.LOW)
    
    # 设置电机速度
    pwm_a.ChangeDutyCycle(MOTOR_SPEED)
    pwm_b.ChangeDutyCycle(MOTOR_SPEED)
    print(f"小车前行，速度：{MOTOR_SPEED}%")

def backward():
    """控制所有轮子向后转动"""
    # 左轮向后：AIN1低，AIN2高
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.HIGH)
    
    # 右轮向后：BIN1低，BIN2高
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.HIGH)
    
    # 设置电机速度
    pwm_a.ChangeDutyCycle(MOTOR_SPEED)
    pwm_b.ChangeDutyCycle(MOTOR_SPEED)
    print(f"小车后退，速度：{MOTOR_SPEED}%")

def stop_motors():
    """停止所有电机"""
    # 停止PWM输出
    pwm_a.ChangeDutyCycle(0)
    pwm_b.ChangeDutyCycle(0)
    
    # 所有方向引脚置低
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.LOW)
    print("小车停止")

def button_callback(channel):
    """按键中断回调函数"""
    global button_pressed, led_state
    
    # 消抖处理
    time.sleep(0.05)
    if GPIO.input(BUTTON_PIN) == GPIO.LOW:
        button_pressed = True
        print("\n按键按下！开始执行完整测试序列")
        
        # 切换LED状态
        led_state = not led_state
        GPIO.output(LED_D5, GPIO.HIGH if led_state else GPIO.LOW)
        GPIO.output(LED_D6, GPIO.LOW if led_state else GPIO.HIGH)
        
        # 蜂鸣器短鸣提示
        short_beep()
        
        # 执行完整的四个动作序列
        # 第1步：前进2秒
        print("执行：前进2秒")
        forward()
        time.sleep(2)
        stop_motors()
        time.sleep(0.5)  # 动作间隔
        
        # 第2步：后退2秒
        print("执行：后退2秒")
        backward()
        time.sleep(2)
        stop_motors()
        time.sleep(0.5)  # 动作间隔
        
        # 第3步：左转1秒
        print("执行：左转1秒")
        # 左轮后退，右轮前进实现左转
        GPIO.output(AIN1, GPIO.LOW)
        GPIO.output(AIN2, GPIO.HIGH)
        GPIO.output(BIN1, GPIO.HIGH)
        GPIO.output(BIN2, GPIO.LOW)
        pwm_a.ChangeDutyCycle(MOTOR_SPEED)
        pwm_b.ChangeDutyCycle(MOTOR_SPEED)
        time.sleep(1)
        stop_motors()
        time.sleep(0.5)  # 动作间隔
        
        # 第4步：右转1秒
        print("执行：右转1秒")
        # 左轮前进，右轮后退实现右转
        GPIO.output(AIN1, GPIO.HIGH)
        GPIO.output(AIN2, GPIO.LOW)
        GPIO.output(BIN1, GPIO.LOW)
        GPIO.output(BIN2, GPIO.HIGH)
        pwm_a.ChangeDutyCycle(MOTOR_SPEED)
        pwm_b.ChangeDutyCycle(MOTOR_SPEED)
        time.sleep(1)
        stop_motors()
        
        print("完整测试序列执行完成")
        time.sleep(0.5)  # 防止重复触发
        button_pressed = False

def measure_distance():
    """测量超声波距离（厘米）"""
    # 发送10us触发信号
    GPIO.output(TRIG, GPIO.LOW)
    time.sleep(0.000002)
    GPIO.output(TRIG, GPIO.HIGH)
    time.sleep(0.00001)
    GPIO.output(TRIG, GPIO.LOW)
    
    # 等待回波信号
    start_time = time.time()
    timeout = start_time + 0.1  # 100ms超时保护
    while GPIO.input(ECHO) == GPIO.LOW:
        start_time = time.time()
        if start_time > timeout:
            return 1000  # 超时返回大值表示无障碍物
    
    end_time = time.time()
    timeout = end_time + 0.1
    while GPIO.input(ECHO) == GPIO.HIGH:
        end_time = time.time()
        if end_time > timeout:
            return 1000  # 超时返回大值
    
    # 计算距离（声速34320cm/s，往返距离/2）
    duration = end_time - start_time
    distance = duration * 34320 / 2
    return round(distance, 2)

def read_ir_sensors():
    """读取所有红外传感器状态，检测到障碍物返回True"""
    # 红外探头通常检测到障碍物时输出低电平，无障碍物时输出高电平
    left_obstacle = not GPIO.input(LEFT_IR)
    right_obstacle = not GPIO.input(RIGHT_IR)
    bottom_left = not GPIO.input(BOTTOM_LEFT_IR)
    bottom_right = not GPIO.input(BOTTOM_RIGHT_IR)
    return left_obstacle, right_obstacle, bottom_left, bottom_right

def sensors_test_loop():
    """超声波和所有红外传感器死循环测试"""
    global sensors_running
    sensors_running = True
    print("\n开始传感器循环测试...")
    print(f"超声波：当检测到{OBSTACLE_THRESHOLD}cm内障碍物时，蜂鸣器将长鸣一声")
    print("侧方红外：检测到障碍物时，蜂鸣器将短鸣一声")
    print("下方红外（左13/右26）：检测到障碍物时，蜂鸣器将短鸣一声")
    print("按键（GPIO19）：按下时切换LED状态并短鸣")
    print("按Ctrl+C结束测试")
    
    # 用于避免重复触发蜂鸣器的标记
    ultrasonic_beep_triggered = False
    left_ir_beep_triggered = False
    right_ir_beep_triggered = False
    bottom_left_triggered = False
    bottom_right_triggered = False
    
    try:
        while sensors_running:
            # 超声波测试
            distance = measure_distance()
            
            # 所有红外测试（侧方+下方）- 移除了中间红外
            left_obstacle, right_obstacle, bottom_left, bottom_right = read_ir_sensors()
            
            # 打印所有传感器状态
            status = (f"距离: {distance} cm | "
                      f"左红外: {'有障碍' if left_obstacle else '无障碍'} | "
                      f"右红外: {'有障碍' if right_obstacle else '无障碍'} | "
                      f"下左红外: {'有障碍' if bottom_left else '无障碍'} | "
                      f"下右红外: {'有障碍' if bottom_right else '无障碍'}")
            print(status, end='\r')
            
            # 超声波障碍物检测
            if distance < OBSTACLE_THRESHOLD and distance > 0:
                if not ultrasonic_beep_triggered:
                    long_beep()
                    ultrasonic_beep_triggered = True  # 标记已触发
            else:
                ultrasonic_beep_triggered = False  # 无障碍物时重置标记
            
            # 侧方左侧红外障碍物检测
            if left_obstacle:
                if not left_ir_beep_triggered:
                    print("\n左侧红外检测到障碍物")
                    short_beep()
                    left_ir_beep_triggered = True
            else:
                left_ir_beep_triggered = False
            
            # 侧方右侧红外障碍物检测
            if right_obstacle:
                if not right_ir_beep_triggered:
                    print("\n右侧红外检测到障碍物")
                    short_beep()
                    right_ir_beep_triggered = True
            else:
                right_ir_beep_triggered = False
            
            # 下方左侧红外障碍物检测（引脚13）
            if bottom_left:
                if not bottom_left_triggered:
                    print("\n下方左侧红外（13）检测到障碍物")
                    short_beep()
                    bottom_left_triggered = True
            else:
                bottom_left_triggered = False
            
            # 下方右侧红外障碍物检测（引脚26）
            if bottom_right:
                if not bottom_right_triggered:
                    print("\n下方右侧红外（26）检测到障碍物")
                    short_beep()
                    bottom_right_triggered = True
            else:
                bottom_right_triggered = False
            
            time.sleep(0.1)  # 检测间隔
    except KeyboardInterrupt:
        pass
    finally:
        sensors_running = False
        print("\n传感器循环测试结束")

def led_blink_test():
    """LED交替闪烁测试（一次性）"""
    print("开始LED交替闪烁测试...")
    for _ in range(3):  # 交替闪烁3轮
        GPIO.output(LED_D5, GPIO.HIGH)
        GPIO.output(LED_D6, GPIO.LOW)
        print("D5亮，D6灭")
        time.sleep(1)
        
        GPIO.output(LED_D5, GPIO.LOW)
        GPIO.output(LED_D6, GPIO.HIGH)
        print("D5灭，D6亮")
        time.sleep(1)
    
    GPIO.output(LED_D5, GPIO.LOW)
    GPIO.output(LED_D6, GPIO.LOW)
    print("LED闪烁测试结束")
    time.sleep(1)

def set_servo_angle(channel, angle, max_angle):
    """设置舵机角度"""
    if angle < 0:
        angle = 0
    elif angle > max_angle:
        angle = max_angle
    # 计算脉冲值（从角度映射到脉冲范围）
    pulse = int((angle / 180) * (PULSE_MAX - PULSE_MIN) + PULSE_MIN)
    pca9685.set_pwm(channel, 0, pulse)

def servo_test(channel, max_angle, init_angle, name):
    """测试指定通道的舵机（一次性）"""
    print(f"\n开始PCA9685 {name}（PWM{channel}）测试（0-{max_angle}度）...")
    
    # 从0度转到最大角度
    print(f"舵机从0度转到{max_angle}度...")
    for angle in range(0, max_angle + 1, 5):
        set_servo_angle(channel, angle, max_angle)
        time.sleep(0.1)
    
    time.sleep(1)  # 暂停1秒
    
    # 从最大角度转回0度
    print(f"舵机从{max_angle}度转回0度...")
    for angle in range(max_angle, -1, -5):
        set_servo_angle(channel, angle, max_angle)
        time.sleep(0.1)
    
    # 回到初始位置
    print(f"舵机回到初始位置（{init_angle}度）...")
    set_servo_angle(channel, init_angle, max_angle)
    time.sleep(0.5)
    
    print(f"PCA9685 {name}测试结束")
    time.sleep(1)

def reset_servos_to_initial():
    """将所有舵机恢复到初始位置"""
    print("\n正在将所有舵机恢复到初始位置...")
    set_servo_angle(PWM_CHANNEL_12, INIT_ANGLE_12, 180)
    set_servo_angle(PWM_CHANNEL_13, INIT_ANGLE_13, 180)
    set_servo_angle(PWM_CHANNEL_14, INIT_ANGLE_14, 90)
    time.sleep(1)  # 等待舵机到位

def main():
    try:
        # 初始化GPIO和设备
        init_gpio()
        # 注册信号处理
        signal.signal(signal.SIGINT, handle_signal)
        
        # 执行LED交替闪烁测试（一次性）
        led_blink_test()
        
        # 蜂鸣器测试（一次性）
        print("\n开始蜂鸣器测试...")
        beep(2, 500)  # 响2次，每次500毫秒
        print("蜂鸣器测试结束")
        time.sleep(1)
        
        # 执行PCA9685舵机测试（一次性）
        servo_test(PWM_CHANNEL_12, 180, INIT_ANGLE_12, "PWM12通道（180度）")
        servo_test(PWM_CHANNEL_13, 180, INIT_ANGLE_13, "PWM13通道（180度）")
        servo_test(PWM_CHANNEL_14, 90, INIT_ANGLE_14, "PWM14通道（90度）")
        
        # 确保所有舵机回到初始位置
        reset_servos_to_initial()
        
        # 测试完成提示，进入传感器循环测试
        print("\n所有一次性测试完成，即将进入传感器（超声波+红外）循环测试...")
        beep(3, 300)  # 响3次，每次300毫秒
        time.sleep(1)
        
        # 执行传感器死循环测试（超声波+所有红外）
        sensors_test_loop()
        
        # 清理资源
        buzzer_pwm.stop()
        for ch in [PWM_CHANNEL_12, PWM_CHANNEL_13, PWM_CHANNEL_14]:
            pca9685.set_pwm(ch, 0, 0)
        GPIO.cleanup()
        
    except Exception as e:
        print(f"发生错误: {e}")
        # 出错时清理资源
        if buzzer_pwm:
            buzzer_pwm.stop()
        if pca9685:
            reset_servos_to_initial()
            for ch in [PWM_CHANNEL_12, PWM_CHANNEL_13, PWM_CHANNEL_14]:
                pca9685.set_pwm(ch, 0, 0)
        GPIO.cleanup()

if __name__ == "__main__":
    main()