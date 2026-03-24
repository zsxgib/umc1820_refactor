"""
信号生成模块 - 信号检测和生成相关功能
"""

import numpy as np
import logging
import alsaaudio
import subprocess

from .config import (
    OUTPUT_WAV_GAIN,
    OUTPUT_CHIRP_GAIN,
    TOTAL_DURATION,
    R_SIGNALS_PER_CHANNEL,
    L_SIGNALS_PER_CHANNEL,
    R_CHIRPS_PER_CHANNEL,
    L_CHIRPS_PER_CHANNEL,
    INITIAL_R_CHIRP_TEMPLATE,
    INITIAL_L_CHIRP_TEMPLATE,
    INITIAL_R_SIGNAL_TEMPLATE,
    INITIAL_L_SIGNAL_TEMPLATE,
    DEFAULT_R_CHIRP_CONFIG,
    DEFAULT_L_CHIRP_CONFIG,
    DEFAULT_R_SIGNAL_CONFIG,
    DEFAULT_L_SIGNAL_CONFIG,
)

logger = logging.getLogger(__name__)


class SoftwareSyncCapability:
    """软件同步能力检测"""
    @staticmethod
    def detect_pcm_link_support(device='default'):
        """检测PCM设备链接支持"""
        try:
            # 测试ALSA库是否支持设备链接
            # 通过尝试创建双向PCM设备来检测
            test_pcm = alsaaudio.PCM(
                type=alsaaudio.PCM_DUPLEX,
                mode=alsaaudio.PCM_NORMAL,
                device=device,
                format=alsaaudio.PCM_FORMAT_S32_LE,
                channels=1,
                rate=192000,
                periodsize=1024
            )
            test_pcm.close()
            logger.debug("✅ PCM设备支持双向模式（可能支持链接）")
            return True
        except Exception as e:
            logger.debug(f"⚠️ PCM双向模式不支持: {e}")
            return False

    @staticmethod
    def detect_hw_timestamp_support():
        """检测硬件时间戳支持"""
        try:
            # 检查ALSA版本
            result = subprocess.run(['aplay', '--version'], capture_output=True, text=True)
            alsa_version = result.stdout

            # 检查是否有硬件时间戳相关错误
            test_pcm = alsaaudio.PCM(type=alsaaudio.PCM_CAPTURE)
            # 尝试设置硬件时间戳（如果支持）
            # 这里简化处理，实际需要调用ALSA底层API

            logger.debug(f"✅ ALSA版本检测: {alsa_version.split()[2]}")
            return True
        except Exception as e:
            logger.debug(f"⚠️ 硬件时间戳检测失败: {e}")
            return False

    @staticmethod
    def detect_realtime_sched_support():
        """检测实时调度支持"""
        try:
            # 检查是否可设置实时优先级
            import resource
            # 尝试获取实时优先级限制
            soft, hard = resource.getrlimit(resource.RLIMIT_RTPRIO)
            if soft == 0 and hard == 0:
                logger.debug("⚠️ 系统不支持实时优先级调度")
                return False

            logger.debug(f"✅ 实时调度支持: soft={soft}, hard={hard}")
            return True
        except Exception as e:
            logger.debug(f"⚠️ 实时调度检测失败: {e}")
            return False


