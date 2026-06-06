# ROS2 + MuJoCo Humanoid-Lite 입문 교과서

이 문서는 `/Users/minhyuk/workspace/ros2-quickstart` 프로젝트를 기준으로 ROS2와 MuJoCo를 처음부터 이해하기 위한 3시간 학습 가이드입니다.

대상 독자는 Python과 딥러닝 프로그래밍에는 익숙하지만, 로봇 소프트웨어, ROS2, 물리 시뮬레이터 경험은 거의 없다고 가정합니다. 그래서 가능한 한 비유를 많이 씁니다.

## 0. 학습 목표와 전체 시간표

이 문서를 끝까지 공부하면 다음을 설명하고 실행할 수 있어야 합니다.

- ROS2에서 node, topic, service, parameter, launch가 각각 무엇인지 설명할 수 있다.
- MuJoCo가 로봇의 물리 상태를 어떻게 계산하는지 큰 그림을 이해한다.
- `ros2-quickstart` 코드 트리에서 어느 파일이 어떤 책임을 갖는지 말할 수 있다.
- `pixi`, `colcon`, `source install/setup.zsh`, `ros2 ...` 명령의 역할을 구분할 수 있다.
- tmux를 이용해 여러 ROS2 터미널을 동시에 관리할 수 있다.
- `/squat`, `/stand`, `/joint_targets` 같은 명령이 MuJoCo 관절 목표값으로 전달되는 흐름을 추적할 수 있다.

추천 시간표:

| 시간 | 목표 | 읽을 장 |
| --- | --- | --- |
| 0:00-0:25 | ROS2와 MuJoCo의 큰 그림 잡기 | 1장, 2장 |
| 0:25-0:55 | 이 프로젝트를 실행하며 ROS2 graph 보기 | 3장, 4장 |
| 0:55-1:35 | 코드 트리와 각 파일의 책임 이해 | 5장 |
| 1:35-2:10 | 빌드, 실행, topic, service 실습 | 6장, 7장 |
| 2:10-2:35 | tmux로 여러 터미널 운영하기 | 8장 |
| 2:35-3:00 | 디버깅 감각과 다음 확장 방향 | 9장, 10장 |

## 1. 한 문장으로 보는 전체 시스템

이 프로젝트는 ROS2 명령을 받아 MuJoCo 시뮬레이터의 휴머노이드 관절 target으로 바꾸고, MuJoCo가 계산한 관절 상태를 다시 ROS2 topic으로 내보내는 작은 bridge입니다.

비유하면:

- MuJoCo는 로봇 인형이 놓인 물리 실험실입니다.
- ROS2는 실험실 밖에서 연구원들이 주고받는 무전 통신망입니다.
- bridge node는 무전으로 온 명령을 실험실 안의 모터 명령으로 번역하는 통역사입니다.
- `/joint_states`는 실험실 안 로봇 상태를 밖으로 생중계하는 센서 방송입니다.
- `/squat`, `/stand`는 "정해진 자세로 바꿔줘"라고 요청하는 버튼입니다.

```mermaid
flowchart LR
    User["사용자 터미널"] -->|ros2 service call /squat| ROS["ROS2 통신망"]
    User -->|ros2 topic pub /joint_targets| ROS
    ROS --> Bridge["humanoid_lite_bridge node"]
    Bridge -->|관절 target vector| Mujoco["MuJoCo physics"]
    Mujoco -->|qpos, qvel, torso quaternion| Bridge
    Bridge -->|/joint_states| ROS
    Bridge -->|/torso_imu| ROS
    ROS --> User
    Mujoco --> Viewer["MuJoCo viewer 창"]
```

## 2. ROS2를 Python 개발자 눈높이로 이해하기

