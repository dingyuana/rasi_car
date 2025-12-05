#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TS90A 舵机三通道测试：
PWM12 / PWM13：0-180° 往返
PWM14：0-90°   往返

使用 adafruit-circuitpython-pca9685 和 adafruit-circuitpython-servokit 库
"""

import time
# 导入新的 Adafruit CircuitPython 库
import board
import busio
# 导入 ServoKit，它是 Adafruit_PCA9685 最方便的替代品，直接提供舵机控制
from adafruit_servokit import ServoKit

# --- 初始化 ServoKit ---
# 默认 I2C 地址是 0x40，这是 PCA9685 的标准地址。
# 使用 ServoKit，我们不再需要手动处理 set_pwm_freq 和 set_pwm。
# ServoKit 默认控制 16 个通道 (0-15)，因此我们设置 channels=16。
# 注意：在 Raspberry Pi 上，I2C 会自动通过 'board' 和 'busio' 设置。

# 创建 I2C 对象
i2c = busio.I2C(board.SCL, board.SDA)

# 使用 I2C 对象初始化 ServoKit (默认地址 0x40)
# 此对象将自动管理频率设置 (默认 50Hz，适用于大多数舵机)
kit = ServoKit(channels=16, i2c=i2c)

# --- 配置您的舵机通道 ---
# 我们使用 ServoKit 的 servo 数组，通过索引访问通道。
# 您的原通道号 CH12, CH13, CH14 对应 kit.servo[12], kit.servo[13], kit.servo[14]

CH12, CH13, CH14 = 12, 13, 14

# --- 舵机参数（不再需要 PULSE_MIN/MAX，因为 kit.servo 默认使用角度）---
# 只需要为 TS90A 设置其最小和最大角度的脉冲宽度（如果默认不准确）
# 默认脉冲范围 (500us 到 2500us) 通常对应 0-180°。
# 如果默认不准确，您可以在初始化后手动设置：
# kit.servo[CH12].set_pulse_width_range(min_pulse=500, max_pulse=2500)

# 如果您的 TS90A 脉冲范围是 150-600 (对应 4096 范围)，即 300us-1200us
# 那么默认的 500-2500us (0-180度) 可能会不适用。
# 如果您确定 150-600 是您旧代码中正确的范围（对应 4096 计数），
# 并且它在 50Hz (20ms) 下代表 300us 到 1200us，您可以这样设置：
kit.servo[CH12].set_pulse_width_range(min_pulse=300, max_pulse=1200)
kit.servo[CH13].set_pulse_width_range(min_pulse=300, max_pulse=1200)
kit.servo[CH14].set_pulse_width_range(min_pulse=300, max_pulse=1200)


def set_angle(ch, ang, limit=180):
    """通用角度设置，直接使用 ServoKit 的角度 API"""
    # 确保角度在 0 和 limit 之间
    ang = max(0, min(limit, ang))
    
    # ServoKit API: 直接设置角度，无需计算脉冲
    kit.servo[ch].angle = ang

def sweep(ch, max_angle=180, loops=3, step=5):
    """指定通道的往返摆动"""
    print(f"  > 通道 {ch} 摆动 ({max_angle}° max)")
    for _ in range(loops):
        # 0 到 max_angle
        for a in range(0, max_angle + 1, step):
            set_angle(ch, a, limit=max_angle)
            time.sleep(0.02)
        
        # max_angle 到 0
        for a in range(max_angle, -1, -step):
            set_angle(ch, a, limit=max_angle)
            time.sleep(0.02)

def home(ch):
    """回中并停止"""
    print(f"  > 通道 {ch} 回中并停止")
    # 回到 90 度
    kit.servo[ch].angle = 90
    time.sleep(0.5)
    
    # 停止 PWM 输出，释放舵机
    kit.servo[ch].angle = None

def main():
    try:
        print("开始测试 PWM12 …")
        sweep(CH12, max_angle=180)
        home(CH12)

        print("开始测试 PWM13 …")
        sweep(CH13, max_angle=180)
        home(CH13)

        print("开始测试 PWM14（0-90°）…")
        # 由于 TS90A 脉冲范围限制，0-90° 摆动使用 limit=90
        # 如果您使用 kit.servo[CH14].set_pulse_width_range(300, 750) 则无需 limit
        sweep(CH14, max_angle=90) 
        home(CH14)

        print("全部测试完成，所有通道已回中并停止。")
    except KeyboardInterrupt:
        print("\n测试被用户中断。")
    except Exception as e:
        print(f"发生错误: {e}")
    finally:
        # 确保所有通道停止 PWM 输出
        print("清理并停止所有通道...")
        for ch in (CH12, CH13, CH14):
            # 将 angle 设置为 None 是停止 PWM 输出的标准方法
            kit.servo[ch].angle = None 

if __name__ == "__main__":
    main()