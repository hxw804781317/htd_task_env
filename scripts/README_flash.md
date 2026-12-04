# `flash` —— htd_env 的 OpenOCD 批量烧录命令

`flash` 是集成进 `htd_env_windows\scripts` 的一个命令，用来按 JSON 配置调用 OpenOCD，
把 bootloader、app、分区/配置区、任意数据区一次性烧进 STM32。

设计要点：

- **一份 JSON 描述全部镜像**，改地址只改配置，不改脚本；
- **一次 OpenOCD 会话内连续 `program`**，J-Link 只连一次，不用为每个 bin 重新握手；
- **烧录前统一校验**：文件存在、地址必填、大小是否超区、地址是否重叠、是否超出 Flash 范围；
- 命令不限制当前目录字符集，`D:\豆包项目\...` 这种中文路径可直接用。

---

## 1. 安装

在 htd_env 的 ConEmu 窗口里执行一次即可：

```bat
pip install D:\github-open\htd_env_windows\scripts
```

改了 `cmd_flash.py` 之后需要重装：

```bat
pip install D:\github-open\htd_env_windows\scripts --no-deps --force-reinstall
```

`--no-deps` 是为了不重复走网络安装 SCons、kconfiglib 那些已有依赖。

安装后会生成三个等价入口：

| 命令 | 说明 |
| ---- | ---- |
| `flash` | 简写，推荐 |
| `htd-flash` | 别名，避免和其他工具重名时使用 |
| `htd-env flash` | 走 htd-env 的子命令分发 |

验证：

```bat
flash --help
```

---

## 2. 快速开始

```bat
cd /d D:\豆包项目\htd_task\example\stm32xxx\stm32f411xx-bootapp

flash --init        rem 1. 生成 flash.json 模板
flash --dry-run     rem 2. 先看会执行什么，不碰硬件
flash               rem 3. 真正烧录
```

`--init` 生成的模板里地址是示例值，必须先按你的分区布局改 `addr` 和 `file`，
再执行真正的烧录。

---

## 3. 命令参数

```bat
flash [json路径] [选项]
```

| 参数 | 说明 |
| ---- | ---- |
| `json路径` | 可选，默认使用当前目录的 `flash.json` |
| `--init` | 在当前目录生成 `flash.json` 模板，已存在则拒绝覆盖 |
| `--list` | 只校验配置并列出镜像，不烧录 |
| `--dry-run` | 只打印将要执行的 OpenOCD 完整命令 |
| `--only a,b` | 只烧指定名称的镜像，逗号分隔 |
| `--no-verify` | 关闭回读校验，烧录更快 |
| `--strict-overlap` | 地址重叠时直接报错（默认只告警） |
| `--openocd PATH` | 指定 `openocd.exe` 路径 |
| `--scripts DIR` | 指定 OpenOCD 的 `share/openocd/scripts` 目录 |

示例：

```bat
flash board_a.json --dry-run
flash --only bootloader,app
flash board_a.json --openocd D:\github-open\htd_env_windows\openocd\bin\openocd.exe
```

---

## 4. JSON 配置说明

JSON 支持 `//`、`#`、`/* */` 三种注释写法，方便标注地址来源。

```json
{
  "openocd": {
    "exe": "",
    "interface": "interface/jlink.cfg",
    "transport": "swd",
    "target": "target/stm32f4x.cfg",
    "adapter_speed_khz": 2000,
    "pre_init": [],
    "post_program": []
  },

  "options": {
    "base_dir": ".",
    "verify": true,
    "halt_before": true,
    "reset_after": "run",
    "mass_erase": false,
    "strict_overlap": false,
    "flash_base": "0x08000000",
    "flash_size": "0x80000"
  },

  "images": [
    {
      "name": "bootloader",
      "file": "build/htd_boot.bin",
      "addr": "0x08000000",
      "max_size": "0x10000",
      "enabled": true,
      "optional": false
    }
  ]
}
```

### 4.1 `openocd` 段

