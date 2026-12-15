import rclpy
from rclpy.node import Node
from rclpy.serialization import serialize_message
from datetime import datetime
import json
import os

from mcap.writer import Writer
from .msgdef_utils import build_msgdef, import_message_class
from .plugin_ouster_lidar import OusterLidarPlugin
from .plugin_ouster_imu import OusterImuPlugin
from .plugin_zed_imu import ZedImuPlugin
from .plugin_zed_image import ZedImagePlugin
from .plugin_zed_camera_info import ZedCameraInfoPlugin
from .plugin_tf import TFPlugin, TFStaticPlugin
# plugin_fairy, plugin_zed, and plugin_gps are not imported here - the real
# Orin publishes an Ouster LiDAR (not the Robosense Fairy from the original
# brief) and compressed/split ZED topics (not plugin_zed.py's raw-image,
# index-0/1/2 assumption). plugin_gps.py is kept for when GPS hardware is
# actually live - week1_bag has nothing on a GPS topic yet.

class RecorderNode(Node):
    def __init__(self):
        super().__init__('scanner_recorder')

        # Session metadata
        self.session = {
            "device_serial": "SCANNER-01",
            "operator": os.environ.get("OPERATOR_NAME", "unknown"),
            "mission_id": os.environ.get("MISSION_ID", "unassigned"),
            "start_time": datetime.utcnow().isoformat(),
            "calibration_version": "v0.1",
            "notes": "",
        }

        # Load plugins - one instance per real topic seen in week1_bag.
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

        # Create a subscription for each plugin, and register it with the
        # MCAP writer so messages actually get recorded (not just logged).
        self.channel_ids = {}  # topic_name -> MCAP channel_id
        for plugin in self.plugins:
            self.get_logger().info(
                f"Subscribing to {plugin.topic_name()}"
            )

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

        self.get_logger().info("Recorder started.")

    def _get_msg_type(self, type_string):
        # Handles both 'pkg/Msg' (e.g. "sensor_msgs/PointCloud2") and
        # 'pkg/msg/Msg' (e.g. "tf2_msgs/msg/TFMessage") - the naive
        # string-replace approach used here before broke on the latter.
        return import_message_class(type_string)

    def on_message(self, msg, plugin):
        timestamp = self.get_clock().now().nanoseconds

        # Plugin-specific side processing (filtering, stats, validation) -
        # never touches the file, that's the recorder's job below.
        plugin.on_message(msg, timestamp)

        self.mcap_writer.add_message(
            channel_id=self.channel_ids[plugin.topic_name()],
            log_time=timestamp,
            data=serialize_message(msg),
            publish_time=timestamp,
        )

        self.get_logger().info(
            f"Recorded message on {plugin.topic_name()}"
        )

    def destroy_node(self):
        # Use standard print instead of self.get_logger().info to avoid the rosout warning
        print("[scanner_recorder]: Shutting down recorder, closing file...")
        self.mcap_writer.finish()
        self.mcap_file.close()

        # Write sidecar metadata JSON
        self.session["end_time"] = datetime.utcnow().isoformat()
        sidecar_path = self.mcap_path.replace(".mcap", "_meta.json")
        with open(sidecar_path, "w") as f:
            json.dump(self.session, f, indent=2)
        print(f"[scanner_recorder]: Metadata written to {sidecar_path}")

        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = RecorderNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        # Safely catch the case where ROS 2 already shut down the context
        try:
            rclpy.shutdown()
        except rclpy._rclpy_pybind11.RCLError:
            pass  # Already shut down by Ctrl+C, safe to ignore

if __name__ == '__main__':
    main()