ROS2는 로봇용 분산 런타임입니다. 딥러닝 프로젝트에서 여러 Python script가 데이터셋, 모델, 로그, API를 주고받듯이, 로봇 프로젝트에서는 여러 process가 센서, 제어 명령, 상태, 계획 결과를 주고받습니다. ROS2는 그 process들이 서로 찾고, 메시지를 주고받고, 실행 순서를 관리하게 해주는 공통 언어입니다.

### 2.1 Node

node는 ROS2에서 하나의 실행 단위입니다. Python으로 치면 `python train.py`, `python server.py`, `python worker.py`처럼 독립 process 하나라고 생각하면 됩니다.

이 프로젝트의 node:

```text
/humanoid_lite_bridge
```

이 node는 다음 일을 합니다.

- MuJoCo simulation을 step합니다.
- `/joint_states` topic을 publish합니다.
- `/torso_imu` topic을 publish합니다.
- `/joint_targets` topic을 subscribe합니다.
- `/stand`, `/squat`, `/step_left`, `/step_right`, `/reset` service를 제공합니다.

### 2.2 Topic

topic은 계속 흘러가는 방송 채널입니다.

딥러닝 비유:

- TensorBoard scalar stream처럼 계속 값이 쌓인다.
- Kafka topic처럼 producer와 consumer가 느슨하게 연결된다.
- `print(loss)`를 네트워크 방송으로 바꾼 느낌이다.

이 프로젝트의 topic:

| Topic | 방향 | 타입 | 뜻 |
| --- | --- | --- | --- |
| `/joint_states` | bridge가 publish | `sensor_msgs/msg/JointState` | 현재 관절 각도와 속도 |
| `/torso_imu` | bridge가 publish | `sensor_msgs/msg/Imu` | torso orientation |
| `/joint_targets` | bridge가 subscribe | `std_msgs/msg/Float64MultiArray` | 사용자가 직접 넣는 관절 목표값 |

### 2.3 Service

service는 요청과 응답이 있는 함수 호출입니다.

딥러닝 비유:

- REST API의 `POST /reset` 같은 느낌입니다.
- "한 번만 실행하고 결과를 알려줘"에 가깝습니다.
- topic이 streaming이라면 service는 RPC입니다.

이 프로젝트의 service:

| Service | 타입 | 뜻 |
| --- | --- | --- |
| `/stand` | `std_srvs/srv/Trigger` | 관절 target을 stand preset으로 설정 |
| `/squat` | `std_srvs/srv/Trigger` | 관절 target을 squat preset으로 설정 |
| `/step_left` | `std_srvs/srv/Trigger` | 왼발 stepping pose |
| `/step_right` | `std_srvs/srv/Trigger` | 오른발 stepping pose |
| `/reset` | `std_srvs/srv/Trigger` | MuJoCo state reset 후 stand |

### 2.4 Parameter

parameter는 node 실행 중 사용할 설정값입니다. Python 함수의 keyword argument나 config YAML과 비슷합니다.

이 프로젝트의 parameter:

| Parameter | 기본값 | 뜻 |
| --- | --- | --- |
| `model_path` | `humanoid_lite.xml` | 로드할 MJCF 모델 |
| `sim_steps_per_tick` | `10` | ROS timer 한 번마다 MuJoCo physics step을 몇 번 돌릴지 |
| `publish_hz` | `50.0` | ROS topic publish 주기 |
| `enable_viewer` | `false` | MuJoCo viewer 창을 열지 여부 |

### 2.5 Launch

launch는 여러 node를 한 번에 실행하기 위한 실행 레시피입니다. 지금 예제는 node가 하나뿐이라 간단하지만, 실제 로봇에서는 camera node, lidar node, localization node, controller node, simulator node가 한꺼번에 뜹니다.

비유하면 `docker compose up` 또는 `make run-dev`와 비슷합니다.

## 3. MuJoCo를 처음 보는 사람을 위한 큰 그림

MuJoCo는 물리 엔진입니다. 즉, "지금 로봇의 관절에 이런 target을 주면 다음 순간 로봇이 어떻게 움직일까?"를 계산합니다.

