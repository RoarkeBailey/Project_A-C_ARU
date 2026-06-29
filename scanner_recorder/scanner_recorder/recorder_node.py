import rclpy
from rclpy.node import Node
from datetime import datetime
import json
import os

from mcap.writer import Writer
from .plugin_fairy import FairyLiDARPlugin
from .plugin_zed import ZEDCameraPlugin
from .plugin_imu import IMUPlugin
from .plugin_gps import GPSPlugin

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

        # Load plugins
        self.plugins = [
            FairyLiDARPlugin(),
	    ZEDCameraPlugin(0),
	    ZEDCameraPlugin(1),
	    ZEDCameraPlugin(2),
            IMUPlugin(),
	    GPSPlugin(),

        ]

        # Open MCAP file
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        self.mcap_path = f"/tmp/recording_{timestamp}.mcap"
        self.mcap_file = open(self.mcap_path, "wb")
        self.mcap_writer = Writer(self.mcap_file)
        self.mcap_writer.start()
        self.get_logger().info(f"Writing to {self.mcap_path}")

        # Create a subscription for each plugin
        for plugin in self.plugins:
            self.get_logger().info(
                f"Subscribing to {plugin.topic_name()}"
            )
            self.create_subscription(
                self._get_msg_type(plugin.message_type()),
                plugin.topic_name(),
                lambda msg, p=plugin: self.on_message(msg, p),
                10
            )

        self.get_logger().info("Recorder started.")

    def _get_msg_type(self, type_string):
        # Dynamically import the message type from a string
        # e.g. "sensor_msgs/PointCloud2" -> sensor_msgs.msg.PointCloud2
        parts = type_string.replace("/", ".msg.").split(".")
        module = __import__(".".join(parts[:-1]), fromlist=[parts[-1]])
        return getattr(module, parts[-1])

    def on_message(self, msg, plugin):
        plugin.on_message(msg, self.get_clock().now().nanoseconds)
        self.get_logger().info(
            f"Received message on {plugin.topic_name()}"
        )

    def destroy_node(self):
        # Clean shutdown — close MCAP file properly
        self.get_logger().info("Shutting down recorder, closing file...")
        self.mcap_writer.finish()
        self.mcap_file.close()

        # Write sidecar metadata JSON
        self.session["end_time"] = datetime.utcnow().isoformat()
        sidecar_path = self.mcap_path.replace(".mcap", "_meta.json")
        with open(sidecar_path, "w") as f:
            json.dump(self.session, f, indent=2)
        self.get_logger().info(f"Metadata written to {sidecar_path}")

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
        rclpy.shutdown()

if __name__ == '__main__':
    main()
