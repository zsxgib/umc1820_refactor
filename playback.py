"""
播放模块 - 音频播放相关功能
"""

import numpy as np
import logging
import alsaaudio
import subprocess
import tempfile
import wave
import time

logger = logging.getLogger(__name__)


class AudioPlayback:
    """音频播放类"""

    def __init__(self, sample_rate=192000, channels=8, period_size=256, output_device=None, output_volume=110):
        self.sample_rate = sample_rate
        self.channels = channels
        self.period_size = period_size
        self.output_device = output_device
        self.output_volume = output_volume

    def generate_device_list(self, device_path):
        """根据设备路径生成设备列表

        Args:
            device_path: 设备路径，如 'hw:4,0'

        Returns:
            list: 设备列表
        """
        from .config import OUTPUT_SPEAKER_GAIN, OUTPUT_WAV_GAIN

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
                        logger.debug(f"⚠️ 设备 {dev} 失败: {result.stderr.strip()}")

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
                        logger.debug(f"设备 {dev} 忙，尝试下一个...")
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

    def record_while_playing(self, device, stereo_wav_path, sample_rate, channels, period_size, unpack_func):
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
                channels=channels,
                rate=192000,
                periodsize=period_size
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

            total_duration = 20.0
            total_frames = int(total_duration * sample_rate)
            target_samples = total_frames * channels

            while recorded_samples < target_samples:
                try:
                    length, record_data = pcm_in.read()
                    if length > 0:
                        audio_chunk = unpack_func(record_data)
                        audio_data.append(audio_chunk)
                        recorded_samples += len(audio_chunk)

                        if len(audio_data) % 500 == 0:
                            current_duration = recorded_samples / channels / sample_rate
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
            total_frames = len(final_audio_1d) // channels
            final_audio = final_audio_1d.reshape(total_frames, channels)

            logger.debug(f"✅ 录音完成: {final_audio.shape}")
            return final_audio

        except Exception as e:
            logger.error(f"❌ 播放录音失败: {e}")
            import traceback
            traceback.print_exc()
            return np.array([])

    def continuous_record_with_playback(self, device, r_signal_files, l_signal_files, sample_rate, channels, period_size, signal_sequence, chirp_duration, signal_duration, unpack_func):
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
                        channels=channels,  # 多通道录制
                        rate=192000,  # 强制192kHz
                        periodsize=period_size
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

            # 总录音时长 = 20秒（用户要求：(1.99+0.01+1)*6 +2）
            total_duration = 20
            total_frames = int(total_duration * sample_rate)  # 2,688,000帧
            target_samples = total_frames * channels  # 21,504,000样本值 (帧×通道)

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
                sig_config = signal_sequence[i]
                if sig_config['type'] == 'sweep':
                    freq_desc = f"扫频{sig_config['freq_start']}-{sig_config['freq_end']}Hz"
                elif sig_config['type'] == 'sine':
                    freq_desc = f"{sig_config['freq']}Hz正弦波"
                elif sig_config['type'] == 'square':
                    freq_desc = f"{sig_config['freq']}Hz方波"
                else:
                    freq_desc = sig_config['name']

                total_sig_duration = chirp_duration + signal_duration

                # R声道 - 使用R用文件（信号在右声道）
                r_start_time = r_start_times[i]
                playback_schedule.append({
                    'start': r_start_time,
                    'end': r_start_time + total_sig_duration,
                    'chirp_start': r_start_time,
                    'chirp_end': r_start_time + chirp_duration,
                    'signal_start': r_start_time + chirp_duration,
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
                    'chirp_end': l_start_time + chirp_duration,
                    'signal_start': l_start_time + chirp_duration,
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
                        audio_chunk = unpack_func(record_data)
                        # 直接作为单声道处理
                        audio_data.append(audio_chunk)
                        recorded_samples += len(audio_chunk)

                        # 每500个周期输出一次进度
                        if len(audio_data) % 500 == 0:
                            current_frames = recorded_samples / channels
                            current_duration = current_frames / sample_rate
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
            total_frames = len(final_audio_1d) // channels
            final_audio = final_audio_1d.reshape(total_frames, channels)
            actual_duration = total_frames / sample_rate

            logger.debug(f"✅ 合并后数据: {final_audio.shape} ({total_frames}帧 × {channels}通道) = {actual_duration:.2f}s")

            return final_audio

        except Exception as e:
            logger.error(f"❌ 连续录音失败: {e}")
            import traceback
            traceback.print_exc()
            return np.array([])
