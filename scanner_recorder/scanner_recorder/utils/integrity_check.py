#!/usr/bin/env python3
import argparse
import sys
import os
import importlib
from collections import defaultdict
import numpy as np
from mcap.reader import make_reader
from rclpy.serialization import deserialize_message

# Define expected rates (Hz) for your real SCANNER-01 sensor suite
EXPECTED_RATES = {
    # Ouster LiDAR
    "/ouster/points": 10.0,
    "/ouster/imu": 100.0,

    # ZED X One Camera IMUs
    "/zed_multi/zed_front/imu/data": 100.0,
    "/zed_multi/zed_left/imu/data": 100.0,
    "/zed_multi/zed_right/imu/data": 100.0,

    # ZED X One Camera Streams (Targeting 30 FPS)
    "/zed_multi/zed_front/rgb/color/rect/image/compressed": 30.0,
    "/zed_multi/zed_left/rgb/color/rect/image/compressed": 30.0,
    "/zed_multi/zed_right/rgb/color/rect/image/compressed": 30.0,

    # Optional Camera Info Metastreams
    "/zed_multi/zed_front/rgb/color/rect/camera_info": 30.0,
    "/zed_multi/zed_left/rgb/color/rect/camera_info": 30.0,
    "/zed_multi/zed_right/rgb/color/rect/camera_info": 30.0,
}

# Plain English field troubleshooting hints for operators
HARDWARE_HINTS = {
    "ouster": {
        "missing": "The Ouster LiDAR is completely silent. Check if the thick yellow network cable is loose, ensure the power box (PoE injector) is plugged in and showing green lights, and verify the sensor is fully turned on.",
        "drops": "The Ouster is dropping data. The data cable might be loose, or the recording computer is running too hot and lagging behind."
    },
    "zed": {
        "missing": "The ZED Camera is not sending any pictures. Check the camera link cables, make sure the camera power supply rig has electricity, and check if the camera background software crashed.",
        "drops": "The ZED camera is skipping frames. The recording computer is overwhelmed or running out of memory. Try turning off extra software or lowering the camera frame rate."
    },
    "generic": {
        "missing": "This sensor stream is totally empty. Make sure the sensor is turned on and the software node hasn't crashed.",
        "drops": "The sensor data is stuttering. The computer is likely lagging or busy handling too many tasks at once."
    }
}

def get_hardware_hint(topic, issue_type):
    """Matches a topic path to its hardware subsystem hint dictionary."""
    key = "generic"
    if "ouster" in topic.lower():
        key = "ouster"
    elif "zed" in topic.lower():
        key = "zed"
    return HARDWARE_HINTS[key][issue_type]

def get_ros2_message_class(schema_name):
    try:
        parts = schema_name.split('/')
        if len(parts) == 2:
            pkg, msg_type = parts[0], parts[1]
        elif len(parts) == 3:
            pkg, _, msg_type = parts[0], parts[1], parts[2]
        else:
            return None
        module = importlib.import_module(f"{pkg}.msg")
        return getattr(module, msg_type)
    except Exception:
        return None

