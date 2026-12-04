# -*- coding:utf-8 -*-
"""按 JSON 配置调用 OpenOCD 批量烧录。

一份 JSON 描述所有镜像（bootloader / app / app_b / 配置区 / 任意数据区），
一次 OpenOCD 会话内连续 program，J-Link 只连一次。

用法:
  flash                      # 使用当前目录 flash.json
  flash my_board.json        # 指定配置
  flash --init               # 生成一份 flash.json 模板
  flash --list               # 只校验配置并列出镜像
  flash --dry-run            # 只打印 OpenOCD 命令
  flash --only bootloader,app
  flash --no-verify
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_RUN_FAIL = 1
EXIT_CFG_FAIL = 2
EXIT_NO_TOOL = 3

NO_ADDR_SUFFIX = ('.elf', '.hex')

TEMPLATE = """{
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
      "optional": false,
      "note": "bootloader 区"
    },
    {
      "name": "app",
      "file": "build/htd_app.bin",
      "addr": "0x08010000",
      "max_size": "0x10000",
      "enabled": true,
      "optional": false,
      "note": "A 区应用，地址必须等于 HTD_BOOT_BANKA_ADDR"
    }
  ]
}
"""


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------
def _prepare_console():
    """cp437 / ascii 终端下切到 UTF-8，避免中文乱码；cp936 保持不动。"""
    if os.name != 'nt':
        return
    enc = (getattr(sys.stdout, 'encoding', '') or '').lower().replace('_', '-')
    if enc in ('utf-8', 'utf8', 'cp936', 'gbk', 'gb2312', 'cp950', 'big5'):
        return
    try:
        os.system('chcp 65001 > nul')
    except Exception:
        pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


def _strip_comments(text):
    """去掉 // 、/* */ 和 # 注释，字符串内部不处理。"""
    out = []
    i, n = 0, len(text)
    in_str = False
    escaped = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == '"':
                in_str = False
            i += 1
            continue

        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
        elif ch == '/' and i + 1 < n and text[i + 1] == '/':
            while i < n and text[i] != '\n':
                i += 1
        elif ch == '/' and i + 1 < n and text[i + 1] == '*':
            i += 2
            while i + 1 < n and not (text[i] == '*' and text[i + 1] == '/'):
                i += 1
            i = min(i + 2, n)
        elif ch == '#':
            while i < n and text[i] != '\n':
                i += 1
        else:
            out.append(ch)
            i += 1
    return ''.join(out)


def _parse_int(value, field):
    if isinstance(value, bool):
        raise ValueError('%s: 不能是布尔值' % field)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        s = value.strip().replace('_', '')
        try:
            return int(s, 0)
        except ValueError:
            raise ValueError('%s: 无法解析为整数 -> %r' % (field, value))
    raise ValueError('%s: 类型不支持 -> %s' % (field, type(value).__name__))


def _fmt_size(n):
    if n < 1024:
        return '%d B' % n
    if n < 1024 * 1024:
        return '%.1f KB' % (n / 1024.0)
    return '%.2f MB' % (n / 1024.0 / 1024.0)


def _resolve(value, base):
    p = Path(value)
    return p if p.is_absolute() else (base / p)


def _tcl_path(path):
    return Path(path).resolve().as_posix()


# --------------------------------------------------------------------------
# OpenOCD 定位
# --------------------------------------------------------------------------
def _find_openocd(cfg, base, cli_path=None):
    candidates = []

    if cli_path:
        candidates.append(_resolve(cli_path, base))

    exe = (cfg.get('openocd') or {}).get('exe')
    if exe:
        candidates.append(_resolve(exe, base))

    env_exe = os.environ.get('OPENOCD_EXE')
    if env_exe:
        candidates.append(Path(env_exe))

    env_root = os.environ.get('ENV_ROOT')
    if env_root:
        candidates.append(Path(env_root) / 'openocd' / 'bin' / 'openocd.exe')
        candidates.append(Path(env_root) / 'bin' / 'openocd.exe')
        candidates.append(Path(env_root) / 'bin' / 'openocd.bat')

    which = shutil.which('openocd')
    if which:
        candidates.append(Path(which))

    for c in candidates:
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    return None


