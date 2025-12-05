import cv2
import mediapipe as mp

# 初始化MediaPipe手部检测
mp_hands = mp.solutions.hands
# 降低检测和跟踪置信度阈值，减少计算量
hands = mp_hands.Hands(
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
    max_num_hands=1  # 只检测一只手，减少计算
)
mp_draw = mp.solutions.drawing_utils

# 打开摄像头
cap = cv2.VideoCapture(0)

# 降低摄像头分辨率（根据实际情况调整）
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

# 控制处理频率（每n帧处理一次）
process_interval = 2  # 每2帧处理一次
frame_count = 0

while True:
    ret, frame = cap.read()
    if not ret:
        break
        
    frame = cv2.flip(frame, 1)
    frame_count += 1
    
    # 只在指定间隔的帧进行处理
    if frame_count % process_interval == 0:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = hands.process(rgb)
        
        # 如果检测到手部关键点，绘制它们
        if result.multi_hand_landmarks:
            for hand_landmarks in result.multi_hand_landmarks:
                mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
    else:
        # 非处理帧不进行检测，直接显示
        pass

    cv2.imshow("Hand Gesture Recognition (Optimized)", frame)
    
    # 增加等待时间，降低显示帧率
    if cv2.waitKey(30) & 0xFF == ord('q'):  # 30ms等待，约33fps
        break

# 释放资源
cap.release()
cv2.destroyAllWindows()
