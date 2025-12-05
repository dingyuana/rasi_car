# hal.py
import RPi.GPIO as GPIO
import time
import config

# 尝试导入舵机控制相关模块
try:
    from adafruit_servokit import ServoKit
    import board
    import busio
    SERVO_AVAILABLE = True
except ImportError:
    print("Warning: adafruit_servokit not available, servo control will be disabled")
    SERVO_AVAILABLE = False

class HardwareLayer:
    def __init__(self):
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        self.servo_available = SERVO_AVAILABLE
        self._init_motors()
        self._init_sensors()
        self._init_servos()
        self._init_buzzer()

    def _init_motors(self):
        # 初始化电机引脚
        for pin in [config.PWMA, config.AIN1, config.AIN2, 
                    config.PWMB, config.BIN1, config.BIN2]:
            GPIO.setup(pin, GPIO.OUT)
        
        self.pwm_a = GPIO.PWM(config.PWMA, 1000)
        self.pwm_b = GPIO.PWM(config.PWMB, 1000)
        self.pwm_a.start(0)
        self.pwm_b.start(0)

    def _init_sensors(self):
        # 红外循迹
        GPIO.setup(config.IR_TRACK_L, GPIO.IN)
        GPIO.setup(config.IR_TRACK_M, GPIO.IN)
        GPIO.setup(config.IR_TRACK_R, GPIO.IN)
        # 红外避障
        GPIO.setup(config.IR_OBSTACLE_L, GPIO.IN)
        GPIO.setup(config.IR_OBSTACLE_R, GPIO.IN)
        # 超声波
        GPIO.setup(config.TRIG_PIN, GPIO.OUT)
        GPIO.setup(config.ECHO_PIN, GPIO.IN)

    def _init_servos(self):
        if not self.servo_available:
            print("Servo initialization skipped: adafruit_servokit not available")
            return
        
        try:
            i2c = busio.I2C(board.SCL, board.SDA)
            self.kit = ServoKit(channels=16, i2c=i2c)
            # 根据 p9685.py 设置脉宽范围
            self.kit.servo[config.CAM_PAN_CH].set_pulse_width_range(300, 1200)
            self.kit.servo[config.CAM_TILT_CH].set_pulse_width_range(300, 1200)
            self.kit.servo[config.ULTRA_SCAN_CH].set_pulse_width_range(300, 1200)
        except Exception as e:
            print(f"Servo Init Error: {e}")

    def _init_buzzer(self):
        GPIO.setup(config.BUZZER_PIN, GPIO.OUT)

    # --- 电机控制 ---
    def motor_run(self, left_speed, right_speed):
        """
        控制电机 (速度范围 -100 到 100)
        """
        # 左轮
        if left_speed >= 0:
            GPIO.output(config.AIN1, GPIO.HIGH)
            GPIO.output(config.AIN2, GPIO.LOW)
            self.pwm_a.ChangeDutyCycle(left_speed)
        else:
            GPIO.output(config.AIN1, GPIO.LOW)
            GPIO.output(config.AIN2, GPIO.HIGH)
            self.pwm_a.ChangeDutyCycle(abs(left_speed))
            
        # 右轮
        if right_speed >= 0:
            GPIO.output(config.BIN1, GPIO.HIGH)
            GPIO.output(config.BIN2, GPIO.LOW)
            self.pwm_b.ChangeDutyCycle(right_speed)
        else:
            GPIO.output(config.BIN1, GPIO.LOW)
            GPIO.output(config.BIN2, GPIO.HIGH)
            self.pwm_b.ChangeDutyCycle(abs(right_speed))

    def motor_stop(self):
        GPIO.output(config.AIN1, GPIO.LOW)
        GPIO.output(config.AIN2, GPIO.LOW)
        GPIO.output(config.BIN1, GPIO.LOW)
        GPIO.output(config.BIN2, GPIO.LOW)
        self.pwm_a.ChangeDutyCycle(0)
        self.pwm_b.ChangeDutyCycle(0)

    # --- 舵机控制 ---
    def set_servo(self, channel, angle):
        if not self.servo_available:
            return
            
        if 0 <= angle <= 180:
            try:
                self.kit.servo[channel].angle = angle
            except:
                pass

    # --- 传感器读取 ---
    def get_ultrasonic_distance(self):
        GPIO.output(config.TRIG_PIN, GPIO.LOW)
        time.sleep(0.000002)
        GPIO.output(config.TRIG_PIN, GPIO.HIGH)
        time.sleep(0.00001)
        GPIO.output(config.TRIG_PIN, GPIO.LOW)
        
        start_time = time.time()
        timeout = start_time + 0.05
        while GPIO.input(config.ECHO_PIN) == GPIO.LOW:
            if time.time() > timeout: return -1
            start_time = time.time()

        end_time = time.time()
        while GPIO.input(config.ECHO_PIN) == GPIO.HIGH:
            if time.time() > timeout: return -1
            end_time = time.time()
            
        distance = (end_time - start_time) * 34320 / 2
        return round(distance, 2)

    def get_ir_track(self):
        # 0=白(无黑线), 1=黑(检测到线) - 根据 ir_line_tracking.py 逻辑反转
        # 假设传感器：黑线输出LOW(0)，白地输出HIGH(1)
        # 代码逻辑：not GPIO.input -> True(1) if LOW
        return [
            1 if not GPIO.input(config.IR_TRACK_L) else 0,
            1 if not GPIO.input(config.IR_TRACK_M) else 0,
            1 if not GPIO.input(config.IR_TRACK_R) else 0
        ]

    def get_ir_obstacle(self):
        # 1=有障碍, 0=无障碍
        return [
            1 if not GPIO.input(config.IR_OBSTACLE_L) else 0,
            1 if not GPIO.input(config.IR_OBSTACLE_R) else 0
        ]

    def beep(self, duration=0.1):
        GPIO.output(config.BUZZER_PIN, GPIO.HIGH)
        time.sleep(duration)
        GPIO.output(config.BUZZER_PIN, GPIO.LOW)

    def cleanup(self):
        self.motor_stop()
        GPIO.cleanup()