#!/bin/bash
# A2RL Docker コンテナ起動スクリプト

set -e

# ROS2環境の設定
source /opt/ros/humble/setup.bash
source /workspace/isaac_ros_ws/install/setup.bash

# 環境変数の設定
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-0}
export ROS_LOCALHOST_ONLY=${ROS_LOCALHOST_ONLY:-0}

# ログ出力
echo "=========================================="
echo "A2RL ドローンレースシステム起動中..."
echo "ROS_DOMAIN_ID: $ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY: $ROS_LOCALHOST_ONLY"
echo "=========================================="

# 引数が指定されている場合は実行
if [ $# -gt 0 ]; then
    echo "コマンド実行: $@"
    exec "$@"
else
    echo "インタラクティブモードで起動"
    exec bash
fi






