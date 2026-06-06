from __future__ import annotations

from pathlib import Path

from builtin_interfaces.msg import Time
from sensor_msgs.msg import Imu, JointState
from std_msgs.msg import Float64MultiArray
from std_srvs.srv import Trigger

import rclpy
from rclpy.node import Node

from .bridge_core import HumanoidCommandMapper, JOINT_NAMES
from .mujoco_runner import MujocoHumanoidRunner, default_model_path


class HumanoidLiteNode(Node):
    def __init__(self):
        super().__init__("humanoid_lite_bridge")
        self.declare_parameter("model_path", str(default_model_path()))
        self.declare_parameter("sim_steps_per_tick", 10)
        self.declare_parameter("publish_hz", 50.0)
        self.declare_parameter("enable_viewer", False)

        model_path = Path(self.get_parameter("model_path").value)
        sim_steps_per_tick = int(self.get_parameter("sim_steps_per_tick").value)
        publish_hz = float(self.get_parameter("publish_hz").value)
        enable_viewer = bool(self.get_parameter("enable_viewer").value)

        self._mapper = HumanoidCommandMapper()
        self._runner = MujocoHumanoidRunner(
            model_path=model_path,
            enable_viewer=enable_viewer,
        )
        self._sim_steps_per_tick = max(1, sim_steps_per_tick)

        self._joint_pub = self.create_publisher(JointState, "joint_states", 10)
        self._imu_pub = self.create_publisher(Imu, "torso_imu", 10)
        self.create_subscription(
            Float64MultiArray, "joint_targets", self._on_joint_targets, 10
        )

        self.create_service(Trigger, "reset", self._on_reset)
        self.create_service(Trigger, "stand", self._preset_handler("stand"))
        self.create_service(Trigger, "squat", self._preset_handler("squat"))
        self.create_service(Trigger, "step_left", self._preset_handler("step_left"))
        self.create_service(Trigger, "step_right", self._preset_handler("step_right"))

        period = 1.0 / max(1.0, publish_hz)
        self.create_timer(period, self._tick)
        self.get_logger().info(
            "Humanoid-Lite bridge started. Joint target order: "
            + ", ".join(JOINT_NAMES)
        )
        if enable_viewer:
            self.get_logger().info("MuJoCo viewer enabled.")

    def _tick(self) -> None:
        snapshot = self._runner.step(self._sim_steps_per_tick)
        stamp = self.get_clock().now().to_msg()
        self._joint_pub.publish(self._to_joint_state(stamp, snapshot))
        self._imu_pub.publish(self._to_imu(stamp, snapshot))

    def _on_joint_targets(self, msg: Float64MultiArray) -> None:
        if len(msg.data) != len(JOINT_NAMES):
            self.get_logger().error(
                f"Expected {len(JOINT_NAMES)} joint targets, received {len(msg.data)}"
            )
            return
        targets = dict(zip(JOINT_NAMES, msg.data, strict=True))
        self._runner.set_targets(targets)

    def _on_reset(self, request: Trigger.Request, response: Trigger.Response):
        del request
        self._runner.reset()
        response.success = True
        response.message = "Simulation reset to stand preset"
        return response

    def _preset_handler(self, preset_name: str):
        def handle(request: Trigger.Request, response: Trigger.Response):
            del request
            self._runner.set_preset(preset_name)
            response.success = True
            response.message = f"Applied preset '{preset_name}'"
            return response

        return handle

    def _to_joint_state(self, stamp: Time, snapshot) -> JointState:
        msg = JointState()
        msg.header.stamp = stamp
        msg.name = list(snapshot.joint_names)
        msg.position = list(snapshot.joint_positions)
        msg.velocity = list(snapshot.joint_velocities)
        return msg

    def _to_imu(self, stamp: Time, snapshot) -> Imu:
        msg = Imu()
        msg.header.stamp = stamp
        msg.header.frame_id = "torso"
        msg.orientation.w = snapshot.torso_quaternion[0]
        msg.orientation.x = snapshot.torso_quaternion[1]
        msg.orientation.y = snapshot.torso_quaternion[2]
        msg.orientation.z = snapshot.torso_quaternion[3]
        return msg

    def destroy_node(self):
        self._runner.close()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = HumanoidLiteNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