딥러닝에서 optimizer가 parameter를 업데이트하듯이, MuJoCo는 매 timestep마다 물리 상태를 업데이트합니다.

```text
현재 위치 qpos
현재 속도 qvel
제어 입력 ctrl
중력, 관성, 접촉, joint limit
        |
        v
다음 위치 qpos
다음 속도 qvel
```

### 3.1 MJCF

MJCF는 MuJoCo XML model format입니다. 이 프로젝트에서는 다음 파일입니다.

```text
src/humanoid_lite_bridge/models/humanoid_lite.xml
```

이 파일은 다음을 정의합니다.

- body: torso, head, upper leg, lower leg, foot, arm
- joint: hip, knee, ankle, shoulder
- geom: capsule, box, sphere 같은 시각적/충돌 geometry
- actuator: 각 joint를 움직이는 position actuator

### 3.2 왜 torso를 고정했나

이 예제의 torso는 world에 고정되어 있습니다.

실제 휴머노이드는 floating base입니다. 즉 몸통이 공중에 떠 있는 하나의 rigid body이고, 발 접촉과 균형 제어로 넘어지지 않아야 합니다. 그런데 균형 controller 없이 floating base를 쓰면 로봇은 바로 쓰러집니다. 그러면 ROS2 명령이 관절 target으로 들어가는 장면을 보기 어렵습니다.

그래서 이 예제는 첫 학습용으로 torso를 고정했습니다. 비유하면 자전거 타는 법을 배우기 전에 자전거를 정비대에 고정해 놓고 페달과 기어가 어떻게 움직이는지 보는 단계입니다.

```mermaid
flowchart TD
    A["실제 휴머노이드"] --> B["floating base"]
    B --> C["균형 controller 필요"]
    C --> D["초보 학습에는 복잡"]
    E["이 예제"] --> F["torso 고정"]
    F --> G["관절 명령 변화가 잘 보임"]
    G --> H["ROS2 topic/service 학습에 집중"]
```

## 4. 현재 프로젝트의 실행 흐름

실행 흐름은 다음과 같습니다.

```mermaid
sequenceDiagram
    participant Terminal as Terminal
    participant ROS as ROS2 CLI
    participant Node as humanoid_lite_bridge
    participant Core as bridge_core.py
    participant Sim as mujoco_runner.py
    participant XML as humanoid_lite.xml

    Terminal->>ROS: ros2 service call /squat
    ROS->>Node: Trigger request
    Node->>Core: targets_from_preset("squat")
    Core-->>Node: joint target dict
    Node->>Sim: set_preset("squat")
    Sim->>XML: actuator order 확인
    Sim->>Sim: data.ctrl 업데이트
    Sim->>Sim: mj_step 반복
    Sim-->>Node: HumanoidSnapshot
    Node->>ROS: publish /joint_states
    ROS-->>Terminal: echo로 확인
```

핵심은 "ROS2 명령이 직접 MuJoCo를 만지지 않는다"는 점입니다. 중간에 bridge node가 있습니다.

## 5. 코드 트리 해설

학습할 때는 `.pixi`, `build`, `install`, `log`를 처음부터 다 보려고 하지 않는 것이 좋습니다. 먼저 `src`와 `pixi.toml`만 봅니다.

```text
ros2-quickstart/
  pixi.toml
  pixi.lock
  README.md
  docs/
    ros2_mujoco_humanoid_lite_textbook.md
  src/
    humanoid_lite_bridge/
      package.xml
      setup.py
      setup.cfg
      resource/
        humanoid_lite_bridge
      launch/
        humanoid_lite.launch.py
      models/
        humanoid_lite.xml
      humanoid_lite_bridge/
        __init__.py
        bridge_core.py
        mujoco_runner.py
        ros_node.py
      test/
        test_bridge_core.py
  build/
  install/
  log/
```

