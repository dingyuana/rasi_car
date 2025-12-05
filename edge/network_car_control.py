import socket
import threading
import time
import RPi.GPIO as GPIO
import signal
import sys

# 从driver.py导入电机控制相关定义和函数
PWMA = 18   # 左轮PWM控制
AIN1 = 22   # 左轮方向控制1
AIN2 = 27   # 左轮方向控制2
PWMB = 23   # 右轮PWM控制
BIN1 = 25   # 右轮方向控制1
BIN2 = 24   # 右轮方向控制2

# 电机速度（0-100）
MOTOR_SPEED = 50
TURN_SPEED = 40  # 转向速度，比直行速度稍慢

# 网络设置
HOST = '192.168.71.2'  # 小车服务器IP地址
PORT = 8888       # 监听端口

# 全局变量
pwm_a = None
pwm_b = None
server_socket = None
client_socket = None
is_running = True

class NetworkCarController:
    def __init__(self):
        self.setup_gpio()
        self.setup_server()
    
    def setup_gpio(self):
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
        
        print("GPIO初始化完成")
    
    def setup_server(self):
        """设置网络服务器"""
        global server_socket
        
        # 创建socket对象
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        # 绑定地址和端口
        server_socket.bind((HOST, PORT))
        
        # 开始监听，最大连接数为1
        server_socket.listen(1)
        
        print(f"网络控制服务器启动，监听 {HOST}:{PORT}")
        print("等待客户端连接...")
    
    def forward(self):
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
        print("小车前行")
    
    def backward(self):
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
        print("小车后退")
    
    def turn_left(self):
        """控制小车左转"""
        # 左轮向后，右轮向前实现左转
        GPIO.output(AIN1, GPIO.LOW)
        GPIO.output(AIN2, GPIO.HIGH)  # 左轮向后
        
        GPIO.output(BIN1, GPIO.HIGH)
        GPIO.output(BIN2, GPIO.LOW)  # 右轮向前
        
        # 设置转向速度
        pwm_a.ChangeDutyCycle(TURN_SPEED)
        pwm_b.ChangeDutyCycle(TURN_SPEED)
        print("小车左转")
    
    def turn_right(self):
        """控制小车右转"""
        # 左轮向前，右轮向后实现右转
        GPIO.output(AIN1, GPIO.HIGH)
        GPIO.output(AIN2, GPIO.LOW)  # 左轮向前
        
        GPIO.output(BIN1, GPIO.LOW)
        GPIO.output(BIN2, GPIO.HIGH)  # 右轮向后
        
        # 设置转向速度
        pwm_a.ChangeDutyCycle(TURN_SPEED)
        pwm_b.ChangeDutyCycle(TURN_SPEED)
        print("小车右转")
    
    def stop_motors(self):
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
    
    def handle_command(self, command):
        """处理接收到的命令"""
        command = command.strip().upper()
        
        if command == 'W':
            self.forward()
        elif command == 'S':
            self.backward()
        elif command == 'A':
            self.turn_left()
        elif command == 'D':
            self.turn_right()
        elif command == 'X':
            self.stop_motors()
        else:
            print(f"未知命令: {command}")
    
    def handle_client(self, client_socket, client_address):
        """处理客户端连接"""
        global is_running
        
        print(f"客户端 {client_address} 已连接")
        
        # 发送欢迎消息
        welcome_msg = "欢迎使用网络小车控制系统！\n"
        welcome_msg += "控制说明：\n"
        welcome_msg += "W - 前进\n"
        welcome_msg += "S - 后退\n"
        welcome_msg += "A - 左转\n"
        welcome_msg += "D - 右转\n"
        welcome_msg += "STOP - 停止\n"
        welcome_msg += "输入 'QUIT' 退出连接\n"
        
        try:
            client_socket.send(welcome_msg.encode('utf-8'))
            
            while is_running:
                # 接收客户端数据
                data = client_socket.recv(1024)
                
                if not data:
                    break
                
                command = data.decode('utf-8').strip()
                
                if command.upper() == 'QUIT':
                    print(f"客户端 {client_address} 请求断开连接")
                    break
                
                # 处理命令
                self.handle_command(command)
                
                # 发送确认消息
                response = f"命令已执行: {command}\n"
                client_socket.send(response.encode('utf-8'))
                
        except Exception as e:
            print(f"处理客户端 {client_address} 时发生错误: {e}")
        finally:
            # 停止电机
            self.stop_motors()
            # 关闭客户端连接
            client_socket.close()
            print(f"客户端 {client_address} 连接已关闭")
    
    def start_server(self):
        """启动服务器"""
        global server_socket, is_running
        
        try:
            while is_running:
                # 等待客户端连接
                client_socket, client_address = server_socket.accept()
                
                # 为每个客户端创建新线程
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket, client_address)
                )
                client_thread.daemon = True
                client_thread.start()
                
        except KeyboardInterrupt:
            print("\n接收到中断信号，正在关闭服务器...")
        except Exception as e:
            print(f"服务器运行时发生错误: {e}")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """清理资源"""
        global is_running, server_socket, pwm_a, pwm_b
        
        print("正在清理资源...")
        
        # 停止运行标志
        is_running = False
        
        # 停止电机
        self.stop_motors()
        
        # 停止PWM
        if pwm_a:
            pwm_a.stop()
        if pwm_b:
            pwm_b.stop()
        
        # 关闭服务器socket
        if server_socket:
            server_socket.close()
        
        # 清理GPIO
        GPIO.cleanup()
        
        print("资源清理完成")

def main():
    """主函数"""
    print("=== 网络小车控制系统 ===")
    print("按 Ctrl+C 停止程序")
    
    # 创建控制器实例
    controller = NetworkCarController()
    
    try:
        # 启动服务器
        controller.start_server()
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"程序运行时发生错误: {e}")
    finally:
        controller.cleanup()

if __name__ == "__main__":
    main()