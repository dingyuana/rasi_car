import RPi.GPIO as GPIO
import time
import signal
import sys

# -------------------------- 硬件参数定义 --------------------------
BUZZER_PIN = 17  # 蜂鸣器控制引脚（BCM模式）
ALARM_FREQ = 1000  # 基础报警频率（Hz）
ALARM_DURATION = 0.3  # 报警短响时长（秒）
PAUSE_DURATION = 0.5  # 报警间隔时长（秒）

# -------------------------- 音调定义（音乐播放用） --------------------------
CL1, CL2, CL3 = 131, 147, 165
CM1, CM2, CM3, CM4, CM5, CM6, CM7 = 262, 294, 330, 350, 393, 441, 495
CH1 = 525

# 《小星星》简谱（音调和节拍）
song = [CM1, CM1, CM5, CM5, CM6, CM6, CM5,
        CM4, CM4, CM3, CM3, CM2, CM2, CM1,
        CM5, CM5, CM4, CM4, CM3, CM3, CM2,
        CM5, CM5, CM4, CM4, CM3, CM3, CM2,
        CM1, CM1, CM5, CM5, CM6, CM6, CM5,
        CM4, CM4, CM3, CM3, CM2, CM2, CM1]

beat = [1, 1, 1, 1, 1, 1, 2,
        1, 1, 1, 1, 1, 1, 2,
        1, 1, 1, 1, 1, 1, 2,
        1, 1, 1, 1, 1, 1, 2,
        1, 1, 1, 1, 1, 1, 2,
        1, 1, 1, 1, 1, 1, 2]

# -------------------------- 信号处理与初始化 --------------------------
def handle_interrupt(signo, frame):
    """捕获Ctrl+C，清理GPIO资源"""
    print("\n程序已停止，清理资源...")
    if 'pwm' in globals():
        pwm.stop()
    GPIO.cleanup()
    sys.exit(0)

def buzzer_init():
    """初始化蜂鸣器GPIO与PWM"""
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(BUZZER_PIN, GPIO.OUT)
    global pwm
    pwm = GPIO.PWM(BUZZER_PIN, ALARM_FREQ)
    pwm.start(0)  # 初始不发声

# -------------------------- 功能函数 --------------------------
def alarm():
    """基础报警：短响循环"""
    print("进入基础报警模式，按Ctrl+C停止...")
    while True:
        pwm.ChangeDutyCycle(50)
        time.sleep(ALARM_DURATION)
        pwm.ChangeDutyCycle(0)
        time.sleep(PAUSE_DURATION)

def play_music():
    """播放《小星星》"""
    print("进入音乐播放模式，按Ctrl+C停止...")
    while True:
        print("播放音乐...")
        for i in range(len(song)):
            pwm.ChangeFrequency(song[i])
            pwm.ChangeDutyCycle(50)
            time.sleep(beat[i] * 0.5)
            pwm.ChangeDutyCycle(0)
            time.sleep(0.1)
        time.sleep(2)

def morse_code_sos():
    """发送SOS摩尔斯电码"""
    print("进入SOS报警模式，按Ctrl+C停止...")
    t = 0.2
    sos_code = ['.', '.', '.', ' ', '-', '-', '-', ' ', '.', '.', '.']
    while True:
        print("发送SOS信号...")
        for code in sos_code:
            if code == '.':
                pwm.ChangeFrequency(800)
                pwm.ChangeDutyCycle(50)
                time.sleep(t)
                pwm.ChangeDutyCycle(0)
                time.sleep(t)
            elif code == '-':
                pwm.ChangeFrequency(800)
                pwm.ChangeDutyCycle(50)
                time.sleep(3*t)
                pwm.ChangeDutyCycle(0)
                time.sleep(t)
            elif code == ' ':
                time.sleep(2*t)
        time.sleep(3)

# -------------------------- 主程序 --------------------------
if __name__ == "__main__":
    # 注册中断处理
    signal.signal(signal.SIGINT, handle_interrupt)
    # 初始化蜂鸣器
    buzzer_init()
    
    # 选择功能模式
    print("请选择功能模式：")
    print("1 - 基础报警（短响循环）")
    print("2 - 播放《小星星》")
    print("3 - SOS摩尔斯电码报警")
    mode = input("输入模式编号（1/2/3）：")
    
    # 执行对应功能
    if mode == '1':
        alarm()
    elif mode == '2':
        play_music()
    elif mode == '3':
        morse_code_sos()
    else:
        print("无效模式！")
        pwm.stop()
        GPIO.cleanup()