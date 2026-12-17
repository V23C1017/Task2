# SPDX-FileCopyrightText: 2026 YUKIFUMIITOHIYA
# SPDX-License-Identifier: BSD-3-Clause

"""ROS 2 node that monitors Android and iPhone battery status."""

import re
import subprocess
from typing import Dict, Optional

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, Float32, Int32, String

STATUS_MAP = {
    '1': 'unknown',
    '2': 'charging',
    '3': 'discharging',
    '4': 'not_charging',
    '5': 'full',
}


def parse_dumpsys_battery(output: str) -> Optional[Dict[str, object]]:
    """Parse output of `adb shell dumpsys battery`."""
    level_match = re.search(r'^\s*level:\s*(\d+)\s*$', output, re.MULTILINE)
    temp_match = re.search(r'^\s*temperature:\s*(-?\d+)\s*$', output, re.MULTILINE)
    status_match = re.search(r'^\s*status:\s*(\d+)\s*$', output, re.MULTILINE)

    if not level_match or not temp_match or not status_match:
        return None

    level = int(level_match.group(1))
    temperature_c = int(temp_match.group(1)) / 10.0
    status = STATUS_MAP.get(status_match.group(1), 'unknown')

    return {
        'level': level,
        'temperature_c': temperature_c,
        'status': status,
    }


def parse_ideviceinfo_battery(output: str) -> Optional[Dict[str, object]]:
    """Parse output of `ideviceinfo -q com.apple.mobile.battery`."""
    level_match = re.search(
        r'^\s*BatteryCurrentCapacity:\s*(\d+)\s*$',
        output,
        re.MULTILINE,
    )
    if not level_match:
        return None

    level = int(level_match.group(1))
    is_charging_match = re.search(
        r'^\s*BatteryIsCharging:\s*(true|false)\s*$',
        output,
        re.MULTILINE | re.IGNORECASE,
    )
    external_match = re.search(
        r'^\s*ExternalConnected:\s*(true|false)\s*$',
        output,
        re.MULTILINE | re.IGNORECASE,
    )

    is_charging = (
        is_charging_match is not None
        and is_charging_match.group(1).lower() == 'true'
    )
    external_connected = (
        external_match is not None
        and external_match.group(1).lower() == 'true'
    )

    if is_charging:
        status = 'charging'
    elif external_connected and level >= 100:
        status = 'full'
    elif external_connected:
        status = 'not_charging'
    else:
        status = 'discharging'

    return {
        'level': level,
        'temperature_c': -1.0,
        'status': status,
    }


def fetch_android_battery_status(
    device_serial: str = '',
) -> Optional[Dict[str, object]]:
    """Run `adb shell dumpsys battery` and parse the result."""
    cmd = ['adb']
    if device_serial:
        cmd.extend(['-s', device_serial])
    cmd.extend(['shell', 'dumpsys', 'battery'])

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        return None

    if result.returncode != 0:
        return None

    return parse_dumpsys_battery(result.stdout)


def fetch_ios_battery_status(
    device_serial: str = '',
) -> Optional[Dict[str, object]]:
    """Run `ideviceinfo -q com.apple.mobile.battery` and parse the result."""
    cmd = ['ideviceinfo']
    if device_serial:
        cmd.extend(['-u', device_serial])
    cmd.extend(['-q', 'com.apple.mobile.battery'])

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        return None

    if result.returncode != 0:
        return None

    return parse_ideviceinfo_battery(result.stdout)


def fetch_battery_status(
    device_serial: str = '',
    device_type: str = 'auto',
) -> Optional[Dict[str, object]]:
    """Fetch battery status from Android (ADB) or iPhone (ideviceinfo)."""
    mode = device_type.lower()
    if mode == 'android':
        return fetch_android_battery_status(device_serial)
    if mode == 'ios':
        return fetch_ios_battery_status(device_serial)

    data = fetch_android_battery_status(device_serial)
    if data is not None:
        return data
    return fetch_ios_battery_status(device_serial)


class AndroidBatteryNode(Node):
    """Publish Android or iPhone battery telemetry to ROS 2 topics."""

    def __init__(self) -> None:
        """Initialize publishers, parameters, and timer."""
        super().__init__('android_battery_monitor')

        self.declare_parameter('publish_rate_sec', 2.0)
        self.declare_parameter('device_serial', '')
        self.declare_parameter('overheat_threshold_c', 40.0)
        self.declare_parameter('device_type', 'auto')

        interval = float(self.get_parameter('publish_rate_sec').value)
        self._overheat_threshold = float(
            self.get_parameter('overheat_threshold_c').value
        )

        self._level_pub = self.create_publisher(
            Int32, '/android_battery/level', 10
        )
        self._temp_pub = self.create_publisher(
            Float32, '/android_battery/temperature_c', 10
        )
        self._status_pub = self.create_publisher(
            String, '/android_battery/status', 10
        )
        self._overheat_pub = self.create_publisher(
            Bool, '/android_battery/overheat_warning', 10
        )

        self._timer = self.create_timer(interval, self.publish_battery)
        self.get_logger().info(
            f'android_battery_monitor started '
            f'(device_type: {self.get_parameter("device_type").value}, '
            f'interval: {interval}s, '
            f'overheat_threshold: {self._overheat_threshold}C)'
        )

    def publish_battery(self) -> None:
        """Read battery status and publish ROS 2 messages."""
        serial = str(self.get_parameter('device_serial').value)
        device_type = str(self.get_parameter('device_type').value)
        data = fetch_battery_status(serial, device_type)

        if data is None:
            self.get_logger().warning(
                'Failed to read battery status via ADB or ideviceinfo.'
            )
            return

        level = int(data['level'])
        temperature_c = float(data['temperature_c'])
        status = str(data['status'])
        overheat = (
            temperature_c >= self._overheat_threshold
            if temperature_c >= 0.0
            else False
        )

        level_msg = Int32()
        level_msg.data = level
        self._level_pub.publish(level_msg)

        temp_msg = Float32()
        temp_msg.data = temperature_c
        self._temp_pub.publish(temp_msg)

        status_msg = String()
        status_msg.data = status
        self._status_pub.publish(status_msg)

        overheat_msg = Bool()
        overheat_msg.data = overheat
        self._overheat_pub.publish(overheat_msg)


def main(args=None) -> None:
    """Entry point for the battery monitor node."""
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