### 5.1 `pixi.toml`

`pixi.toml`은 환경 정의서입니다. Python 프로젝트의 `pyproject.toml`, Conda의 `environment.yml`, Node.js의 `package.json` 역할을 섞어 놓은 파일이라고 보면 됩니다.

중요한 부분:

```toml
channels = ["conda-forge", "robostack-jazzy"]
platforms = ["osx-arm64"]
```

Apple Silicon Mac에서 RoboStack의 ROS2 Jazzy 패키지를 쓰겠다는 뜻입니다.

```toml
[pypi-dependencies]
mujoco = ">=3.2.0"
```

MuJoCo Python package는 PyPI에서 설치합니다.

```toml
[tasks]
test-core = "..."
build = "..."
launch-viewer = "..."
```

자주 쓰는 명령을 짧은 이름으로 묶어 둔 것입니다.

실습:

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi run test-core
pixi run build
```

### 5.2 `package.xml`

ROS2 package metadata입니다. 이 package 이름, 의존성, build type을 알려줍니다.

중요한 부분:

```xml
<name>humanoid_lite_bridge</name>
<depend>rclpy</depend>
<depend>sensor_msgs</depend>
<depend>std_msgs</depend>
<depend>std_srvs</depend>
<build_type>ament_python</build_type>
```

해석:

- 이 package 이름은 `humanoid_lite_bridge`다.
- Python ROS2 client library인 `rclpy`가 필요하다.
- `JointState`, `Imu`, `Float64MultiArray`, `Trigger` 같은 message/service 타입이 필요하다.
- Python package 방식으로 빌드한다.

### 5.3 `setup.py`

Python package 설치 규칙입니다. ROS2의 `colcon build`가 이 파일을 보고 executable과 data file을 install합니다.

중요한 부분:

```python
entry_points={
    "console_scripts": [
        "humanoid_lite_bridge = humanoid_lite_bridge.ros_node:main",
    ],
}
```

이 뜻은 다음과 같습니다.

```bash
ros2 run humanoid_lite_bridge humanoid_lite_bridge
```

라고 입력하면 내부적으로:

```python
humanoid_lite_bridge.ros_node.main()
```

이 실행됩니다.

### 5.4 `models/humanoid_lite.xml`

MuJoCo 모델 파일입니다.

읽는 법:

- `<worldbody>` 안에 실제 body들이 있습니다.
- `<body name="torso">`가 몸통입니다.
- `<joint name="left_knee">` 같은 항목이 관절입니다.
- `<actuator>` 아래가 제어 가능한 모터 목록입니다.

관절 이름과 actuator 순서는 `bridge_core.py`의 `JOINT_NAMES`와 맞아야 합니다.

### 5.5 `bridge_core.py`

ROS2도 MuJoCo도 import하지 않는 순수 Python core입니다.

책임:

- 관절 이름 순서를 정의한다.
- `stand`, `squat`, `step_left`, `step_right` preset을 정의한다.
- 사용자가 넣은 target을 안전 범위 안으로 clamp한다.
- MuJoCo actuator 순서에 맞는 list로 변환한다.

왜 이 파일을 따로 뺐을까요?

테스트하기 쉽기 때문입니다. ROS2와 MuJoCo는 설치와 실행이 무겁습니다. 반면 command mapping은 순수 Python logic입니다. 딥러닝 코드에서도 dataset parsing, tensor shape 변환, metric 계산을 따로 빼면 테스트가 쉬워지는 것과 같습니다.

### 5.6 `mujoco_runner.py`

MuJoCo와 직접 대화하는 파일입니다.

주요 class:

```python
class MujocoHumanoidRunner:
```

책임:

- MJCF XML을 로드한다.
- `MjModel`, `MjData`를 만든다.
- `data.ctrl`에 actuator target을 넣는다.
- `mj_step`으로 물리를 진행한다.
- 현재 joint position, velocity, torso quaternion을 snapshot으로 뽑는다.
- viewer 옵션이 켜져 있으면 MuJoCo viewer와 sync한다.

핵심 흐름:

```python
self._model = mujoco.MjModel.from_xml_path(...)
self._data = mujoco.MjData(self._model)
self._data.ctrl[:] = target_vector
mujoco.mj_step(self._model, self._data)
```

비유하면:

- `MjModel`은 모델 구조, 즉 neural network architecture입니다.
- `MjData`는 현재 runtime state, 즉 activations와 optimizer state 같은 것입니다.
- `ctrl`은 외부에서 넣는 action입니다.

### 5.7 `ros_node.py`

ROS2 node 본체입니다.

책임:

- ROS2 parameter를 선언한다.
- publisher를 만든다.
- subscriber를 만든다.
- service server를 만든다.
- timer callback에서 MuJoCo를 step하고 상태를 publish한다.

중요한 코드 흐름:

```python
self._joint_pub = self.create_publisher(JointState, "joint_states", 10)
self._imu_pub = self.create_publisher(Imu, "torso_imu", 10)
self.create_subscription(Float64MultiArray, "joint_targets", self._on_joint_targets, 10)
self.create_service(Trigger, "squat", self._preset_handler("squat"))
self.create_timer(period, self._tick)
```

`_tick()`은 심장박동 같은 함수입니다. 일정 주기마다 호출되어 MuJoCo를 진행시키고 상태를 방송합니다.

### 5.8 `launch/humanoid_lite.launch.py`

ROS2 launch 파일입니다.

지금은 node 하나만 띄우지만, parameter를 launch argument로 받을 수 있게 되어 있습니다.

예:

```bash
ros2 launch humanoid_lite_bridge humanoid_lite.launch.py publish_hz:=20.0
```

### 5.9 `test/test_bridge_core.py`

순수 Python unittest입니다.

테스트하는 것:

- 관절 이름 순서가 안정적인가
- `stand` preset은 모두 0인가
- `squat` preset은 양쪽 다리를 대칭으로 굽히는가
- 모르는 preset과 joint를 거부하는가
- target clamp가 동작하는가
- MuJoCo actuator vector 순서가 맞는가

실습:

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi run test-core
```

