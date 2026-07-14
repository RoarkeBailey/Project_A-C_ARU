"""
Builds the ROS2 message-definition text MCAP needs as schema data, for a
given message type string (e.g. "sensor_msgs/PointCloud2" or
"sensor_msgs/msg/PointCloud2" - both forms accepted since the plugins use
the short ROS1-style form).

Resolves nested message types (e.g. PointCloud2 -> Header) recursively so
tools like Foxglove or `ros2 bag echo` can fully decode the recorded data,
not just the top-level fields.
"""

from ament_index_python.packages import get_package_share_directory
from rosidl_adapter.parser import parse_message_file

_SEPARATOR = "=" * 80


def normalise_type(type_string: str):
    """Accepts 'pkg/Msg' or 'pkg/msg/Msg' -> returns (pkg, msg_name).

    Both forms show up in practice: most plugins use the short ROS1-style
    form ('sensor_msgs/PointCloud2'), but some ROS2-native types are only
    ever referred to in the long form (e.g. 'tf2_msgs/msg/TFMessage') - so
    both need to work.
    """
    parts = type_string.split("/")
    if len(parts) == 3 and parts[1] == "msg":
        return parts[0], parts[2]
    if len(parts) == 2:
        return parts[0], parts[1]
    raise ValueError(f"Unrecognised message type string: {type_string!r}")


def import_message_class(type_string: str):
    """'sensor_msgs/PointCloud2' or 'tf2_msgs/msg/TFMessage' -> the message class."""
    pkg, msg_name = normalise_type(type_string)
    module = __import__(f"{pkg}.msg", fromlist=[msg_name])
    return getattr(module, msg_name)


def _msg_file_path(pkg: str, msg_name: str):
    return f"{get_package_share_directory(pkg)}/msg/{msg_name}.msg"


def _resolve_dependencies(spec, seen, ordered):
    for field in spec.fields:
        base_type = field.type.type
        if field.type.is_primitive_type() or "/" not in base_type:
            continue
        dep_pkg, dep_name = base_type.split("/", 1)
        key = f"{dep_pkg}/{dep_name}"
        if key in seen:
            continue
        seen.add(key)

        dep_path = _msg_file_path(dep_pkg, dep_name)
        dep_spec = parse_message_file(dep_pkg, dep_path)
        _resolve_dependencies(dep_spec, seen, ordered)
        with open(dep_path) as f:
            ordered.append((dep_pkg, dep_name, f.read()))


def build_msgdef(type_string: str) -> str:
    """Returns the concatenated schema text for use as MCAP Schema data."""
    pkg, msg_name = normalise_type(type_string)
    primary_path = _msg_file_path(pkg, msg_name)
    primary_spec = parse_message_file(pkg, primary_path)

    seen = {f"{pkg}/{msg_name}"}
    dependencies = []
    _resolve_dependencies(primary_spec, seen, dependencies)

    with open(primary_path) as f:
        chunks = [f.read()]
    for dep_pkg, dep_name, dep_text in dependencies:
        chunks.append(f"{_SEPARATOR}\nMSG: {dep_pkg}/{dep_name}\n{dep_text}")

    return "\n".join(chunks)


def ros2_type_string(short_type: str) -> str:
    """'sensor_msgs/PointCloud2' -> 'sensor_msgs/msg/PointCloud2', for get_message()."""
    pkg, msg_name = normalise_type(short_type)
    return f"{pkg}/msg/{msg_name}"
