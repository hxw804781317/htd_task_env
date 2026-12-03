# -*- coding:utf-8 -*-
import os
import platform
import re
import sys
from vars import Import

# 获取生成的目标文件名字
def get_target_file(filename):
    try:
        config = open(filename, "r")
    except:
        print('open config:%s failed' % filename)
        return None
    for line in config:
        line = line.lstrip(' ').replace('\n', '').replace('\r', '')
        if len(line) == 0:
            continue

        if line[0] == '#':
            continue
        else:
            setting = line.split('=')
            if len(setting) >= 2:
                if setting[0].startswith('CONFIG_TARGET_FILE'):
                    target_fn = re.findall(r"^.*?=(.*)$", line)[0]
                    if target_fn.startswith('"'):
                        target_fn = target_fn.replace('"', '')
                    if target_fn == '':
                        return None
                    else:
                        return target_fn
    return 'htd_config.h'

# 生成配置文件
def mk_config(filename):
    try:
        config = open(filename, 'r');
    except Exception as e:
        print('Error message:%s' % e);
        print('open config:%s failed' % filename);
        return

    target_fn = get_target_file(filename);
    if target_fn == None:
        return

    config_fd = open(target_fn, 'w');
    config_fd.write('#ifndef _HTD_CONFIG_H_\n');
    config_fd.write('#define _HTD_CONFIG_H_\n\n');
    for line in config:
        line = line.lstrip(' ').replace('\n', '').replace('\r', '');
        if len(line) == 0:
            config_fd.write('\n');
            continue
        if line[0] == '#':
            if len(line) == 1:
                continue
            if line.startswith('# CONFIG_'):
                line = ' ' + line[9:];
            else:
                line = line[1:]
            config_fd.write('/*%s */\n' % line);
        else:
            setting = line.split('=');
            if len(setting) >= 2:
                if setting[0].startswith('CONFIG_'):
                    setting[0] = setting[0][7:];
                if setting[1] == 'y':
                    config_fd.write('#define %s 1\n' % setting[0]);
                else:
                    config_fd.write('#define %s %s\n' % (setting[0], re.findall(r"^.*?=(.*)$", line)[0]));
    if os.path.isfile('version.h'):
        config_fd.write('\n#include "version.h"\n');
    if os.path.isfile('htd_config_project.h'):
        config_fd.write('\n#include "htd_config_project.h"\n');
    
    config_fd.write('\n');
    config_fd.write('#endif /*_HTD_CONFIG_H_*/\n');
    config_fd.close();

# 执行命令
def cmd(args):
    import menuconfig
    import defconfig
    
    # 不存在 Kconfig 时，报错提示
    if not os.path.exists('Kconfig'):
        if platform.system() == "Windows":  # 切UTF‑8打印红色中文报错
            os.system('chcp 65001  > nul')
        print("\n\033[1;31;40mYou should check if there is a Kconfig file in your bsp root first.\033[0m")
        return False
        
    # 切回437，准备启动menuconfig绘制边框UI
    if platform.system() == "Windows":
        os.system('chcp 437  > nul')

    # 直接生成 htd_config.h 
    if args.menuconfig_g:
        print('generate htd_config.h from .config')
        mk_config(".config")
        return
    
    # 记录当前 .config 的时间属性
    if os.path.isfile(".config"):
        mtime = os.path.getmtime(".config")
    else:
        mtime = -1

    # 使用指定的配置文件作为 .config 
    if args.menuconfig_fn:
        print('use', args.menuconfig_fn)
        import shutil
        shutil.copy(args.menuconfig_fn, ".config")

    # 绘制配置页面
    sys.argv = ['menuconfig', 'Kconfig']
    menuconfig._main()
    
    # .config 有更新的话，生成 htd_config.h
    if os.path.isfile(".config"):
        mtime2 = os.path.getmtime(".config")
    else:
        mtime2 = -1
    if mtime != mtime2:
        mk_config(".config");

# 命令解析
def add_parser(sub):
    parser = sub.add_parser(
        'menuconfig',
        help=__doc__,
        description=__doc__,
    )
    parser.add_argument(
        '--config',
        help='Using the user specified configuration file.',
        dest='menuconfig_fn',
    )
    parser.add_argument(
        '--generate',
        help='generate htd_config.h by .config.',
        action='store_true',
        default=False,
        dest='menuconfig_g',
    )
    parser.set_defaults(func=cmd)
