from .plugin_base import SensorPlugin

class ZEDCameraPlugin(SensorPlugin):
    """
    Plugin for the ZED X One cameras.
    Parameterised by camera index so we can instantiate 3 times.
    """

    def __init__(self, camera_index: int):
        self.camera_index = camera_index

    def topic_name(self) -> str:
        return f"/zed/camera_{self.camera_index}/image_raw"

    def message_type(self) -> str:
        return "sensor_msgs/Image"

    def expected_rate_hz(self) -> float:
        return 30.0

    def metadata(self) -> dict:
        return {
            "sensor": f"ZED X One Camera {self.camera_index}",
            "type": "Camera",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        pass