## 6. 빌드와 실행을 정확히 이해하기

ROS2 Python package는 그냥 `python file.py`만으로 끝나지 않습니다. ROS2 graph에서 package와 executable을 찾으려면 build와 setup source 과정이 필요합니다.

### 6.1 `pixi install`

환경을 설치합니다.

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi install
```

비유:

- `pip install -r requirements.txt`
- `conda env create`
- 프로젝트별 가상환경 생성

### 6.2 `pixi shell`

환경 안으로 들어갑니다.

```bash
pixi shell
```

프롬프트가 다음처럼 보이면 Pixi 환경 안입니다.

```text
(ros2-mujoco-humanoid-lite) ...
```

### 6.3 `colcon build`

ROS2 workspace를 빌드합니다.

```bash
pixi run build
```

내부적으로는:

```bash
colcon build --symlink-install
```

`--symlink-install`은 Python 코드를 수정했을 때 install 폴더가 source 파일을 symlink로 보게 해서 개발을 편하게 해줍니다.

빌드 후 생기는 폴더:

| 폴더 | 뜻 |
| --- | --- |
| `build/` | 빌드 중간 산출물 |
| `install/` | ROS2가 찾는 실행 가능 package 설치 위치 |
| `log/` | colcon build 로그 |

### 6.4 `source install/setup.zsh`

현재 shell에 "방금 빌드한 package를 ROS2가 찾을 수 있게 해줘"라고 알려주는 명령입니다.

비유:

- Python의 `PYTHONPATH`를 설정하는 것
- shell에서 PATH를 추가하는 것
- notebook에서 `%env`로 환경 변수를 잡는 것

빌드 후 새 터미널을 열 때마다 필요합니다.

```bash
source install/setup.zsh
```

### 6.5 `RMW_IMPLEMENTATION`

```bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
```

ROS2 아래에는 DDS라는 통신 계층이 있습니다. RMW는 ROS2가 어떤 DDS backend를 쓸지 고르는 인터페이스입니다.

비유:

- HTTP client에서 `requests`를 쓸지 `httpx`를 쓸지 고르는 느낌
- DB 드라이버에서 PostgreSQL driver를 고르는 느낌

이 프로젝트에서는 macOS에서 로그가 덜 시끄러운 CycloneDDS를 사용합니다.

## 7. 실습: 직접 실행하며 이해하기

### 7.1 터미널 1에서 viewer bridge 실행

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi run launch-viewer
```

