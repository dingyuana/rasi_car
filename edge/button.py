#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import RPi.GPIO as GPIO
import time
import signal
import sys

# 设置引脚编号模式为BCM
GPIO.setmode(GPIO.BCM)

# 定义按键、蜂鸣器和LED引脚
KEY_PIN = 19
BUZZER_PIN = 17
LED_D5 = 5
LED_D6 = 6

# 设置按键引脚为输入模式，启用下拉电阻
GPIO.setup(KEY_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
# 设置蜂鸣器引脚为输出模式
GPIO.setup(BUZZER_PIN, GPIO.OUT)
# 设置LED引脚为输出模式
GPIO.setup(LED_D5, GPIO.OUT)
GPIO.setup(LED_D6, GPIO.OUT)

# 创建PWM对象，设置频率为1000Hz
buzzer_pwm = GPIO.PWM(BUZZER_PIN, 1000)
# 初始占空比为0，蜂鸣器不发声
buzzer_pwm.start(0)

# 初始化LED状态
led_states = {
    LED_D5: False,
    LED_D6: False
}

def beep(duration_ms):
    """
    控制蜂鸣器以当前频率响duration_ms毫秒
    """
    buzzer_pwm.ChangeDutyCycle(50)
    time.sleep(duration_ms / 1000)
    buzzer_pwm.ChangeDutyCycle(0)

def toggle_leds():
    """
    切换LED灯状态
    """
    global led_states
    
    # 切换D5 LED状态
    led_states[LED_D5] = not led_states[LED_D5]
    GPIO.output(LED_D5, GPIO.HIGH if led_states[LED_D5] else GPIO.LOW)
    print(f"D5 LED: {'亮' if led_states[LED_D5] else '灭'}")
    
    # 切换D6 LED状态（与D5相反）
    led_states[LED_D6] = not led_states[LED_D6]
    GPIO.output(LED_D6, GPIO.HIGH if led_states[LED_D6] else GPIO.LOW)
    print(f"D6 LED: {'亮' if led_states[LED_D6] else '灭'}")

# 信号处理函数，用于捕获Ctrl+C，清理GPIO资源
def handle_signal(signo, frame):
    if signo == signal.SIGINT:
        print("\n程序已停止")
        # 关闭所有LED
        GPIO.output(LED_D5, GPIO.LOW)
        GPIO.output(LED_D6, GPIO.LOW)
        # 清理GPIO设置
        buzzer_pwm.stop()
        GPIO.cleanup()
        sys.exit(0)

# 设置信号捕获，处理Ctrl+C
signal.signal(signal.SIGINT, handle_signal)

try:
    print("按键 + 蜂鸣器 + LED测试，按下按键触发蜂鸣器响1秒并切换LED状态...")
    while True:
        if GPIO.input(KEY_PIN) == GPIO.HIGH:
            print("按键按下，蜂鸣器响，LED状态切换")
            beep(300)
            toggle_leds()
            time.sleep(0.2)  # 防抖动
except KeyboardInterrupt:
    buzzer_pwm.stop()
    GPIO.cleanup()
    print("程序结束")