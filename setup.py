cat << 'EOF' > ~/ros2_ws/src/Task2/setup.py
from setuptools import find_packages, setup

package_name = 'android_battery_monitor'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='chiba',
    maintainer_email='s23c1017kb@chibatech.ac.jp',
    description='Monitor Android device battery level, temperature, and charging status via ADB.',
    license='BSD-3-Clause',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'battery_node = android_battery_monitor.battery_node:main',
        ],
    },
)
EOF
