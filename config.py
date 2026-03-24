"""
配置常量模块 - 包含所有全局配置常量
"""

# 🎛️ 增益配置 - 方便测试修改
# -------------------------------------------------
# 输出喇叭增益 (127/127 = 100%音量)
OUTPUT_SPEAKER_GAIN = 127  # 范围: 0-127 (最大)

# 输出WAV文件增益 (1.0 = 100%幅度)
OUTPUT_WAV_GAIN = 1  # 范围: 0.0-1.0 (无削波建议 < 0.95)

# Chirp信号增益 (0.5 = 50%幅度，避免影响主信号)
OUTPUT_CHIRP_GAIN = 0.8  # 范围: 0.0-1.0

# 输入麦克风增益 (127/127 = 100%灵敏度)
INPUT_MIC_GAIN = 100  # 范围: 0-127

# 🎙️ Mic,1混合器控制 (解决单声道增益卡在50%的问题)
MIC_MONO_GAIN = 127  # 范围: 0-127 (127=100%, 64=50%)
# 修复: 使用正确语法'amixer set Mic,1 127'而非'amixer set Mic 1 127'

# 🔄 自动恢复设置控制 (解决脚本影响其他程序的问题)
AUTO_RESTORE_SETTINGS = True  # True=自动保存并恢复, False=保持设置不变
# 启用后：脚本开始前保存设置，结束后自动恢复
# 禁用后：脚本设置的音量会持久化，影响其他程序

# 🎚️ 软件增益放大倍数 (解决麦克风信号弱的问题)
MIC_SOFTWARE_GAIN = 10.0  # 软件增益倍数 (1.0=无增益, 2.0=2倍, 10.0=10倍)
# 注意：过大可能导致削波，建议在5.0-20.0范围内调整
# -------------------------------------------------

# 🎵 信号全局配置
# -------------------------------------------------
TOTAL_DURATION = 22  # 总时长 (秒)
R_SIGNALS_PER_CHANNEL = 7  # R通道信号数量
L_SIGNALS_PER_CHANNEL = 7  # L通道信号数量
R_CHIRPS_PER_CHANNEL = 7  # R通道chirp数量
L_CHIRPS_PER_CHANNEL = 7  # L通道chirp数量
# -------------------------------------------------

# 🎵 信号配置 - 时间表和频率类型（完全解耦）
# chirp_start: 全局绝对起始时间(秒)
# chirp_up_down: 'down'=从freq_start向freq_end扫, 'up'=从freq_end向freq_start扫
# chirp_freq_change: 频率变化量(Hz) = abs(chirp_freq_end - chirp_freq_start)
# chirp_rate: 扫频速率分数形式 (chirp_freq_change/chirp_duration)，如 490000/1 = 490000 Hz/s






# 初始R通道Chirp配置模板 (完整的6个配置)
INITIAL_R_CHIRP_TEMPLATE = [
    {'chirp_start': 0.39, 'chirp_duration': 0.2, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 3.89, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 6.89, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 9.89, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 12.89, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 15.89, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
]
# 初始R通道Signal配置模板 (完整的6个配置)
INITIAL_R_SIGNAL_TEMPLATE = [
    {'signal_start': 1.00, 'name': '低频正弦', 'type': 'sine', 'freq': 1000, 'main_duration': 1.0},
    {'signal_start': 4.00, 'name': '中频正弦', 'type': 'sine', 'freq': 1200, 'main_duration': 1.0},
    {'signal_start': 7.00, 'name': '高频正弦', 'type': 'sine', 'freq': 1500, 'main_duration': 1.0},
    {'signal_start': 10.00, 'name': '方波', 'type': 'square', 'freq': 1700, 'main_duration': 1.0},
    {'signal_start': 13.00, 'name': '扫频', 'type': 'sweep', 'freq_start': 100, 'freq_end': 2000, 'main_duration': 1.0},
    {'signal_start': 16.00, 'name': '超高频正弦', 'type': 'sine', 'freq': 2500, 'main_duration': 1.0},
]

# 初始L通道Chirp配置模板 (完整的6个配置)
INITIAL_L_CHIRP_TEMPLATE = [
    {'chirp_start': 0.59, 'chirp_duration': 0.3, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 3.99, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 6.99, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 9.99, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 12.99, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
    {'chirp_start': 15.99, 'chirp_duration': 0.1, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'},
]

# 初始L通道Signal配置模板 (完整的6个配置)
INITIAL_L_SIGNAL_TEMPLATE = [
    {'signal_start': 1.60, 'name': '低频正弦', 'type': 'sine', 'freq': 1000, 'main_duration': 1.0},
    {'signal_start': 4.60, 'name': '中频正弦', 'type': 'sine', 'freq': 1200, 'main_duration': 1.0},
    {'signal_start': 7.60, 'name': '高频正弦', 'type': 'sine', 'freq': 1500, 'main_duration': 1.0},
    {'signal_start': 10.60, 'name': '方波', 'type': 'square', 'freq': 1700, 'main_duration': 1.0},
    {'signal_start': 13.60, 'name': '扫频', 'type': 'sweep', 'freq_start': 100, 'freq_end': 2000, 'main_duration': 1.0},
    {'signal_start': 16.60, 'name': '超高频正弦', 'type': 'sine', 'freq': 2500, 'main_duration': 1.0},
]

# 默认Chirp配置 - 填充时用这个，R和L错开，chirp在信号之前
DEFAULT_R_CHIRP_CONFIG = {'chirp_start': 19.49, 'chirp_duration': 0.01, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'}
DEFAULT_L_CHIRP_CONFIG = {'chirp_start': 19.79, 'chirp_duration': 0.01, 'chirp_freq_start': 5000, 'chirp_freq_end': 100, 'chirp_up_down': 'down', 'chirp_freq_change': 490000, 'chirp_rate': '490000/1'}

# 默认Signal配置 - 填充时用这个，R和L错开
DEFAULT_R_SIGNAL_CONFIG = {'signal_start': 19.5, 'name': '默认', 'type': 'sine', 'freq': 1000, 'main_duration': 1.0}
DEFAULT_L_SIGNAL_CONFIG = {'signal_start': 19.8, 'name': '默认', 'type': 'sine', 'freq': 1000, 'main_duration': 1.0}

# -------------------------------------------------
