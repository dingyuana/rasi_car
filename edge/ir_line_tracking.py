#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import RPi.GPIO as GPIO
import time
import signal
import sys

# 红外循迹探头引脚定义（BCM模式）
LEFT_IR = 13    # 左红外探头，对应P23
MIDDLE_IR = 19  # 中红外探头，对应P24
RIGHT_IR = 26   # 右红外探头，对应P25

# 电机控制引脚定义（BCM模式）
PWMA = 18       # 左轮PWM
AIN2 = 27       # 左轮方向2
AIN1 = 22       # 左轮方向1
PWMB = 23       # 右轮PWM
BIN2 = 24       # 右轮方向2
BIN1 = 25       # 右轮方向1

# 全局变量
pwm_a = None
pwm_b = None
MOTOR_SPEED = 40  # 电机速度（0-100），循迹时建议使用中低速
TURN_SPEED = 30   # 转向时速度

def handle_signal(signo, frame):
    """信号处理函数，捕获Ctrl+C退出"""
    print("\n程序已停止")
    t_stop(0)
    GPIO.cleanup()
    sys.exit(0)

def setup():
    """初始化GPIO设置"""
    # 使用BCM模式
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    
    # 红外探头引脚设置为输入模式
    GPIO.setup(LEFT_IR, GPIO.IN)
    GPIO.setup(MIDDLE_IR, GPIO.IN)
    GPIO.setup(RIGHT_IR, GPIO.IN)
    
    # 电机控制引脚设置
    GPIO.setup(PWMA, GPIO.OUT)
    GPIO.setup(AIN2, GPIO.OUT)
    GPIO.setup(AIN1, GPIO.OUT)
    GPIO.setup(PWMB, GPIO.OUT)
    GPIO.setup(BIN2, GPIO.OUT)
    GPIO.setup(BIN1, GPIO.OUT)
    
    # 初始化PWM，频率100Hz
    global pwm_a, pwm_b
    pwm_a = GPIO.PWM(PWMA, 100)
    pwm_b = GPIO.PWM(PWMB, 100)
    pwm_a.start(0)
    pwm_b.start(0)

def t_forward(speed):
    """直行"""
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(AIN1, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(speed)
    
    GPIO.output(BIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.HIGH)
    pwm_b.ChangeDutyCycle(speed)

def t_stop(t_time):
    """停止"""
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(AIN1, GPIO.LOW)
    pwm_a.ChangeDutyCycle(0)
    
    GPIO.output(BIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.LOW)
    pwm_b.ChangeDutyCycle(0)
    
    if t_time > 0:
        time.sleep(t_time / 1000.0)

def t_left(speed):
    """左转（左轮减速，右轮正常）"""
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(AIN1, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(speed // 2)  # 左轮减速
    
    GPIO.output(BIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.HIGH)
    pwm_b.ChangeDutyCycle(speed)       # 右轮正常

def t_right(speed):
    """右转（右轮减速，左轮正常）"""
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(AIN1, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(speed)       # 左轮正常
    
    GPIO.output(BIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.HIGH)
    pwm_b.ChangeDutyCycle(speed // 2)  # 右轮减速

def read_ir_sensors():
    """读取红外传感器状态"""
    # 红外循迹探头检测到黑线时输出LOW，检测到白色时输出HIGH
    # 转换为：True表示检测到黑线，False表示检测到白色
    left = not GPIO.input(LEFT_IR)
    middle = not GPIO.input(MIDDLE_IR)
    right = not GPIO.input(RIGHT_IR)
    return left, middle, right

def main():
    try:
        setup()
        signal.signal(signal.SIGINT, handle_signal)
        
        print("三红外循迹程序启动，按Ctrl+C停止...")
        print("左红外: GPIO13, 中红外: GPIO19, 右红外: GPIO26")
        print("状态说明: 1=检测到黑线, 0=未检测到")
        
        while True:
            left, middle, right = read_ir_sensors()
            print(f"左: {left:d}  中: {middle:d}  右: {right:d}", end='\r')
            
            # 循迹逻辑判断
            if not left and not middle and not right:
                # 没有任何探头检测到黑线，继续直行
                t_forward(MOTOR_SPEED)
                
            elif left and not middle and not right:
                # 仅左探头检测到黑线（小车偏右），左转调整
                print("\n左探头检测到黑线 - 左转")
                t_left(TURN_SPEED)
                time.sleep(0.05)  # 转向持续时间
                
            elif not left and not middle and right:
                # 仅右探头检测到黑线（小车偏左），右转调整
                print("\n右探头检测到黑线 - 右转")
                t_right(TURN_SPEED)
                time.sleep(0.05)  # 转向持续时间
                
            elif not left and middle and not right:
                # 仅中探头检测到黑线，直行
                print("\n仅中探头检测到黑线 - 直行")
                t_forward(MOTOR_SPEED)
                
            elif left and middle and not right:
                # 左和中探头检测到黑线，轻微左转
                print("\n左+中探头检测到黑线 - 轻微左转")
                t_left(TURN_SPEED + 10)
                time.sleep(0.03)
                
            elif not left and middle and right:
                # 中和右探头检测到黑线，轻微右转
                print("\n中+右探头检测到黑线 - 轻微右转")
                t_right(TURN_SPEED + 10)
                time.sleep(0.03)
                
            elif left and middle and right:
                # 三个探头都检测到黑线，可能是十字线或终点，停止
                print("\n三个探头均检测到黑线 - 停止")
                t_stop(500)
                
            time.sleep(0.02)  # 检测间隔
            
    except Exception as e:
        print("发生错误: {0}".format(e))
        t_stop(0)
        GPIO.cleanup()

if __name__ == "__main__":
    main()
