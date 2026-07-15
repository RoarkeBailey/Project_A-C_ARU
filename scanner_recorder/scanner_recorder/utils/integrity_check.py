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
    # Ouster LiDAR (Set to 10.0, or lower if you run it in a lower FPS mode)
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

            # Track absolute start and end times of the entire recording
            if global_min_time is None or message.log_time < global_min_time:
                global_min_time = message.log_time
            if global_max_time is None or message.log_time > global_max_time:
                global_max_time = message.log_time

    # Calculate total file duration in seconds
    global_duration = (global_max_time - global_min_time) / 1e9 if global_min_time and global_max_time else 0

    # 2. Compute Integrity Metrics
    results = []
    for topic, times in topic_timestamps.items():
        if len(times) < 2:
            results.append({
                "Topic": topic,
                "Total": len(times),
                "Rate": "N/A (Too few msgs)",
                "MaxGap": "N/A",
                "Drops": 0,
                "Status": "⚠️ Insufficient Data"
            })
            continue

        times_sec = np.array(times) / 1e9
        deltas = np.diff(times_sec)
        max_gap_ms = np.max(deltas) * 1000

        expected_rate = EXPECTED_RATES.get(topic, None)
        dropped_frames = 0
        status = "🟢 Pass"

        if expected_rate:
            expected_period = 1.0 / expected_rate
            
            # --- Jitter-Proof Drop Calculation ---
            # Total expected frames across the duration of the recording
            expected_total = global_duration * expected_rate
            # Actual drops are simply what we expected minus what we got
            dropped_frames = max(0, int(round(expected_total)) - len(times))
            
            drop_percentage = (dropped_frames / expected_total) * 100 if expected_total > 0 else 0

            # --- Adaptive Jitter Gap Threshold ---
            # High-frequency streams can have normal OS scheduling jitters up to 50ms
            if expected_rate >= 50.0:
                gap_threshold = max(0.05, expected_period * 4.0)
            else:
                gap_threshold = expected_period * 2.5
                
            gaps_detected = np.sum(deltas > gap_threshold)

            # --- Smart Pass/Fail Thresholds ---
            # 15% packet loss allowance for heavy-load Jetson Orin recording setups
            if drop_percentage > 15.0:
                status = "🔴 Critical Drops"
            elif drop_percentage > 5.0 or gaps_detected > 40:
                status = "🟡 Warning"
        else:
            status = "⚪ Unmonitored"

        avg_rate = len(times) / global_duration if global_duration > 0 else 0

        results.append({
            "Topic": topic,
            "Total": len(times),
            "Rate": f"{avg_rate:.2f} (Target: {expected_rate if expected_rate else 'Any'})",
            "MaxGap": f"{max_gap_ms:.1f} ms",
            "Drops": dropped_frames,
            "Status": status
        })

    # 3. Print the ASCII Report
    header = f"{'Topic':<55} | {'Total Msgs':<10} | {'Avg Rate (Hz)':<25} | {'Max Gap':<12} | {'Drops (Est)':<12} | {'Status'}"
    print(header)
    print("-" * len(header))
    for r in results:
        print(f"{r['Topic']:<55} | {r['Total']:<10} | {r['Rate']:<25} | {r['MaxGap']:<12} | {r['Drops']:<12} | {r['Status']}")
    print("=" * len(header))

    has_critical_failures = any("🔴" in r["Status"] for r in results)
    if has_critical_failures:
        print("❌ INTEGRITY CHECK FAILED: High packet loss or stream gaps detected.")
        sys.exit(1)
    else:
        print("✅ INTEGRITY CHECK PASSED: All active streams are running within bounds.")
        sys.exit(0)

def main():
    parser = argparse.ArgumentParser(description="SCANNER-01 Stream Integrity Validator")
    parser.add_argument("--file", type=str, required=True, help="Path to the input MCAP file")
    args = parser.parse_args()

    analyze_mcap_integrity(args.file)

if __name__ == "__main__":
    main()
