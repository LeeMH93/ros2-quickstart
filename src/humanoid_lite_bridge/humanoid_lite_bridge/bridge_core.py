from __future__ import annotations

from dataclasses import dataclass


JOINT_NAMES = (
    "left_hip_pitch",
    "left_knee",
    "left_ankle_pitch",
    "right_hip_pitch",
    "right_knee",
    "right_ankle_pitch",
    "left_shoulder_pitch",
    "right_shoulder_pitch",
)

PRESETS = {
    "stand": {
        "left_hip_pitch": 0.0,
        "left_knee": 0.0,
        "left_ankle_pitch": 0.0,
        "right_hip_pitch": 0.0,
        "right_knee": 0.0,
        "right_ankle_pitch": 0.0,
        "left_shoulder_pitch": 0.0,
        "right_shoulder_pitch": 0.0,
    },
    "squat": {
        "left_hip_pitch": -0.35,
        "left_knee": 0.7,
        "left_ankle_pitch": -0.35,
        "right_hip_pitch": -0.35,
        "right_knee": 0.7,
        "right_ankle_pitch": -0.35,
        "left_shoulder_pitch": 0.15,
        "right_shoulder_pitch": 0.15,
    },
    "step_left": {
        "left_hip_pitch": 0.35,
        "left_knee": 0.25,
        "left_ankle_pitch": -0.2,
        "right_hip_pitch": -0.25,
        "right_knee": 0.15,
        "right_ankle_pitch": 0.05,
        "left_shoulder_pitch": -0.25,
        "right_shoulder_pitch": 0.25,
    },
    "step_right": {
        "left_hip_pitch": -0.25,
        "left_knee": 0.15,
        "left_ankle_pitch": 0.05,
        "right_hip_pitch": 0.35,
        "right_knee": 0.25,
        "right_ankle_pitch": -0.2,
        "left_shoulder_pitch": 0.25,
        "right_shoulder_pitch": -0.25,
    },
}


@dataclass(frozen=True)
class HumanoidCommandMapper:
    limit_radians: float = 1.2

    def available_presets(self) -> tuple[str, ...]:
        return tuple(PRESETS)

    def targets_from_preset(self, preset_name: str) -> dict[str, float]:
        if preset_name not in PRESETS:
            valid = ", ".join(self.available_presets())
            raise ValueError(f"Unknown humanoid preset '{preset_name}'. Valid presets: {valid}")
        return self.normalize_targets(PRESETS[preset_name])

    def normalize_targets(self, targets: dict[str, float]) -> dict[str, float]:
        normalized = {name: 0.0 for name in JOINT_NAMES}
        for name, value in targets.items():
            if name not in normalized:
                valid = ", ".join(JOINT_NAMES)
                raise ValueError(f"Unknown humanoid joint '{name}'. Valid joints: {valid}")
            normalized[name] = self._clamp(float(value))
        return normalized

    def to_control_vector(self, targets: dict[str, float]) -> list[float]:
        normalized = self.normalize_targets(targets)
        return [normalized[name] for name in JOINT_NAMES]

    def _clamp(self, value: float) -> float:
        return max(-self.limit_radians, min(self.limit_radians, value))
