#!/usr/bin/env python3
"""
SCANNER-01 Data Export Utility
Handles time-slice sub-clipping and topic flattening to CSV from MCAP containers.
"""

import argparse
import csv
import os
import sys
from mcap.reader import make_reader
from mcap.writer import Writer


def extract_subclip(input_mcap: str, output_mcap: str, start_sec: float, end_sec: float):
    """
    Extracts a time-bounded window from an MCAP file and builds a pristine sub-clip.
    """
    if not os.path.exists(input_mcap):
        print(f"❌ Error: Input file '{input_mcap}' does not exist.")
        sys.exit(1)

    print(f"Slicing out window: {start_sec}s to {end_sec}s")
    print(f"Reading: {input_mcap}")

    # Find global start time to calculate relative offsets safely
    global_start = None
    with open(input_mcap, "rb") as f:
        reader = make_reader(f)
        for _, _, msg in reader.iter_messages():
            global_start = msg.log_time
            break

    if global_start is None:
        print("❌ Error: MCAP file appears to be completely empty.")
        sys.exit(1)

    start_ns = global_start + int(start_sec * 1e9)
    end_ns = global_start + int(end_sec * 1e9)

    written_count = 0

    with open(output_mcap, "wb") as out_f:
        writer = Writer(out_f)
        writer.start(profile="ros2")

        # Map channel and schema references across allocations
        channel_map = {}
        schema_map = {}

        with open(input_mcap, "rb") as in_f:
            reader = make_reader(in_f)
            for schema, channel, message in reader.iter_messages():
                if message.log_time < start_ns:
                    continue
                if message.log_time > end_ns:
                    continue

                # Register schema if missing in new container
                if schema and schema.id not in schema_map:
                    new_schema_id = writer.register_schema(
                        name=schema.name,
                        encoding=schema.encoding,
                        data=schema.data
                    )
                    schema_map[schema.id] = new_schema_id

                # Register channel if missing in new container
                if channel.id not in channel_map:
                    schema_id = schema_map.get(channel.schema_id) if channel.schema_id else None
                    new_channel_id = writer.register_channel(
                        topic=channel.topic,
                        message_encoding=channel.message_encoding,
                        schema_id=schema_id,
                        metadata=channel.metadata
                    )
                    channel_map[channel.id] = new_channel_id

                # Write out sliced log data frame using core add_message API
                writer.add_message(
                    channel_id=channel_map[channel.id],
                    log_time=message.log_time,
                    data=message.data,
                    publish_time=message.publish_time,
                    sequence=message.sequence
                )
                written_count += 1

        writer.finish()

    print(f"Successfully generated sub-clip: {output_mcap}")
    print(f"Packed {written_count} sequential sensor messages into slice.")


def flatten_message_to_dict(msg_obj, prefix="") -> dict:
    """
    Recursively unpacks custom ROS2 classes down into a flat string dictionary.
    """
    flat = {}
    if hasattr(msg_obj, "get_fields_and_field_types"):
        for field in msg_obj.get_fields_and_field_types().keys():
            val = getattr(msg_obj, field)
            flat.update(flatten_message_to_dict(val, prefix=f"{prefix}{field}."))
    elif isinstance(msg_obj, (list, tuple)):
        for i, item in enumerate(msg_obj):
            flat.update(flatten_message_to_dict(item, prefix=f"{prefix}{i}."))
    else:
        # Standard primitive numeric/string attribute endpoint reached
        clean_key = prefix.rstrip(".")
        flat[clean_key] = msg_obj
    return flat


def export_topic_to_csv(input_mcap: str, target_topic: str, output_csv: str):
    """
    Parses binary records out of a target topic and flattens them completely into a CSV spreadsheet.
    """
    if not os.path.exists(input_mcap):
        print(f"❌ Error: Input file '{input_mcap}' does not exist.")
        sys.exit(1)

    print(f"Scanning for topic stream: '{target_topic}'")
    
    # Delayed import of ROS2 deserializers to keep script portable on bare workstations
    try:
        import importlib
        from rclpy.serialization import deserialize_message
    except ImportError:
        print("❌ Error: ROS 2 context missing. Run this tool within a sourced terminal.")
        sys.exit(1)

    def get_ros2_msg_class(schema_name):
        try:
            parts = schema_name.split('/')
            pkg, msg_type = parts[0], parts[-1]
            module = importlib.import_module(f"{pkg}.msg")
            return getattr(module, msg_type)
        except Exception:
            return None

    rows = []
    fieldnames = set(["global_log_time", "sequence"])
    msg_class = None

    with open(input_mcap, "rb") as f:
        reader = make_reader(f)
        for schema, channel, message in reader.iter_messages():
            if channel.topic != target_topic:
                continue

            if not msg_class and schema:
                msg_class = get_ros2_msg_class(schema.name)

            if not msg_class:
                row = {"global_log_time": message.log_time, "sequence": message.sequence, "raw_bytes_len": len(message.data)}
                rows.append(row)
                fieldnames.update(row.keys())
                continue

            # Deserialize binary payload stream into real programmatic attributes
            ros_msg = deserialize_message(message.data, msg_class)
            flat_data = flatten_message_to_dict(ros_msg)

            row = {"global_log_time": message.log_time, "sequence": message.sequence}
            row.update(flat_data)
            rows.append(row)
            fieldnames.update(row.keys())

    if not rows:
        print(f"No messages found matching the topic target name: '{target_topic}'")
        return

    # Sort fields systematically to keep layout structure uniform
    sorted_fields = sorted(list(fieldnames))

    with open(output_csv, mode="w", newline="") as csv_f:
        writer = csv.DictWriter(csv_f, fieldnames=sorted_fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Exported {len(rows)} messages from '{target_topic}' to '{output_csv}' successfully!")


def main():
    parser = argparse.ArgumentParser(description="SCANNER-01 Production Data Export Pipeline Utilities")
    subparsers = parser.add_subparsers(dest="mode", required=True, help="Processing Execution Modes")

    # Time-Slice Sub-clip Parser Configuration
    slice_parser = subparsers.add_parser("slice", help="Cut down a recording to a tight relative time window.")
    slice_parser.add_argument("--input", required=True, help="Path to raw source file (.mcap)")
    slice_parser.add_argument("--output", required=True, help="Destination target path (.mcap)")
    slice_parser.add_argument("--start", type=float, default=0.0, help="Window start offset in seconds (from initial log frame)")
    slice_parser.add_argument("--end", type=float, required=True, help="Window closing limit offset in seconds")

    # CSV Spreadsheet Dump Configuration
    csv_parser = subparsers.add_parser("csv", help="Flatten and extract a binary ROS2 topic out to raw tabular fields.")
    csv_parser.add_argument("--input", required=True, help="Path to target storage file (.mcap)")
    csv_parser.add_argument("--topic", required=True, help="Exact ROS 2 topic name string (e.g. /ouster/imu)")
    csv_parser.add_argument("--output", required=True, help="Destination spreadsheet output file (.csv)")

    args = parser.parse_args()

    if args.mode == "slice":
        extract_subclip(args.input, args.output, args.start, args.end)
    elif args.mode == "csv":
        export_topic_to_csv(args.input, args.topic, args.output)


if __name__ == "__main__":
    main()
