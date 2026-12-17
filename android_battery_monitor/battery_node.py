cat << 'EOF' > ~/ros2_ws/src/Task2/android_battery_monitor/battery_node.py
# SPDX-FileCopyrightText: 2026 YUKIFUMIITOHIYA
# SPDX-License-Identifier: BSD-3-Clause

"""ROS 2 node that monitors Android battery status via ADB."""

import re
import subprocess
from typing import Dict, Optional

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, Float32, Int32, String


def parse_dumpsys_battery(output: str) -> Optional[Dict[str, object]]:
    """Parse `adb shell dumpsys battery` output into a dictionary.

    Returns None if required fields cannot be parsed.
    """
    level_match = re.search(r'^\s*level:\s*(\d+)', output, re.MULTILINE)
    temp_match = re.search(r'^\s*temperature:\s*(-?\d+)', output, re.MULTILINE)
    status_match = re.search(r'^\s*status:\s*(\d+)', output, re.MULTILINE)

    if not (level_match and temp_match):
        return None

    level = int(level_match.group(1))
    temperature_c = int(temp_match.group(1)) / 10.0

    status_map = {
        1: 'unknown',
        2: 'charging',
        3: 'discharging',
        4: 'not_charging',
        5: 'full',
    }
    status_code = int(status_match.group(1)) if status_match else 1
    status_str = status_map.get(status_code, 'unknown')

    return {
        'level': level,
        'temperature_c': temperature_c,
        'status': status_str,
    }


def fetch_battery_status(serial: str = '') -> Optional[Dict[str, object]]:
    """Run adb to fetch battery information from a connected Android device."""
    cmd = ['adb']
    if serial:
        cmd.extend(['-s', serial])
    cmd.extend(['shell', 'dumpsys', 'battery'])

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (subprocess.SubprocessError, OSError):
        return None

    if result.returncode != 0:
        return None

    return parse_dumpsys_battery(result.stdout)


class AndroidBatteryNode(Node):
    """Publish Android battery level, temperature, charging status, and overheat warning."""

    def __init__(self):
        """Initialize parameters, publishers, and periodic timer."""
        super().__init__('android_battery_monitor')
        self.declare_parameter('publish_rate_sec', 2.0)
        self.declare_parameter('device_serial', '')
        self.declare_parameter('overheat_threshold_c', 40.0)

        rate = float(self.get_parameter('publish_rate_sec').value)
        self.serial = str(self.get_parameter('device_serial').value)
        self.overheat_threshold_c = float(
            self.get_parameter('overheat_threshold_c').value
        )

        self.level_pub = self.create_publisher(Int32, 'android_battery/level', 10)
        self.temp_pub = self.create_publisher(
            Float32, 'android_battery/temperature_c', 10
        )
        self.status_pub = self.create_publisher(String, 'android_battery/status', 10)
        self.warn_pub = self.create_publisher(
            Bool, 'android_battery/overheat_warning', 10
        )

        self.timer = self.create_timer(rate, self.publish_battery)
        self.get_logger().info(
            f'android_battery_monitor started (interval: {rate}s, '
            f'overheat_threshold: {self.overheat_threshold_c}C)'
        )

    def publish_battery(self):
        """Fetch battery info and publish ROS 2 topics."""
        info = fetch_battery_status(self.serial)
        if info is None:
            self.get_logger().warn('Failed to read Android battery status via ADB.')
            return

        level_msg = Int32()
        level_msg.data = int(info['level'])
        self.level_pub.publish(level_msg)

        temp_c = float(info['temperature_c'])
        temp_msg = Float32()
        temp_msg.data = temp_c
        self.temp_pub.publish(temp_msg)

        status_msg = String()
        status_msg.data = str(info['status'])
        self.status_pub.publish(status_msg)

        warn_msg = Bool()
        warn_msg.data = temp_c >= self.overheat_threshold_c
        self.warn_pub.publish(warn_msg)


def main(args=None):
    """Run the android_battery_monitor node."""
    rclpy.init(args=args)
    node = AndroidBatteryNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
EOF