def _find_scripts(cfg, exe, cli_dir=None):
    candidates = []

    if cli_dir:
        candidates.append(Path(cli_dir))

    scripts = (cfg.get('openocd') or {}).get('scripts')
    if scripts:
        candidates.append(Path(scripts))

    env_scripts = os.environ.get('OPENOCD_SCRIPTS')
    if env_scripts:
        candidates.append(Path(env_scripts))

    # <openocd>/bin/openocd.exe -> <openocd>/share/openocd/scripts
    candidates.append(Path(exe).parent.parent / 'share' / 'openocd' / 'scripts')

    for c in candidates:
        try:
            if (c / 'target').is_dir():
                return c
        except OSError:
            continue
    return None


# --------------------------------------------------------------------------
# 配置读取与校验
# --------------------------------------------------------------------------
def _load(path):
    try:
        raw = path.read_text(encoding='utf-8-sig')
    except OSError as e:
        print('[ERROR] 读取配置失败: %s\n        %s' % (path, e))
        sys.exit(EXIT_CFG_FAIL)

    try:
        cfg = json.loads(_strip_comments(raw))
    except json.JSONDecodeError as e:
        print('[ERROR] JSON 解析失败: %s' % path)
        print('        第 %d 行 第 %d 列: %s' % (e.lineno, e.colno, e.msg))
        sys.exit(EXIT_CFG_FAIL)

    if not isinstance(cfg, dict):
        print('[ERROR] JSON 顶层必须是对象')
        sys.exit(EXIT_CFG_FAIL)
    return cfg


def _collect(cfg, base, only, no_verify, strict_overlap):
    items = cfg.get('images')
    if not isinstance(items, list) or not items:
        print('[ERROR] 配置里缺少非空的 images 数组')
        sys.exit(EXIT_CFG_FAIL)

    opts = cfg.get('options') or {}
    global_verify = bool(opts.get('verify', True)) and not no_verify

    images = []
    errors = []

    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            errors.append('images[%d] 必须是对象' % idx)
            continue

        name = str(item.get('name') or 'image%d' % idx).strip()

        if only and name not in only:
            continue
        if not item.get('enabled', True):
            continue

        file_field = item.get('file')
        if not file_field:
            errors.append('[%s] 缺少 file 字段' % name)
            continue

        path = _resolve(str(file_field), base)
        if not path.is_file():
            if item.get('optional', False):
                print('[SKIP] %s: 文件不存在，按 optional 跳过 -> %s' % (name, path))
                continue
            errors.append('[%s] 文件不存在 -> %s' % (name, path))
            continue

        addr_field = item.get('addr', item.get('offset'))
        addr = None
        if addr_field in (None, ''):
            if path.suffix.lower() not in NO_ADDR_SUFFIX:
                errors.append('[%s] %s 必须填写 addr' % (name, path.suffix))
                continue
        else:
            try:
                addr = _parse_int(addr_field, '[%s].addr' % name)
            except ValueError as e:
                errors.append(str(e))
                continue

        max_size = None
        if item.get('max_size') not in (None, ''):
            try:
                max_size = _parse_int(item['max_size'], '[%s].max_size' % name)
            except ValueError as e:
                errors.append(str(e))
                continue

        size = path.stat().st_size
        if max_size is not None and size > max_size:
            errors.append('[%s] 文件 %s 超出区大小 %s'
                          % (name, _fmt_size(size), _fmt_size(max_size)))
            continue

        images.append({
            'name': name,
            'path': path,
            'addr': addr,
            'size': size,
            'max_size': max_size,
            'verify': global_verify and bool(item.get('verify', True)),
            'pad': bool(item.get('pad', False)),
        })

    if errors:
        print('[ERROR] 配置校验未通过:')
        for e in errors:
            print('        - %s' % e)
        sys.exit(EXIT_CFG_FAIL)

    if not images:
        print('[ERROR] 没有可烧录的镜像（全部被过滤或禁用）')
        sys.exit(EXIT_CFG_FAIL)

    # 地址重叠
    ranged = [im for im in images if im['addr'] is not None]
    ranged.sort(key=lambda x: x['addr'])
    for a, b in zip(ranged, ranged[1:]):
        a_end = a['addr'] + a['size']
        if a_end > b['addr']:
            msg = ('地址重叠: %s [%#010x,%#010x) 与 %s %#010x'
                   % (a['name'], a['addr'], a_end, b['name'], b['addr']))
            if strict_overlap:
                print('[ERROR] %s' % msg)
                sys.exit(EXIT_CFG_FAIL)
            print('[WARN] %s' % msg)

    # Flash 范围
    flash_base = opts.get('flash_base')
    flash_size = opts.get('flash_size')
    if flash_base is not None and flash_size is not None:
        try:
            lo = _parse_int(flash_base, 'options.flash_base')
            hi = lo + _parse_int(flash_size, 'options.flash_size')
        except ValueError:
            lo = hi = None
        if lo is not None:
            for im in ranged:
                if im['addr'] < lo or im['addr'] + im['size'] > hi:
                    print('[WARN] %s 超出 flash 范围 [%#010x,%#010x)，请确认 flash_size'
                          % (im['name'], lo, hi))

    return images


