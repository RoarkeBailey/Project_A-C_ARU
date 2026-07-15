from abc import ABC, abstractmethod

class SensorPlugin(ABC):
    """
    Base class for all sensor plugins.
    Every sensor that the recorder supports must implement this interface.
    """

    @abstractmethod
    def topic_name(self) -> str:
        """The ROS 2 topic this plugin subscribes to."""
        pass

    @abstractmethod
    def message_type(self) -> str:
        """The ROS 2 message type e.g. sensor_msgs/PointCloud2"""
        pass

    @abstractmethod
    def expected_rate_hz(self) -> float:
        """Expected publishing rate in Hz."""
        pass

    @abstractmethod
    def metadata(self) -> dict:
        """Plugin metadata to embed in the recording sidecar."""
        pass

    def on_message(self, msg, timestamp: int):
        """
        Called every time a message arrives on this plugin's topic.
        Override if the plugin needs to do per-message processing.
        timestamp is in nanoseconds.
        """
        pass

    def qos_profile(self):
        """
        Optional QoS override. Return None (default) to use the recorder's
        standard QoS. Override if the publisher isn't RELIABLE/VOLATILE -
        e.g. BEST_EFFORT LiDAR data, or TRANSIENT_LOCAL latched topics.
        """
        return None
