from .plugin_base import SensorPlugin

class IMUPlugin(SensorPlugin):
    """
    Plugin for the IMU sensor.
    """

    def topic_name(self) -> str:
        return "/imu/data"

    def message_type(self) -> str:
        return "sensor_msgs/Imu"

    def expected_rate_hz(self) -> float:
        return 200.0

    def metadata(self) -> dict:
        return {
            "sensor": "IMU",
            "type": "IMU",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        pass
