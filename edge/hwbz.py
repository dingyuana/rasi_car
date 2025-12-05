#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import RPi.GPIO as GPIO
import time
import signal
import sys

# 红外避障探头引脚定义（BCM模式）
LEFT_IR = 12    # 左红外探头，对应wiringPi 26
RIGHT_IR = 16   # 右红外探头，对应wiringPi 27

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
MOTOR_SPEED = 50  # 电机速度（0-100）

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

def t_up(speed, t_time):
    """前进"""
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(AIN1, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(speed)
    
    GPIO.output(BIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.HIGH)
    pwm_b.ChangeDutyCycle(speed)
    
    if t_time > 0:
        time.sleep(t_time / 1000.0)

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

def t_left(speed, t_time):
    """左转"""
    # 左轮停，右轮前进实现左转
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(AIN1, GPIO.LOW)
    pwm_a.ChangeDutyCycle(0)
    
    GPIO.output(BIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.HIGH)
    pwm_b.ChangeDutyCycle(speed)
    
    time.sleep(t_time / 1000.0)

def t_right(speed, t_time):
    """右转"""
    # 左轮前进，右轮停实现右转
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(AIN1, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(speed)
    
    GPIO.output(BIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.LOW)
    pwm_b.ChangeDutyCycle(0)
    
    time.sleep(t_time / 1000.0)

def read_ir_sensors():
    """读取红外传感器状态"""
    # 红外探头通常检测到障碍物时输出低电平，无障碍物时输出高电平
    left_obstacle = not GPIO.input(LEFT_IR)  # True表示检测到障碍物
    right_obstacle = not GPIO.input(RIGHT_IR)
    return left_obstacle, right_obstacle

def main():
    try:
        setup()
        signal.signal(signal.SIGINT, handle_signal)
        
        print("红外避障程序启动，按Ctrl+C停止...")
        print("左红外探头接GPIO12，右红外探头接GPIO16")
        
        while True:
            left, right = read_ir_sensors()
            print("左红外: {0}  右红外: {1}".format("有障碍" if left else "无障碍", 
                                                    "有障碍" if right else "无障碍"), end='\r')
            
            if left and right:
                # 左右都检测到障碍物，停止
                print("\n左右均检测到障碍物，停止")
                t_stop(500)
                # 可添加后退逻辑
                # t_down(MOTOR_SPEED, 300)
                
            elif left:
                # 左侧有障碍物，右转避开
                print("\n左侧有障碍物，右转")
                t_right(MOTOR_SPEED, 300)
                
            elif right:
                # 右侧有障碍物，左转避开
                print("\n右侧有障碍物，左转")
                t_left(MOTOR_SPEED, 300)
                
            else:
                # 无障碍物，前进
                t_up(MOTOR_SPEED, 10)
            
            time.sleep(0.05)  # 检测间隔
            
    except Exception as e:
        print("发生错误: {0}".format(e))
        t_stop(0)
        GPIO.cleanup()

if __name__ == "__main__":
    main()
