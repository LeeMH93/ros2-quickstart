import math
import unittest

from humanoid_lite_bridge.bridge_core import (
    JOINT_NAMES,
    PRESETS,
    HumanoidCommandMapper,
)


class HumanoidCommandMapperTest(unittest.TestCase):
    def test_joint_names_are_stable_and_humanoid_like(self):
        self.assertEqual(
            JOINT_NAMES,
            (
                "left_hip_pitch",
                "left_knee",
                "left_ankle_pitch",
                "right_hip_pitch",
                "right_knee",
                "right_ankle_pitch",
                "left_shoulder_pitch",
                "right_shoulder_pitch",
            ),
        )

    def test_stand_preset_maps_to_zero_targets(self):
        mapper = HumanoidCommandMapper()

        targets = mapper.targets_from_preset("stand")

        self.assertEqual(targets, {name: 0.0 for name in JOINT_NAMES})

    def test_squat_preset_bends_both_legs_symmetrically(self):
        mapper = HumanoidCommandMapper()

        targets = mapper.targets_from_preset("squat")

        self.assertAlmostEqual(targets["left_hip_pitch"], -0.35)
        self.assertAlmostEqual(targets["right_hip_pitch"], -0.35)
        self.assertAlmostEqual(targets["left_knee"], 0.7)
        self.assertAlmostEqual(targets["right_knee"], 0.7)
        self.assertAlmostEqual(targets["left_ankle_pitch"], -0.35)
        self.assertAlmostEqual(targets["right_ankle_pitch"], -0.35)

    def test_unknown_preset_names_are_rejected(self):
        mapper = HumanoidCommandMapper()

        with self.assertRaisesRegex(ValueError, "Unknown humanoid preset"):
            mapper.targets_from_preset("moonwalk")

    def test_joint_targets_are_clamped_and_unknown_joints_are_rejected(self):
        mapper = HumanoidCommandMapper(limit_radians=1.0)

        clamped = mapper.normalize_targets(
            {
                "left_hip_pitch": 2.5,
                "left_knee": -3.0,
            }
        )

        self.assertEqual(clamped["left_hip_pitch"], 1.0)
        self.assertEqual(clamped["left_knee"], -1.0)

        with self.assertRaisesRegex(ValueError, "Unknown humanoid joint"):
            mapper.normalize_targets({"tail": math.pi})

    def test_control_vector_follows_mujoco_actuator_order(self):
        mapper = HumanoidCommandMapper()
        targets = mapper.normalize_targets(
            {
                "right_knee": 0.4,
                "left_hip_pitch": -0.2,
            }
        )

        control = mapper.to_control_vector(targets)

        self.assertEqual(control, [-0.2, 0.0, 0.0, 0.0, 0.4, 0.0, 0.0, 0.0])

    def test_presets_are_documented_in_mapper(self):
        mapper = HumanoidCommandMapper()

        self.assertEqual(mapper.available_presets(), tuple(PRESETS))


if __name__ == "__main__":
    unittest.main()
