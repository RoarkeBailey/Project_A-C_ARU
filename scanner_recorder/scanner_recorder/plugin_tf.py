from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, HistoryPolicy

from .plugin_base import SensorPlugin

class TFPlugin(SensorPlugin):
    """
    Plugin for dynamic /tf. Note: in week1_bag this topic had a count of 0 -
    nothing was actually publishing dynamic transforms during that
    recording, which may be expected (e.g. no localization node running
    yet) or may be worth checking with whoever owns the TF tree.
    """

    def topic_name(self) -> str:
        return "/tf"

    def message_type(self) -> str:
        return "tf2_msgs/msg/TFMessage"

    def expected_rate_hz(self) -> float:
        return 0.0  # event-driven, not a fixed rate

    def metadata(self) -> dict:
        return {
            "sensor": "TF (dynamic)",
            "type": "Transform",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def on_message(self, msg, timestamp: int):
        pass


class TFStaticPlugin(SensorPlugin):
    """
    Plugin for /tf_static. Latched - published once (or a handful of times,
    7 in week1_bag) near the start of a session rather than continuously.
    """

    def topic_name(self) -> str:
        return "/tf_static"

    def message_type(self) -> str:
        return "tf2_msgs/msg/TFMessage"

    def expected_rate_hz(self) -> float:
        return 0.0  # latched, not periodic

    def metadata(self) -> dict:
        return {
            "sensor": "TF (static)",
            "type": "Transform",
            "topic": self.topic_name(),
            "expected_rate_hz": self.expected_rate_hz(),
        }

    def qos_profile(self):
        # /tf_static publishers are conventionally TRANSIENT_LOCAL
        # ("latched") - a VOLATILE subscriber only sees messages published
        # *after* it subscribes, missing whatever was published before the
        # recorder started up. A test recording came in at 2 messages vs
        # the original bag's 7, consistent with exactly this.
        return QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=50,
        )

    def on_message(self, msg, timestamp: int):
        pass
