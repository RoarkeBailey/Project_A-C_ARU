from .plugin_base import SensorPlugin

class ZedImuPlugin(SensorPlugin):
    """
    Plugin for a ZED X One camera's IMU. Parameterised by camera name so
    it can be instantiated once per camera (left/right/front), matching
    the real topic layout under /zed_multi/.
    """

    def __init__(self, camera_name: str):
        self.camera_name = camera_name

    def topic_name(self) -> str:
        return f"/zed_multi/zed_{self.camera_name}/imu/data"

    def message_type(self) -> str:
        return "sensor_msgs/Imu"

    def expected_rate_hz(self) -> float:
        return 98.0  # observed in week1_bag: ~97.7-97.9 Hz across all three cameras

    def metadata(self) -> dict:
        return {
            "sensor": f"ZED X One {self.camera_name} IMU",
            "type": "IMU",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        pass