def analyze_mcap_integrity(mcap_path):
    if not os.path.exists(mcap_path):
        print(f"Error: File not found at '{mcap_path}'")
        sys.exit(1)

    print(f"\nParsing MCAP file: {mcap_path}")
    print("=" * 115)

    topic_timestamps = defaultdict(list)
    global_min_time = None
    global_max_time = None

    # 1. Read the MCAP file and track timestamps
    with open(mcap_path, "rb") as f:
        reader = make_reader(f)

        for schema, channel, message in reader.iter_messages():
            if not schema:
                continue

            topic = channel.topic
            topic_timestamps[topic].append(message.log_time)

            if global_min_time is None or message.log_time < global_min_time:
                global_min_time = message.log_time
            if global_max_time is None or message.log_time > global_max_time:
                global_max_time = message.log_time

    global_duration = (global_max_time - global_min_time) / 1e9 if global_min_time and global_max_time else 0

    # 2. Compute Integrity Metrics
    results = []
    for topic, times in topic_timestamps.items():
        if len(times) < 2:
            results.append({
                "Topic": topic,
                "Total": len(times),
                "Rate": "N/A (Empty)",
                "MaxGap": "N/A",
                "Drops": 0,
                "Status": "⚠️ Insufficient Data",
                "Reason": f"The sensor only sent {len(times)} message(s) during the entire recording. We need at least 2 to run a test.",
                "HintType": "missing"
            })
            continue

        times_sec = np.array(times) / 1e9
        deltas = np.diff(times_sec)
        max_gap_ms = np.max(deltas) * 1000

        expected_rate = EXPECTED_RATES.get(topic, None)
        dropped_frames = 0
        drop_percentage = 0.0
        gaps_detected = 0
        status = "🟢 Pass"
        reason = "Sensor is working perfectly within normal bounds."
        hint_type = "none"

        if expected_rate:
            expected_period = 1.0 / expected_rate
            expected_total = int(round(global_duration * expected_rate))
            dropped_frames = max(0, expected_total - len(times))
            drop_percentage = (dropped_frames / expected_total) * 100 if expected_total > 0 else 0

            if expected_rate >= 50.0:
                gap_threshold = max(0.05, expected_period * 4.0)
            else:
                gap_threshold = expected_period * 2.5

            gaps_detected = np.sum(deltas > gap_threshold)

            # Pass/Fail Assessment Logic
            if drop_percentage > 15.0:
                status = "🔴 Critical Drops"
                reason = f"Losing way too much data ({drop_percentage:.1f}% lost). Expected {expected_total} messages, but only received {len(times)} messages."
                hint_type = "drops"
            elif drop_percentage > 5.0 or gaps_detected > 40:
                status = "🟡 Warning"
                reason = f"Sensor is lagging or stuttering ({drop_percentage:.1f}% lost). Expected {expected_total} messages, but got {len(times)} messages. It temporarily froze/paused {gaps_detected} times."
                hint_type = "drops"
        else:
            status = "⚪ Unmonitored"

        avg_rate = len(times) / global_duration if global_duration > 0 else 0

        results.append({
            "Topic": topic,
            "Total": len(times),
            "Rate": f"{avg_rate:.2f} (Target: {expected_rate if expected_rate else 'Any'})",
            "MaxGap": f"{max_gap_ms:.1f} ms",
            "Drops": dropped_frames,
            "Status": status,
            "Reason": reason,
            "HintType": hint_type
        })

    # 3. Print the ASCII Report Matrix
    header = f"{'Topic':<55} | {'Total Msgs':<10} | {'Avg Rate (Hz)':<25} | {'Max Gap':<12} | {'Drops (Est)':<12} | {'Status'}"
    print(header)
    print("-" * len(header))
    for r in results:
        print(f"{r['Topic']:<55} | {r['Total']:<10} | {r['Rate']:<25} | {r['MaxGap']:<12} | {r['Drops']:<12} | {r['Status']}")
    print("=" * len(header))

    # 4. COMPREHENSIVE COMPONENT DIAGNOSTICS & FIELD HELP
    anomalous_streams = [r for r in results if r["Status"] in ["🔴 Critical Drops", "🟡 Warning", "nsufficient Data"]]

    if anomalous_streams:
        print("\n" + "!" * 45)
        print("!!!    HARDWARE TROUBLESHOOTING GUIDE     !!!")
        print("!" * 45)
        
        for idx, r in enumerate(anomalous_streams, 1):
            print(f"\n[{idx}] PROBLEM DETECTED ON: {r['Topic']}")
            print(f"    ├─ What happened: {r['Reason']}")
            print(f"    └─ What to check: {get_hardware_hint(r['Topic'], r['HintType'])}")
        
        print("\n" + "=" * 115)

    has_critical_failures = any("🔴" in r["Status"] for r in results)
    if has_critical_failures:
        print("❌ INTEGRITY CHECK FAILED: Hardware connection or lagging issue detected. See advice above.")
        sys.exit(1)
    else:
        print("✅ INTEGRITY CHECK PASSED: All sensors are running fine.")
        sys.exit(0)

def main():
    parser = argparse.ArgumentParser(description="SCANNER-01 Stream Integrity Validator")
    parser.add_argument("--file", type=str, required=True, help="Path to the input MCAP file")
    args = parser.parse_args()

    analyze_mcap_integrity(args.file)

if __name__ == "__main__":
    main()
