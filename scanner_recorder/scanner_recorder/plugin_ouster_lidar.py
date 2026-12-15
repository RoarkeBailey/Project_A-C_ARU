from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy

from .plugin_base import SensorPlugin

class OusterLidarPlugin(SensorPlugin):
    """
    Plugin for the Ouster LiDAR point cloud.

    NOTE: expected_rate_hz below reflects what was actually observed in
    week1_bag (57 messages / 83.8s), not a spec-sheet number - and it's
    worth flagging that ~0.68 Hz is unusually slow for a spinning LiDAR
    (10 Hz is typical), and the per-message rate log for this topic showed
    high variance too (min 0.087s, max 1.691s between messages). Worth
    checking the Ouster driver config before trusting this as "normal."
    """

    def topic_name(self) -> str:
        return "/ouster/points"

    def message_type(self) -> str:
        return "sensor_msgs/PointCloud2"

    def expected_rate_hz(self) -> float:
        return 0.68  # observed in week1_bag - see note above, likely not the true target rate

    def metadata(self) -> dict:
        return {
            "sensor": "Ouster LiDAR",
            "type": "LiDAR",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def qos_profile(self):
        # The Ouster driver publishes BEST_EFFORT - confirmed via
        # `ros2 topic info -v /ouster/points` on the Orin. A RELIABLE
        # subscriber (the recorder's default) is incompatible with a
        # BEST_EFFORT publisher in DDS: not degraded, zero messages,
        # silently, no error - this bit us once already.
        return QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=5,
        )

    def on_message(self, msg, timestamp: int):
        pass
