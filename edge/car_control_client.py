import socket
import threading
import time
import msvcrt  # Windows下的键盘输入模块
import sys

class CarControlClient:
    def __init__(self, host='192.168.71.2', port=8888):
        self.host = host
        self.port = port
        self.client_socket = None
        self.is_connected = False
    
    def connect(self):
        """连接到服务器"""
        try:
            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.client_socket.connect((self.host, self.port))
            self.is_connected = True
            print(f"已连接到服务器 {self.host}:{self.port}")
            
            # 接收欢迎消息
            welcome_msg = self.client_socket.recv(1024).decode('utf-8')
            print(welcome_msg)
            
            return True
        except Exception as e:
            print(f"连接失败: {e}")
            return False
    
    def send_command(self, command):
        """发送命令到服务器"""
        if not self.is_connected:
            print("未连接到服务器")
            return False
        
        try:
            self.client_socket.send(command.encode('utf-8'))
            
            # 接收响应
            response = self.client_socket.recv(1024).decode('utf-8')
            print(response.strip())
            
            return True
        except Exception as e:
            print(f"发送命令失败: {e}")
            self.is_connected = False
            return False
    
    def disconnect(self):
        """断开连接"""
        if self.client_socket:
            try:
                self.send_command('QUIT')
                self.client_socket.close()
            except:
                pass
            finally:
                self.client_socket = None
                self.is_connected = False
                print("已断开连接")
    
    def get_single_key(self):
        """获取单个按键输入，无需按回车"""
        if msvcrt.kbhit():  # 检查是否有按键
            key = msvcrt.getch()  # 获取按键
            if key == b'\x03':  # Ctrl+C
                raise KeyboardInterrupt
            return key.decode('utf-8').upper()
        return None
    
    def interactive_control(self):
        """交互式控制界面 - 实时响应按键"""
        if not self.connect():
            return
        
        print("\n=== 实时控制模式 ===")
        print("直接按键盘控制小车，无需按回车：")
        print("W - 前进  S - 后退  A - 左转  D - 右转")
        print("X - 停止  Q - 退出")
        print("按 Ctrl+C 退出程序")
        
        try:
            while self.is_connected:
                key = self.get_single_key()
                
                if key is None:
                    time.sleep(0.01)  # 短暂休眠，避免CPU占用过高
                    continue
                
                if key == 'Q':
                    print("\n请求退出...")
                    break
                
                if key in ['W', 'S', 'A', 'D', 'X']:
                    self.send_command(key)
                else:
                    print(f"\n无效命令: {key}，请使用 W, S, A, D, X 或 Q")
                    
        except KeyboardInterrupt:
            print("\n控制被中断")
        finally:
            self.disconnect()

def main():
    """主函数"""
    print("=== 小车网络控制客户端 ===")
    print(f"默认连接地址: 192.168.71.2:8888")
    print("实时按键控制模式 - 无需按回车")
    
    # 创建客户端实例
    client = CarControlClient()
    
    # 启动交互式控制
    client.interactive_control()

if __name__ == "__main__":
    main()