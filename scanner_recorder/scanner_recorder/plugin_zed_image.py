from .plugin_base import SensorPlugin

class ZedImagePlugin(SensorPlugin):
    """
    Plugin for a ZED X One camera's rectified, compressed RGB stream.
    The real driver publishes CompressedImage, not raw Image - the
    original plugin_zed.py assumed raw Image and indexed cameras 0/1/2,
    neither of which matches the actual /zed_multi/... topic layout.
    """

    def __init__(self, camera_name: str):
        self.camera_name = camera_name

    def topic_name(self) -> str:
        return f"/zed_multi/zed_{self.camera_name}/rgb/color/rect/image/compressed"

    def message_type(self) -> str:
        return "sensor_msgs/CompressedImage"

    def expected_rate_hz(self) -> float:
        return 29.1  # observed in week1_bag: ~29.1-29.2 Hz across all three cameras

    def metadata(self) -> dict:
        return {
            "sensor": f"ZED X One {self.camera_name} RGB",
            "type": "Camera",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        pass
