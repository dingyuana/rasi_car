#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import RPi.GPIO as GPIO
import time
import signal
import sys

# 超声波传感器引脚定义（WiringPi编号对应）
# Trig对应WiringPi 28，Echo对应WiringPi 29
# 转换为BCM模式：28->GPIO20, 29->GPIO21
TRIG = 20
ECHO = 21

# 电机控制引脚定义（WiringPi编号）
# 转换为BCM模式
PWMA = 18   # WiringPi 1 -> BCM 18
AIN2 = 27   # WiringPi 2 -> BCM 27
AIN1 = 22   # WiringPi 3 -> BCM 22
PWMB = 23   # WiringPi 4 -> BCM 23
BIN2 = 24   # WiringPi 5 -> BCM 24
BIN1 = 25   # WiringPi 6 -> BCM 25

# 全局变量
pwm_a = None
pwm_b = None

def handle_signal(signo, frame):
    """信号处理函数，捕获Ctrl+C退出"""
    print("\n程序已停止")
    t_stop(0)
    GPIO.cleanup()
    sys.exit(0)

def setup():
    """初始化GPIO设置"""
    # 使用BCM模式（对应GPIO编号）
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    
    # 超声波引脚设置
    GPIO.setup(TRIG, GPIO.OUT)
    GPIO.setup(ECHO, GPIO.IN)
    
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
    
    time.sleep(t_time / 1000.0)  # 转换为秒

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

def t_down(speed, t_time):
    """后退"""
    GPIO.output(AIN2, GPIO.HIGH)
    GPIO.output(AIN1, GPIO.LOW)
    pwm_a.ChangeDutyCycle(speed)
    
    GPIO.output(BIN2, GPIO.HIGH)
    GPIO.output(BIN1, GPIO.LOW)
    pwm_b.ChangeDutyCycle(speed)
    
    time.sleep(t_time / 1000.0)

def t_left(speed, t_time):
    """左转"""
    # 左轮后退，右轮前进实现左转
    GPIO.output(AIN2, GPIO.HIGH)
    GPIO.output(AIN1, GPIO.LOW)
    pwm_a.ChangeDutyCycle(speed)
    
    GPIO.output(BIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.HIGH)
    pwm_b.ChangeDutyCycle(speed)
    
    time.sleep(t_time / 1000.0)

def t_right(speed, t_time):
    """右转"""
    # 左轮前进，右轮后退实现右转
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(AIN1, GPIO.HIGH)
    pwm_a.ChangeDutyCycle(speed)
    
    GPIO.output(BIN2, GPIO.HIGH)
    GPIO.output(BIN1, GPIO.LOW)
    pwm_b.ChangeDutyCycle(speed)
    
    time.sleep(t_time / 1000.0)

def dis_measure():
    """测量距离（厘米）"""
    # 发送10us的触发信号
    GPIO.output(TRIG, GPIO.LOW)
    time.sleep(0.000002)
    GPIO.output(TRIG, GPIO.HIGH)
    time.sleep(0.00001)
    GPIO.output(TRIG, GPIO.LOW)
    
    # 等待回波信号
    # 记录高电平开始时间
    start_time = time.time()
    timeout = start_time + 0.1  # 100ms超时
    while GPIO.input(ECHO) == GPIO.LOW:
        start_time = time.time()
        if start_time > timeout:
            return 1000  # 超时返回大值
    
    # 记录高电平结束时间
    end_time = time.time()
    timeout = end_time + 0.1
    while GPIO.input(ECHO) == GPIO.HIGH:
        end_time = time.time()
        if end_time > timeout:
            return 1000  # 超时返回大值
    
    # 计算距离
    duration = end_time - start_time
    distance = duration * 34320 / 2  # 声速34320 cm/s
    return round(distance, 2)

def main():
    try:
        setup()
        # 注册信号处理
        signal.signal(signal.SIGINT, handle_signal)
        
        print("超声波避障程序启动，按Ctrl+C停止...")
        
        while True:
            dis = dis_measure()
            # 将f-string改为format方法，兼容低版本Python
            print("distance = {0:.2f} cm".format(dis))
            
            if dis < 30 and dis > 0:  # 检测到障碍物（小于30cm）
                t_down(50, 300)  # 后退300ms
                t_left(50, 300)  # 左转300ms
            else:
                t_up(50, 10)  # 前进10ms
            
    except Exception as e:
        # 同样修改错误信息的格式化方式
        print("发生错误: {0}".format(e))
        t_stop(0)
        GPIO.cleanup()

if __name__ == "__main__":
    main()
