"""
配置常量模块 - 数字信号分析专用配置

10个15ms Chirp (100-8KHz) + 2个1.5KHz CW各1秒
左右喇叭同时播放，间隔1秒
"""

# 🎛️ 增益配置
# -------------------------------------------------
OUTPUT_SPEAKER_GAIN = 127
OUTPUT_WAV_GAIN = 1
OUTPUT_CHIRP_GAIN = 0.8
INPUT_MIC_GAIN = 100
MIC_MONO_GAIN = 127
AUTO_RESTORE_SETTINGS = True
MIC_SOFTWARE_GAIN = 1.0
# -------------------------------------------------

# 🎵 信号全局配置
# -------------------------------------------------
TOTAL_DURATION = 16
R_SIGNALS_PER_CHANNEL = 2
L_SIGNALS_PER_CHANNEL = 2
R_CHIRPS_PER_CHANNEL = 10
L_CHIRPS_PER_CHANNEL = 10
# -------------------------------------------------

# ============================================================================
# R通道Chirp配置 (10个) - 100-30KHz, 15ms, up
# ============================================================================
INITIAL_R_CHIRP_TEMPLATE = [
    {'chirp_start': 2.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 3.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 4.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 5.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 6.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 7.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 8.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 9.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 10.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 11.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
]

# ============================================================================
# L通道Chirp配置 (10个) - 与R同时
# ============================================================================
INITIAL_L_CHIRP_TEMPLATE = [
    {'chirp_start': 2.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 3.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 4.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 5.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 6.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 7.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 8.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 9.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 10.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
    {'chirp_start': 11.0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'},
]

# ============================================================================
# R通道CW配置 (2个) - 1.5KHz各1秒
# ============================================================================
INITIAL_R_SIGNAL_TEMPLATE = [
    {'signal_start': 12.0, 'name': 'CW_1.5K_1', 'type': 'sine', 'freq': 1500, 'main_duration': 1.0},
    {'signal_start': 14.0, 'name': 'CW_1.5K_2', 'type': 'sine', 'freq': 1500, 'main_duration': 1.0},
]

# ============================================================================
# L通道CW配置 (2个) - 与R同时
# ============================================================================
INITIAL_L_SIGNAL_TEMPLATE = [
    {'signal_start': 12.0, 'name': 'CW_1.5K_1', 'type': 'sine', 'freq': 1500, 'main_duration': 1.0},
    {'signal_start': 14.0, 'name': 'CW_1.5K_2', 'type': 'sine', 'freq': 1500, 'main_duration': 1.0},
]

# 默认配置
DEFAULT_R_CHIRP_CONFIG = {'chirp_start': 0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'}
DEFAULT_L_CHIRP_CONFIG = {'chirp_start': 0, 'chirp_duration': 0.015, 'chirp_freq_start': 100, 'chirp_freq_end': 30000, 'chirp_up_down': 'up', 'chirp_freq_change': 29900, 'chirp_rate': '1993333/1'}
DEFAULT_R_SIGNAL_CONFIG = {'signal_start': 0, 'name': '默认', 'type': 'sine', 'freq': 1500, 'main_duration': 1.0}
DEFAULT_L_SIGNAL_CONFIG = {'signal_start': 0, 'name': '默认', 'type': 'sine', 'freq': 1500, 'main_duration': 1.0}

# -------------------------------------------------
