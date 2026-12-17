# SPDX-FileCopyrightText: 2026 YUKIFUMIITOHIYA
# SPDX-License-Identifier: BSD-3-Clause

"""Unit and integration tests for android_battery_monitor."""

import time
from unittest.mock import patch

from android_battery_monitor.battery_node import (
    AndroidBatteryNode,
    parse_dumpsys_battery,
)
import rclpy
from std_msgs.msg import Bool, Float32, Int32, String


SAMPLE_DUMPSYS_CHARGING = """Current Battery Service state:
  AC powered: false
  USB powered: true
  status: 2
  level: 85
  temperature: 325
"""

SAMPLE_DUMPSYS_OVERHEAT = """Current Battery Service state:
  status: 3
  level: 40
  temperature: 430
"""


def test_parse_dumpsys_battery_charging():
    """Verify parsing of normal charging output."""
    result = parse_dumpsys_battery(SAMPLE_DUMPSYS_CHARGING)
    assert result is not None
    assert result['level'] == 85
    assert result['temperature_c'] == 32.5
    assert result['status'] == 'charging'


def test_parse_dumpsys_battery_overheat():
    """Verify parsing of high temperature discharging output."""
    result = parse_dumpsys_battery(SAMPLE_DUMPSYS_OVERHEAT)
    assert result is not None
    assert result['level'] == 40
    assert result['temperature_c'] == 43.0
    assert result['status'] == 'discharging'


def test_parse_dumpsys_battery_invalid():
    """Return None when required fields are missing."""
    assert parse_dumpsys_battery('unexpected output') is None


def test_node_publishes_all_topics():
    """Verify AndroidBatteryNode publishes all topics when ADB data is returned."""
    mock_data = {
        'level': 72,
        'temperature_c': 41.5,
        'status': 'charging',
    }
    rclpy.init()
    node = AndroidBatteryNode()
    sub_node = rclpy.create_node('test_battery_subscriber')

    received = {}
    sub_node.create_subscription(
        Int32, 'android_battery/level',
        lambda msg: received.__setitem__('level', msg.data), 10)
    sub_node.create_subscription(
        Float32, 'android_battery/temperature_c',
        lambda msg: received.__setitem__('temp', msg.data), 10)
    sub_node.create_subscription(
        String, 'android_battery/status',
        lambda msg: received.__setitem__('status', msg.data), 10)
    sub_node.create_subscription(
        Bool, 'android_battery/overheat_warning',
        lambda msg: received.__setitem__('warn', msg.data), 10)

    try:
        with patch(
            'android_battery_monitor.battery_node.fetch_battery_status',
            return_value=mock_data,
        ):
            node.publish_battery()
            end_time = time.time() + 2.0
            while time.time() < end_time and len(received) < 4:
                rclpy.spin_once(node, timeout_sec=0.1)
                rclpy.spin_once(sub_node, timeout_sec=0.1)
    finally:
        node.destroy_node()
        sub_node.destroy_node()
        rclpy.shutdown()

    assert received.get('level') == 72
    assert received.get('temp') == 41.5
    assert received.get('status') == 'charging'
    assert received.get('warn') is True