| 字段 | 说明 |
| ---- | ---- |
| `exe` | `openocd.exe` 路径。留空则自动查找，见第 6 节 |
| `scripts` | 可选，`share/openocd/scripts` 目录。留空按 `exe` 位置推导 |
| `interface` | 调试器配置，J-Link 用 `interface/jlink.cfg`，ST-Link 用 `interface/stlink.cfg` |
| `transport` | `swd` 或 `jtag`，STM32F4 一般用 `swd` |
| `target` | 目标芯片配置，F401/F411 用 `target/stm32f4x.cfg` |
| `adapter_speed_khz` | 调试时钟，不稳时降到 1000 或 500 |
| `pre_init` | 追加在 `init` 之前的 OpenOCD 命令数组，例如 `["reset_config srst_only srst_nogate connect_assert_srst"]` |
| `post_program` | 追加在全部 `program` 之后的命令数组 |

### 4.2 `options` 段

| 字段 | 默认 | 说明 |
| ---- | ---- | ---- |
| `base_dir` | `.` | `images[].file` 的相对基准，相对 JSON 所在目录 |
| `verify` | `true` | 全局回读校验开关 |
| `halt_before` | `true` | 烧录前执行 `reset halt`，建议保持开启 |
| `reset_after` | `run` | `run` 烧完运行、`halt` 烧完停住、`none` 不复位 |
| `mass_erase` | `false` | 整片擦除，会清掉 NVS 一类的旧数据，谨慎开启 |
| `strict_overlap` | `false` | 地址重叠从告警升级为错误 |
| `flash_base` | `0x08000000` | Flash 起始地址，用于范围检查 |
| `flash_size` | `0x80000` | Flash 容量，F401RE/F411RE 为 512 KB，F401CC 为 256 KB |

`mass_erase` 内部执行的是 `stm32f4x mass_erase 0`，换芯片系列时要改成对应的命令，
或直接关掉这个选项。

### 4.3 `images` 数组

每一项描述一个镜像，字段如下：

| 字段 | 必填 | 说明 |
| ---- | ---- | ---- |
| `name` | 是 | 名称，`--only` 按它过滤，日志按它显示 |
| `file` | 是 | 文件路径，相对 `base_dir`，也支持绝对路径 |
| `addr` | `.bin` 必填 | 烧录起始地址，`0x` 十六进制或十进制都行，别名 `offset` |
| `max_size` | 否 | 区大小上限，文件超出直接报错 |
| `enabled` | 否 | 默认 `true`，`false` 时保留配置但不参与烧录 |
| `optional` | 否 | 默认 `false`，`true` 时文件缺失只跳过并告警 |
| `verify` | 否 | 单项覆盖全局校验开关 |
| `pad` | 否 | 写入前用 `0xFF` 补齐到擦除边界 |

支持的文件类型：

- `.bin`：必须给 `addr`；
- `.elf` / `.hex`：地址已包含在文件里，`addr` 可省略。

---

## 5. 典型配置

### 5.1 bootloader + app + 配置区

```json
{
  "openocd": {
    "interface": "interface/jlink.cfg",
    "transport": "swd",
    "target": "target/stm32f4x.cfg"
  },
  "options": { "verify": true, "flash_size": "0x80000" },
  "images": [
    { "name": "bootloader", "file": "../stm32f411xx-bootloader/build/htd_boot.bin",
      "addr": "0x08000000", "max_size": "0x10000" },
    { "name": "app", "file": "build/htd_app.bin",
      "addr": "0x08010000", "max_size": "0x10000" },
    { "name": "partition", "file": "build/partition.bin",
      "addr": "0x08030000", "max_size": "0x8000", "optional": true }
  ]
}
```

### 5.2 A/B 双区

```json
"images": [
  { "name": "bootloader", "file": "build/htd_boot.bin", "addr": "0x08000000", "max_size": "0x10000" },
  { "name": "app_a", "file": "build/app_a.bin", "addr": "0x08010000", "max_size": "0x10000" },
  { "name": "app_b", "file": "build/app_b.bin", "addr": "0x08020000", "max_size": "0x10000" },
  { "name": "config", "file": "build/config.bin", "addr": "0x08030000", "max_size": "0x8000" }
]
```

只更新 B 区时可以：

```bat
flash --only app_b
```

### 5.3 追加任意数据区

字库、参数表、资源包都用同一种写法，不需要改脚本：

```json
{ "name": "font", "file": "build/font.bin", "addr": "0x08060000", "max_size": "0x20000" }
```

### 5.4 用 ELF 直接烧

```json
{ "name": "app", "file": "build/htd_app.elf" }
```

不用写 `addr`，OpenOCD 会按 ELF 里的段地址写入。

---

## 6. OpenOCD 是怎么被找到的

按以下顺序取第一个存在的：

