"""
录音模块 - UMC1820Recorder类和AudioSettingsManager
"""

import sys
import os
import numpy as np
import time
import logging
import alsaaudio
from datetime import datetime
from pathlib import Path
import json
import wave
import subprocess
import tempfile
import soundfile as sf

from .config import (
    OUTPUT_SPEAKER_GAIN,
    INPUT_MIC_GAIN,
    MIC_MONO_GAIN,
    AUTO_RESTORE_SETTINGS,
    MIC_SOFTWARE_GAIN,
    INITIAL_R_SIGNAL_TEMPLATE,
    TOTAL_DURATION,
)
from .signal_gen import SignalGenerator

logger = logging.getLogger(__name__)


class AudioSettingsManager:
    """音频设置管理器 - 自动保存和恢复UMC1820设备设置"""

    @staticmethod
    def save_original_settings(card_index=5):
        """保存当前UMC1820设备的混合器设置"""
        logger.debug("💾 正在保存当前音频设置...")
        settings = {'card_index': card_index}  # 保存声卡编号

        try:
            # 保存Mic,0 (立体声) 设置
            result = subprocess.run(['amixer', '-c', str(card_index), 'sget', 'Mic', '0'],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                # 解析Front Left和Front Right的值
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'Front Left:' in line and 'Capture' in line:
                        # 提取值，例如: "Front Left: Capture 127 [100%] [0.00dB] [on]"
                        import re
                        match = re.search(r'Capture (\d+)', line)
                        if match:
                            settings['Mic_0_Left'] = int(match.group(1))
                    elif 'Front Right:' in line and 'Capture' in line:
                        match = re.search(r'Capture (\d+)', line)
                        if match:
                            settings['Mic_0_Right'] = int(match.group(1))

            # 保存Mic,1 (单声道) 设置
            result = subprocess.run(['amixer', '-c', str(card_index), 'sget', f'Mic,{1}'],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'Mono:' in line and 'Capture' in line:
                        import re
                        match = re.search(r'Capture (\d+)', line)
                        if match:
                            settings['Mic_1'] = int(match.group(1))

            # 保存输出设置 - UMC1820 Output,0 (立体声)
            result = subprocess.run(['amixer', '-c', str(card_index), 'sget', 'UMC1820 Output', '0'],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'Front Left:' in line and 'Playback' in line:
                        import re
                        match = re.search(r'Playback (\d+)', line)
                        if match:
                            settings['Output_0_Left'] = int(match.group(1))
                    elif 'Front Right:' in line and 'Playback' in line:
                        match = re.search(r'Playback (\d+)', line)
                        if match:
                            settings['Output_0_Right'] = int(match.group(1))

            # 保存输出设置 - UMC1820 Output,1 (单声道)
            result = subprocess.run(['amixer', '-c', str(card_index), 'sget', 'UMC1820 Output', '1'],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'Mono:' in line and 'Playback' in line:
                        import re
                        match = re.search(r'Playback (\d+)', line)
                        if match:
                            settings['Output_1'] = int(match.group(1))

            logger.debug(f"  ✅ 成功保存 {len(settings)-1} 项音频设置")
            for key, value in settings.items():
                if key != 'card_index':
                    logger.debug(f"    {key}: {value}")

            return settings

        except Exception as e:
            logger.debug(f"❌ 保存音频设置失败: {e}")
            return {'card_index': card_index}

    @staticmethod
    def restore_original_settings(settings):
        """恢复保存的音频设置"""
        if not settings or 'card_index' not in settings:
            logger.debug("⚠️ 没有可恢复的设置或缺少声卡信息")
            return

        card_index = settings['card_index']
        logger.debug(f"🔄 正在恢复原始音频设置 (声卡{card_index})...")
        restored_count = 0

        try:
            # 恢复Mic,0 (立体声)
            if 'Mic_0_Left' in settings and 'Mic_0_Right' in settings:
                subprocess.run(['amixer', '-c', str(card_index), 'set', 'Mic', '0', str(settings['Mic_0_Left'])],
                             capture_output=True)
                logger.debug(f"  ✅ 恢复 Mic,0: L={settings['Mic_0_Left']}, R={settings['Mic_0_Right']}")
                restored_count += 2

            # 恢复Mic,1 (单声道)
            if 'Mic_1' in settings:
                subprocess.run(['amixer', '-c', str(card_index), 'set', f'Mic,{1}', str(settings['Mic_1'])],
                             capture_output=True)
                logger.debug(f"  ✅ 恢复 Mic,1: {settings['Mic_1']}")
                restored_count += 1

            # 恢复输出设置 - UMC1820 Output,0 (立体声)
            if 'Output_0_Left' in settings and 'Output_0_Right' in settings:
                subprocess.run(['amixer', '-c', str(card_index), 'set', 'UMC1820 Output', '0',
                              str(settings['Output_0_Left'])], capture_output=True)
                logger.debug(f"  ✅ 恢复 Output,0: L={settings['Output_0_Left']}, R={settings['Output_0_Right']}")
                restored_count += 2

            # 恢复输出设置 - UMC1820 Output,1 (单声道)
            if 'Output_1' in settings:
                subprocess.run(['amixer', '-c', str(card_index), 'set', 'UMC1820 Output', '1',
                              str(settings['Output_1'])], capture_output=True)
                logger.debug(f"  ✅ 恢复 Output,1: {settings['Output_1']}")
                restored_count += 1

            logger.debug(f"  ✅ 成功恢复 {restored_count} 项音频设置")

            # 验证恢复结果
            AudioSettingsManager.verify_restoration(settings)

        except Exception as e:
            logger.error(f"❌ 恢复音频设置失败: {e}")

    @staticmethod
    def verify_restoration(settings):
        """验证设置是否正确恢复"""
        if not settings or 'card_index' not in settings:
            logger.warning("⚠️ 缺少声卡信息，无法验证恢复")
            return

        card_index = settings['card_index']
        logger.debug(f"🔍 验证设置恢复结果 (声卡{card_index})...")
        current_settings = AudioSettingsManager.save_original_settings(card_index)

        mismatches = []
        for key, original_value in settings.items():
            if key in current_settings and key != 'card_index':
                current_value = current_settings[key]
                if current_value != original_value:
                    mismatches.append(f"{key}: {original_value} → {current_value}")

        if mismatches:
            logger.warning(f"  ⚠️ 发现 {len(mismatches)} 项设置不匹配:")
            for mismatch in mismatches:
                logger.debug(f"    {mismatch}")
        else:
            logger.debug("  ✅ 所有设置已完全恢复")


class HardwareClock:
    """音频硬件时钟 - 替代系统时间戳"""

    def __init__(self, pcm_device):
        self.pcm = pcm_device
        self.base_timestamp = None

    def initialize(self):
        """初始化硬件时钟基准（使用纳秒级高精度时间戳）"""
        # 使用高精度单调时钟，不受系统时间调整影响
        from time import clock_gettime, CLOCK_MONOTONIC
        self.base_timestamp = clock_gettime(CLOCK_MONOTONIC)
        logger.debug(f"🕐 高精度硬件时钟初始化: {self.base_timestamp:.9f}秒")

    def get_timestamp_ns(self):
        """获取当前硬件时间戳（纳秒级精度）"""
        from time import clock_gettime, CLOCK_MONOTONIC
        # 使用高精度时钟，获取纳秒级时间戳
        if self.base_timestamp is None:
            return int(clock_gettime(CLOCK_MONOTONIC) * 1e9)
        else:
            current_time = clock_gettime(CLOCK_MONOTONIC)
            elapsed_ns = int((current_time - self.base_timestamp) * 1e9)
            return elapsed_ns

    def get_samples_elapsed(self, sample_rate=192000):
        """获取已采样的样本数（基于高精度时间戳）"""
        ns = self.get_timestamp_ns()
        samples = int(ns * sample_rate / 1e9)
        return samples


class UMC1820Recorder:
    """BEHRINGER UMC1820 24位ALSA时间同步录音测试器"""

    def __init__(self, use_gui_selection=False, device_path=None):
        # 音频参数配置 - 24位专业级
        self.sample_rate = 192000  # 使用192kHz专业采样率
        self.channels = 10         # 10通道录制（UMC1820的10路麦克风输入）
        self.period_size = 256     # ALSA周期大小 - 减小减少延迟
        self.buffer_size = 1024    # ALSA缓冲区大小 - 减小减少延迟
        self.signal_duration = 1.0  # 每种信号1秒
        self.signal_interval = 1.99  # 信号间隔1.99秒
        self.pre_record_time = 0.99  # 预录音0.99秒
        self.post_record_time = 2.0  # 后录音2秒
        self.bit_depth = 24        # 24位位深

        # 🎛️ ALSA设备音量控制配置（方便调整）
        # 使用常量配置
        self.input_gain = INPUT_MIC_GAIN
        self.output_volume = OUTPUT_SPEAKER_GAIN

        # 信号序列 - 6种测试信号，每种前面有Chirp时间标记
        # Chirp: 10ms 从5000Hz扫到100Hz
        # 主信号: 1秒
        # 间隔: 2秒（chirp包含在间隔时间内，纯静音1.99秒）
        # 总时长 = 预录音2s + 6×3s(信号块) + 后录音2s = 20秒
        self.signal_sequence = INITIAL_R_SIGNAL_TEMPLATE
        self.chirp_duration = 0.01  # Chirp时长10ms
        self.signal_duration = 1.0  # 主信号时长1秒

        # ALSA设备配置
        self.use_gui_selection = use_gui_selection
        self.device_path = device_path
        self.input_device = None   # 将在设备设置后设置
        self.output_device = None  # 将在设备设置后设置
        self.card_index = None     # 声卡编号，将在设备设置后设置

        # 同步数据存储
        self.input_recordings = []  # 存储录音数据
        self.output_recordings = []  # 存储播放数据
        self.sync_timestamps = []
        self.sync_data = []

        # 录音控制
        self.is_recording = False
        self.record_start_time = None

        # 初始化信号生成器
        self.signal_generator = SignalGenerator(
            sample_rate=self.sample_rate,
            signal_sequence=self.signal_sequence,
            chirp_duration=self.chirp_duration,
            signal_duration=self.signal_duration
        )

        # 🔄 延迟保存音频设置（在设备设置后）
        self.original_settings = None
        if AUTO_RESTORE_SETTINGS:
            logger.debug("🔄 初始化：自动恢复已启用，将在设备设置后保存原始音频设置")
        else:
            logger.debug("🔄 初始化：自动恢复已禁用")

        logger.debug("🎛️ BEHRINGER UMC1820 ALSA 24位同步录音测试器已初始化")

    def auto_select_device_with_select_tool(self):
        """使用select_audio_device工具进行自动设备选择"""
        try:
            from select_audio_device import select_audio_device

            # 调用自动选择函数
            logger.debug("🔍 调用select_audio_device工具进行自动选择...")
            device_info = select_audio_device(preferred_behringer=True, auto_select=True)

            if device_info:
                self.input_device = device_info['input_device']
                self.output_device = device_info['output_device']
                self.selected_device_info = device_info
                logger.debug(f"✅ 自动选择设备成功: {device_info['name']} (声卡{device_info['index']})")
                logger.debug(f"📋 设备信息: 输入={self.input_device}, 输出={self.output_device}")
                return device_info['index']
            else:
                logger.warning("⚠️ 自动选择失败，回退到传统方法")
                return self.find_umc1820_device()

        except ImportError:
            logger.debug("⚠️ select_audio_device不可用，回退到传统方法")
            return self.find_umc1820_device()
        except Exception as e:
            logger.error(f"❌ 自动选择设备失败: {e}")
            logger.warning("⚠️ 回退到传统方法")
            return self.find_umc1820_device()

    def generate_device_list(self, device_path):
        """根据设备路径生成设备列表

        Args:
            device_path: 设备路径，如 'hw:4,0'

        Returns:
            list: 设备列表
        """
        # 提取声卡编号
        try:
            card_match = device_path.split(':')[1].split(',')[0]
        except:
            card_match = '0'  # 默认使用卡0

        return [
            device_path,                    # 指定设备
            f'plughw:{card_match},0',       # 插件设备
            f'hw:{card_match},0',           # 硬件设备
            f'plughw:{card_match}',         # 通用插件
            'default',                      # 系统默认
        ]

    def setup_device(self):
        """设置ALSA设备 - 根据用户选择或自动检测"""
        if self.device_path:
            # 手动指定设备
            logger.debug(f"🎯 使用指定设备: {self.device_path}")
            self.input_device = self.device_path
            self.output_device = self.device_path
            # 尝试从设备路径提取声卡编号
            try:
                self.card_index = int(self.device_path.split(':')[1].split(',')[0])
            except:
                logger.warning("⚠️ 无法解析设备路径，将使用默认设备")
                self.card_index = 0
                self.input_device = 'hw:0,0'
                self.output_device = 'hw:0,0'
        elif self.use_gui_selection:
            # 交互式GUI选择
            logger.debug("🎯 使用GUI设备选择器")
            self.card_index = self.select_device_interactive()
        else:
            # 自动检测 - 使用select_audio_device工具
            logger.debug("🎯 使用自动设备选择（select_audio_device.py）")
            self.card_index = self.auto_select_device_with_select_tool()

        # 保存原始音频设置（如果启用自动恢复）
        if AUTO_RESTORE_SETTINGS and self.card_index is not None:
            logger.debug("💾 设备设置完成，保存原始音频设置")
            self.original_settings = AudioSettingsManager.save_original_settings(self.card_index)

        return self.card_index

    def kill_audio_processes(self):
        """终止可能占用音频设备的进程 - 循环清理直到设备释放"""
        logger.debug("🔪 正在清理音频进程...")
        try:
            # 使用正确的顺序停止systemd服务（socket必须在service之前停止）
            logger.debug("  🛑 停止pipewire.socket...")
            subprocess.run(['systemctl', '--user', 'stop', 'pipewire.socket'], capture_output=True)
            logger.debug("  🛑 停止pipewire.service...")
            subprocess.run(['systemctl', '--user', 'stop', 'pipewire'], capture_output=True)
            logger.debug("  🛑 停止wireplumber.service...")
            subprocess.run(['systemctl', '--user', 'stop', 'wireplumber'], capture_output=True)
            # 终止其他音频进程
            for proc in ['pulseaudio', 'jackd']:
                subprocess.run(['pkill', '-9', '-f', proc], capture_output=True)
            subprocess.run(['pkill', '-9', '-f', 'aplay'], capture_output=True)
            subprocess.run(['pkill', '-9', '-f', 'arecord'], capture_output=True)

            # 循环清理：最多等待30秒，每秒检查设备状态
            logger.debug("  ⏳ 等待设备完全释放...")
            for i in range(30):  # 最多等待30秒
                time.sleep(1)

                # 检查设备是否释放
                if self.card_index is not None:
                    result_p = subprocess.run(['lsof', f'/dev/snd/pcmC{self.card_index}D0p'],
                                          capture_output=True, text=True)
                    result_c = subprocess.run(['lsof', f'/dev/snd/pcmC{self.card_index}D0c'],
                                          capture_output=True, text=True)
                    if result_p.returncode != 0 and result_c.returncode != 0:
                        logger.debug(f"  ✅ 设备已释放 (等待{i+1}秒)")
                        break
                    else:
                        holding = []
                        for line in result_p.stdout.split('\n') + result_c.stdout.split('\n'):
                            parts = line.split()
                            if parts and parts[0] not in ('COMMAND', ''):
                                holding.append(parts[0])
                        holding = list(set(holding))
                        logger.debug(f"  ⚠️ 设备仍被占用 [{', '.join(holding)}]，继续清理... ({i+1}/30)")
                        # 再次尝试杀死残留进程
                        subprocess.run(['systemctl', '--user', 'stop', 'pipewire.socket'], capture_output=True)
                        subprocess.run(['pkill', '-9', '-f', 'aplay'], capture_output=True)
                else:
                    break

            logger.debug("  ✅ 音频进程清理完成")
        except Exception as e:
            logger.warning(f"  ⚠️ 清理进程时出错: {e}")

    def check_umc1820_device(self):
        """检查UMC1820设备状态 - 基于成功经验"""
        logger.debug("🔍 检查UMC1820设备状态...")
        try:
            # 检查声卡编号是否已设置
            if self.card_index is None:
                logger.debug("  ⚠️ 未设置声卡编号，跳过设备检查")
                return False

            # 检查声卡是否存在
            card_path = f'/proc/asound/card{self.card_index}'
            if os.path.exists(card_path):
                logger.debug(f"  ✅ 声卡存在 (card{self.card_index})")

                # 检查设备ID
                try:
                    with open(f'{card_path}/id', 'r') as f:
                        device_id = f.read().strip()
                        logger.debug(f"  ✅ 设备ID: {device_id}")
                except:
                    logger.warning("  ⚠️ 无法读取设备ID")

                # 检查播放设备
                pcm_devices = []
                for item in os.listdir(card_path):
                    if item.startswith('pcm'):
                        pcm_devices.append(item)

                if pcm_devices:
                    logger.debug(f"  ✅ 发现PCM设备: {pcm_devices}")
                else:
                    logger.warning("  ⚠️ 未发现PCM设备")

                return True
            else:
                logger.error(f"  ❌ 声卡不存在 (card{self.card_index})")
                return False
        except Exception as e:
            logger.error(f"  ⚠️ 检查设备时出错: {e}")
            return False

    def check_system_volume(self):
        """检查并设置系统音量设置 - 基于成功经验"""
        logger.debug("🔊 检查系统音量设置...")

        # 检查是否已设置声卡编号
        if self.card_index is None:
            logger.warning("  ⚠️ 未设置声卡编号，跳过音量设置")
            return False

        try:
            # 检查UMC1820设备的音量
            result = subprocess.run(['amixer', '-c', str(self.card_index), 'scontents'],
                                  capture_output=True, text=True)
            if result.returncode == 0:
                logger.debug("  ✅ UMC1820设备音量控制可用")

                # 自动设置输入增益（基于配置）
                logger.debug(f"  🔧 设置输入增益: {self.input_gain}/127 ({(self.input_gain/127)*100:.0f}%)")
                subprocess.run(['amixer', '-c', str(self.card_index), 'set', 'Mic', '0', str(self.input_gain)],
                             capture_output=True)

                # 🔧 修复：使用正确语法设置Mic,1 (单声道控制) - 基于测试结果
                logger.debug(f"  🔧 设置Mic,1单声道增益: {MIC_MONO_GAIN}/127 ({(MIC_MONO_GAIN/127)*100:.0f}%)")
                # 使用引号包围控制名称 'Mic,1'，这是测试成功的语法
                subprocess.run(['amixer', '-c', str(self.card_index), 'set', f'Mic,{1}', str(MIC_MONO_GAIN)],
                             capture_output=True)

                # 验证设置是否生效 - 使用正确语法
                result = subprocess.run(['amixer', '-c', str(self.card_index), 'sget', f'Mic,{1}'],
                                      capture_output=True, text=True)
                logger.debug(f"  🔍 Mic,1状态验证: {result.stdout.strip()}")

                # 如果设置失败，尝试替代语法
                if '50%' in result.stdout:
                    logger.warning(f"  ⚠️ Mic,1仍为50%，尝试替代方法")
                    subprocess.run(['amixer', '-c', str(self.card_index), 'set', 'Mic', '1', '127'],
                                 capture_output=True)
                    result = subprocess.run(['amixer', '-c', str(self.card_index), 'sget', f'Mic,{1}'],
                                          capture_output=True, text=True)
                    logger.debug(f"  🔄 重新验证结果: {result.stdout.strip()}")

                # 自动设置输出音量（基于配置）
                logger.debug(f"  🔧 设置输出音量: {self.output_volume}/127 ({(self.output_volume/127)*100:.0f}%)")
                subprocess.run(['amixer', '-c', str(self.card_index), 'set', 'UMC1820 Output', '0', str(self.output_volume)],
                             capture_output=True)
                subprocess.run(['amixer', '-c', str(self.card_index), 'set', 'UMC1820 Output', '1', str(self.output_volume)],
                             capture_output=True)

                # 显示音量设置结果
                result = subprocess.run(['amixer', '-c', str(self.card_index), 'scontents'],
                                      capture_output=True, text=True)
                lines = result.stdout.split('\n')
                logger.debug("  ✅ 当前音量设置:")
                for line in lines[:8]:  # 显示前8行
                    if 'dB' in line or '%' in line:
                        logger.debug(f"    {line.strip()}")
            else:
                logger.warning("  ⚠️ 无法访问UMC1820音量控制")

            return True
        except Exception as e:
            logger.warning(f"  ⚠️ 检查音量时出错: {e}")
            return False

    def find_umc1820_device(self):
        """查找UMC1820设备"""
        try:
            # 直接检查/proc/asound/cards文件
            with open('/proc/asound/cards', 'r') as f:
                cards_info = f.read()

            logger.debug("发现系统声卡:")
            logger.debug(cards_info)

            # 解析声卡信息 - 查找UMC1820相关关键字
            for line in cards_info.split('\n'):
                line = line.strip()
                if not line:
                    continue

                # 检查是否包含UMC1820相关关键字
                if any(keyword in line.upper() for keyword in ['BEHRINGER', 'UMC1820', 'U1820']):
                    # 提取声卡编号（行首的数字）
                    card_match = line.split()[0]
                    if card_match.isdigit():
                        card_index = int(card_match)
                        self.card_index = card_index  # 保存声卡编号
                        logger.debug(f"✅ 找到UMC1820设备: 声卡{card_index}")
                        logger.debug(f"📋 设备信息: {line}")
                        # 使用hw设备直接访问硬件，强制192kHz
                        self.input_device = f'hw:{card_index},0'
                        self.output_device = f'hw:{card_index},0'
                        return card_index

            # 如果没找到，但看到U1820，也认为是UMC1820设备
            for line in cards_info.split('\n'):
                line = line.strip()
                if 'U1820' in line:
                    card_match = line.split()[0]
                    if card_match.isdigit():
                        card_index = int(card_match)
                        self.card_index = card_index  # 保存声卡编号
                        logger.debug(f"✅ 找到UMC1820设备 (U1820): 声卡{card_index}")
                        logger.debug(f"📋 设备信息: {line}")
                        # 使用hw设备直接访问硬件，强制192kHz
                        self.input_device = f'hw:{card_index},0'
                        self.output_device = f'hw:{card_index},0'
                        return card_index

            logger.warning("⚠️ 未找到UMC1820设备，未设置默认设备")
            self.card_index = None
            self.input_device = None
            self.output_device = None
            return None

        except Exception as e:
            logger.error(f"❌ 查找UMC1820设备失败: {e}")
            logger.warning("⚠️ 设备检测异常，未设置默认设备")
            self.card_index = None
            self.input_device = None
            self.output_device = None
            return None

    def select_device_interactive(self):
        """使用select_audio_device.py进行交互式设备选择"""
        try:
            from select_audio_device import select_audio_device_gui, DEVICE_SELECTION_AVAILABLE
        except ImportError:
            DEVICE_SELECTION_AVAILABLE = False

        if not DEVICE_SELECTION_AVAILABLE:
            logger.warning("⚠️ 声卡选择工具不可用，使用自动检测")
            return self.find_umc1820_device()

        try:
            logger.debug("🎯 启动设备选择器...")
            device_info = select_audio_device_gui()

            if device_info:
                card_index = device_info['index']
                logger.debug(f"✅ 用户选择设备: {device_info['name']} (声卡{card_index})")
                logger.debug(f"📋 设备信息:")
                logger.debug(f"  - 设备名称: {device_info['name']}")
                logger.debug(f"  - 设备类型: {device_info['device_type']}")
                logger.debug(f"  - 输入设备: {device_info['input_device']}")
                logger.debug(f"  - 输出设备: {device_info['output_device']}")

                # 使用用户选择的设备
                self.input_device = device_info['input_device']
                self.output_device = device_info['output_device']
                return card_index
            else:
                logger.warning("⚠️ 用户取消设备选择，使用自动检测")
                return self.find_umc1820_device()

        except Exception as e:
            logger.error(f"❌ 设备选择失败: {e}")
            logger.warning("⚠️ 使用自动检测")
            return self.find_umc1820_device()

    def generate_signal(self, signal_type, duration, freq=None, freq_start=None, freq_end=None, return_mono=True):
        """生成测试信号"""
        return self.signal_generator.generate_signal(signal_type, duration, freq, freq_start, freq_end, return_mono)

    def unpack_24bit_3bytes_audio(self, data_bytes):
        """正确解包ALSA返回的24位3字节音频数据"""
        if not data_bytes or len(data_bytes) == 0:
            return np.array([])

        # 24位3字节数据：每样本3字节
        # 确保数据长度是3的倍数
        data_len = len(data_bytes)
        if data_len % 3 != 0:
            # 如果不是3的倍数，截断到最近的3的倍数
            data_len = (data_len // 3) * 3
            data_bytes = data_bytes[:data_len]

        if data_len == 0:
            return np.array([])

        # 解析24位3字节数据
        audio_24 = np.frombuffer(data_bytes, dtype=np.uint8).reshape(-1, 3)

        # 转换为int24
        # 小端格式：低字节在前面
        audio_int24 = (audio_24[:, 0].astype(np.int32) |
                     (audio_24[:, 1].astype(np.int32) << 8) |
                     (audio_24[:, 2].astype(np.int32) << 16))

        # 符号扩展：将第24位作为符号位
        audio_int24 = np.where(audio_int24 >= 8388608,
                             audio_int24 - 16777216,
                             audio_int24)

        # 归一化到[-1, 1]范围
        # 使用24位最大值8388607进行归一化
        audio_float = audio_int24.astype(np.float32) / 8388607.0

        return audio_float

    def unpack_32bit_audio(self, data_bytes):
        """正确解包ALSA返回的32位音频数据（24位有效数据）"""
        if not data_bytes or len(data_bytes) == 0:
            return np.array([])

        # 32位数据：每样本4字节
        # 直接从字节数据转换为int32数组
        audio_32bit = np.frombuffer(data_bytes, dtype=np.int32)

        # 归一化到[-1, 1]范围
        # 注意：ALSA S32_LE格式中的24位有效数据，使用24位最大值8388607进行归一化
        audio_float = audio_32bit.astype(np.float32) / 8388607.0

        return audio_float

    def pre_generate_signal_files(self):
        """预生成所有测试信号文件 - 立体声版本（左静音，右单声道信号）
        每个信号前面有10ms的Chirp作为时间标记
        用于驱动2/R声道输出"""
        logger.debug("🎵 预生成测试信号文件（立体声：左静音+右信号）...")

        signal_files = []
        for i, signal_config in enumerate(self.signal_sequence):
            # 1. 生成Chirp时间标记（10ms）
            chirp_signal = self.generate_signal(
                'chirp',
                self.chirp_duration,
                freq_start=signal_config['chirp_freq_start'],
                freq_end=signal_config['chirp_freq_end'],
                return_mono=True
            )

            # 2. 生成主信号
            if signal_config['type'] == 'sweep':
                main_signal = self.generate_signal(
                    'sweep',
                    self.signal_duration,
                    freq_start=signal_config['freq_start'],
                    freq_end=signal_config['freq_end'],
                    return_mono=True
                )
            else:
                main_signal = self.generate_signal(
                    signal_config['type'],
                    self.signal_duration,
                    freq=signal_config.get('freq'),
                    return_mono=True
                )

            # 3. 拼接Chirp + 主信号
            combined_signal = np.concatenate([chirp_signal, main_signal])

            # 构建频率描述字符串用于文件名
            if signal_config['type'] == 'sweep':
                freq_str = f"{signal_config['freq_start']}-{signal_config['freq_end']}Hz"
            elif signal_config['type'] == 'square':
                freq_str = f"{signal_config['freq']}Hz_square"
            else:
                freq_str = f"{signal_config['freq']}Hz"

            # 创建临时WAV文件（立体声）
            # 信号#1,3,5 → 右声道有信号，左声道静音（R先）
            # 信号#2,4,6 → 左声道有信号，右声道静音（L先）
            with tempfile.NamedTemporaryFile(suffix=f'_signal_{i+1}_{freq_str}.wav', delete=False, dir='/tmp') as tmp:
                if i % 2 == 0:  # #1, #3, #5 → R先
                    left_channel = np.zeros(len(combined_signal), dtype=np.float32)
                    right_channel = combined_signal
                else:  # #2, #4, #6 → L先
                    left_channel = combined_signal
                    right_channel = np.zeros(len(combined_signal), dtype=np.float32)

                # 转换为16位整数
                left_16bit = (left_channel * 32767).astype(np.int16)
                right_16bit = (right_channel * 32767).astype(np.int16)

                # 创建立体声数组 (左, 右)
                stereo = np.column_stack([left_16bit, right_16bit])

                # 写入WAV文件
                import wave
                with wave.open(tmp.name, 'wb') as wav_file:
                    wav_file.setnchannels(2)  # 立体声
                    wav_file.setsampwidth(2)  # 16位
                    wav_file.setframerate(self.sample_rate)
                    wav_file.writeframes(stereo.tobytes())

                signal_files.append({
                    'path': tmp.name,
                    'config': signal_config,
                    'index': i,
                    'chirp_samples': len(chirp_signal),  # Chirp的采样点数（用于分析）
                    'chirp_duration': self.chirp_duration  # Chirp时长（秒）
                })
                channel_desc = "R先(右)" if i % 2 == 0 else "L先(左)"
                logger.debug(f"  ✅ 信号{i+1} [{signal_config['name']}]: Chirp {self.chirp_duration*1000:.0f}ms + 主信号 {self.signal_duration*1000:.0f}ms ({channel_desc})")

        return signal_files

    def pre_generate_stereo_signal_files(self):
        """预生成所有测试信号文件 - 立体声版本（R和L分开）
        每个信号生成两个版本：R用（信号在右声道）和L用（信号在左声道）
        这样R和L播放时都能从各自对应的声道获取信号"""
        logger.debug("🎵 预生成测试信号文件（R用和L用分开的立体声）...")

        r_signal_files = []
        l_signal_files = []

        for i, signal_config in enumerate(self.signal_sequence):
            # 1. 生成Chirp时间标记（10ms）
            chirp_signal = self.generate_signal(
                'chirp',
                self.chirp_duration,
                freq_start=signal_config['chirp_freq_start'],
                freq_end=signal_config['chirp_freq_end'],
                return_mono=True
            )

            # 2. 生成主信号
            if signal_config['type'] == 'sweep':
                main_signal = self.generate_signal(
                    'sweep',
                    self.signal_duration,
                    freq_start=signal_config['freq_start'],
                    freq_end=signal_config['freq_end'],
                    return_mono=True
                )
            else:
                main_signal = self.generate_signal(
                    signal_config['type'],
                    self.signal_duration,
                    freq=signal_config.get('freq'),
                    return_mono=True
                )

            # 3. 拼接Chirp + 主信号
            combined_signal = np.concatenate([chirp_signal, main_signal])

            # 构建频率描述字符串用于文件名
            if signal_config['type'] == 'sweep':
                freq_str = f"{signal_config['freq_start']}-{signal_config['freq_end']}Hz"
            elif signal_config['type'] == 'square':
                freq_str = f"{signal_config['freq']}Hz_square"
            else:
                freq_str = f"{signal_config['freq']}Hz"

            # 创建R用WAV文件（信号在右声道，左声道静音）
            with tempfile.NamedTemporaryFile(suffix=f'_signal_{i+1}_{freq_str}_R.wav', delete=False, dir='/tmp') as tmp_r:
                left_channel = np.zeros(len(combined_signal), dtype=np.float32)
                right_channel = combined_signal

                left_16bit = (left_channel * 32767).astype(np.int16)
                right_16bit = (right_channel * 32767).astype(np.int16)
                stereo = np.column_stack([left_16bit, right_16bit])

                import wave
                with wave.open(tmp_r.name, 'wb') as wav_file:
                    wav_file.setnchannels(2)
                    wav_file.setsampwidth(2)
                    wav_file.setframerate(self.sample_rate)
                    wav_file.writeframes(stereo.tobytes())

                r_signal_files.append({
                    'path': tmp_r.name,
                    'config': signal_config,
                    'index': i,
                    'chirp_samples': len(chirp_signal),
                    'chirp_duration': self.chirp_duration
                })

            # 创建L用WAV文件（信号在左声道，右声道静音）
            with tempfile.NamedTemporaryFile(suffix=f'_signal_{i+1}_{freq_str}_L.wav', delete=False, dir='/tmp') as tmp_l:
                left_channel = combined_signal
                right_channel = np.zeros(len(combined_signal), dtype=np.float32)

                left_16bit = (left_channel * 32767).astype(np.int16)
                right_16bit = (right_channel * 32767).astype(np.int16)
                stereo = np.column_stack([left_16bit, right_16bit])

                with wave.open(tmp_l.name, 'wb') as wav_file:
                    wav_file.setnchannels(2)
                    wav_file.setsampwidth(2)
                    wav_file.setframerate(self.sample_rate)
                    wav_file.writeframes(stereo.tobytes())

                l_signal_files.append({
                    'path': tmp_l.name,
                    'config': signal_config,
                    'index': i,
                    'chirp_samples': len(chirp_signal),
                    'chirp_duration': self.chirp_duration
                })

            logger.debug(f"  ✅ 信号{i+1} [{signal_config['name']}]: R用→右声道, L用→左声道")

        return r_signal_files, l_signal_files

    def play_signal_with_aplay(self, audio_data, device=None, name=""):
        """使用aplay播放音频 - 基于成功经验的稳定播放"""
        from .config import OUTPUT_SPEAKER_GAIN, OUTPUT_WAV_GAIN

        if device is None:
            device = self.output_device

        try:
            logger.debug(f"🎵 播放信号: {name}")

            # 🔧 修复：确保音频数据在有效范围内
            audio_data = np.clip(audio_data, -1.0, 1.0)

            # 创建立体声
            stereo = np.column_stack([audio_data, audio_data])

            # 🎛️ 使用变量控制音量 (OUTPUT_SPEAKER_GAIN + OUTPUT_WAV_GAIN)
            volume_factor = self.output_volume / 127.0  # 127→1.0, 64→0.5, 等
            final_volume = volume_factor * OUTPUT_WAV_GAIN
            stereo = stereo * final_volume
            logger.debug(f"🔊 音量控制: OUTPUT_SPEAKER_GAIN={self.output_volume}/127 ({volume_factor*100:.1f}%) × OUTPUT_WAV_GAIN={OUTPUT_WAV_GAIN} = {final_volume*100:.1f}%")

            # 转换为16位整数（更兼容）
            audio_16bit = (stereo * 32767).astype(np.int16)

            logger.debug(f"🔊 播放音量范围: min={np.min(audio_16bit)}, max={np.max(audio_16bit)}")

            # 创建临时WAV文件
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
                # 使用wave模块写入WAV文件
                import wave
                with wave.open(tmp.name, 'wb') as wav_file:
                    wav_file.setnchannels(self.channels)
                    wav_file.setsampwidth(2)  # 16位
                    wav_file.setframerate(self.sample_rate)
                    wav_file.writeframes(audio_16bit.tobytes())

                # 尝试不同的设备配置
                devices = self.generate_device_list(device)

                for dev in devices:
                    cmd = ['aplay', '-D', dev, tmp.name]
                    logger.debug(f"尝试播放设备 {dev}: {' '.join(cmd)}")

                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

                    if result.returncode == 0:
                        logger.debug(f"✅ 播放成功: {name} (设备: {dev})")
                        return True
                    else:
                        logger.warning(f"⚠️ 设备 {dev} 失败: {result.stderr.strip()}")

                return False

        except Exception as e:
            logger.error(f"❌ 播放异常: {e}")
            return False

    def play_signal_with_alsa(self, audio_data, device=None, name=""):
        """直接ALSA播放 - 后备方案"""
        if device is None:
            device = self.output_device

        try:
            logger.debug(f"🎵 尝试ALSA直接播放: {name}")

            # 创建立体声16位音频
            stereo = np.column_stack([audio_data, audio_data])
            audio_16bit = (stereo * 32767).astype(np.int16)

            # 尝试不同的设备配置
            devices = self.generate_device_list(device)

            for dev in devices:
                try:
                    logger.debug(f"尝试ALSA设备: {dev}")

                    # 创建PCM设备
                    pcm = alsaaudio.PCM(
                        type=alsaaudio.PCM_PLAYBACK,
                        mode=alsaaudio.PCM_NORMAL,
                        device=dev,
                        format=alsaaudio.PCM_FORMAT_S16_LE,
                        channels=self.channels,
                        rate=self.sample_rate,
                        periodsize=self.period_size
                    )

                    # 分段写入音频数据
                    chunk_size = self.period_size * self.channels * 2  # 16位数据
                    audio_bytes = audio_16bit.tobytes()

                    for i in range(0, len(audio_bytes), chunk_size):
                        chunk = audio_bytes[i:i+chunk_size]
                        if chunk:
                            pcm.write(chunk)

                    pcm.close()
                    logger.debug(f"✅ ALSA播放成功: {name} (设备: {dev})")
                    return True

                except alsaaudio.ALSAAudioError as e:
                    if 'Device or resource busy' in str(e):
                        logger.warning(f"设备 {dev} 忙，尝试下一个...")
                        continue
                    else:
                        logger.error(f"设备 {dev} 错误: {e}")
                        continue
                except Exception as e:
                    logger.error(f"设备 {dev} 异常: {e}")
                    continue

            logger.error(f"所有ALSA设备都失败")
            return False

        except Exception as e:
            logger.error(f"直接ALSA播放失败: {e}")
            return False

    def record_while_playing(self, device, stereo_wav_path):
        """同时播放立体声WAV和录音"""
        try:
            device_path = device.replace('hw:', 'plughw:')
            logger.debug(f"🎯 使用ALSA设备: {device_path}")

            # 杀死可能占用设备的进程
            subprocess.run(['pkill', '-9', '-f', 'aplay'], capture_output=True)
            subprocess.run(['pkill', '-9', '-f', 'jackd'], capture_output=True)
            time.sleep(0.5)

            # 创建ALSA录音设备
            pcm_in = alsaaudio.PCM(
                type=alsaaudio.PCM_CAPTURE,
                mode=alsaaudio.PCM_NORMAL,
                device=device_path,
                format=alsaaudio.PCM_FORMAT_S32_LE,
                channels=self.channels,
                rate=192000,
                periodsize=self.period_size
            )

            # 启动播放（后台）
            logger.debug(f"🔊 开始播放: {stereo_wav_path}")
            play_proc = subprocess.Popen(
                ['aplay', '-D', device_path, stereo_wav_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            # 开始录音
            logger.debug("🎤 开始录音...")
            record_start_time = time.time()
            audio_data = []
            recorded_samples = 0

            total_duration = TOTAL_DURATION
            total_frames = int(total_duration * self.sample_rate)
            target_samples = total_frames * self.channels

            while recorded_samples < target_samples:
                try:
                    length, record_data = pcm_in.read()
                    if length > 0:
                        audio_chunk = self.unpack_32bit_audio(record_data)
                        audio_data.append(audio_chunk)
                        recorded_samples += len(audio_chunk)

                        if len(audio_data) % 500 == 0:
                            current_duration = recorded_samples / self.channels / self.sample_rate
                            logger.info(f"  录音进度: {current_duration:.1f}s / {total_duration}s")
                except alsaaudio.ALSAAudioError as e:
                    if "Input/output error" in str(e):
                        time.sleep(0.01)
                        continue
                    raise

            # 等待播放结束
            play_proc.wait()
            logger.debug(f"🔊 播放完成")

            # 关闭录音设备
            pcm_in.close()

            # 合并数据
            final_audio_1d = np.concatenate(audio_data)
            total_frames = len(final_audio_1d) // self.channels
            final_audio = final_audio_1d.reshape(total_frames, self.channels)

            logger.debug(f"✅ 录音完成: {final_audio.shape}")
            return final_audio

        except Exception as e:
            logger.error(f"❌ 播放录音失败: {e}")
            import traceback
            traceback.print_exc()
            return np.array([])

    def continuous_record_with_playback(self, device, r_signal_files, l_signal_files):
        """连续录音期间播放信号 - R和L分别使用独立文件"""
        try:
            # 使用plughw设备提供更好的隔离，减少硬件回环泄漏
            device_path = device.replace('hw:', 'plughw:')
            logger.debug(f"🎯 使用ALSA设备: {device_path} (强制192kHz多通道录音)")

            # 创建ALSA录音设备（带重试机制，应对device busy）
            pcm_in = None
            for retry in range(5):
                logger.debug(f"  🔄 尝试打开PCM设备 (尝试{retry+1}/5)...")
                try:
                    pcm_in = alsaaudio.PCM(
                        type=alsaaudio.PCM_CAPTURE,
                        mode=alsaaudio.PCM_NORMAL,
                        device=device_path,
                        format=alsaaudio.PCM_FORMAT_S32_LE,  # 32位小端（UMC1820实际格式）
                        channels=self.channels,  # 多通道录制
                        rate=192000,  # 强制192kHz
                        periodsize=self.period_size
                    )
                    logger.debug(f"  ✅ PCM设备打开成功 (重试{retry}次)")
                    break
                except Exception as e:
                    if retry < 4:
                        logger.warning(f"  ⚠️ 设备忙，等待1秒后重试... (错误: {e})")
                        time.sleep(1)
                    else:
                        logger.error(f"  ❌ 设备持续繁忙，最终失败: {e}")
                        raise

            # 等待设备初始化
            time.sleep(0.1)

            # 总录音时长 = TOTAL_DURATION秒（用户要求：(1.99+0.01+1)*6 +2）
            total_duration = TOTAL_DURATION
            total_frames = int(total_duration * self.sample_rate)  # 2,688,000帧
            target_samples = total_frames * self.channels  # 21,504,000样本值 (帧×通道)

            logger.debug(f"🎤 开始JACK风格ALSA录音+播放: {total_duration}s")
            logger.debug(f"📋 目标帧数: {total_frames}, 目标样本值: {target_samples}")

            # 存储录音数据
            audio_data = []

            # 信号播放时间表（基于开始时间）
            # R: 0.99s开始, 间隔2.0s, 即每次开始时间是0.99, 3.99, 6.99
            # L: 1.99s开始, 间隔2.0s, 即每次开始时间是1.99, 4.99, 7.99
            playback_schedule = []

            # R和L各自播放相同的信号序列，时间错开1秒
            # R: 信号#1在0.99s, #2在3.99s, #3在6.99s, #4在9.99s, #5在12.99s, #6在15.99s
            # L: 信号#1在1.99s, #2在4.99s, #3在7.99s, #4在10.99s, #5在13.99s, #6在16.99s
            r_start_times = [0.99, 3.99, 6.99, 9.99, 12.99, 15.99]  # R信号开始时间
            l_start_times = [1.99, 4.99, 7.99, 10.99, 13.99, 16.99]  # L信号开始时间

            # 构建R和L的播放时间表（都是播放信号#1-#6）
            for i in range(6):  # i = 0-5 对应信号#1-#6
                sig_config = self.signal_sequence[i]
                if sig_config['type'] == 'sweep':
                    freq_desc = f"扫频{sig_config['freq_start']}-{sig_config['freq_end']}Hz"
                elif sig_config['type'] == 'sine':
                    freq_desc = f"{sig_config['freq']}Hz正弦波"
                elif sig_config['type'] == 'square':
                    freq_desc = f"{sig_config['freq']}Hz方波"
                else:
                    freq_desc = sig_config['name']

                total_sig_duration = self.chirp_duration + self.signal_duration

                # R声道 - 使用R用文件（信号在右声道）
                r_start_time = r_start_times[i]
                playback_schedule.append({
                    'start': r_start_time,
                    'end': r_start_time + total_sig_duration,
                    'chirp_start': r_start_time,
                    'chirp_end': r_start_time + self.chirp_duration,
                    'signal_start': r_start_time + self.chirp_duration,
                    'file': r_signal_files[i]['path'],
                    'index': i,
                    'freq': freq_desc,
                    'type': sig_config['type'],
                    'config': sig_config,
                    'channel': 'R',
                    'chirp_samples': r_signal_files[i]['chirp_samples']
                })

                # L声道 - 使用L用文件（信号在左声道）
                l_start_time = l_start_times[i]
                playback_schedule.append({
                    'start': l_start_time,
                    'end': l_start_time + total_sig_duration,
                    'chirp_start': l_start_time,
                    'chirp_end': l_start_time + self.chirp_duration,
                    'signal_start': l_start_time + self.chirp_duration,
                    'file': l_signal_files[i]['path'],
                    'index': i,
                    'freq': freq_desc,
                    'type': sig_config['type'],
                    'config': sig_config,
                    'channel': 'L',
                    'chirp_samples': l_signal_files[i]['chirp_samples']
                })

            # 按开始时间排序
            playback_schedule.sort(key=lambda x: x['start'])

            logger.debug("📅 播放时间表:")
            for sched in playback_schedule:
                logger.debug(f"  [{sched['channel']}]信号{sched['index']+1}: {sched['start']:.3f}s-{sched['end']:.3f}s [{sched['freq']}] (Chirp: {sched['chirp_start']:.3f}s-{sched['chirp_end']:.3f}s)")

            # 开始录音
            logger.debug(f"🎬 开始20秒连续录音...")
            record_start_time = time.time()
            next_playback_idx = 0
            recorded_samples = 0

            # 连续读取ALSA数据，直到达到目标样本数
            while recorded_samples < target_samples:
                # 检查是否需要播放信号
                current_time = time.time() - record_start_time

                # 播放信号（如果时间到了）
                if next_playback_idx < len(playback_schedule):
                    sched = playback_schedule[next_playback_idx]
                    if current_time >= sched['start'] and current_time < sched['end']:
                        # 🔧 使用后台播放（不阻塞主程序）
                        import subprocess
                        playback_device = device_path.replace('plughw:', 'plughw:')
                        subprocess.Popen(['aplay', '-D', playback_device, sched['file']],
                                       stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE)
                        logger.debug(f"🔊 [{current_time:.1f}s] 后台播放信号{sched['index']+1} [{sched['freq']}] (设备: {playback_device})")
                        next_playback_idx += 1

                # 读取ALSA数据
                try:
                    length, record_data = pcm_in.read()
                    if length > 0:
                        # 解包32位音频数据
                        audio_chunk = self.unpack_32bit_audio(record_data)
                        # 直接作为单声道处理
                        audio_data.append(audio_chunk)
                        recorded_samples += len(audio_chunk)

                        # 每500个周期输出一次进度
                        if len(audio_data) % 500 == 0:
                            current_frames = recorded_samples / self.channels
                            current_duration = current_frames / self.sample_rate
                            logger.info(f"  进度: {len(audio_data)}周期, {current_duration:.1f}s, {recorded_samples}/{target_samples}样本值")
                except alsaaudio.ALSAAudioError as e:
                    if "Input/output error" in str(e):
                        logger.warning(f"⚠️ I/O错误: {e}, 重试中...")
                        time.sleep(0.01)
                        continue
                    else:
                        raise e

            logger.debug(f"✅ 录音完成: {len(audio_data)}个数据块, {recorded_samples}样本")

            # 关闭设备
            pcm_in.close()

            # 合并所有录音数据
            final_audio_1d = np.concatenate(audio_data)
            # 重塑为(帧数, 通道数)格式 - UMC1820数据是交错存储的
            total_frames = len(final_audio_1d) // self.channels
            final_audio = final_audio_1d.reshape(total_frames, self.channels)
            actual_duration = total_frames / self.sample_rate

            logger.debug(f"✅ 合并后数据: {final_audio.shape} ({total_frames}帧 × {self.channels}通道) = {actual_duration:.2f}s")

            return final_audio

        except Exception as e:
            logger.error(f"❌ 连续录音失败: {e}")
            import traceback
            traceback.print_exc()
            return np.array([])

    def play_and_record_sync(self, pre_time=1.0, signal_time=1.0, post_time=1.0):
        """ALSA兼容的同步播放录音 - 预生成信号+连续录音+时间调度播放"""
        from time import clock_gettime, CLOCK_MONOTONIC

        total_test_duration = 20.0  # 固定20秒

        logger.debug(f"🎬 开始ALSA同步播放录音: {total_test_duration:.1f}秒")
        logger.debug(f"📋 完整流程: 生成完整立体声WAV → 同时播放录音")

        # 存储结果
        recording_result = {'data': None, 'success': False}

        # Step 1: 生成完整的立体声输出信号
        start_time = time.time_ns()
        logger.debug(f"🚀 同步开始时间: {start_time}")

        logger.debug("📝 Step 1: 生成完整的立体声输出信号...")
        stereo_output = self.generate_complete_stereo_output()

        # 保存为临时立体声WAV文件
        with tempfile.NamedTemporaryFile(suffix='_complete_stereo.wav', delete=False, dir='/tmp') as tmp:
            stereo_path = tmp.name

            # 转换为16位立体声
            stereo_16bit = (stereo_output * 32767).astype(np.int16)

            import wave
            with wave.open(stereo_path, 'wb') as wav_file:
                wav_file.setnchannels(2)  # 立体声
                wav_file.setsampwidth(2)  # 16位
                wav_file.setframerate(self.sample_rate)
                wav_file.writeframes(stereo_16bit.tobytes())

            logger.debug(f"  完整立体声文件: {stereo_path}")
            logger.debug(f"  时长: {len(stereo_16bit)/self.sample_rate:.2f}秒")

        # Step 2: 同时播放和录音
        logger.debug("🎤 Step 2: 开始播放+录音...")
        recorded_audio = self.record_while_playing(self.input_device, stereo_path)

        if len(recorded_audio) > 0:
            recording_result['data'] = recorded_audio
            recording_result['success'] = True
            actual_duration = len(recorded_audio) / self.sample_rate
            logger.debug(f"✅ 录音成功: {len(recorded_audio)} 样本 = {actual_duration:.2f}s")
        else:
            logger.error("❌ 录音失败")

        # 记录结束时间
        end_time = time.time_ns()
        logger.debug(f"🏁 同步结束时间: {end_time}")
        logger.debug(f"⏱️  总耗时: {(end_time - start_time) / 1e9:.3f}秒")

        # 处理结果
        if recording_result['success']:
            # 保存录音数据（单声道）
            recorded_data = recording_result['data']
            logger.debug(f"🔍 调试: 录音数据 shape={recorded_data.shape}, dtype={recorded_data.dtype}")

            self.input_recordings.append({
                'signal_index': len(self.input_recordings),
                'data': recorded_data,
                'duration': len(recorded_data) / self.sample_rate,  # 去掉 /self.channels，单声道
                'sync_start_time': start_time,
                'sync_end_time': end_time
            })
            logger.debug(f"✅ 录音数据已保存: {len(recorded_data)} 样本")
            logger.debug(f"✅ 播放参考信号已保存")

            # 记录同步时间戳
            self.sync_timestamps.append({
                'start_time': start_time,
                'end_time': end_time,
                'duration': (end_time - start_time) / 1e9,
                'type': 'alsa_sync_playback_recording'
            })

        else:
            logger.warning("⚠️ 未能录制到音频数据")

    def try_playback_with_fallback(self, signal, pre_time, signal_time, post_time):
        """尝试播放，使用稳定的播放机制"""
        # 准备播放信号
        pre_silence = np.zeros((int(self.sample_rate * pre_time), self.channels), dtype=np.float32)
        post_silence = np.zeros((int(self.sample_rate * post_time), self.channels), dtype=np.float32)
        full_signal = np.vstack([pre_silence, signal, post_silence])

        logger.debug(f"🔊 开始播放信号序列: {pre_time + signal_time + post_time:.1f}秒")

        # 方法1: 使用aplay播放（更稳定）
        if self.play_signal_with_aplay(full_signal, name="测试信号"):
            logger.debug("✅ aplay播放成功")
            return True

        # 方法2: 直接ALSA播放（后备方案）
        elif self.play_signal_with_alsa(full_signal, name="测试信号"):
            logger.debug("✅ ALSA直接播放成功")
            return True

        else:
            logger.error("❌ 所有播放方式都失败")
            return False

    def play_with_system_audio(self, audio_signal):
        """使用系统音频播放作为后备方案"""
        try:
            import tempfile
            import subprocess

            # 创建临时WAV文件
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp_file:
                # 转换为float32格式，sf.write会自动处理PCM_24转换
                # 确保数据在[-1, 1]范围内
                audio_float = np.clip(audio_signal, -1.0, 1.0).astype(np.float32)
                sf.write(tmp_file.name, audio_float, self.sample_rate, subtype='PCM_24')

                logger.debug(f"🎵 使用系统播放器播放: {tmp_file.name}")

                # 使用aplay播放
                result = subprocess.run(['aplay', '-D', self.output_device, tmp_file.name],
                                      capture_output=True, text=True, timeout=30)

                if result.returncode == 0:
                    logger.debug("✅ 系统播放完成")
                    return True
                else:
                    logger.error(f"❌ 系统播放失败: {result.stderr}")
                    return False

        except Exception as e:
            logger.error(f"❌ 系统播放失败: {e}")
            return False

    def run_sync_test(self):
        """运行完整同步测试 - 改进版本"""
        logger.debug("🎬 开始UMC1820 ALSA 24位同步测试")

        # 如果没有设置设备，先设置
        if self.card_index is None:
            logger.info("🔧 未检测到设备，开始设置...")
            self.setup_device()

        # 检查设备是否可用
        if not self.input_device or not self.output_device or self.card_index is None:
            logger.error("❌ 未找到合适的音频设备")
            return

        logger.debug(f"🎯 使用输入设备: {self.input_device}")
        logger.debug(f"🎯 使用输出设备: {self.output_device}")

        # 🎛️ 应用音量设置 (OUTPUT_SPEAKER_GAIN)
        self.check_system_volume()

        # 运行单次完整测试 - 包含所有6个信号
        logger.debug(f"🔊 开始完整测试（包含所有6个信号）")
        self.play_and_record_sync(
            pre_time=self.pre_record_time,
            signal_time=self.signal_duration,
            post_time=self.post_record_time
        )

        # 保存录音结果
        self.save_sync_recordings()

        logger.debug("🎉 UMC1820 ALSA完整测试完成！")

    def save_sync_recordings(self):
        """保存同步录音 - 严格遵循JACK版本逻辑 - 24位版本"""
        try:
            if len(self.input_recordings) == 0:
                logger.warning("⚠️  无录音数据可供保存")
                return

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # 设置输出目录为umc1820_refactor目录下的behringer_test_output
            project_dir = Path(__file__).parent
            output_dir = project_dir / "behringer_test_output"
            output_dir.mkdir(exist_ok=True)

            # 分离输入输出数据（与JACK版本逻辑一致）
            input_audio_blocks = []
            output_audio_blocks = []
            sync_info = []

            for recording in self.input_recordings:
                if 'data' in recording and len(recording['data']) > 0:
                    # 输入数据：保留多通道格式
                    input_data = recording['data']
                    logger.debug(f"🔍 原始输入数据: {input_data.shape}, dtype={input_data.dtype}")
                    if input_data.ndim == 1:
                        # 单声道数据，转换为(n,1)格式以保持一致性
                        input_data = input_data.reshape(-1, 1)
                        logger.debug(f"  转换为多通道格式: {input_data.shape}")
                    input_audio_blocks.append(input_data)
                    logger.debug(f"📦 添加输入块: shape={input_data.shape}, dtype={input_data.dtype}")

                    # 输出数据：重新生成作为参考（与JACK版本的block['output']对应）
                    # 使用完整的立体声输出函数生成正确的L/R交错信号
                    output_reference = self.generate_complete_stereo_output()
                    output_audio_blocks.append(output_reference)
                    logger.debug(f"📦 添加输出块: shape={output_reference.shape}, dtype={output_reference.dtype}")

                    # 同步信息
                    if 'sync_start_time' in recording:
                        sync_info.append({
                            'start_time': recording['sync_start_time'],
                            'end_time': recording['sync_end_time'],
                            'duration': recording['duration']
                        })

            # 验证所有块的维度一致性
            logger.debug(f"\n🔍 数据块验证:")
            logger.debug(f"  输入块数量: {len(input_audio_blocks)}")
            logger.debug(f"  输出块数量: {len(output_audio_blocks)}")

            for i, (inp, out) in enumerate(zip(input_audio_blocks, output_audio_blocks)):
                logger.debug(f"  块{i}: 输入{inp.shape} vs 输出{out.shape}")
                if inp.ndim != out.ndim:
                    logger.warning(f"⚠️  块{i}维度不匹配! 输入{inp.ndim}D vs 输出{out.ndim}D")
                    if inp.ndim == 2 and out.ndim == 1:
                        # 多通道输入 vs 单声道输出：将多通道平均为单声道进行对比分析
                        inp_mono = inp.mean(axis=1)  # (frames, channels) -> (frames,)
                        logger.debug(f"  多通道平均: {inp.shape} -> {inp_mono.shape}")
                        # 注意：input_audio_blocks[i] 仍然保持原始多通道数据用于保存文件
                    else:
                        # 其他情况：保持原样
                        logger.debug(f"  保持原样不做转换")

            if not input_audio_blocks:
                logger.warning("⚠️  没有有效的录音数据")
                return

            # 合并音频数据（与JACK版本一致）
            logger.debug(f"🔄 合并前检查: input_audio_blocks={len(input_audio_blocks)} 个, 总样本={sum(len(b) for b in input_audio_blocks)}")
            logger.debug(f"🔄 合并前检查: output_audio_blocks={len(output_audio_blocks)} 个, 总样本={sum(len(b) for b in output_audio_blocks)}")

            # 最终验证：多通道数据保持2D格式
            for i, block in enumerate(input_audio_blocks):
                if block.ndim == 1:
                    # 单声道，转为2D
                    input_audio_blocks[i] = block.reshape(-1, 1)
                    logger.debug(f"  输入块{i}单声道转2D: {block.shape} → {input_audio_blocks[i].shape}")
                elif block.ndim >= 2:
                    # 多通道数据，检查格式是否正确 (frames, channels)
                    if block.shape[1] != self.channels:
                        # 如果通道数不对，尝试重塑
                        logger.warning(f"  ⚠️ 输入块{i}通道数{self.channels}与数据{block.shape[1]}不匹配")
                    logger.debug(f"  输入块{i}保持多通道: {block.shape}")

            for i, block in enumerate(output_audio_blocks):
                logger.debug(f"  输出块{i}保持2D: {block.shape}")

            logger.debug(f"🔄 保持2D后检查: input_audio_blocks={len(input_audio_blocks)} 个")
            logger.debug(f"🔄 保持2D后检查: output_audio_blocks={len(output_audio_blocks)} 个, 总样本={sum(len(b) for b in output_audio_blocks)}")

            logger.debug(f"\n🔗 开始合并 {len(input_audio_blocks)} 个输入块和 {len(output_audio_blocks)} 个输出块...")

            # 合并输入数据
            if len(input_audio_blocks) == 0:
                logger.error("❌ 没有输入音频块")
                return
            elif len(input_audio_blocks) == 1:
                input_audio = input_audio_blocks[0]
                logger.debug(f"✅ 单个输入块: {input_audio.shape}")
                logger.debug(f"🔍 合并后立即检查输入: {input_audio.shape}, id={id(input_audio)}")
            else:
                try:
                    input_audio = np.concatenate(input_audio_blocks, axis=0)
                    logger.debug(f"✅ 合并输入: {input_audio.shape}")
                except Exception as e:
                    logger.error(f"❌ 输入合并失败: {e}")
                    return

            # 合并输出数据
            if len(output_audio_blocks) == 0:
                logger.error("❌ 没有输出音频块")
                return
            elif len(output_audio_blocks) == 1:
                output_audio = output_audio_blocks[0]
                logger.debug(f"✅ 单个输出块: {output_audio.shape}")
                logger.debug(f"🔍 合并后立即检查输出: {output_audio.shape}, id={id(output_audio)}")
            else:
                try:
                    output_audio = np.concatenate(output_audio_blocks, axis=0)
                    logger.debug(f"✅ 合并输出: {output_audio.shape}")
                except Exception as e:
                    logger.error(f"❌ 输出合并失败: {e}")
                    return

            logger.debug(f"\n📊 最终合并数据:")
            logger.debug(f"  输入: {input_audio.shape} (dtype: {input_audio.dtype})")
            logger.debug(f"  输出: {output_audio.shape} (dtype: {output_audio.dtype})")
            logger.debug(f"  长度匹配: {'✅' if len(input_audio) == len(output_audio) else '❌'}")
            logger.debug(f"  预期长度: {int(TOTAL_DURATION * self.sample_rate)} ({TOTAL_DURATION}秒 @ {self.sample_rate}Hz)")

            # 保存输入录音 - 24位版本（与JACK版本完全一致）
            input_filename = f"umc1820_sync_input_24bit_{timestamp}.wav"
            input_filepath = output_dir / input_filename

            # 转换为24位PCM（与TMP版本一致的逻辑）
            if input_audio.dtype != np.int32:
                # 24位音频范围: -8388608 到 8388607
                input_audio_24 = (input_audio * 8388607).astype(np.int32)
            else:
                input_audio_24 = input_audio

            # 转换为float32格式，让sf.write自动处理PCM_24转换
            input_audio_float = np.clip(input_audio_24 / 8388607.0, -1.0, 1.0).astype(np.float32)

            logger.debug(f"🔊 输入24位: max={np.max(input_audio_float)}, min={np.min(input_audio_float)}")

            # 保存24位整数，保留原始幅度比例
            sf.write(input_filepath, input_audio_float, self.sample_rate, subtype='PCM_24')

            # 保存输出录音 - 24位版本（与TMP版本一致的逻辑）
            output_filename = f"umc1820_sync_output_24bit_{timestamp}.wav"
            output_filepath = output_dir / output_filename

            if output_audio.dtype != np.int32:
                # 24位音频范围: -8388608 到 8388607
                output_audio_24 = (output_audio * 8388607).astype(np.int32)
            else:
                output_audio_24 = output_audio

            # 转换为float32格式，让sf.write自动处理PCM_24转换
            output_audio_float = np.clip(output_audio_24 / 8388607.0, -1.0, 1.0).astype(np.float32)

            logger.debug(f"🔊 输出24位: max={np.max(output_audio_float)}, min={np.min(output_audio_float)}")

            # 保存24位整数，保留原始幅度比例
            sf.write(output_filepath, output_audio_float, self.sample_rate, subtype='PCM_24')

            # 保存合并文件：通道1=L输出, 通道2=R输出, 通道3-10=8个输入
            combined_filename = f"combined_output_input_24bit_{timestamp}.wav"
            combined_filepath = output_dir / combined_filename
            # output_audio现在是(frames, 2)双声道；input_audio是(frames, 8)
            output_for_combined = output_audio  # (frames, 2) 原始float32

            # 确保长度一致：padding输出到与输入相同长度
            if len(output_for_combined) < len(input_audio):
                padding_len = len(input_audio) - len(output_for_combined)
                padding = np.zeros((padding_len, 2), dtype=output_for_combined.dtype)
                output_for_combined = np.vstack([output_for_combined, padding])
                logger.debug(f"  📝 输出padding {padding_len} 样本到 {len(input_audio)}")

            # 拼接：通道1=L输出, 通道2=R输出, 通道3-10=输入
            combined_audio = np.concatenate([output_for_combined, input_audio], axis=1)

            logger.debug(f"🔊 合并音频: max={np.max(combined_audio)}, min={np.min(combined_audio)}")

            sf.write(combined_filepath, combined_audio, self.sample_rate, subtype='PCM_24')
            logger.info(f"✅ 合并文件已保存: {combined_filepath}")
            logger.debug(f"   通道1=L输出, 通道2=R输出, 通道3-10=输入 ({combined_audio.shape[1]}通道)")

            # 保存时间戳信息（与JACK版本一致）
            timestamp_info = {
                'recording_start_frame': self.sync_timestamps[0]['start_time'] if self.sync_timestamps else 0,
                'total_frames': len(input_audio),
                'sample_rate': self.sample_rate,
                'bit_depth': self.bit_depth,
                'pre_record_time': self.pre_record_time,
                'post_record_time': self.post_record_time,
                'signal_sequence': self.signal_sequence,
                'sync_info': sync_info
            }

            timestamp_filename = f"umc1820_sync_timestamps_24bit_{timestamp}.json"
            timestamp_filepath = output_dir / timestamp_filename

            with open(timestamp_filepath, 'w') as f:
                json.dump(timestamp_info, f, indent=2)

            logger.debug(f"✅ UMC1820 24位同步录音已保存（与JACK版本一致）:")
            logger.debug(f"  输入文件: {input_filepath}")
            logger.debug(f"  输出文件: {output_filepath}")
            logger.debug(f"  时间戳: {timestamp_filepath}")

            # 文件统计 - 24位版本
            input_size = input_filepath.stat().st_size
            output_size = output_filepath.stat().st_size
            input_duration = len(input_audio) / self.sample_rate
            output_duration = len(output_audio) / self.sample_rate

            logger.debug(f"📊 UMC1820 24位文件信息（与JACK版本一致）:")
            logger.debug(f"  输入: 大小={input_size/1024:.1f}KB, 时长={input_duration:.2f}秒, 位深=24位")
            logger.debug(f"  输出: 大小={output_size/1024:.1f}KB, 时长={output_duration:.2f}秒, 位深=24位")
            logger.debug(f"  理论文件大小比16位增加: 50%")

            # 基础同步验证（与JACK版本一致）
            self.basic_sync_verification(input_audio, output_audio)

        except Exception as e:
            logger.error(f"❌ UMC1820 24位同步录音保存失败: {e}")

    def _generate_signal_block(self, signal_config):
        """生成单个信号块（Chirp + 主信号）- 单声道版本"""
        chirp = self.generate_signal(
            'chirp',
            self.chirp_duration,
            freq_start=signal_config['chirp_freq_start'],
            freq_end=signal_config['chirp_freq_end'],
            return_mono=True
        )
        if signal_config['type'] == 'sweep':
            main_signal = self.generate_signal(
                'sweep',
                self.signal_duration,
                freq_start=signal_config['freq_start'],
                freq_end=signal_config['freq_end'],
                return_mono=True
            )
        else:
            main_signal = self.generate_signal(
                signal_config['type'],
                self.signal_duration,
                freq=signal_config.get('freq'),
                return_mono=True
            )
        return np.concatenate([chirp, main_signal])

    def generate_complete_stereo_output(self):
        """生成完整的立体声输出信号（按照用户表的时间表）
        R: 信号#1在0.99s, #2在3.99s, #3在6.99s, #4在9.99s, #5在12.99s, #6在15.99s
        L: 信号#1在1.99s, #2在4.99s, #3在7.99s, #4在10.99s, #5在13.99s, #6在16.99s
        每个信号块 = 0.01s Chirp + 1s 主信号 = 1.01s
        间隔 = 1.99s
        """
        return self.signal_generator.generate_complete_stereo_output()

    def basic_sync_verification(self, input_audio, output_audio):
        """基础同步验证（无复杂互相关计算）- 严格遵循JACK版本"""
        try:
            logger.debug(f"\n🔄 UMC1820基础同步验证（ALSA版本）:")
            logger.debug("=" * 40)

            # 基本参数对比（与JACK版本一致）
            input_duration = len(input_audio) / self.sample_rate
            output_duration = len(output_audio) / self.sample_rate
            duration_diff_ms = abs(input_duration - output_duration) * 1000

            logger.debug(f"📊 录音长度对比:")
            logger.debug(f"  输入时长: {input_duration:.4f}秒")
            logger.debug(f"  输出时长: {output_duration:.4f}秒")
            logger.debug(f"  时长差: {duration_diff_ms:.1f}ms")

            if duration_diff_ms < 1.0:
                logger.debug(f"  ✅ 时间同步: 优秀 (<1ms)")
            elif duration_diff_ms < 10.0:
                logger.debug(f"  ✅ 时间同步: 良好 (<10ms)")
            else:
                logger.debug(f"  ⚠️  时间同步: 需要检查 (>10ms)")

            # 幅度分析（简化版）（与JACK版本一致）
            input_max = np.max(np.abs(input_audio))
            input_rms = np.sqrt(np.mean(input_audio**2))
            output_max = np.max(np.abs(output_audio))
            output_rms = np.sqrt(np.mean(output_audio**2))

            logger.debug(f"📈 UMC1820 24位幅度对比:")
            logger.debug(f"  输入: 最大值={input_max:.6f}, RMS={input_rms:.6f}")
            logger.debug(f"  输出: 最大值={output_max:.6f}, RMS={output_rms:.6f}")

            # 简单的能量对比（避免复杂计算）（与JACK版本一致）
            if input_rms > 0 and output_rms > 0:
                gain_db = 20 * np.log10(output_rms / input_rms)
                logger.debug(f"  能量增益: {gain_db:.1f}dB")

            # 分段能量对比（避免互相关）（与JACK版本一致）
            self.basic_segment_analysis(input_audio, output_audio)

        except Exception as e:
            logger.error(f"❌ UMC1820基础同步验证失败: {e}")

    def basic_segment_analysis(self, input_audio, output_audio):
        """基础分段分析（无复杂计算）- 严格遵循JACK版本"""
        try:
            logger.debug(f"\n📊 UMC1820 24位基础分段分析:")

            # 计算每个阶段的样本范围（与JACK版本一致）
            pre_record_samples = int(self.pre_record_time * self.sample_rate)
            signal_duration_samples = int(len(self.signal_sequence) * (self.signal_duration + self.signal_interval) * self.sample_rate)

            # 预录音段分析（背景噪声）- 简化计算（与JACK版本一致）
            if len(input_audio) >= pre_record_samples and len(output_audio) >= pre_record_samples:
                input_pre = input_audio[:pre_record_samples]
                output_pre = output_audio[:pre_record_samples]

                # 使用采样估计而非完整计算（与JACK版本一致）
                sample_size = min(10000, len(input_pre))  # 限制采样大小
                input_pre_sample = input_pre[:sample_size]
                output_pre_sample = output_pre[:sample_size]

                input_pre_rms = np.sqrt(np.mean(input_pre_sample**2))
                output_pre_rms = np.sqrt(np.mean(output_pre_sample**2))

                logger.debug(f"🔇 预录音段 (0-{self.pre_record_time}秒) - UMC1820 24位:")
                logger.debug(f"  输入背景噪声: RMS={input_pre_rms:.8f}")
                logger.debug(f"  输出背景噪声: RMS={output_pre_rms:.8f}")

            # 信号段分析 - 简化计算（与JACK版本一致）
            if len(input_audio) >= pre_record_samples + signal_duration_samples:
                input_signal = input_audio[pre_record_samples:pre_record_samples + signal_duration_samples]
                output_signal = output_audio[pre_record_samples:pre_record_samples + signal_duration_samples]

                # 采样估计（与JACK版本一致）
                signal_sample_size = min(50000, len(input_signal))  # 限制采样大小
                input_signal_sample = input_signal[:signal_sample_size]
                output_signal_sample = output_signal[:signal_sample_size]

                input_signal_rms = np.sqrt(np.mean(input_signal_sample**2))
                output_signal_rms = np.sqrt(np.mean(output_signal_sample**2))

                logger.debug(f"🎵 信号段 ({self.pre_record_time}-{self.pre_record_time + len(self.signal_sequence) * (self.signal_duration + self.signal_interval)}秒) - UMC1820 24位:")
                logger.debug(f"  输入信号强度: RMS={input_signal_rms:.8f}")
                logger.debug(f"  输出信号强度: RMS={output_signal_rms:.8f}")

                if input_signal_rms > 0:
                    gain_db = 20 * np.log10(output_signal_rms / input_signal_rms + 1e-10)
                    logger.debug(f"  信号增益: {gain_db:.1f}dB")

        except Exception as e:
            logger.error(f"❌ UMC1820 24位基础分段分析失败: {e}")
