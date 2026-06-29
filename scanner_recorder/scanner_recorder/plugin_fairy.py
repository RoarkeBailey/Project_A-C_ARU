from .plugin_base import SensorPlugin

class FairyLiDARPlugin(SensorPlugin):
    """
    Plugin for the Robosense Fairy LiDAR.
    Subscribes to the point cloud topic and records it.
    """

    def topic_name(self) -> str:
        return "/robosense/point_cloud"

    def message_type(self) -> str:
        return "sensor_msgs/PointCloud2"

    def expected_rate_hz(self) -> float:
        return 10.0

    def metadata(self) -> dict:
        return {
            "sensor": "Robosense Fairy",
            "type": "LiDAR",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        # Can add per-message processing here later
        # e.g. filtering, validation, stats tracking
        pass
