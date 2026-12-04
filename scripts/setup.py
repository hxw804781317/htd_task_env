from setuptools import setup

setup(
    name='env',
    version='0.0.1',
    description='Env',
    python_requires='>=3.6',
    install_requires=[
        'SCons>=4.0.0',
        'requests',
        'psutil',
        'tqdm',
        'kconfiglib',
        'windows-curses; platform_system=="Windows"',
    ],
    packages=[
        'env',
        'env.cmds',
    ],
    package_dir={
        'env': '.',
        'env.cmds': 'cmds',
    },
    package_data={'': ['*.*']},
    exclude_package_data={'': ['MANIFEST.in']},
    include_package_data=True,
    entry_points={
        'console_scripts': [
            'htd-env=env.env:main',
            'menuconfig=env.env:menuconfig',
            'flash=env.env:flash',
            'htd-flash=env.env:flash',
            'system=env.env:system',
        ]
    },
)
