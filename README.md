# ROS2 + MuJoCo Humanoid-Lite Quickstart

이 예제는 로컬 Mac에서 ROS2 개념을 빠르게 익히기 위한 작은 휴머노이드형 시뮬레이션입니다. 목적은 완벽한 보행이 아니라, 휴머노이드 제어에서 자주 만나는 ROS2 흐름을 작게 경험하는 것입니다.

처음부터 차근차근 공부하려면 3시간 학습 문서인 [ROS2 + MuJoCo Humanoid-Lite 입문 교과서](docs/ros2_mujoco_humanoid_lite_textbook.md)를 먼저 읽으세요.

## What You Will Learn

- node: `humanoid_lite_bridge`
- topic publish: `/joint_states`, `/torso_imu`
- topic subscribe: `/joint_targets`
- service: `/stand`, `/squat`, `/step_left`, `/step_right`, `/reset`
- launch: `humanoid_lite.launch.py`
- parameter: `publish_hz`, `sim_steps_per_tick`
- simulator bridge: ROS2 message를 MuJoCo actuator target으로 변환

## Install Pixi

Homebrew가 있다면:

```bash
brew install pixi
```

설치 확인:

```bash
pixi --version
```

## Create The Environment

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi install
```

RoboStack/conda-forge 패키지와 PyPI의 `mujoco`가 설치됩니다. 처음 한 번은 시간이 꽤 걸릴 수 있습니다.

## Build The ROS2 Package

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi run build
```

빌드 후 현재 터미널에서 ROS2 overlay를 source합니다.

```bash
source install/setup.zsh
```

## Run The Bridge

터미널 1:

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi shell
source install/setup.zsh
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ros2 launch humanoid_lite_bridge humanoid_lite.launch.py
```

MuJoCo 시뮬레이션 화면까지 보고 싶다면 viewer 옵션을 켭니다.

```bash
mjpython -m humanoid_lite_bridge.ros_node --ros-args -p enable_viewer:=true
```

또는 Pixi task로 바로 실행합니다.

```bash
pixi run launch-viewer
```

tmux에 보이는 숫자 화면은 ROS2 topic/service 관찰용입니다. MuJoCo viewer 창은 별도의 macOS GUI 창으로 뜨며, 그 창에서 몸통과 다리/발이 있는 Humanoid-Lite 모델을 볼 수 있습니다.

터미널 2:

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi shell
source install/setup.zsh
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ros2 topic list
ros2 service list
```

## 30-Minute Learning Route

### 1. Node And Graph

```bash
ros2 node list
ros2 node info /humanoid_lite_bridge
```

확인할 것:

- 어떤 topic을 publish/subscribe하는가
- 어떤 service를 제공하는가

### 2. Joint State Feedback

```bash
ros2 topic echo /joint_states --once
```

확인할 것:

- `name`: 휴머노이드 관절 이름
- `position`: MuJoCo의 현재 관절 각도
- `velocity`: 현재 관절 속도

### 3. Torso Orientation

```bash
ros2 topic echo /torso_imu --once
```

확인할 것:

- torso quaternion이 publish되는 방식
- 실제 휴머노이드에서는 이 값이 balance controller의 핵심 입력이 됨

### 4. Preset Services

```bash
ros2 service call /squat std_srvs/srv/Trigger {}
ros2 topic echo /joint_states --once
ros2 service call /stand std_srvs/srv/Trigger {}
ros2 service call /step_left std_srvs/srv/Trigger {}
ros2 service call /step_right std_srvs/srv/Trigger {}
ros2 service call /reset std_srvs/srv/Trigger {}
```

확인할 것:

- service request/response 흐름
- service가 내부 MuJoCo target pose를 바꾸는 방식

### 5. Direct Joint Command

`/joint_targets`는 `Float64MultiArray`이며 순서는 아래와 같습니다.

```text
left_hip_pitch
left_knee
left_ankle_pitch
right_hip_pitch
right_knee
right_ankle_pitch
left_shoulder_pitch
right_shoulder_pitch
```

예시:

```bash
ros2 topic pub --once /joint_targets std_msgs/msg/Float64MultiArray \
"{data: [-0.2, 0.4, -0.2, -0.2, 0.4, -0.2, 0.1, 0.1]}"
```

확인할 것:

- topic publish가 service보다 더 streaming control에 가까움
- 실제 humanoid controller는 보통 joint target 또는 torque command를 계속 publish함

### 6. Launch Parameters

```bash
ros2 launch humanoid_lite_bridge humanoid_lite.launch.py publish_hz:=20.0 sim_steps_per_tick:=25
```

확인할 것:

- ROS publish rate와 physics step의 차이
- simulation time과 ROS wall time의 관계

viewer를 같이 켜는 예:

```bash
mjpython -m humanoid_lite_bridge.ros_node --ros-args -p enable_viewer:=true -p publish_hz:=30.0
```

## Files

```text
src/humanoid_lite_bridge/
  humanoid_lite_bridge/
    bridge_core.py      # ROS2와 독립적인 command mapping
    mujoco_runner.py    # MuJoCo model loading and stepping
    ros_node.py         # ROS2 topic/service bridge
  launch/
    humanoid_lite.launch.py
  models/
    humanoid_lite.xml   # MJCF humanoid-like model
  test/
    test_bridge_core.py
```

## Why Humanoid-Lite?

풀 휴머노이드 보행은 로컬 학습용 첫 예제로는 너무 큽니다. 이 모델은 몸통, 양쪽 다리, 발, 간단한 팔만 갖고 있어서 다음 개념을 작게 익힐 수 있습니다.

이 예제의 torso는 기본적으로 world에 고정되어 있습니다. 실제 휴머노이드처럼 floating base를 두면 균형 controller가 없을 때 바로 넘어져서, ROS2 command가 MuJoCo joint target으로 들어가는 장면을 보기 어렵기 때문입니다.

- articulated humanoid-style joint chain
- hip/knee/ankle command
- torso orientation feedback
- pose preset과 streaming joint target의 차이
- 넘어짐과 reset loop

나중에 확장할 때는 이 bridge 구조를 유지한 채 MJCF를 실제 humanoid 모델로 교체하거나, `ros2_control` 계층을 추가하면 됩니다.
