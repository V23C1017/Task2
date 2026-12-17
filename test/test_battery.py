# SPDX-FileCopyrightText: 2026 YUKIFUMIITOHIYA
# SPDX-License-Identifier: BSD-3-Clause

"""Unit and node communication tests for android_battery_monitor."""

from unittest.mock import patch

from android_battery_monitor.battery_node import (
    AndroidBatteryNode,
    fetch_battery_status,
    parse_dumpsys_battery,
    parse_ideviceinfo_battery,
)
import rclpy
from std_msgs.msg import Bool, Float32, Int32, String


def test_parse_dumpsys_battery_valid():
    """Valid Android dumpsys output should be parsed accurately."""
    sample = """Current Battery Service state:
  status: 2
  level: 85
  temperature: 325
"""
    result = parse_dumpsys_battery(sample)
    assert result is not None
    assert result['level'] == 85
    assert result['temperature_c'] == 32.5
    assert result['status'] == 'charging'


def test_parse_dumpsys_battery_invalid():
    """Incomplete Android output should return None."""
    assert parse_dumpsys_battery('level: 50\n') is None


def test_parse_ideviceinfo_battery_charging():
    """Valid iPhone ideviceinfo output (charging) should be parsed."""
    sample = """BatteryCurrentCapacity: 78
BatteryIsCharging: true
ExternalConnected: true
"""
    result = parse_ideviceinfo_battery(sample)
    assert result is not None
    assert result['level'] == 78
    assert result['temperature_c'] == -1.0
    assert result['status'] == 'charging'


def test_parse_ideviceinfo_battery_discharging():
    """Valid iPhone ideviceinfo output (discharging) should be parsed."""
    sample = """BatteryCurrentCapacity: 42
BatteryIsCharging: false
ExternalConnected: false
"""
    result = parse_ideviceinfo_battery(sample)
    assert result is not None
    assert result['level'] == 42
    assert result['temperature_c'] == -1.0
    assert result['status'] == 'discharging'


def test_parse_ideviceinfo_battery_invalid():
    """Incomplete iPhone output should return None."""
    assert parse_ideviceinfo_battery('BatteryIsCharging: true\n') is None


def test_fetch_battery_status_auto_fallback_to_ios():
    """Auto mode should fall back to iOS when Android returns None."""
    ios_data = {
        'level': 90,
        'temperature_c': -1.0,
        'status': 'charging',
    }
    with patch(
        'android_battery_monitor.battery_node.fetch_android_battery_status',
        return_value=None,
    ), patch(
        'android_battery_monitor.battery_node.fetch_ios_battery_status',
        return_value=ios_data,
    ):
        result = fetch_battery_status('', 'auto')
    assert result == ios_data


def test_node_publishes_topics():
    """Node should publish all four battery topics when data is available."""
    rclpy.init()
    node = AndroidBatteryNode()
    received = {}

    node.create_subscription(
        Int32,
        '/android_battery/level',
        lambda msg: received.update({'level': msg.data}),
        10,
    )
    node.create_subscription(
        Float32,
        '/android_battery/temperature_c',
        lambda msg: received.update({'temperature_c': msg.data}),
        10,
    )
    node.create_subscription(
        String,
        '/android_battery/status',
        lambda msg: received.update({'status': msg.data}),
        10,
    )
    node.create_subscription(
        Bool,
        '/android_battery/overheat_warning',
        lambda msg: received.update({'overheat': msg.data}),
        10,
    )

    mock_data = {
        'level': 92,
        'temperature_c': 41.0,
        'status': 'charging',
    }
    with patch(
        'android_battery_monitor.battery_node.fetch_battery_status',
        return_value=mock_data,
    ):
        node.publish_battery()
        for _ in range(10):
            if len(received) == 4:
                break
            rclpy.spin_once(node, timeout_sec=0.2)

    node.destroy_node()
    rclpy.shutdown()

    assert received.get('level') == 92
    assert received.get('temperature_c') == 41.0
    assert received.get('status') == 'charging'
    assert received.get('overheat') is True
