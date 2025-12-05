#!/usr/bin/python3  
# coding=utf-8  
# 本段代码实现红外传感器检测功能，检测到信号时蜂鸣器长鸣一声
# 仅保留传感器检测和蜂鸣器功能，无电机控制
# 代码使用BCM编码方式

import RPi.GPIO as GPIO  
import time  
import sys 

# 红外传感器引脚定义
T_SensorRight = 26
T_SensorLeft  = 13

# 按钮和LED引脚定义
BtnPin  = 19
Gpin    = 5
Rpin    = 6

# 蜂鸣器引脚定义
BUZZER_PIN = 17

# 全局变量用于避免重复触发蜂鸣器
left_beep_triggered = False
right_beep_triggered = False
 
# 蜂鸣器长鸣函数
def long_beep():
    """蜂鸣器长鸣1秒"""
    buzzer_pwm.ChangeDutyCycle(50)  # 开启蜂鸣器（占空比50%）
    time.sleep(1)                   # 持续1秒
    buzzer_pwm.ChangeDutyCycle(0)   # 关闭蜂鸣器
        
def keysacn():
    """按键扫描函数"""
    val = GPIO.input(BtnPin)
    while GPIO.input(BtnPin) == False:
        val = GPIO.input(BtnPin)
    while GPIO.input(BtnPin) == True:
        time.sleep(0.01)
        val = GPIO.input(BtnPin)
        if val == True:
            GPIO.output(Rpin, 1)
            while GPIO.input(BtnPin) == False:
                GPIO.output(Rpin, 0)
        else:
            GPIO.output(Rpin, 0)
            
def setup():
    """初始化设置"""
    global buzzer_pwm  # 声明全局变量
    
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)       # 按BCM编号方式设置GPIO
    GPIO.setup(Gpin, GPIO.OUT)   # 设置绿色LED引脚为输出模式
    GPIO.setup(Rpin, GPIO.OUT)   # 设置红色LED引脚为输出模式
    # 设置按钮引脚为输入模式，上拉到高电平(3.3V)
    GPIO.setup(BtnPin, GPIO.IN, pull_up_down=GPIO.PUD_UP)    
    # 红外传感器引脚设置
    GPIO.setup(T_SensorRight, GPIO.IN)
    GPIO.setup(T_SensorLeft, GPIO.IN)
    
    # 蜂鸣器设置
    GPIO.setup(BUZZER_PIN, GPIO.OUT)
    buzzer_pwm = GPIO.PWM(BUZZER_PIN, 1000)  # 创建PWM对象，频率1000Hz
    buzzer_pwm.start(0)  # 初始化PWM，占空比0（不发声）
    
if __name__ == '__main__':
    setup()
    print("程序启动，等待按键触发...")
    # keysacn()  # 等待按键触发
    print("开始检测，按Ctrl+C退出")
    
    try:
        while True:
            # 读取红外传感器状态
            SR = GPIO.input(T_SensorRight)
            SL = GPIO.input(T_SensorLeft)
            
            # 检测左侧传感器信号并控制蜂鸣器
            if SL == True:
                if not left_beep_triggered:
                    print("左侧检测到障碍物，蜂鸣器长鸣")
                    long_beep()
                    left_beep_triggered = True  # 标记已触发
            else:
                left_beep_triggered = False  # 无障碍物时重置标记
            
            # 检测右侧传感器信号并控制蜂鸣器
            if SR == True:
                if not right_beep_triggered:
                    print("右侧检测到障碍物，蜂鸣器长鸣")
                    long_beep()
                    right_beep_triggered = True  # 标记已触发
            else:
                right_beep_triggered = False  # 无障碍物时重置标记
            
            time.sleep(0.1)  # 短暂延时，避免频繁检测
            
    except KeyboardInterrupt:  # 当按下'Ctrl+C'时，执行清理操作
        buzzer_pwm.stop()  # 停止蜂鸣器PWM
        GPIO.cleanup()     # 清理GPIO资源
        print("\n程序已停止")
