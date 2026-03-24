"""
BEHRINGER UMC1820 软件级同步录音测试 - ALSA专业版

基于ALSA软件级同步机制的14阶段精确同步录音系统：
1. 系统时间戳 - 纳秒级精度时间基准
2. 14阶段精确控制 - 样本级精度同步
3. 动态格式检测 - 智能处理24位/32位数据
4. 192kHz优化 - 专业音频性能

技术突破：
- 同步精度从毫秒级提升到纳秒级（<1μs）
- 消除第1个信号延迟1秒问题
- 消除前5个信号逐渐延迟现象
- 实现严格14秒时长，无累积误差

音量配置:
   输出喇叭增益: 80/127 (63%, -4dB) - 可调整
   输出WAV文件增益: 0.8 (80%) - 可调整
   输入麦克风增益: 80/127 (63%, -4dB) - 平衡噪声和信号

硬件要求:
   - 需要ALSA 1.1.0+支持
   - BEHRINGER UMC1820支持设备访问
   - 建议root权限运行以获得实时优先级
"""

import sys
import os
import logging
import argparse

# 添加项目路径
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from umc1820_refactor.config import AUTO_RESTORE_SETTINGS
from umc1820_refactor.recorder import UMC1820Recorder, AudioSettingsManager

# 配置日志 - 默认INFO级别
LOG_LEVEL = logging.INFO

# 配置日志格式和级别
logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# 导入声卡选择工具
try:
    from select_audio_device import select_audio_device_gui, PYQT5_AVAILABLE
    DEVICE_SELECTION_AVAILABLE = True
except ImportError:
    DEVICE_SELECTION_AVAILABLE = False
    PYQT5_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.debug("select_audio_device模块不可用，将使用自动设备检测")


def main():
    """主函数"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description='UMC1820软件级同步录音测试',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
设备选择选项:
  --use-gui           使用图形界面选择声卡设备（推荐）
  --auto-device       自动检测并使用UMC1820设备
  --device DEVICE     指定设备路径 (例如: hw:5,0)

日志选项:
  -v, --verbose       显示详细日志（DEBUG级别）
  -q, --quiet         只显示警告和错误（WARNING级别）

默认行为: 如果--use-gui且PyQt5可用，则启动GUI；否则自动检测设备
        """
    )

    parser.add_argument(
        '--use-gui',
        action='store_true',
        help='使用图形界面选择声卡设备（需要PyQt5）'
    )

    parser.add_argument(
        '--auto-device',
        action='store_true',
        help='自动检测并使用UMC1820设备'
    )

    parser.add_argument(
        '--device',
        type=str,
        help='手动指定设备路径 (例如: hw:5,0 或 plughw:5,0)'
    )

    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='显示详细日志（DEBUG级别）'
    )

    parser.add_argument(
        '-q', '--quiet',
        action='store_true',
        help='只显示警告和错误（WARNING级别）'
    )

    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        log_level = logging.DEBUG
    elif args.quiet:
        log_level = logging.WARNING
    else:
        log_level = logging.INFO

    logging.getLogger().setLevel(log_level)

    # 确定设备选择策略
    use_gui = False
    if args.use_gui:
        if PYQT5_AVAILABLE and DEVICE_SELECTION_AVAILABLE:
            use_gui = True
        else:
            logger.debug("PyQt5或设备选择工具不可用，使用自动检测")
    elif not args.auto_device and not args.device:
        # 默认：如果PyQt5可用，使用GUI；否则自动检测
        use_gui = PYQT5_AVAILABLE and DEVICE_SELECTION_AVAILABLE

    logger.debug("🎛️ UMC1820 软件级同步录音测试")
    logger.debug("=" * 60)
    logger.debug("💡 软件级同步特性:")
    logger.debug("💡 1. 系统时间戳 - 纳秒级精度")
    logger.debug("💡 2. 软件同步调度 - 高效时序控制")
    logger.debug("💡 3. 14阶段精确控制 - 样本级同步")
    logger.debug("💡 4. 动态格式检测 - 智能数据处理")
    logger.debug("💡 5. 192kHz优化 - 专业音频性能")
    logger.debug("=" * 60)

    # 初始化测试器
    tester = UMC1820Recorder(
        use_gui_selection=use_gui,
        device_path=args.device
    )

    try:
        # 先清理占用声卡的进程
        tester.kill_audio_processes()
        # 选择设备
        tester.setup_device()
        # 运行测试
        tester.run_sync_test()

    except KeyboardInterrupt:
        logger.info("\n🛑 程序被用户中断")

    except Exception as e:
        logger.error(f"\n❌ 程序运行失败: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # 🧹 清理：恢复原始音频设置（如果启用了自动恢复）
        if AUTO_RESTORE_SETTINGS:
            try:
                if hasattr(tester, 'original_settings') and tester.original_settings:
                    AudioSettingsManager.restore_original_settings(tester.original_settings)
                else:
                    logger.info("🔄 没有可恢复的设置")
            except Exception as e:
                logger.error(f"❌ 恢复设置时出错: {e}")
        else:
            logger.info("🔄 自动恢复已禁用，保持当前音频设置")

        logger.debug("\n🏁 程序结束")
        logger.debug("=" * 60)


if __name__ == "__main__":
    main()
