import rclpy
from rclpy.node import Node
from rclpy.serialization import serialize_message
from rclpy.executors import ExternalShutdownException
from datetime import datetime
import json
import os
import duckdb

from mcap.writer import Writer
from .msgdef_utils import build_msgdef, import_message_class
from .plugin_ouster_lidar import OusterLidarPlugin
from .plugin_ouster_imu import OusterImuPlugin
from .plugin_zed_imu import ZedImuPlugin
from .plugin_zed_image import ZedImagePlugin
from .plugin_zed_camera_info import ZedCameraInfoPlugin
from .plugin_tf import TFPlugin, TFStaticPlugin

class RecorderNode(Node):
    def __init__(self):
        super().__init__("scanner_recorder")

        # 1. Declare ROS 2 parameters with their default values
        self.declare_parameter("device_serial", "SCANNER-01")
        self.declare_parameter("operator", "unknown")
        self.declare_parameter("mission_id", "unassigned")
        self.declare_parameter("calibration_version", "v0.1")
        self.declare_parameter("notes", "")

        # 2. Retrieve initial parameter values
        device_serial = self.get_parameter("device_serial").value
        operator = self.get_parameter("operator").value
        mission_id = self.get_parameter("mission_id").value
        calibration_version = self.get_parameter("calibration_version").value
        notes = self.get_parameter("notes").value

        # 3. Populate initial session metadata
        self.session = {
            "device_serial": device_serial,
            "operator": operator,
            "mission_id": mission_id,
            "start_time": datetime.utcnow().isoformat(),
            "calibration_version": calibration_version,
            "notes": notes,
        }
        self.received_topics = set()

        # Load plugins
        self.plugins = [
            OusterLidarPlugin(),
            OusterImuPlugin(),
            ZedImuPlugin("left"),
            ZedImuPlugin("right"),
            ZedImuPlugin("front"),
            ZedImagePlugin("left"),
            ZedImagePlugin("right"),
            ZedImagePlugin("front"),
            ZedCameraInfoPlugin("left"),
            ZedCameraInfoPlugin("right"),
            ZedCameraInfoPlugin("front"),
            TFPlugin(),
            TFStaticPlugin(),
        ]

        # Open MCAP file - OUTPUT_DIR env var overrides the default below.
        # NOTE: os.path.expanduser() is required here - Python's open()
        # does NOT expand '~' to the home directory the way a shell does;
        # a literal '~' in a path is just a relative path Python may or may
        # not be able to resolve depending on the current working directory.
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        output_dir = os.path.expanduser(
            os.environ.get(
                "OUTPUT_DIR",
                "~/ros2_ws/src/Project_A-C_ARU/scanner_recorder/Recordings",
            )
        )
        os.makedirs(output_dir, exist_ok=True)
        self.mcap_path = os.path.join(output_dir, f"recording_{timestamp}.mcap")
        self.mcap_file = open(self.mcap_path, "wb")
        self.mcap_writer = Writer(self.mcap_file)
        self.mcap_writer.start()
        self.get_logger().info(f"Writing to {self.mcap_path}")

        # Channel mapping and setup
        self.channel_ids = {}
        for plugin in self.plugins:
            self.get_logger().info(f"Subscribing to {plugin.topic_name()}")

            schema_id = self.mcap_writer.register_schema(
                name=plugin.message_type(),
                encoding="ros2msg",
                data=build_msgdef(plugin.message_type()).encode(),
            )
            channel_id = self.mcap_writer.register_channel(
                topic=plugin.topic_name(),
                message_encoding="cdr",
                schema_id=schema_id,
            )
            self.channel_ids[plugin.topic_name()] = channel_id

            # Use the plugin's own QoS override if it declares one (e.g.
            # BEST_EFFORT for the Ouster, TRANSIENT_LOCAL for /tf_static) -
            # otherwise fall back to the same depth-10 default as before.
            qos = plugin.qos_profile()
            if qos is None:
                qos = 10

            self.create_subscription(
                self._get_msg_type(plugin.message_type()),
                plugin.topic_name(),
                lambda msg, p=plugin: self.on_message(msg, p),
                qos
            )

        self.get_logger().info("Recorder started. Waiting for first sensor messages...")

    def _get_msg_type(self, type_string):
        return import_message_class(type_string)

    def on_message(self, msg, plugin):
        timestamp = self.get_clock().now().nanoseconds
        topic_name = plugin.topic_name()

        if topic_name not in self.received_topics:
            self.received_topics.add(topic_name)
            self.get_logger().info(f"--> [SUCCESS] First message received on: '{topic_name}'!")

        plugin.on_message(msg, timestamp)

        self.mcap_writer.add_message(
            channel_id=self.channel_ids[topic_name],
            log_time=timestamp,
            data=serialize_message(msg),
            publish_time=timestamp,
        )

    def destroy_node(self):
        print("[scanner_recorder]: Shutting down recorder, closing file...")
        self.mcap_writer.finish()
        self.mcap_file.close()

        # Update metadata dictionary
        self.session["device_serial"] = self.get_parameter("device_serial").value
        self.session["operator"] = self.get_parameter("operator").value
        self.session["mission_id"] = self.get_parameter("mission_id").value
        self.session["calibration_version"] = self.get_parameter("calibration_version").value
        self.session["notes"] = self.get_parameter("notes").value
        self.session["end_time"] = datetime.utcnow().isoformat()

        # Write sidecar JSON
        sidecar_path = self.mcap_path.replace(".mcap", "_meta.json")
        with open(sidecar_path, "w") as f:
            json.dump(self.session, f, indent=2)
        print(f"[scanner_recorder]: Metadata written to {sidecar_path}")

        # --- DIRECT DUCKDB APPEND ---
        try:
            db_path = "/home/user/ros2_ws/src/Project_A-C_ARU/data_catalog/recordings.db"
            print(f"[scanner_recorder]: Logging this session directly to DuckDB at {db_path}...")
            
            con = duckdb.connect(db_path)
            con.execute("""
                INSERT INTO central_catalog VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                self.session["device_serial"],
                self.session["operator"],
                self.session["mission_id"],
                self.session["start_time"],
                self.session["end_time"],
                self.session["calibration_version"],
                self.session["notes"],
                self.mcap_path
            ))
            con.close()
            print("[scanner_recorder]: Successfully cataloged run in recordings.db!")
        except Exception as e:
            print(f"[scanner_recorder] [ERROR] Failed to save to DuckDB: {e}")
        # ----------------------------

        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = RecorderNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):  # Catch the shutdown exception here
        pass
    finally:
        node.destroy_node()
        try:
            rclpy.shutdown()
        except rclpy._rclpy_pybind11.RCLError:
            pass

if __name__ == '__main__':
    main()