# --------------------------------------------------------------------------
# 命令拼装与执行
# --------------------------------------------------------------------------
def _build(cfg, exe, scripts, images):
    oc = cfg.get('openocd') or {}
    opts = cfg.get('options') or {}

    cmd = [str(exe)]
    if scripts is not None:
        cmd += ['-s', Path(scripts).as_posix()]

    if oc.get('interface'):
        cmd += ['-f', str(oc['interface'])]

    if oc.get('transport'):
        cmd += ['-c', 'transport select %s' % oc['transport']]

    if oc.get('target'):
        cmd += ['-f', str(oc['target'])]

    if oc.get('adapter_speed_khz'):
        cmd += ['-c', 'adapter speed %d' % int(oc['adapter_speed_khz'])]

    for extra in oc.get('pre_init') or []:
        cmd += ['-c', str(extra)]

    cmd += ['-c', 'init']

    if opts.get('halt_before', True):
        cmd += ['-c', 'reset halt']

    if opts.get('mass_erase', False):
        # STM32F4 整片擦除；换芯片时改成对应的 mass_erase 命令
        cmd += ['-c', 'stm32f4x mass_erase 0']

    for im in images:
        piece = 'program {%s}' % _tcl_path(im['path'])
        if im['addr'] is not None:
            piece += ' %#010x' % im['addr']
        if im['verify']:
            piece += ' verify'
        if im['pad']:
            piece += ' pad'
        cmd += ['-c', piece]

    for extra in oc.get('post_program') or []:
        cmd += ['-c', str(extra)]

    reset_after = str(opts.get('reset_after', 'run')).lower()
    if reset_after == 'run':
        cmd += ['-c', 'reset run']
    elif reset_after == 'halt':
        cmd += ['-c', 'reset halt']

    cmd += ['-c', 'shutdown']
    return cmd


def _wrap_shell(cmd):
    """openocd 若解析到 .bat/.cmd 包装脚本，需要 cmd /c 启动。"""
    if Path(cmd[0]).suffix.lower() in ('.bat', '.cmd'):
        return [os.environ.get('COMSPEC', 'cmd.exe'), '/c'] + cmd
    return cmd


def _print_plan(cfg, exe, scripts, images):
    oc = cfg.get('openocd') or {}
    print('=' * 78)
    print(' OpenOCD 批量烧录')
    print('=' * 78)
    print(' OpenOCD : %s' % exe)
    print(' scripts : %s' % (scripts if scripts else '(使用 OpenOCD 默认搜索路径)'))
    print(' 接口    : %s  transport=%s' % (oc.get('interface', '-'), oc.get('transport', '-')))
    print(' 目标    : %s' % oc.get('target', '-'))
    print('-' * 78)
    print(' %-3s%-14s%-14s%-12s%s' % ('#', '名称', '地址', '大小', '文件'))
    total = 0
    for i, im in enumerate(images, start=1):
        addr = ('%#010x' % im['addr']) if im['addr'] is not None else '(ELF/HEX)'
        print(' %-3d%-14s%-14s%-12s%s'
              % (i, im['name'], addr, _fmt_size(im['size']), im['path']))
        total += im['size']
    print('-' * 78)
    print(' 共 %d 个镜像，合计 %s' % (len(images), _fmt_size(total)))
    print('=' * 78)


def _print_hint(rc):
    print()
    print('常见问题:')
    print('  1) No J-Link device found -> J-Link 未被识别，先用 SEGGER 工具确认能连；')
    print('     Windows 下 OpenOCD 的 jlink 驱动与 SEGGER 驱动可能冲突，必要时换 WinUSB 驱动。')
    print('  2) flash write failed / timeout -> 检查 VTref、GND、SWDIO(PA13)、SWCLK(PA14)、NRST；')
    print('     确认目标板已上电，必要时把 adapter_speed_khz 降到 1000 或 500。')
    print('  3) 地址相关报错 -> 核对 json 里的 addr 是否等于 bootloader 分区与链接脚本。')
    print('  OpenOCD 退出码: %d' % rc)


