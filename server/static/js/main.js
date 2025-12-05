/**
 * 完整修复版 main.js
 * 包含：WebSocket防抖、图表优化、控制面板状态保护
 */

// ==================== 1. 全局变量 ====================
let selectedDevice = null;
let websocket = null;
let currentWsClientId = null; // 记录当前连接的设备ID
let isConnecting = false;     // WebSocket 连接锁

// 图表相关
let distanceChart = null;
let speedChart = null;

// 图表数据缓存 (使用对象管理，防止数组混乱)
const chartData = {
    labels: [],
    distance: [],
    speedLeft: [],
    speedRight: []
};

// 后端配置
const API_PORT = '8000'; // 确保这里与你的 Python/Node 后端端口一致

// ==================== 2. 初始化流程 ====================
document.addEventListener('DOMContentLoaded', function() {
    console.log('系统初始化...');
    
    // 初始化图表
    initCharts();
    
    // 立即加载一次设备
    loadDevices();
    
    // 定期刷新设备列表 (每1秒)
    // 注意：这里只更新列表数据，WebSocket连接由内部逻辑判断是否需要重连
    setInterval(loadDevices, 1000);
    
    // 定期更新UI时间 (每1秒)
    setInterval(updateTime, 1000);
    
    // 定期发送心跳包 (每25秒，比协议要求的30秒提前5秒)
    setInterval(sendHeartbeat, 25000);
});

