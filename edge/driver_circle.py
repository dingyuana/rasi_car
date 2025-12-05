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

# 红外循迹探头引脚定义
LEFT_IR = 13    # 左红外探头
RIGHT_IR = 26   # 右红外探头

# 电机速度（0-100）
MOTOR_SPEED = 40  # 直行速度改为40
TURN_SPEED = 30   # 转弯速度改为30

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
    
    # 设置红外探头引脚为输入模式
    GPIO.setup(LEFT_IR, GPIO.IN)
    GPIO.setup(RIGHT_IR, GPIO.IN)
    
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
    GPIO.output(AIN2, GPIO.HIGH)
    GPIO.output(BIN1, GPIO.HIGH)
    GPIO.output(BIN2, GPIO.LOW)
    
    # 设置电机速度（转弯速度）
    pwm_a.ChangeDutyCycle(TURN_SPEED)
    pwm_b.ChangeDutyCycle(TURN_SPEED)
    print(f"小车左转，速度：{TURN_SPEED}%")

def turn_right():
    """控制小车右转"""
    # 左轮向前，右轮向后实现右转
    GPIO.output(AIN1, GPIO.HIGH)
    GPIO.output(AIN2, GPIO.LOW)
    GPIO.output(BIN1, GPIO.LOW)
    GPIO.output(BIN2, GPIO.HIGH)
    
    # 设置电机速度（转弯速度）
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

def drive_forward_circle():
    """前进转一圈"""
    print("开始前进转一圈...")
    # 前进一段时间
    forward()
    time.sleep(2)
    
    # 右转90度
    turn_right()
    time.sleep(0.8)  # 调整时间以实现90度转弯
    
    # 前进一段时间
    forward()
    time.sleep(2)
    
    # 右转90度
    turn_right()
    time.sleep(0.8)
    
    # 前进一段时间
    forward()
    time.sleep(2)
    
    # 右转90度
    turn_right()
    time.sleep(0.8)
    
    # 前进一段时间
    forward()
    time.sleep(2)
    
    # 右转90度完成一圈
    turn_right()
    time.sleep(0.8)
    
    stop_motors()
    print("前进转一圈完成")

def drive_backward_circle():
    """后退转一圈"""
    print("开始后退转一圈...")
    # 后退一段时间
    backward()
    time.sleep(2)
    
    # 左转90度
    turn_left()
    time.sleep(0.8)  # 调整时间以实现90度转弯
    
    # 后退一段时间
    backward()
    time.sleep(2)
    
    # 左转90度
    turn_left()
    time.sleep(0.8)
    
    # 后退一段时间
    backward()
    time.sleep(2)
    
    # 左转90度
    turn_left()
    time.sleep(0.8)
    
    # 后退一段时间
    backward()
    time.sleep(2)
    
    # 左转90度完成一圈
    turn_left()
    time.sleep(0.8)
    
    stop_motors()
    print("后退转一圈完成")

def read_ir_sensors():
    """读取红外传感器状态
    转换为：True表示检测到白线，False表示检测到黑色
    返回：(左红外状态, 右红外状态)
    """
    # 读取红外传感器值（黑线时LOW，白线时HIGH）
    left_ir_value = GPIO.input(LEFT_IR)
    right_ir_value = GPIO.input(RIGHT_IR)
    
    # 转换为：True表示检测到白线，False表示检测到黑色
    left_detected = not left_ir_value  # LOW(黑线)→False, HIGH(白线)→True
    right_detected = not right_ir_value
    
    return left_detected, right_detected

def line_tracking():
    """红外循迹主函数"""
    print("开始红外循迹...")
    
    try:
        while True:
            # 读取红外传感器状态
            left_ir, right_ir = read_ir_sensors()
            
            # 根据红外传感器状态控制小车
            if left_ir and right_ir:  # 左白右白，直行
                forward()
                print("双白 - 直行")
            elif not left_ir and right_ir:  # 左黑右白，右转
                turn_right()
                print("左黑右白 - 右转")
            elif left_ir and not right_ir:  # 左白右黑，左转
                turn_left()
                print("左白右黑 - 左转")
            elif not left_ir and not right_ir:  # 双黑，停止
                stop_motors()
                print("双黑 - 停止")
                break  # 检测到停止线，退出循迹
            
            # 短暂延时，避免过于频繁的检测
            time.sleep(0.1)
            
    except KeyboardInterrupt:
        print("\n循迹被用户中断")
    except Exception as e:
        print(f"循迹过程中发生错误：{e}")
    finally:
        stop_motors()
        print("红外循迹结束")

def main():
    try:
        # 初始化GPIO
        setup_gpio()
        
        # 注册信号处理
        signal.signal(signal.SIGINT, handle_signal)
        
        print("小车红外循迹程序启动，按Ctrl+C停止...")
        print("左红外: GPIO13, 右红外: GPIO26")
        print("状态说明: 1=检测到白线, 0=检测到黑色")
        print("3秒后开始红外循迹...")
        time.sleep(3)
        
        # 直接进入红外循迹模式
        line_tracking()
        
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"发生错误：{e}")
    finally:
        stop_motors()
        pwm_a.stop()
        pwm_b.stop()
        GPIO.cleanup()
        print("程序结束")

if __name__ == "__main__":
    main()