1. 命令行 `--openocd` 指定的路径；
2. JSON 里 `openocd.exe`；
3. 环境变量 `OPENOCD_EXE`；
4. `%ENV_ROOT%\openocd\bin\openocd.exe`；
5. `%ENV_ROOT%\bin\openocd.exe` / `openocd.bat`；
6. `PATH` 上的 `openocd`。

`scripts` 目录同理：`--scripts` → JSON `openocd.scripts` → `OPENOCD_SCRIPTS`
→ `<openocd.exe>\..\..\share\openocd\scripts`。

如果解析到的是 `.bat` 包装脚本，程序会自动用 `cmd /c` 启动它。

在 htd_env 的 ConEmu 窗口里，第 4 条即可命中，通常不用配任何路径。

---

## 7. 实际执行的命令

`flash --dry-run` 会原样打印，典型输出：

```text
openocd.exe -s .../share/openocd/scripts
  -f interface/jlink.cfg
  -c "transport select swd"
  -f target/stm32f4x.cfg
  -c "adapter speed 2000"
  -c init
  -c "reset halt"
  -c "program {D:/proj/build/htd_boot.bin} 0x08000000 verify"
  -c "program {D:/proj/build/htd_app.bin} 0x08010000 verify"
  -c "reset run"
  -c shutdown
```

路径用 `{}` 包住，所以目录带空格也不会截断；
所有 `program` 在同一个会话里连续执行，芯片只复位一次。

---

## 8. 退出码

| 码 | 含义 |
| -- | ---- |
| `0` | 成功 |
| `1` | OpenOCD 执行失败（连接、擦写、校验等） |
| `2` | 配置或文件校验失败（JSON 错、文件缺失、超区、重叠等） |
| `3` | 找不到 OpenOCD 或无法启动 |

可以直接串联：

```bat
flash && echo FLASH_OK
```

---

## 9. 常见问题

**`找不到 openocd`**

没在 htd_env 的 ConEmu 窗口里运行，或 `ENV_ROOT` 没设置。用 `flash --openocd <路径>` 指定，
或在 JSON 里写死 `openocd.exe`。

**`No J-Link device found`**

J-Link 未被识别。先用 SEGGER 工具确认能连；Windows 下 OpenOCD 的 jlink 驱动走 libusb，
和 SEGGER 自带驱动可能冲突，必要时换 WinUSB 驱动。

**`flash write failed` / 超时**

检查 `VTref`、`GND`、`SWDIO(PA13)`、`SWCLK(PA14)`、`NRST`，确认目标板已上电；
把 `adapter_speed_khz` 降到 1000 或 500 再试。

**`[ERROR] 文件不存在`**

先构建对应工程，或把该项 `enabled` 设为 `false`，或加 `optional: true`。

**`[ERROR] 超出区大小`**

bin 比 `max_size` 大，说明布局或编译选项需要调整，不要靠调大 `max_size` 掩盖问题。

**`[WARN] 地址重叠`**

两个镜像区间相交，通常是 `addr` 抄错或 bootloader 分区改过但配置没同步。

**中文乱码**

命令会自动处理 cp437 终端；如果仍然乱码，在 ConEmu 里先执行 `chcp 65001`。

---

## 10. 地址必须自己核对

`flash` 只负责把文件写到指定地址，**不会校验地址与分区语义是否一致**。地址要同时对齐两处：

1. bootloader 里的 `HTD_BOOTLOADER_ADDR` / `HTD_BOOT_BANKA_ADDR` /
   `HTD_BOOT_BANKB_ADDR` / `HTD_BOOT_CONFIG_ADDR`；
2. 应用工程链接脚本（`.ld` / `.icf` / `.sct`）里的 Flash 起始地址。

两边不一致时，烧录会“成功”，但芯片启动会失败或跑飞。

---

## 11. 相关文件

| 位置 | 说明 |
| ---- | ---- |
| `htd_env_windows\scripts\cmds\cmd_flash.py` | 命令实现 |
| `htd_env_windows\scripts\env.py` | 子命令注册与入口函数 |
| `htd_env_windows\scripts\setup.py` | `console_scripts` 声明 |
| `htd_task\example\stm32xxx\stm32f411xx-bootapp\flash.json` | 可直接用的配置示例 |
| `htd_task\example\stm32xxx\stm32f411xx-bootapp\flash_auto.py` | 免安装的独立版本，逻辑等价 |