def _init_template(path):
    if path.is_file():
        print('[ERROR] %s 已存在，不覆盖' % path)
        sys.exit(EXIT_CFG_FAIL)
    path.write_text(TEMPLATE, encoding='utf-8')
    print('[OK] 已生成模板: %s' % path)
    print('     按实际布局修改 images[].addr / file 后再执行 flash')
    sys.exit(EXIT_OK)


# --------------------------------------------------------------------------
# 命令入口
# --------------------------------------------------------------------------
def cmd(args):
    _prepare_console()

    json_path = Path(args.flash_json).resolve() if args.flash_json else Path.cwd() / 'flash.json'

    if args.flash_init:
        _init_template(json_path)
        return

    if not json_path.is_file():
        print('[ERROR] 配置文件不存在: %s' % json_path)
        print('        在工程目录执行 flash --init 可生成模板')
        sys.exit(EXIT_CFG_FAIL)

    cfg = _load(json_path)
    base = _resolve(str((cfg.get('options') or {}).get('base_dir', '.')), json_path.parent)

    only = None
    if args.flash_only:
        only = set(s.strip() for s in args.flash_only.split(',') if s.strip())

    strict_overlap = args.flash_strict_overlap or bool(
        (cfg.get('options') or {}).get('strict_overlap', False))

    images = _collect(cfg, base, only, args.flash_no_verify, strict_overlap)

    exe = _find_openocd(cfg, json_path.parent, args.flash_openocd)
    if exe is None:
        print('[ERROR] 找不到 openocd')
        print('        请确认已通过 htd_env.bat 进入环境，或在 json 的 openocd.exe 填写绝对路径，')
        print('        或使用 --openocd 指定，或设置环境变量 OPENOCD_EXE。')
        sys.exit(EXIT_NO_TOOL)

    exe = exe.resolve()
    scripts = _find_scripts(cfg, exe, args.flash_scripts)
    if scripts is not None:
        scripts = scripts.resolve()

    _print_plan(cfg, exe, scripts, images)

    if args.flash_list:
        sys.exit(EXIT_OK)

    cmdline = _wrap_shell(_build(cfg, exe, scripts, images))

    if args.flash_dry_run:
        print('[DRY-RUN] 将执行:')
        print()
        print(subprocess.list2cmdline(cmdline))
        print()
        sys.exit(EXIT_OK)

    print('开始烧录 ...')
    print()
    try:
        rc = subprocess.call(cmdline)
    except OSError as e:
        print('[ERROR] 无法启动 OpenOCD: %s' % e)
        sys.exit(EXIT_NO_TOOL)

    print()
    if rc == 0:
        print('[OK] 烧录完成，共 %d 个镜像' % len(images))
        sys.exit(EXIT_OK)

    print('[FAILED] OpenOCD 返回 %d' % rc)
    _print_hint(rc)
    sys.exit(EXIT_RUN_FAIL)


def add_parser(sub):
    parser = sub.add_parser(
        'flash',
        prog='flash',
        help='按 JSON 配置调用 OpenOCD 批量烧录多个固件/数据区',
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        'flash_json',
        nargs='?',
        default=None,
        help='JSON 配置路径，默认使用当前目录的 flash.json',
    )
    parser.add_argument(
        '--init',
        action='store_true',
        default=False,
        dest='flash_init',
        help='在当前目录生成 flash.json 模板',
    )
    parser.add_argument(
        '--list',
        action='store_true',
        default=False,
        dest='flash_list',
        help='只校验配置并列出镜像，不烧录',
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        default=False,
        dest='flash_dry_run',
        help='只打印 OpenOCD 命令，不执行',
    )
    parser.add_argument(
        '--only',
        default=None,
        dest='flash_only',
        help='只烧录指定名称，逗号分隔，如 bootloader,app',
    )
    parser.add_argument(
        '--no-verify',
        action='store_true',
        default=False,
        dest='flash_no_verify',
        help='关闭回读校验',
    )
    parser.add_argument(
        '--strict-overlap',
        action='store_true',
        default=False,
        dest='flash_strict_overlap',
        help='地址重叠时直接报错',
    )
    parser.add_argument(
        '--openocd',
        default=None,
        dest='flash_openocd',
        help='指定 openocd 可执行文件路径',
    )
    parser.add_argument(
        '--scripts',
        default=None,
        dest='flash_scripts',
        help='指定 OpenOCD scripts 目录',
    )
    parser.set_defaults(func=cmd)