macOS에서는 MuJoCo viewer를 열 때 `mjpython`이 필요합니다. `pixi run launch-viewer`는 그 차이를 숨겨 놓은 편의 명령입니다.

### 7.2 터미널 2에서 ROS2 환경 준비

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi shell
source install/setup.zsh
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
```

### 7.3 graph 확인

```bash
ros2 node list
ros2 topic list
ros2 service list
```

기대하는 node:

```text
/humanoid_lite_bridge
```

기대하는 topic:

```text
/joint_states
/joint_targets
/parameter_events
/rosout
/torso_imu
```

기대하는 service:

```text
/stand
/squat
/step_left
/step_right
/reset
```

### 7.4 상태 보기

```bash
ros2 topic echo /joint_states --once
```

관찰할 값:

- `name`: 관절 이름
- `position`: 현재 관절 각도
- `velocity`: 현재 관절 속도

### 7.5 preset service 호출

```bash
ros2 service call /stand std_srvs/srv/Trigger {}
ros2 service call /squat std_srvs/srv/Trigger {}
ros2 service call /step_left std_srvs/srv/Trigger {}
ros2 service call /step_right std_srvs/srv/Trigger {}
ros2 service call /reset std_srvs/srv/Trigger {}
```

`/squat`을 호출하면 MuJoCo viewer에서 무릎이 굽혀지는 것을 볼 수 있습니다.

### 7.6 직접 관절 target 보내기

`/joint_targets`는 8개 숫자 배열입니다. 순서는 중요합니다.

```text
0 left_hip_pitch
1 left_knee
2 left_ankle_pitch
3 right_hip_pitch
4 right_knee
5 right_ankle_pitch
6 left_shoulder_pitch
7 right_shoulder_pitch
```

명령:

```bash
ros2 topic pub --once /joint_targets std_msgs/msg/Float64MultiArray \
"{data: [-0.6, 1.0, -0.5, 0.4, 0.2, -0.2, -0.8, 0.8]}"
```

이건 service보다 controller에 더 가까운 방식입니다. 실제 로봇에서는 controller가 매 순간 joint target이나 torque command를 계속 publish합니다.

### 7.7 publish rate 바꾸기

viewer 없이 launch:

```bash
ros2 launch humanoid_lite_bridge humanoid_lite.launch.py publish_hz:=20.0 sim_steps_per_tick:=25
```

viewer와 함께 실행하려면:

```bash
mjpython -m humanoid_lite_bridge.ros_node --ros-args \
  -p enable_viewer:=true \
  -p publish_hz:=30.0 \
  -p sim_steps_per_tick:=10
```

## 8. tmux 사용법과 로봇 엔지니어식 터미널 운영

ROS2는 여러 process를 동시에 보는 일이 많습니다. 그래서 로봇 엔지니어들은 tmux를 자주 씁니다.

비유하면 tmux는 터미널 안의 모니터 분할기입니다. IDE에서 터미널을 여러 개 띄우는 것과 비슷하지만, 원격 SSH 환경에서도 안정적으로 유지됩니다.

### 8.1 설치 확인

```bash
tmux -V
```

설치가 안 되어 있다면:

```bash
brew install tmux
```

### 8.2 새 세션 만들기

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
tmux new-session -s ros2-humanoid
```

