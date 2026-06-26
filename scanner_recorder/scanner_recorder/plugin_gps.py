from .plugin_base import SensorPlugin

class GPSPlugin(SensorPlugin):
    """
    Plugin for GPS/GNSS sensor.
    Falls back to mock data if hardware is not available.
    """

    def topic_name(self) -> str:
        return "/gps/fix"

    def message_type(self) -> str:
        return "sensor_msgs/NavSatFix"

    def expected_rate_hz(self) -> float:
        return 10.0

    def metadata(self) -> dict:
        return {
            "sensor": "GPS",
            "type": "GNSS",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        pass
