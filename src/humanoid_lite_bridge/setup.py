from glob import glob
from pathlib import Path

from setuptools import find_packages, setup


package_name = "humanoid_lite_bridge"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
        (f"share/{package_name}/launch", glob("launch/*.launch.py")),
        (f"share/{package_name}/models", glob("models/*.xml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="minhyuk",
    maintainer_email="you@example.com",
    description="ROS2 to MuJoCo bridge for a lightweight humanoid learning simulation.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "humanoid_lite_bridge = humanoid_lite_bridge.ros_node:main",
        ],
    },
)
