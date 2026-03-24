"""
UMC1820 Refactor Package
BEHRINGER UMC1820 USB音频接口测试工具
"""

from .recorder import UMC1820Recorder, AudioSettingsManager, HardwareClock
from .signal_gen import SoftwareSyncCapability, SignalGenerator
from .config import (
    OUTPUT_SPEAKER_GAIN,
    OUTPUT_WAV_GAIN,
    OUTPUT_CHIRP_GAIN,
    INPUT_MIC_GAIN,
    MIC_MONO_GAIN,
    AUTO_RESTORE_SETTINGS,
    MIC_SOFTWARE_GAIN
)

__all__ = [
    'UMC1820Recorder',
    'AudioSettingsManager',
    'HardwareClock',
    'SoftwareSyncCapability',
    'SignalGenerator',
    'OUTPUT_SPEAKER_GAIN',
    'OUTPUT_WAV_GAIN',
    'OUTPUT_CHIRP_GAIN',
    'INPUT_MIC_GAIN',
    'MIC_MONO_GAIN',
    'AUTO_RESTORE_SETTINGS',
    'MIC_SOFTWARE_GAIN',
]
