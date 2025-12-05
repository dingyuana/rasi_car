import RPi.GPIO as GPIO
import time
import signal
import sys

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
TURN_SPEED = 40  # 转向速度，比直行速度稍慢

# 信号处理函数：捕获Ctrl+C，停止电机并清理资源
def handle_signal(signo, frame):
    print("\n程序已停止")
    stop_motors()
    GPIO.cleanup()
    sys.exit(0)

def setup_gpio():
    """初始化GPIO设置"""
    GPIO.setmode(GPIO.BCM)
    
    # 设置所有电机控制引脚为输出模式
    GPIO.setup(PWMA, GPIO.OUT)
    GPIO.setup(AIN1, GPIO.OUT)
    GPIO.setup(AIN2, GPIO.OUT)
    GPIO.setup(PWMB, GPIO.OUT)
    GPIO.setup(BIN1, GPIO.OUT)
    GPIO.setup(BIN2, GPIO.OUT)
    
    # 初始化PWM，频率设置为1000Hz
    global pwm_a, pwm_b
    pwm_a = GPIO.PWM(PWMA, 1000)
    pwm_b = GPIO.PWM(PWMB, 1000)
    
    # 启动PWM，初始占空比为0（电机不转）
    pwm_a.start(0)
    pwm_b.start(0)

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

def turn_left():
    """控制小车左转"""
    # 左轮向后，右轮向前实现左转
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.HIGH)  # 左轮向后
    
    GPIO.output(BIN1, GPIO.HIGH)
    GPIO.output(BIN2, GPIO.LOW)  # 右轮向前
    
    # 设置转向速度
    pwm_a.ChangeDutyCycle(TURN_SPEED)
    pwm_b.ChangeDutyCycle(TURN_SPEED)
    print(f"小车左转，速度：{TURN_SPEED}%")

def turn_right():
    """控制小车右转"""
    # 左轮向前，右轮向后实现右转
    GPIO.output(AIN1, GPIO.HIGH)
    GPIO.output(AIN2, GPIO.LOW)  # 左轮向前
    
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.HIGH)  # 右轮向后
    
    # 设置转向速度
    pwm_a.ChangeDutyCycle(TURN_SPEED)
    pwm_b.ChangeDutyCycle(TURN_SPEED)
    print(f"小车右转，速度：{TURN_SPEED}%")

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

def main():
    try:
        # 初始化GPIO
        setup_gpio()
        
        # 注册信号处理
        signal.signal(signal.SIGINT, handle_signal)
        
        print("小车运动控制程序启动，按Ctrl+C停止...")
        print("3秒后开始运动...")
        time.sleep(3)
        
        # 前行3秒
        print("=== 测试前行 ===")
        forward()
        time.sleep(3)
        
        # 短暂停止
        stop_motors()
        time.sleep(0.5)  # 停顿0.5秒，避免方向切换时电流冲击
        
        # 后退3秒
        print("=== 测试后退 ===")
        backward()
        time.sleep(3)
        
        # 短暂停止
        stop_motors()
        time.sleep(0.5)
        
        # 左转2秒
        print("=== 测试左转 ===")
        turn_left()
        time.sleep(2)
        
        # 短暂停止
        stop_motors()
        time.sleep(0.5)
        
        # 右转2秒
        print("=== 测试右转 ===")
        turn_right()
        time.sleep(2)
        
        # 最终停止
        stop_motors()
        print("所有运动测试结束")
        
        # 清理资源
        pwm_a.stop()
        pwm_b.stop()
        GPIO.cleanup()
        
    except Exception as e:
        print(f"发生错误：{e}")
        stop_motors()
        GPIO.cleanup()

if __name__ == "__main__":
    main()