class SignalGenerator:
    """信号生成器"""

    def __init__(self, sample_rate=192000, signal_sequence=None, chirp_duration=0.01, signal_duration=1.0):
        self.sample_rate = sample_rate
        self.signal_sequence = signal_sequence or []
        self.chirp_duration = chirp_duration
        self.signal_duration = signal_duration

    @staticmethod
    def _pad_config_with_defaults(config, template, target_count, default_config=None):
        """用初始模板和默认配置填充到目标数量
        填充顺序: 初始模板 -> 默认配置(填满剩余)
        """
        if len(config) >= target_count:
            return config[:target_count]

        padded = list(config)
        current_len = len(config)

        # Step 1: 用初始模板填充
        template_idx = 0
        while current_len < target_count and template_idx < len(template):
            padded.append(dict(template[template_idx]))
            current_len += 1
            template_idx += 1

        # Step 2: 用默认配置填满剩余
        if current_len < target_count and default_config:
            while current_len < target_count:
                padded.append(dict(default_config))
                current_len += 1

        return padded

    def generate_signal(self, signal_type, duration, freq=None, freq_start=None, freq_end=None, return_mono=True, chirp_config=None):
        """生成测试信号
        chirp_config: chirp配置字典，用于获取chirp_up_down设置
        """

        samples = int(self.sample_rate * duration)
        t = np.linspace(0, duration, samples, dtype=np.float32)

        if signal_type == 'sine':
            signal = OUTPUT_WAV_GAIN * np.sin(2 * np.pi * freq * t)

        elif signal_type == 'square':
            signal = OUTPUT_WAV_GAIN * np.where(np.sin(2 * np.pi * freq * t) >= 0, 1.0, -1.0)

        elif signal_type == 'sweep':
            # 频率扫描信号
            instantaneous_freq = np.linspace(freq_start, freq_end, samples)
            phase = np.cumsum(2 * np.pi * instantaneous_freq / self.sample_rate)
            signal = OUTPUT_WAV_GAIN * np.sin(phase)

        elif signal_type == 'chirp':
            # Chirp时间标记信号：根据chirp_config设置扫频方向和速率
            chirp_up_down = 'down'
            chirp_freq_change = 490000  # 默认频率变化量490k Hz
            chirp_rate_str = '490000/1'  # 默认速率分数形式
            if chirp_config:
                chirp_up_down = chirp_config.get('chirp_up_down', 'down')
                chirp_freq_change = chirp_config.get('chirp_freq_change', 490000)
                chirp_rate_str = chirp_config.get('chirp_rate', '490000/1')

            # chirp_rate是分数形式如 '490000/1'，表示490000 Hz/s
            # 解析chirp_rate计算实际速率
            if '/' in chirp_rate_str:
                num, denom = chirp_rate_str.split('/')
                chirp_rate = float(num) / float(denom)
            else:
                chirp_rate = float(chirp_rate_str)

            # 计算每样本的频率变化量
            freq_delta_per_sample = chirp_rate / self.sample_rate

            if chirp_up_down == 'up':
                # 向上扫频: 从freq_end(低)向freq_start(高)
                instantaneous_freq = freq_end + freq_delta_per_sample * np.arange(samples)
            else:
                # 向下扫频: 从freq_start(高)向freq_end(低)
                instantaneous_freq = freq_start - freq_delta_per_sample * np.arange(samples)

            phase = np.cumsum(2 * np.pi * instantaneous_freq / self.sample_rate)
            signal = OUTPUT_CHIRP_GAIN * np.sin(phase)

        else:
            signal = np.zeros(samples, dtype=np.float32)

        # 如果需要单声道，返回1D数组
        if return_mono:
            return signal.astype(np.float32)

        # 否则转换为立体声（用于WAV文件）
        stereo_signal = np.column_stack([signal, signal])
        return stereo_signal.astype(np.float32)

    def _generate_signal_block(self, signal_config, chirp_config):
        """生成单个信号块（Chirp + 主信号）- 单声道版本
        signal_config: 主信号配置
        chirp_config: chirp配置，chirp_start为全局绝对时间（块定位用）
        块内chirp在0位置，主信号在chirp_duration位置
        """
        chirp_duration = chirp_config['chirp_duration']
        main_duration = signal_config['main_duration']

        # 总信号长度 = chirp持续 + 主信号持续
        total_duration = chirp_duration + main_duration
        total_samples = int(total_duration * self.sample_rate)

        # 初始化为零
        block = np.zeros(total_samples, dtype=np.float32)

        # 生成chirp信号
        chirp_signal = self.generate_signal(
            'chirp',
            chirp_duration,
            freq_start=chirp_config['chirp_freq_start'],
            freq_end=chirp_config['chirp_freq_end'],
            return_mono=True,
            chirp_config=chirp_config
        )

        # 生成主信号
        if signal_config['type'] == 'sweep':
            main_signal = self.generate_signal(
                'sweep',
                main_duration,
                freq_start=signal_config['freq_start'],
                freq_end=signal_config['freq_end'],
                return_mono=True
            )
        else:
            main_signal = self.generate_signal(
                signal_config['type'],
                main_duration,
                freq=signal_config.get('freq'),
                return_mono=True
            )

        # 放置chirp到块内0位置
        chirp_end_sample = len(chirp_signal)
        block[0:chirp_end_sample] = chirp_signal

        # 放置主信号（chirp之后）
        main_start_sample = chirp_end_sample
        main_end_sample = main_start_sample + len(main_signal)
        block[main_start_sample:main_end_sample] = main_signal

        return block

    def _generate_chirp_block(self, chirp_config):
        """生成单个chirp块 - 单声道版本
        chirp_config: chirp参数配置（不含时间）
        """
        chirp_duration = chirp_config['chirp_duration']
        chirp_signal = self.generate_signal(
            'chirp',
            chirp_duration,
            freq_start=chirp_config['chirp_freq_start'],
            freq_end=chirp_config['chirp_freq_end'],
            return_mono=True,
            chirp_config=chirp_config
        )
        return chirp_signal

    def _generate_signal_block_only(self, signal_config):
        """生成单个主信号块 - 单声道版本
        signal_config: 主信号参数配置
        """
        main_duration = signal_config['main_duration']

        if signal_config['type'] == 'sweep':
            main_signal = self.generate_signal(
                'sweep',
                main_duration,
                freq_start=signal_config['freq_start'],
                freq_end=signal_config['freq_end'],
                return_mono=True
            )
        else:
            main_signal = self.generate_signal(
                signal_config['type'],
                main_duration,
                freq=signal_config.get('freq'),
                return_mono=True
            )
        return main_signal

    def generate_complete_stereo_output(self):
        """生成完整的立体声输出信号（按照config.py中的时间表）
        Chirp和Signal完全解耦：起始时间在各自config字典中
        如果用户配置数量不足对应通道的SIGNALS_PER_CHANNEL，用默认模板填充
        """
        target_len = int(TOTAL_DURATION * self.sample_rate)

        # 用初始模板和默认配置填充配置到各通道指定数量
        r_chirp_configs = self._pad_config_with_defaults([], INITIAL_R_CHIRP_TEMPLATE, R_SIGNALS_PER_CHANNEL, DEFAULT_R_CHIRP_CONFIG)
        l_chirp_configs = self._pad_config_with_defaults([], INITIAL_L_CHIRP_TEMPLATE, L_SIGNALS_PER_CHANNEL, DEFAULT_L_CHIRP_CONFIG)
        r_signal_configs = self._pad_config_with_defaults([], INITIAL_R_SIGNAL_TEMPLATE, R_SIGNALS_PER_CHANNEL, DEFAULT_R_SIGNAL_CONFIG)
        l_signal_configs = self._pad_config_with_defaults([], INITIAL_L_SIGNAL_TEMPLATE, L_SIGNALS_PER_CHANNEL, DEFAULT_L_SIGNAL_CONFIG)

        # 初始化左右声道为零
        l_channel = np.zeros(target_len, dtype=np.float32)
        r_channel = np.zeros(target_len, dtype=np.float32)

        # R和L分别按各自数量循环，保持交替顺序 R1,L1,R2,L2,...
        max_count = max(R_SIGNALS_PER_CHANNEL, L_SIGNALS_PER_CHANNEL)
        for i in range(max_count):
            # R通道
            if i < R_SIGNALS_PER_CHANNEL:
                r_chirp_config = r_chirp_configs[i]
                r_signal_config = r_signal_configs[i]
                r_chirp_time = r_chirp_config['chirp_start']
                r_signal_time = r_signal_config['signal_start']

                # 生成chirp块
                r_chirp_block = self._generate_chirp_block(r_chirp_config)
                # 生成signal块
                r_signal_block = self._generate_signal_block_only(r_signal_config)

                # 放置chirp
                r_chirp_start_sample = int(r_chirp_time * self.sample_rate)
                r_chirp_end_sample = r_chirp_start_sample + len(r_chirp_block)
                if r_chirp_end_sample <= target_len:
                    r_channel[r_chirp_start_sample:r_chirp_end_sample] = r_chirp_block

                # 放置signal
                r_signal_start_sample = int(r_signal_time * self.sample_rate)
                r_signal_end_sample = r_signal_start_sample + len(r_signal_block)
                if r_signal_end_sample <= target_len:
                    r_channel[r_signal_start_sample:r_signal_end_sample] = r_signal_block

                logger.debug(f"  R#{i+1}: Chirp@{r_chirp_time}s, Signal@{r_signal_time}s")

            # L通道
            if i < L_SIGNALS_PER_CHANNEL:
                l_chirp_config = l_chirp_configs[i]
                l_signal_config = l_signal_configs[i]
                l_chirp_time = l_chirp_config['chirp_start']
                l_signal_time = l_signal_config['signal_start']

                # 生成chirp块
                l_chirp_block = self._generate_chirp_block(l_chirp_config)
                # 生成signal块
                l_signal_block = self._generate_signal_block_only(l_signal_config)

                # 放置chirp
                l_chirp_start_sample = int(l_chirp_time * self.sample_rate)
                l_chirp_end_sample = l_chirp_start_sample + len(l_chirp_block)
                if l_chirp_end_sample <= target_len:
                    l_channel[l_chirp_start_sample:l_chirp_end_sample] = l_chirp_block

                # 放置signal
                l_signal_start_sample = int(l_signal_time * self.sample_rate)
                l_signal_end_sample = l_signal_start_sample + len(l_signal_block)
                if l_signal_end_sample <= target_len:
                    l_channel[l_signal_start_sample:l_signal_end_sample] = l_signal_block

                logger.debug(f"  L#{i+1}: Chirp@{l_chirp_time}s, Signal@{l_signal_time}s")

        # 合并为立体声 (L, R)
        stereo_output = np.column_stack([l_channel, r_channel])

        logger.debug(f"🎵 完整立体声输出: {stereo_output.shape} = {target_len/self.sample_rate:.2f}秒")
        return stereo_output  # (frames, 2)
