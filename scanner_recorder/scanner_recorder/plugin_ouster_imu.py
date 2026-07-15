from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from .plugin_base import SensorPlugin

class OusterImuPlugin(SensorPlugin):
    """Plugin for the Ouster LiDAR's built-in IMU (separate from the point cloud)."""

    def topic_name(self) -> str:
        return "/ouster/imu"

    def message_type(self) -> str:
        return "sensor_msgs/Imu"

    def expected_rate_hz(self) -> float:
        return 42.4  # observed in week1_bag: 3558 msgs / 83.8s

    def metadata(self) -> dict:
        return {
            "sensor": "Ouster IMU",
            "type": "IMU",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        pass

    def qos_profile(self):
        return QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
        )