### 8.3 pane 나누기

tmux 안에서:

```text
Ctrl-b  %
```

좌우 분할입니다.

```text
Ctrl-b  "
```

상하 분할입니다.

### 8.4 pane 이동

방향키가 안 먹는 환경이 있을 수 있습니다. 가장 확실한 방법은:

```text
Ctrl-b  o
```

다음 pane으로 이동합니다.

pane 번호 보기:

```text
Ctrl-b  q
```

숫자가 보일 때 숫자를 누르면 해당 pane으로 이동합니다.

마우스로 pane 클릭을 쓰려면:

```bash
tmux set-option -g mouse on
```

### 8.5 세션에서 빠져나오기

프로세스를 끄지 않고 tmux 화면에서만 빠져나오기:

```text
Ctrl-b  d
```

다시 붙기:

```bash
tmux attach -t ros2-humanoid
```

### 8.6 세션 종료

세션 전체 종료:

```bash
tmux kill-session -t ros2-humanoid
```

### 8.7 추천 tmux 레이아웃

```mermaid
flowchart TB
    subgraph T["tmux session: ros2-humanoid"]
        A["Pane 1: bridge + MuJoCo viewer\npixi run launch-viewer"]
        B["Pane 2: joint state 관찰\nros2 topic echo /joint_states"]
        C["Pane 3: topic/service 목록\nros2 topic list\nros2 service list"]
        D["Pane 4: 명령 입력\nros2 service call /squat ..."]
    end
```

직접 만들어 보는 명령 예:

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
tmux new-session -d -s ros2-humanoid -n ros2
tmux split-window -h -t ros2-humanoid:0
tmux split-window -v -t ros2-humanoid:0.0
tmux split-window -v -t ros2-humanoid:0.1
tmux set-option -g mouse on
tmux attach -t ros2-humanoid
```

각 pane에서 필요한 명령을 직접 실행합니다.

bridge pane:

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi run launch-viewer
```

