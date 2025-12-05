import RPi.GPIO as GPIO
import time
import signal
import sys

# 定义LED对应的GPIO编号（BCM模式）
# 对应原C代码中的GPIO5和GPIO6
LED_D5 = 5
LED_D6 = 6

# 信号处理函数，用于捕获Ctrl+C，清理GPIO资源
def handle_signal(signo, frame):
    if signo == signal.SIGINT:
        print("\n程序已停止")
        # 关闭所有LED
        GPIO.output(LED_D5, GPIO.LOW)
        GPIO.output(LED_D6, GPIO.LOW)
        # 清理GPIO设置
        GPIO.cleanup()
        sys.exit(0)

def main():
    try:
        # 设置GPIO模式为BCM（对应GPIO编号）
        GPIO.setmode(GPIO.BCM)
        
        # 设置信号捕获，处理Ctrl+C
        signal.signal(signal.SIGINT, handle_signal)
        
        # 设置引脚为输出模式
        GPIO.setup(LED_D5, GPIO.OUT)
        GPIO.setup(LED_D6, GPIO.OUT)
        
        print("D5和D6开始分别闪烁，按Ctrl+C停止...")
        
        while True:
            # D5闪烁：亮1秒，灭1秒
            GPIO.output(LED_D5, GPIO.HIGH)
            print("D5亮")
            time.sleep(1)  # 延迟1秒
            
            GPIO.output(LED_D5, GPIO.LOW)
            print("D5灭")
            time.sleep(1)
            
            # D6闪烁：亮1秒，灭1秒
            GPIO.output(LED_D6, GPIO.HIGH)
            print("D6亮")
            time.sleep(1)
            
            GPIO.output(LED_D6, GPIO.LOW)
            print("D6灭")
            time.sleep(1)
            
    except Exception as e:
        print(f"发生错误: {e}")
        GPIO.cleanup()

if __name__ == "__main__":
    main()
