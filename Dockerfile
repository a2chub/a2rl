# A2RL ドローンレースプロジェクト用 Dockerfile
# 段階的ビルドで各ステップの状態を保存

# ベースイメージ: Isaac ROS Humble
FROM nvcr.io/nvidia/isaac/ros2:humble-devel as base

# 基本環境設定
ENV DEBIAN_FRONTEND=noninteractive
ENV ROS_DISTRO=humble
ENV CUDA_VERSION=12.2

# システム更新と基本パッケージインストール
RUN apt-get update && apt-get install -y \
    python3-pip \
    python3-opencv \
    python3-gi \
    python3-gi-cairo \
    gir1.2-gstreamer-1.0 \
    gstreamer1.0-tools \
    gstreamer1.0-plugins-base \
    gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad \
    gstreamer1.0-plugins-ugly \
    v4l-utils \
    media-ctl \
    && rm -rf /var/lib/apt/lists/*

# 作業ディレクトリ設定
WORKDIR /workspace

# 基本環境の準備完了
LABEL stage="base"
LABEL description="Basic Isaac ROS environment with GStreamer support"

# ===========================================
# Step 1: カメラシステム実装
# ===========================================
FROM base as step1_camera

# ROS2パッケージ用ディレクトリ作成
RUN mkdir -p /workspace/isaac_ros_ws/src

# カメラパッケージ用の依存関係
RUN apt-get update && apt-get install -y \
    ros-humble-sensor-msgs \
    ros-humble-cv-bridge \
    ros-humble-image-transport \
    && rm -rf /var/lib/apt/lists/*

# カメラシステム実装用の準備
COPY camera_packages/ /workspace/isaac_ros_ws/src/

# カメラシステムのビルド
RUN cd /workspace/isaac_ros_ws && \
    source /opt/ros/humble/setup.bash && \
    colcon build --symlink-install

LABEL stage="step1_camera"
LABEL description="Camera system implementation (IMX219 ROS2 integration)"

# ===========================================
# Step 2: IMUシステム実装
# ===========================================
FROM step1_camera as step2_imu

# MAVROS関連パッケージのインストール
RUN apt-get update && apt-get install -y \
    ros-humble-mavros \
    ros-humble-mavros-msgs \
    ros-humble-geographic-msgs \
    ros-humble-tf2-geometry-msgs \
    && rm -rf /var/lib/apt/lists/*

# IMUシステム実装用の準備
COPY imu_packages/ /workspace/isaac_ros_ws/src/

# IMUシステムのビルド
RUN cd /workspace/isaac_ros_ws && \
    source /opt/ros/humble/setup.bash && \
    colcon build --symlink-install

LABEL stage="step2_imu"
LABEL description="IMU system implementation (MAVROS integration)"

# ===========================================
# Step 3: SLAMシステム実装
# ===========================================
FROM step2_imu as step3_slam

# PyCuVSLAM関連パッケージのインストール
RUN apt-get update && apt-get install -y \
    python3-numpy \
    python3-matplotlib \
    python3-scipy \
    && rm -rf /var/lib/apt/lists/*

# PyCuVSLAMのインストール
RUN pip3 install pycuvslam

# SLAMシステム実装用の準備
COPY slam_packages/ /workspace/isaac_ros_ws/src/

# SLAMシステムのビルド
RUN cd /workspace/isaac_ros_ws && \
    source /opt/ros/humble/setup.bash && \
    colcon build --symlink-install

LABEL stage="step3_slam"
LABEL description="SLAM system implementation (PyCuVSLAM integration)"

# ===========================================
# Step 4: 制御システム実装
# ===========================================
FROM step3_slam as step4_control

# ジョイスティック関連パッケージのインストール
RUN apt-get update && apt-get install -y \
    ros-humble-joy \
    ros-humble-joy-teleop \
    ros-humble-teleop-twist-joy \
    && rm -rf /var/lib/apt/lists/*

# 制御システム実装用の準備
COPY control_packages/ /workspace/isaac_ros_ws/src/

# 制御システムのビルド
RUN cd /workspace/isaac_ros_ws && \
    source /opt/ros/humble/setup.bash && \
    colcon build --symlink-install

LABEL stage="step4_control"
LABEL description="Control system implementation (Joystick + ArduPilot integration)"

# ===========================================
# Step 5: 経路飛行システム実装
# ===========================================
FROM step4_control as step5_pathfinding

# 経路計画関連パッケージのインストール
RUN apt-get update && apt-get install -y \
    ros-humble-nav2-bringup \
    ros-humble-nav2-common \
    ros-humble-nav2-map-server \
    && rm -rf /var/lib/apt/lists/*

# 経路飛行システム実装用の準備
COPY pathfinding_packages/ /workspace/isaac_ros_ws/src/

# 経路飛行システムのビルド
RUN cd /workspace/isaac_ros_ws && \
    source /opt/ros/humble/setup.bash && \
    colcon build --symlink-install

LABEL stage="step5_pathfinding"
LABEL description="Pathfinding system implementation (Autonomous flight)"

# ===========================================
# 最終イメージ
# ===========================================
FROM step5_pathfinding as final

# 環境変数の設定
ENV ROS_DOMAIN_ID=0
ENV ROS_LOCALHOST_ONLY=0

# 起動スクリプトの作成
COPY scripts/entrypoint.sh /workspace/entrypoint.sh
RUN chmod +x /workspace/entrypoint.sh

# エントリーポイント設定
ENTRYPOINT ["/workspace/entrypoint.sh"]
CMD ["bash"]

LABEL stage="final"
LABEL description="Complete A2RL drone racing system"
