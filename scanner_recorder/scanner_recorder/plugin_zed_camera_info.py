from .plugin_base import SensorPlugin

class ZedCameraInfoPlugin(SensorPlugin):
    """
    Plugin for a ZED X One camera's intrinsics/calibration stream.
    Recording this alongside the image stream means calibration is
    reproducible from the recording itself, not just a separate file
    that can drift out of sync with what was actually used at record time.
    """

    def __init__(self, camera_name: str):
        self.camera_name = camera_name

    def topic_name(self) -> str:
        return f"/zed_multi/zed_{self.camera_name}/rgb/color/rect/camera_info"

    def message_type(self) -> str:
        return "sensor_msgs/CameraInfo"

    def expected_rate_hz(self) -> float:
        return 29.1  # matches the paired image topic's rate

    def metadata(self) -> dict:
        return {
            "sensor": f"ZED X One {self.camera_name} CameraInfo",
            "type": "CameraInfo",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        pass