// ==================== 3. 图表逻辑 ====================
function initCharts() {
    const distanceEl = document.getElementById('distance-chart');
    const speedEl = document.getElementById('speed-chart');
    
    if (!distanceEl || !speedEl) return;

    // --- 超声波距离图表 ---
    distanceChart = new Chart(distanceEl.getContext('2d'), {
        type: 'line',
        data: {
            labels: chartData.labels,
            datasets: [{
                label: '距离 (cm)',
                data: chartData.distance,
                borderColor: '#0d6efd',
                backgroundColor: 'rgba(13, 110, 253, 0.1)',
                borderWidth: 2,
                fill: true,
                tension: 0.3 // 稍微平滑一点
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false, // 禁用动画以提升性能
            scales: {
                y: { beginAtZero: true },
                x: { ticks: { maxTicksLimit: 8 } }
            }
        }
    });

    // --- 电机速度图表 ---
    speedChart = new Chart(speedEl.getContext('2d'), {
        type: 'line',
        data: {
            labels: chartData.labels,
            datasets: [{
                label: '左电机',
                data: chartData.speedLeft,
                borderColor: '#198754',
                backgroundColor: 'rgba(25, 135, 84, 0.1)',
                borderWidth: 2,
                tension: 0.3
            }, {
                label: '右电机',
                data: chartData.speedRight,
                borderColor: '#dc3545',
                backgroundColor: 'rgba(220, 53, 69, 0.1)',
                borderWidth: 2,
                tension: 0.3
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            scales: {
                y: { min: -100, max: 100 },
                x: { ticks: { maxTicksLimit: 8 } }
            }
        }
    });
}

function updateChartData(distance, leftSpeed, rightSpeed) {
    if (!distanceChart || !speedChart) return;

    const maxPoints = 20; // 图表保留最近20个点
    const now = new Date().toLocaleTimeString();

    // 推入新数据
    chartData.labels.push(now);
    chartData.distance.push(distance);
    chartData.speedLeft.push(leftSpeed);
    chartData.speedRight.push(rightSpeed);

    // 移除旧数据
    if (chartData.labels.length > maxPoints) {
        chartData.labels.shift();
        chartData.distance.shift();
        chartData.speedLeft.shift();
        chartData.speedRight.shift();
    }

    // 更新图表 (模式: none 不做动画，提高实时性)
    distanceChart.update('none');
    speedChart.update('none');
}

// ==================== 4. 设备管理 ====================
async function loadDevices() {
    try {
        // 使用新的API端点
        const response = await fetch('/api/v1/devices'); 
        if (!response.ok) throw new Error('API响应异常');
        
        const data = await response.json();
        const devices = data.devices || [];
        
        updateDeviceOverview(devices);
        updateDeviceList(devices);
        
        // 自动选择逻辑
        if (selectedDevice) {
            // 如果已有选中设备，更新数据
            const current = devices.find(d => d.client_id === selectedDevice.client_id);
            if (current) {
                // 保留旧状态以防闪烁，合并新状态
                selectedDevice = { ...selectedDevice, ...current };
                displayDeviceInfo(selectedDevice);
                // 检查连接
                checkAndConnectWebSocket(selectedDevice.client_id);
            }
        } else if (devices.length > 0) {
            // 默认选中第一个
            selectDevice(devices[0]);
        }
    } catch (error) {
        console.error('获取设备列表失败:', error);
        // 降级使用旧版API
        try {
            const response = await fetch('/api/devices');
            if (!response.ok) throw new Error('旧版API响应异常');
            
            const devices = await response.json();
            updateDeviceOverview(devices);
            updateDeviceList(devices);
        } catch (oldError) {
            console.error('使用旧版API获取设备列表失败:', oldError);
        }
    }
}

function updateDeviceOverview(devices) {
    const safeSet = (id, val) => { const el = document.getElementById(id); if(el) el.textContent = val; };
    
    safeSet('total-devices', devices.length);
    safeSet('online-devices', devices.filter(d => d.online).length);
    safeSet('active-devices', devices.filter(d => d.status && Object.keys(d.status).length > 0).length);
}

function updateDeviceList(devices) {
    const listEl = document.getElementById('device-list');
    if (!listEl) return;
    
    // 获取当前选中的设备ID
    const currentSelectedId = selectedDevice ? selectedDevice.client_id : null;
    
    // 遍历现有设备项，更新状态而不是完全重建
    const existingItems = Array.from(listEl.children);
    
    devices.forEach((device, index) => {
        let item;
        const isActive = currentSelectedId === device.client_id;
        
        // 检查是否已存在对应的设备项
        if (index < existingItems.length) {
            item = existingItems[index];
            // 更新现有项的内容和状态
            item.className = `list-group-item list-group-item-action ${isActive ? 'active' : ''}`;
            const statusIndicator = item.querySelector('.status-indicator');
            if (statusIndicator) {
                statusIndicator.className = `status-indicator ${device.online ? 'status-online' : 'status-offline'}`;
            }
            const nameElement = item.querySelector('span:nth-child(2)');
            if (nameElement) {
                nameElement.textContent = device.name || device.client_id;
            }
            const statusElement = item.querySelector('.float-end');
            if (statusElement) {
                statusElement.innerHTML = device.online ? '<span class="text-success">在线</span>' : '<span class="text-muted">离线</span>';
            }
        } else {
            // 创建新项
            item = document.createElement('a');
            item.className = `list-group-item list-group-item-action ${isActive ? 'active' : ''}`;
            item.href = '#';
            item.onclick = (e) => selectDevice(device, e);
            
            item.innerHTML = `
                <span class="status-indicator ${device.online ? 'status-online' : 'status-offline'}"></span>
                <span>${device.name || device.client_id}</span>
                <span class="float-end small">
                    ${device.online ? '<span class="text-success">在线</span>' : '<span class="text-muted">离线</span>'}
                </span>
            `;
            listEl.appendChild(item);
        }
    });
    
    // 移除多余的项（如果设备数量减少了）
    while (listEl.children.length > devices.length) {
        listEl.removeChild(listEl.lastChild);
    }
}

function selectDevice(device, event) {
    if (event) event.preventDefault();
    
    console.log('选择设备:', device.client_id);
    selectedDevice = device;
    
    // UI 高亮更新
    document.querySelectorAll('.list-group-item').forEach(el => el.classList.remove('active'));
    if (event && event.target) {
        event.target.closest('.list-group-item').classList.add('active');
    }
    
    // 显示面板
    displayVideoContainer(device);
    displayDeviceInfo(device);
    displayControlPanel(device);
    
    // 连接 WebSocket
    checkAndConnectWebSocket(device.client_id);
}

// ==================== 5. WebSocket 核心 (修复版) ====================
function checkAndConnectWebSocket(client_id) {
    // 1. 如果正在连接中，不要打断
    if (isConnecting) return;

    // 2. 如果已经连接且是同一个设备，不需要重连
    if (websocket && websocket.readyState === WebSocket.OPEN) {
        if (currentWsClientId === client_id) return;
        // 如果换了设备，先关闭旧连接
        websocket.close();
    }

    connectWebSocket(client_id);
}

function connectWebSocket(client_id) {
    isConnecting = true;
    currentWsClientId = client_id;
    
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.hostname; // 自动获取当前IP，适配局域网
    const url = `${protocol}//${host}:${API_PORT}/ws/client/${client_id}`;
    
    console.log(`正在连接 WS: ${url}`);
    
    try {
        websocket = new WebSocket(url);
        
        websocket.onopen = () => {
            console.log('✅ WebSocket 连接成功');
            isConnecting = false;
            
            // 发送订阅消息，订阅当前设备
            if (currentWsClientId) {
                const subscribeMsg = JSON.stringify({
                    type: 'subscribe',
                    device_id: currentWsClientId
                });
                websocket.send(subscribeMsg);
                console.log(`已发送订阅消息: ${subscribeMsg}`);
            }
        };
        
        websocket.onmessage = (event) => {
            try {
                if (event.data instanceof Blob) {
                    // 处理二进制视频流
                    event.data.arrayBuffer().then(buffer => {
                        const bytes = new Uint8Array(buffer);
                        handleWebSocketBinaryMessage(bytes);
                    });
                } else {
                    // 处理文本消息
                    const msg = JSON.parse(event.data);
                    handleWebSocketMessage(msg);
                }
            } catch (e) {
                console.error('WS消息解析错误', e);
            }
        };
        
        websocket.onerror = (err) => {
            console.error('❌ WebSocket 错误 (请检查后端是否运行在端口 ' + API_PORT + ')');
            isConnecting = false;
        };
        
        websocket.onclose = (e) => {
            console.log(`WebSocket 断开 (代码: ${e.code})`);
            isConnecting = false;
            currentWsClientId = null; // 允许下次重连
        };
        
    } catch (e) {
        console.error('WS 创建失败:', e);
        isConnecting = false;
    }
}

// 发送心跳包
function sendHeartbeat() {
    if (websocket && websocket.readyState === WebSocket.OPEN) {
        websocket.send(JSON.stringify({ type: 'ping' }));
        console.log('心跳包已发送');
    }
}

function handleWebSocketMessage(msg) {
    console.log('收到WebSocket消息:', msg);
    
    switch (msg.type) {
        case 'device_update':
            // 实时更新状态
            if (selectedDevice) {
                selectedDevice.status = { ...selectedDevice.status, ...msg.data };
                displayDeviceInfo(selectedDevice);
                // 如果是模式变化，更新控制面板
                if (msg.data.system?.current_mode) {
                    displayControlPanel(selectedDevice);
                }
            }
            break;
        case 'device_status':
            // 设备状态更新
            if (selectedDevice && msg.data.client_id === selectedDevice.client_id) {
                selectedDevice.status = { ...selectedDevice.status, ...msg.data };
                displayDeviceInfo(selectedDevice);
                if (msg.data.system?.current_mode) {
                    displayControlPanel(selectedDevice);
                }
            }
            break;
        case 'event':
            // 事件警报
            console.log('收到事件警报:', msg.data);
            // 可以添加事件警报的UI处理
            showToast(`事件警报: ${msg.data.message}`, 'warning');
            break;
        case 'command_result':
            // 指令执行结果
            console.log('指令执行结果:', msg.data);
            // 可以添加指令执行结果的UI处理
            showToast(`指令 ${msg.data.cmd_id} 执行${msg.data.status === 'success' ? '成功' : '失败'}`, 
                      msg.data.status === 'success' ? 'success' : 'error');
            break;
        case 'pong':
            // 心跳响应
            console.log('收到心跳响应');
            break;
    }
}

// 视频流优化：添加缓冲和帧率控制
let videoBuffer = [];
let isProcessing = false;
const maxBufferSize = 10; // 最大缓冲帧数
const targetFps = 25; // 目标帧率
const frameInterval = 1000 / targetFps; // 每帧间隔时间（毫秒）
let lastFrameTime = 0;
let successToastShown = false; // 用于控制成功提示只显示一次

// 处理二进制WebSocket消息（视频流）
function handleWebSocketBinaryMessage(data) {
    // 将视频帧添加到缓冲队列
    if (videoBuffer.length < maxBufferSize) {
        videoBuffer.push(data);
    } else {
        // 缓冲满时，替换最旧的帧
        videoBuffer.shift();
        videoBuffer.push(data);
    }
    
    // 显示一次视频流接收成功提示
    if (!successToastShown) {
        showToast('视频流接收正常', 'success');
        successToastShown = true;
    }
    
    // 启动处理循环
    if (!isProcessing) {
        processVideoBuffer();
    }
}

async function processVideoBuffer() {
    isProcessing = true;
    
    while (videoBuffer.length > 0) {
        const currentTime = Date.now();
        const elapsed = currentTime - lastFrameTime;
        
        // 控制帧率
        if (elapsed < frameInterval) {
            // 等待到目标间隔时间
            await new Promise(resolve => setTimeout(resolve, frameInterval - elapsed));
        }
        
        // 获取并移除队列中的第一帧
        const data = videoBuffer.shift();
        lastFrameTime = Date.now();
        
        // 处理并显示视频帧
        const img = document.getElementById('cam-view');
        if (img) {
            try {
                // 解析数据包：前8字节是时间戳，后面是JPEG图片数据
                const jpegData = data.slice(8);
                
                // 将JPEG数据转换为Blob URL
                const blob = new Blob([jpegData], { type: 'image/jpeg' });
                const blobUrl = URL.createObjectURL(blob);
                
                // 更新图片源
                img.src = blobUrl;
                
                // 释放之前的Blob URL，避免内存泄漏
                img.onload = () => {
                    URL.revokeObjectURL(blobUrl);
                };
            } catch (error) {
                console.error('处理视频帧失败:', error);
            }
        }
    }
    
    isProcessing = false;
}

// 显示Toast提示
function showToast(message, type = 'info') {
    // 获取Toast元素
    const toastEl = document.getElementById('commandToast');
    const toastBodyEl = document.getElementById('toastBody');
    
    if (toastEl && toastBodyEl) {
        // 设置提示内容
        toastBodyEl.textContent = message;
        
        // 设置提示样式
        const toastHeaderEl = toastEl.querySelector('.toast-header');
        if (toastHeaderEl) {
            // 移除原有样式
            toastHeaderEl.classList.remove('bg-primary', 'bg-success', 'bg-warning', 'bg-danger');
            
            // 添加新样式
            switch (type) {
                case 'success':
                    toastHeaderEl.classList.add('bg-success');
                    break;
                case 'warning':
                    toastHeaderEl.classList.add('bg-warning');
                    break;
                case 'error':
                    toastHeaderEl.classList.add('bg-danger');
                    break;
                default:
                    toastHeaderEl.classList.add('bg-primary');
            }
        }
        
        // 显示Toast
        const toast = new bootstrap.Toast(toastEl);
        toast.show();
    }
}

// ==================== 6. UI 显示与控制 ====================
function displayVideoContainer(device) {
    const container = document.getElementById('video-container');
    if (!container) return;

    // 创建视频显示区域
    container.innerHTML = `
        <div class="position-relative">
            <img id="cam-view" class="img-fluid rounded" style="max-height: 400px; object-fit: cover;" 
                 src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600' %3E%3Crect width='800' height='600' fill='%23e9ecef'/%3E%3Ctext x='400' y='300' font-size='24' text-anchor='middle' fill='%236c757d'%3E等待视频流...%3C/text%3E%3C/svg%3E" alt="设备视频流" />
            <div class="position-absolute top-0 end-0 bg-dark bg-opacity-50 text-white px-2 py-1 rounded-bottom-start">
                ${device.name || device.client_id}
            </div>
        </div>
    `;
}

function displayDeviceInfo(device) {
    const container = document.getElementById('device-info');
    if (!container) return;

    if (!device.status || Object.keys(device.status).length === 0) {
        // 只在容器为空时设置内容
        if (container.innerHTML.trim() === '') {
            container.innerHTML = `<div class="text-center py-5 text-muted">等待设备数据...</div>`;
        }
        return;
    }

    const s = device.status;
    const sensors = s.sensors || {};
    const actuators = s.actuators || {};

    // 更新图表
    updateChartData(
        sensors.ultrasonic?.distance || 0,
        actuators.motor_l || 0,
        actuators.motor_r || 0
    );

    // 确保容器中有正确的HTML结构
    if (container.innerHTML.trim() === '' || !container.querySelector('h6')) {
        container.innerHTML = `
            <div class="row mb-3">
                <div class="col-12">
                    <h6>设备状态: ${device.online ? '<span class="text-success">在线</span>' : '<span class="text-danger">离线</span>'}</h6>
                    <small>IP: ${s.system?.ip || '--'}</small>
                </div>
            </div>
            <div class="row g-2">
                <div class="col-6 col-md-3 mb-2">
                    <div class="card h-100 shadow-sm">
                        <div class="card-body p-2 text-center">
                            <small class="text-muted">距离</small>
                            <div class="fw-bold">${(sensors.ultrasonic?.distance || 0) + ' cm'}</div>
                        </div>
                    </div>
                </div>
                <div class="col-6 col-md-3 mb-2">
                    <div class="card h-100 shadow-sm">
                        <div class="card-body p-2 text-center">
                            <small class="text-muted">舵机角度</small>
                            <div class="fw-bold">${(sensors.ultrasonic?.servo_angle || 0) + '°'}</div>
                        </div>
                    </div>
                </div>
                <div class="col-6 col-md-3 mb-2">
                    <div class="card h-100 shadow-sm">
                        <div class="card-body p-2 text-center">
                            <small class="text-muted">左避障</small>
                            <div class="fw-bold ${sensors.ir_obstacle?.left ? 'text-danger' : 'text-success'}">${sensors.ir_obstacle?.left ? '有障碍' : '安全'}</div>
                        </div>
                    </div>
                </div>
                <div class="col-6 col-md-3 mb-2">
                    <div class="card h-100 shadow-sm">
                        <div class="card-body p-2 text-center">
                            <small class="text-muted">右避障</small>
                            <div class="fw-bold ${sensors.ir_obstacle?.right ? 'text-danger' : 'text-success'}">${sensors.ir_obstacle?.right ? '有障碍' : '安全'}</div>
                        </div>
                    </div>
                </div>
            </div>
            <div class="row g-2 mt-1">
                <div class="col-4 mb-2">
                    <div class="card h-100 shadow-sm">
                        <div class="card-body p-2 text-center">
                            <small class="text-muted">左循迹</small>
                            <div class="fw-bold">${sensors.ir_track?.l ? '黑线' : '地面'}</div>
                        </div>
                    </div>
                </div>
                <div class="col-4 mb-2">
                    <div class="card h-100 shadow-sm">
                        <div class="card-body p-2 text-center">
                            <small class="text-muted">中循迹</small>
                            <div class="fw-bold">${sensors.ir_track?.m ? '黑线' : '地面'}</div>
                        </div>
                    </div>
                </div>
                <div class="col-4 mb-2">
                    <div class="card h-100 shadow-sm">
                        <div class="card-body p-2 text-center">
                            <small class="text-muted">右循迹</small>
                            <div class="fw-bold">${sensors.ir_track?.r ? '黑线' : '地面'}</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    } else {
        // 只更新需要变化的部分，而不是重新创建整个HTML
        
        // 更新设备状态显示
        const statusElement = container.querySelector('h6');
        if (statusElement) {
            statusElement.innerHTML = `设备状态: ${device.online ? '<span class="text-success">在线</span>' : '<span class="text-danger">离线</span>'}`;
        }
        
        // 更新IP地址显示
        const ipElement = container.querySelector('small');
        if (ipElement) {
            ipElement.textContent = `IP: ${s.system?.ip || '--'}`;
        }

        // 更新各个传感器数据卡片
        const cards = container.querySelectorAll('.card .fw-bold');
        if (cards.length >= 7) {
            // 距离
            cards[0].textContent = (sensors.ultrasonic?.distance || 0) + ' cm';
            
            // 舵机角度
            cards[1].textContent = (sensors.ultrasonic?.servo_angle || 0) + '°';
            
            // 左避障
            const leftObstacle = sensors.ir_obstacle?.left;
            cards[2].textContent = leftObstacle ? '有障碍' : '安全';
            cards[2].className = `fw-bold ${leftObstacle ? 'text-danger' : 'text-success'}`;
            
            // 右避障
            const rightObstacle = sensors.ir_obstacle?.right;
            cards[3].textContent = rightObstacle ? '有障碍' : '安全';
            cards[3].className = `fw-bold ${rightObstacle ? 'text-danger' : 'text-success'}`;
            
            // 左循迹
            cards[4].textContent = sensors.ir_track?.l ? '黑线' : '地面';
            
            // 中循迹
            cards[5].textContent = sensors.ir_track?.m ? '黑线' : '地面';
            
            // 右循迹
            cards[6].textContent = sensors.ir_track?.r ? '黑线' : '地面';
        }
    }
}

function displayControlPanel(device) {
    const panel = document.getElementById('control-panel');
    if (!panel) return;
    
    // 关键修复：防止重复渲染导致滑块无法拖动
    if (panel.dataset.currentDev === device.client_id) return;
    panel.dataset.currentDev = device.client_id;

    panel.innerHTML = `
        <div class="p-3">
            <!-- 模式切换 -->
            <div class="btn-group w-100 mode-switch-group">
                <button class="btn ${(device.status?.system?.current_mode || 'MANUAL') === 'MANUAL' ? 'btn-primary' : 'btn-outline-primary'}" onclick="setMode('MANUAL')">手动</button>
                <button class="btn ${(device.status?.system?.current_mode || 'MANUAL') === 'AUTO_TRACK' ? 'btn-primary' : 'btn-outline-secondary'}" onclick="setMode('AUTO_TRACK')">循迹</button>
                <button class="btn ${(device.status?.system?.current_mode || 'MANUAL') === 'AUTO_AVOID' ? 'btn-primary' : 'btn-outline-secondary'}" onclick="setMode('AUTO_AVOID')">避障</button>
                <button class="btn ${(device.status?.system?.current_mode || 'MANUAL') === 'BODY_TRACK' ? 'btn-primary' : 'btn-outline-secondary'}" onclick="setMode('BODY_TRACK')">人体跟踪</button>
            </div>

            <!-- 电机控制 -->
            <div class="text-center motor-control-group">
                <button class="btn btn-primary btn-lg rounded-circle mb-2" onclick="controlMotor('forward')">
                    <i class="fa fa-arrow-up"></i>
                </button><br>
                <button class="btn btn-primary btn-lg rounded-circle me-2" onclick="controlMotor('left')">
                    <i class="fa fa-arrow-left"></i>
                </button>
                <button class="btn btn-danger btn-lg rounded-circle me-2" onclick="controlMotor('stop')">
                    <i class="fa fa-stop"></i>
                </button>
                <button class="btn btn-primary btn-lg rounded-circle" onclick="controlMotor('right')">
                    <i class="fa fa-arrow-right"></i>
                </button><br>
                <button class="btn btn-primary btn-lg rounded-circle mt-2" onclick="controlMotor('backward')">
                    <i class="fa fa-arrow-down"></i>
                </button>
            </div>

            <!-- 控制模块：2X2布局 -->
            <div class="row g-2">
                <!-- 舵机2：摄像头水平舵机 -->
                <div class="col-6">
                    <div class="servo-control-module small">
                        <label class="form-label d-flex justify-content-between mb-2">
                            <span class="fs-6 fw-bold">摄像头水平舵机</span>
                            <span id="servo2-display" class="fs-6 fw-bold">90°</span>
                        </label>
                        <input type="range" class="form-range mb-3" min="0" max="180" value="90" id="servo2-slider" 
                               oninput="document.getElementById('servo2-display').textContent = this.value + '°'; setServoAngle(2, parseInt(this.value))">
                        <div class="d-flex justify-content-center">
                            <button class="btn btn-sm btn-primary me-2" onclick="setServoAngle(2, 0)">0°</button>
                            <button class="btn btn-sm btn-primary me-2" onclick="setServoAngle(2, 90)">90°</button>
                            <button class="btn btn-sm btn-primary" onclick="setServoAngle(2, 180)">180°</button>
                        </div>
                    </div>
                </div>
                
                <!-- 舵机1：超声波水平舵机 -->
                <div class="col-6">
                    <div class="servo-control-module small">
                        <label class="form-label d-flex justify-content-between mb-2">
                            <span class="fs-6 fw-bold">超声波水平舵机</span>
                            <span id="servo1-display" class="fs-6 fw-bold">90°</span>
                        </label>
                        <input type="range" class="form-range mb-3" min="0" max="180" value="90" id="servo1-slider" 
                               oninput="document.getElementById('servo1-display').textContent = this.value + '°'; setServoAngle(1, parseInt(this.value))">
                        <div class="d-flex justify-content-center">
                            <button class="btn btn-sm btn-primary me-2" onclick="setServoAngle(1, 0)">0°</button>
                            <button class="btn btn-sm btn-primary me-2" onclick="setServoAngle(1, 90)">90°</button>
                            <button class="btn btn-sm btn-primary" onclick="setServoAngle(1, 180)">180°</button>
                        </div>
                    </div>
                </div>
                
                <!-- 舵机3：摄像头上下舵机 -->
                <div class="col-6">
                    <div class="servo-control-module small">
                        <label class="form-label d-flex justify-content-between mb-2">
                            <span class="fs-6 fw-bold">摄像头上下舵机</span>
                            <span id="servo3-display" class="fs-6 fw-bold">90°</span>
                        </label>
                        <input type="range" class="form-range mb-3" min="0" max="180" value="90" id="servo3-slider" 
                               oninput="document.getElementById('servo3-display').textContent = this.value + '°'; setServoAngle(3, parseInt(this.value))">
                        <div class="d-flex justify-content-center">
                            <button class="btn btn-sm btn-primary me-2" onclick="setServoAngle(3, 0)">0°</button>
                            <button class="btn btn-sm btn-primary me-2" onclick="setServoAngle(3, 90)">90°</button>
                            <button class="btn btn-sm btn-primary" onclick="setServoAngle(3, 180)">180°</button>
                        </div>
                    </div>
                </div>
                
                <!-- 电机速度控制 -->
                <div class="col-6">
                    <div class="speed-control-module small p-3 bg-light rounded">
                        <label class="form-label d-flex justify-content-between mb-2">
                            <span class="fs-6 fw-bold">电机速度</span>
                            <span id="speed-display" class="fs-6 fw-bold">50%</span>
                        </label>
                        <input type="range" class="form-range mb-3" min="0" max="100" value="50" id="speed-slider" 
                               oninput="document.getElementById('speed-display').textContent = this.value + '%'">
                        <div class="d-flex justify-content-center">
                            <button class="btn btn-sm btn-primary me-2" onclick="document.getElementById('speed-slider').value = '0'; document.getElementById('speed-display').textContent = '0%'">0%</button>
                            <button class="btn btn-sm btn-primary me-2" onclick="document.getElementById('speed-slider').value = '50'; document.getElementById('speed-display').textContent = '50%'">50%</button>
                            <button class="btn btn-sm btn-primary" onclick="document.getElementById('speed-slider').value = '100'; document.getElementById('speed-display').textContent = '100%'">100%</button>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    `;
}

// ==================== 7. 命令发送 ====================
function sendCommand(cmd) {
    // 优先使用 WebSocket
    if (websocket && websocket.readyState === WebSocket.OPEN) {
        websocket.send(JSON.stringify(cmd));
        console.log('WS 发送:', cmd.type, '命令详情:', cmd);
    } else {
        // 降级使用 HTTP
        if (!selectedDevice) return;
        fetch(`/api/devices/${selectedDevice.client_id}/command`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(cmd)
        }).catch(err => console.error('HTTP 发送失败:', err));
    }
}

function controlMotor(action) {
    const slider = document.getElementById('speed-slider');
    const speed = slider ? parseInt(slider.value) : 50;
    
    let left = 0, right = 0;
    
    switch (action) {
        case 'forward':  left = speed; right = speed; break;
        case 'backward': left = -speed; right = -speed; break;
        case 'left':     left = -speed; right = speed; break;
        case 'right':    left = speed; right = -speed; break;
        case 'stop':     left = 0; right = 0; break;
    }
    
    sendCommand({
        cmd_id: `CMD_${Date.now()}`,
        timestamp: Date.now() / 1000,
        type: 'control',
        params: { motor: { left, right } }
    });
}

function setMode(mode) {
    // 立即更新本地设备状态
    if (selectedDevice) {
        // 确保status和system对象存在
        if (!selectedDevice.status) selectedDevice.status = {};
        if (!selectedDevice.status.system) selectedDevice.status.system = {};
        
        // 更新当前模式
        selectedDevice.status.system.current_mode = mode;
        
        // 立即刷新控制面板，显示新的按钮状态
        displayControlPanel(selectedDevice);
    }
    
    // 发送命令到设备
    sendCommand({
        cmd_id: `MODE_${Date.now()}`,
        timestamp: Date.now() / 1000,
        type: 'set_mode',
        params: { mode: mode }
    });
}

function setServoAngle(servoId, angle) {
    // 更新UI显示
    const servoDisplay = document.getElementById(`servo${servoId}-display`);
    const servoSlider = document.getElementById(`servo${servoId}-slider`);
    if (servoDisplay) servoDisplay.textContent = angle + '°';
    if (servoSlider) servoSlider.value = angle;
    
    // 映射舵机ID到协议字段
    const servoMap = {
        1: 'ultra_scan',  // 超声波水平舵机
        2: 'cam_pan',     // 摄像头水平舵机
        3: 'cam_tilt'     // 摄像头上下舵机
    };
    
    const servoField = servoMap[servoId];
    if (!servoField) return;
    
    // 发送舵机控制命令
    sendCommand({
        cmd_id: `SERVO_${servoId}_${Date.now()}`,
        timestamp: Date.now() / 1000,
        type: 'control',
        params: { 
            servo: {
                [servoField]: angle,
                speed: 50  // 默认速度
            }
        }
    });
}

function updateTime() {
    const el = document.getElementById('last-update');
    if (el) el.textContent = new Date().toLocaleTimeString();
}