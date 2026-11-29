# htd_env_windows

`htd_task` 的 Windows 便携开发环境：ConEmu + Python 3.11 + ARM GCC 10.3，双击启动，不改系统环境变量。

## 快速开始

1. 放到**纯英文、无空格**路径，例如 `D:\htd_env_windows`；
2. 双击 `htd_env.bat`；
3. 首次启动自动创建 `.venv` 并安装 `scripts`（需联网），窗口最后出现 `ENV_ROOT=...` 即完成。

```bat
python --version && arm-none-eabi-gcc --version && scons --version
```

根目录含中文/空格时 `env-init.bat` 会警告；`menuconfig` 的当前目录含中文会直接退出。

## 包含什么

| 组件       | 位置 / 版本                                  | 用途                                             |
| ---------- | -------------------------------------------- | ------------------------------------------------ |
| ConEmu     | `ConEmu/`，230724                            | 终端，默认任务 `{htd-env}`                       |
| Python     | `python-3.11.9-amd64/`，3.11.9               | 运行脚本，`.venv` 内含 SCons 4.11.1              |
| ARM GCC    | `toolchain/arm_gcc/mingw/bin/`，10.3-2021.10 | `arm-none-eabi-gcc/g++/ar/objcopy/size`          |
| 命令行工具 | `bin/`                                       | Make 3.81、AStyle 3.1、ADB 1.0.40、MSYS 工具（grep/sed/find/tar/gzip/diff/less 等）、kconfig |

`requirements.txt` 是完整依赖清单，首次启动不会全装；需要时 `pip install -r requirements.txt`。

## 启动后

会话内自动设置 `ENV_ROOT`、`ENV_EXEC_PATH`、`ENV_CC=gcc`，把 `bin` 和 ARM GCC 前置到 `PATH`，并激活 `.venv`。因此 `python`、`scons`、`menuconfig` 可直接用。

这些变量只在 ConEmu 窗口内有效；普通 `cmd` 里没有 `ENV_ROOT`，不要直接跑 `menuconfig`。

## 配合 htd_task

GCC 构建时，取消工程 `config.py` 里这组注释：

```python
if os.getenv('ENV_CC'):
    CROSS_TOOL = os.getenv('ENV_CC')
if os.getenv('ENV_EXEC_PATH'):
    EXEC_PATH = os.getenv('ENV_EXEC_PATH')
```

`CROSS_TOOL` 和 `EXEC_PATH` 必须同时有，只改前者会报错。然后：

```bat
cd /d D:\htd_task\example\stm32xxx\stm32f411xx
scons
```

Keil / IAR 不在本环境内，需自行安装并配置 `EXEC_PATH`。

`menuconfig` 用于编辑工程 `Kconfig` 并生成 `htd_config.h`：

```bat
menuconfig            # 界面配置，保存后生成 htd_config.h
menuconfig --generate # 由 .config 直接生成
```

当前目录必须有 `Kconfig`；生成文件名可在 `.config` 中用 `CONFIG_TARGET_FILE` 修改。

## 常见问题

- **建 venv 失败**：多为网络问题，删掉 `.venv` 重开窗口，或手动建 venv 后 `pip install -r requirements.txt`。
- **`git` / `qemu` 找不到**：组件已移除，`env-init.bat` 仍会加它们的旧路径，属正常；需要时自行安装。
- **`menuconfig` 花屏**：确认当前目录是纯英文路径，并使用 ConEmu 窗口。
- **改了 `scripts/` 不生效**：执行 `pip install scripts --force-reinstall`。
