# -*- coding:utf-8 -*-
import os
import sys
import argparse
import logging
import platform

script_path = os.path.abspath(__file__)
mpath = os.path.dirname(script_path)
sys.path.insert(0, mpath)

from cmds import *
from vars import Export

__version__ = 'Env Tool v1.5.0'
def init_argparse():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers()
    parser.add_argument('-v', '--version', action='version', version=__version__)
    #cmd_system.add_parser(subs)
    cmd_menuconfig.add_parser(subs)
    cmd_flash.add_parser(subs)
    return parser


def init_logger(env_root):
    log_format = "%(module)s %(lineno)d %(levelname)s %(message)s \n"
    date_format = '%Y-%m-%d  %H:%M:%S %a '
    logging.basicConfig(
        level=logging.WARNING,
        format=log_format,
        datefmt=date_format,
        # filename=log_name
    )


def get_env_root():
    env_root = os.getenv("ENV_ROOT")
    if env_root is None:
        if platform.system() != 'Windows':
            env_root = os.path.join(os.getenv('HOME'), '.env')
        else:
            env_root = os.path.join(os.getenv('USERPROFILE'), '.env')
    return env_root


def get_bsp_root():
    bsp_root = os.getcwd()
    # noinspection PyBroadException
    try:
        bsp_root.encode('utf-8').decode("ascii")
    except Exception as e:
        if platform.system() == "Windows":
            os.system('chcp 65001  > nul')
        print("\n\033[1;31;40m警告：\033[0m")
        print("\033[1;31;40m当前路径不支持非英文字符，请修改当前路径为纯英文路径。\033[0m")
        print("\033[1;31;40mThe current path does not support non-English characters.\033[0m")
        print("\033[1;31;40mPlease modify the current path to a pure English path.\033[0m")
        if platform.system() == "Windows":
            os.system('chcp 437  > nul')
        exit(1)
    return bsp_root


def export_environment_variable():
    script_root = os.path.split(os.path.realpath(__file__))[0]
    sys.path = sys.path + [os.path.join(script_root)]
    env_root = get_env_root()
    bsp_root = get_bsp_root()

    os.environ["ENV_ROOT"] = env_root
    os.environ['BSP_DIR'] = bsp_root
    Export('env_root')
    Export('bsp_root')  


def exec_arg(arg, export_env=True):
    if export_env:
        export_environment_variable()
    init_logger(get_env_root())
    sys.argv.insert(1, arg)
    parser = init_argparse()
    args = parser.parse_args()
    args.func(args)


def main():
    # flash 不依赖 BSP 目录，也不要求当前路径是纯英文
    if len(sys.argv) > 1 and sys.argv[1] == 'flash':
        init_logger(get_env_root())
        parser = init_argparse()
        args = parser.parse_args()
        if not vars(args):
            parser.print_help()
        else:
            args.func(args)
        return

    export_environment_variable()
    init_logger(get_env_root())
    parser = init_argparse()
    args = parser.parse_args()
    if not vars(args):
        parser.print_help()
    else:
        args.func(args)

def menuconfig():
    exec_arg('menuconfig')


def flash():
    # 烧录不依赖 BSP 目录，也不限制当前目录必须是纯英文路径
    exec_arg('flash', export_env=False)

if __name__ == '__main__':
    main()
