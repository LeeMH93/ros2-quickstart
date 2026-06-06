from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .bridge_core import HumanoidCommandMapper, JOINT_NAMES


SOURCE_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "humanoid_lite.xml"


def default_model_path() -> Path:
    if SOURCE_MODEL_PATH.exists():
        return SOURCE_MODEL_PATH
    try:
        from ament_index_python.packages import get_package_share_directory
    except ImportError as exc:
        raise RuntimeError(
            "Cannot find humanoid_lite.xml from source, and ROS2 package lookup is unavailable."
        ) from exc
    return Path(get_package_share_directory("humanoid_lite_bridge")) / "models" / "humanoid_lite.xml"


@dataclass(frozen=True)
class HumanoidSnapshot:
    stamp_seconds: float
    joint_names: tuple[str, ...]
    joint_positions: tuple[float, ...]
    joint_velocities: tuple[float, ...]
    torso_quaternion: tuple[float, float, float, float]


class MujocoHumanoidRunner:
    def __init__(
        self,
        model_path: str | Path | None = None,
        timestep: float = 0.002,
        enable_viewer: bool = False,
    ):
        try:
            import mujoco
        except ImportError as exc:
            raise RuntimeError(
                "MuJoCo is not installed. Install it inside the Pixi environment with "
                "`pixi run python -m pip install mujoco`."
            ) from exc

        self._mujoco = mujoco
        self._mapper = HumanoidCommandMapper()
        self._model = mujoco.MjModel.from_xml_path(str(model_path or default_model_path()))
        self._model.opt.timestep = timestep
        self._data = mujoco.MjData(self._model)
        self._viewer = self._open_viewer() if enable_viewer else None
        self._joint_qpos_addr = self._resolve_joint_addresses("jnt_qposadr")
        self._joint_dof_addr = self._resolve_joint_addresses("jnt_dofadr")
        self.reset()

    def reset(self) -> None:
        self._mujoco.mj_resetData(self._model, self._data)
        self.set_targets(self._mapper.targets_from_preset("stand"))
        self._mujoco.mj_forward(self._model, self._data)

    def set_targets(self, targets: dict[str, float]) -> None:
        self._data.ctrl[:] = self._mapper.to_control_vector(targets)

    def set_preset(self, preset_name: str) -> None:
        self.set_targets(self._mapper.targets_from_preset(preset_name))

    def step(self, steps: int = 1) -> HumanoidSnapshot:
        for _ in range(steps):
            self._mujoco.mj_step(self._model, self._data)
        if self._viewer is not None:
            self._viewer.sync()
        return self.snapshot()

    def close(self) -> None:
        if self._viewer is not None:
            self._viewer.close()
            self._viewer = None

    def snapshot(self) -> HumanoidSnapshot:
        positions = tuple(float(self._data.qpos[index]) for index in self._joint_qpos_addr)
        velocities = tuple(float(self._data.qvel[index]) for index in self._joint_dof_addr)
        torso_body_id = self._mujoco.mj_name2id(
            self._model, self._mujoco.mjtObj.mjOBJ_BODY, "torso"
        )
        quat = tuple(float(value) for value in self._data.xquat[torso_body_id])
        return HumanoidSnapshot(
            stamp_seconds=float(self._data.time),
            joint_names=JOINT_NAMES,
            joint_positions=positions,
            joint_velocities=velocities,
            torso_quaternion=quat,
        )

    def _resolve_joint_addresses(self, field_name: str) -> tuple[int, ...]:
        addresses = []
        for name in JOINT_NAMES:
            joint_id = self._mujoco.mj_name2id(
                self._model, self._mujoco.mjtObj.mjOBJ_JOINT, name
            )
            if joint_id < 0:
                raise ValueError(f"MJCF model is missing joint '{name}'")
            addresses.append(int(getattr(self._model, field_name)[joint_id]))
        return tuple(addresses)

    def _open_viewer(self):
        try:
            from mujoco import viewer
        except ImportError as exc:
            raise RuntimeError("MuJoCo viewer support is unavailable.") from exc
        return viewer.launch_passive(self._model, self._data)