command pane:

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi shell
source install/setup.zsh
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ros2 service call /squat std_srvs/srv/Trigger {}
```

## 9. 자주 만나는 문제와 디버깅법

### 9.1 `ros2: command not found`

Pixi 환경에 들어가지 않았을 가능성이 큽니다.

```bash
cd /Users/minhyuk/workspace/ros2-quickstart
pixi shell
```

### 9.2 package를 못 찾음

`source install/setup.zsh`를 안 했을 가능성이 큽니다.

```bash
source install/setup.zsh
ros2 pkg executables humanoid_lite_bridge
```

### 9.3 service가 안 보임

bridge node가 실행 중인지 확인합니다.

```bash
ros2 node list
ros2 service list
```

bridge 실행:

```bash
pixi run launch-viewer
```

### 9.4 MuJoCo viewer가 안 뜸

macOS에서는 일반 Python이 아니라 `mjpython`으로 viewer를 띄워야 합니다.

권장:

```bash
pixi run launch-viewer
```

또는 모델만 보기:

```bash
pixi run mjpython -m mujoco.viewer --mjcf=src/humanoid_lite_bridge/models/humanoid_lite.xml
```

### 9.5 자세가 바뀌지 않는 것처럼 보임

확인 순서:

```bash
ros2 service call /squat std_srvs/srv/Trigger {}
ros2 topic echo /joint_states --once
```

`left_knee`, `right_knee` 값이 0.6 이상이면 명령은 들어간 것입니다. viewer에서 확대하거나 카메라를 돌려 봅니다.

### 9.6 `/Users/minhyuk/.zprofile` brew 경고

현재 터미널 시작 시 다음 경고가 나올 수 있습니다.

```text
/Users/minhyuk/.zprofile:12: no such file or directory: /usr/local/bin/brew
```

Apple Silicon Homebrew는 보통 `/opt/homebrew/bin/brew`에 있습니다. 이 경고는 ROS2/MuJoCo 실행에는 직접 영향이 없지만, 나중에 `.zprofile`에서 `/usr/local/bin/brew` 참조를 정리하면 깔끔합니다.

## 10. 이 예제가 실제 휴머노이드로 확장되는 방향

현재 예제는 학습용입니다. 실제 휴머노이드 시뮬레이션과는 다음 차이가 있습니다.

| 현재 예제 | 실제 휴머노이드 |
| --- | --- |
| torso 고정 | floating base |
| position target 중심 | torque control, whole-body control |
| preset 자세 | gait planner, MPC, RL policy |
| 간단한 joint chain | 복잡한 URDF/MJCF, collision, actuator model |
| ROS2 직접 bridge | `ros2_control`, controller manager |

확장 순서 추천:

1. 현재 bridge 구조를 완전히 이해한다.
2. `/joint_targets`를 주기적으로 publish하는 작은 Python controller node를 만든다.
3. torso 고정을 해제하고 falling behavior를 관찰한다.
4. IMU orientation을 읽어 간단한 balance correction을 넣는다.
5. `ros2_control` 개념을 공부한다.
6. 실제 휴머노이드 MJCF나 URDF 모델로 바꾼다.
7. RL policy 또는 MPC controller를 ROS2 node로 연결한다.

## 11. 3시간 학습 체크리스트

1시간 차:

- [ ] `pixi run test-core`가 무엇을 검증하는지 설명할 수 있다.
- [ ] `pixi run build` 후 `install/`이 왜 생기는지 설명할 수 있다.
- [ ] `source install/setup.zsh`의 역할을 말할 수 있다.
- [ ] node, topic, service의 차이를 말할 수 있다.

2시간 차:

- [ ] `/joint_states`를 echo해서 position 값을 읽을 수 있다.
- [ ] `/squat` service가 `bridge_core.py`의 preset으로 연결되는 흐름을 설명할 수 있다.
- [ ] `mujoco_runner.py`가 `data.ctrl`과 `mj_step`을 사용한다는 것을 설명할 수 있다.
- [ ] `ros_node.py`에서 publisher, subscriber, service, timer 위치를 찾을 수 있다.

3시간 차:

- [ ] tmux에서 bridge, echo, command pane을 나누어 쓸 수 있다.
- [ ] `/joint_targets`로 직접 8개 관절 target을 publish할 수 있다.
- [ ] viewer가 안 뜰 때 `mjpython`이 필요한 이유를 기억한다.
- [ ] 현재 모델이 왜 torso 고정인지, floating base가 왜 더 어려운지 설명할 수 있다.

## 12. 한 장 요약

이 프로젝트를 가장 짧게 요약하면:

```text
터미널 명령
  -> ROS2 topic/service
  -> ros_node.py
  -> bridge_core.py에서 target 해석
  -> mujoco_runner.py에서 data.ctrl 설정
  -> MuJoCo physics step
  -> /joint_states, /torso_imu publish
  -> 터미널과 viewer에서 관찰
```

딥러닝식으로 비유하면:

- MJCF는 model architecture입니다.
- MjData는 runtime tensor state입니다.
- `data.ctrl`은 action tensor입니다.
- `mj_step`은 forward step입니다.
- ROS2 topic은 streaming dataloader 또는 logging bus입니다.
- ROS2 service는 RPC endpoint입니다.
- launch는 실행 recipe입니다.
- tmux는 실험 dashboard입니다.

이제 목표는 코드를 외우는 것이 아니라, "어떤 process가 어떤 메시지를 누구에게 보내는가"를 머릿속에 그리는 것입니다. ROS2 학습은 그 그림이 선명해지는 과정입니다.
