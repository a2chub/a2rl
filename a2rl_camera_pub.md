# A2RL カメラシステム実装ガイド

## 概要
A2RLプロジェクトのStep 1「カメラからの入力をROS2トピックとして配信する」の実装手順をまとめたガイドです。IMX219モノクロカメラをJetson環境で動作させ、ROS2トピックとして配信するまでの全工程を説明します。

## 前提条件
- **OS**: Ubuntu 20.04 + Jetpack 6.x
- **ハードウェア**: Jetson Orin Nano 8GB
- **カメラ**: IMX219 CSIモノクロカメラ
- **ROS**: ROS2 Humble
- **実行環境**: ホスト上（Docker内ではない）

## システム仕様
- **解像度**: 1280×720（固定）
- **フレームレート**: 60fps
- **エンコーディング**: mono8（モノクロ8bit）
- **トピック名**: `/camera/image_raw`
- **メッセージ型**: `sensor_msgs/msg/Image`

## 実装手順

### 1. ワークスペースの確認
```bash
# 現在のディレクトリ構造を確認
ls -la ~/a2rl/
ls -la ~/repo/isaac_ros_ws/
```

**重要**: 複数のワークスペースが存在する場合があります：
- `~/a2rl/camera_ws/` - カメラ専用ワークスペース
- `~/repo/isaac_ros_ws/` - Isaac ROSワークスペース

### 2. パッケージのビルド
```bash
# Isaac ROSワークスペースでビルド
cd ~/repo/isaac_ros_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select imx219_mono_publisher
```

**よくあるエラー**:
- `colcon: command not found` → ROS2が正しくインストールされていない
- `Package not found` → パッケージ名が間違っている、またはビルドされていない

### 3. 環境設定の確認
```bash
# ROS2環境の設定
source /opt/ros/humble/setup.bash
source ~/repo/isaac_ros_ws/install/setup.bash

# 設定が正しいか確認
echo $ROS_DISTRO  # humble と表示されるはず
```

### 4. カメラノードの実行

#### 4.1 基本実行（デフォルト設定）
```bash
python3 ~/repo/isaac_ros_ws/install/imx219_mono_publisher/lib/imx219_mono_publisher/camera_node.py
```

#### 4.2 パラメータ指定実行（推奨）
```bash
python3 ~/repo/isaac_ros_ws/install/imx219_mono_publisher/lib/imx219_mono_publisher/camera_node.py --ros-args -p topic:=/camera/image_raw
```

**重要なパラメータ**:
- `topic`: トピック名（デフォルト: `camera/image_raw`）
- `sensor_id`: カメラセンサーID（デフォルト: 0）
- `fps`: フレームレート（デフォルト: 30、最大60）

### 5. 動作確認

#### 5.1 トピック一覧の確認
```bash
# 別のターミナルで実行
source /opt/ros/humble/setup.bash
source ~/repo/isaac_ros_ws/install/setup.bash
ros2 topic list
```

**期待される出力**:
```
/camera/image_raw
/parameter_events
/rosout
```

#### 5.2 トピック情報の確認
```bash
ros2 topic info /camera/image_raw
```

**期待される出力**:
```
Type: sensor_msgs/msg/Image
Publisher count: 1
Subscription count: 0
```

#### 5.3 フレームレートの確認
```bash
ros2 topic hz /camera/image_raw
```

**期待される出力**:
```
average rate: 59.999
	min: 0.016 max: 0.017 std dev: 0.000 period: 0.017
```

### 6. ログ出力の確認

正常に動作している場合、以下のようなログが表示されます：

```
[INFO] [timestamp] [imx219_mono_publisher]: GI経由でフレーム取得成功: (720, 1280)
[INFO] [timestamp] [imx219_mono_publisher]: トピック配信成功: builtin_interfaces.msg.Time(sec=..., nanosec=...)
```

**解像度についての注意**:
- ログに `(720, 1280)` と表示されるが、これは **高さ×幅** の順番
- 実際の解像度は **1280×720** で正しい

## よくある問題と解決方法

### 1. カメラが認識されない
**症状**: `OpenCV経由のパイプラインを開けませんでした` エラー

**原因**: 
- カメラが正しく接続されていない
- カメラドライバーが動作していない
- 他のプロセスがカメラを使用中

**解決方法**:
```bash
# カメラデバイスの確認
ls /dev/video*
v4l2-ctl --list-devices

# Argusデーモンの確認
systemctl is-active nvargus-daemon

# 他のプロセスを終了
pkill -f camera
```

### 2. トピックが表示されない
**症状**: `ros2 topic list` でカメラトピックが表示されない

**原因**:
- カメラノードが停止している
- ROS2環境が正しく設定されていない

**解決方法**:
```bash
# カメラノードのプロセス確認
ps aux | grep camera_node

# 環境設定の再確認
source /opt/ros/humble/setup.bash
source ~/repo/isaac_ros_ws/install/setup.bash
```

### 3. フレームレートが低い
**症状**: 60fpsではなく30fps程度で動作

**原因**:
- デフォルトのfpsパラメータが30に設定されている
- システムリソース不足

**解決方法**:
```bash
# 60fpsで実行
python3 ~/repo/isaac_ros_ws/install/imx219_mono_publisher/lib/imx219_mono_publisher/camera_node.py --ros-args -p fps:=60
```

### 4. 解像度の混乱
**症状**: ログに `(720, 1280)` と表示されて混乱

**説明**:
- これは **高さ×幅** の順番で表示されている
- 実際の解像度は **1280×720** で正しい
- GStreamerパイプラインでも `width=1280,height=720` と正しく設定されている

## 技術仕様

### GStreamerパイプライン
```
nvarguscamerasrc sensor-id=0 sensor-mode=4 ! 
video/x-raw(memory:NVMM),width=1280,height=720,framerate=60/1,format=NV12 ! 
queue max-size-buffers=1 max-size-time=0 ! 
nvvidconv ! video/x-raw,format=GRAY8 ! 
queue max-size-buffers=1 max-size-time=0 ! 
appsink name=appsink emit-signals=false drop=true max-buffers=1 sync=false
```

**パイプラインの説明**:
- `nvarguscamerasrc`: JetsonのArgusカメラインターフェース
- `sensor-mode=4`: 1280x720@60fpsモード
- `nvvidconv`: NVIDIAハードウェアアクセラレーション
- `format=GRAY8`: モノクロ8bit出力

### フォールバック機能
1. **OpenCV経由**: `cv2.VideoCapture`でGStreamerパイプラインを開く
2. **GI経由**: GObject Introspectionで直接GStreamerを制御
3. **エラーハンドリング**: 両方失敗時は適切なエラーメッセージ

## 実行例

### 完全な実行手順
```bash
# 1. 環境設定
source /opt/ros/humble/setup.bash
source ~/repo/isaac_ros_ws/install/setup.bash

# 2. カメラノード実行（バックグラウンド）
python3 ~/repo/isaac_ros_ws/install/imx219_mono_publisher/lib/imx219_mono_publisher/camera_node.py --ros-args -p topic:=/camera/image_raw &

# 3. 動作確認
sleep 3
ros2 topic list
ros2 topic info /camera/image_raw
ros2 topic hz /camera/image_raw

# 4. 停止
pkill -f camera_node
```

## 次のステップ

Step 1が完了したら、以下のステップに進みます：

1. **Step 2**: MAVROSを使ったIMU情報の配信
2. **Step 3**: PyCuVSLAMのインストールとROS2ノード化
3. **Step 4**: SLAMデータをArduPilotに送信

## 注意事項

1. **Docker環境**: カメラはDocker内では動作しないため、ホスト上で実行
2. **解像度固定**: A2RL要件により1280x720は変更不可
3. **FPS制限**: IMX219仕様により最大60FPS
4. **Jetson環境**: CSIカメラはArgus経由でアクセス
5. **GStreamer依存**: python3-gst-1.0パッケージが必要

## トラブルシューティング

### ログレベル変更
デバッグ情報を表示したい場合：
```bash
# ログレベルをDEBUGに変更
export RCUTILS_LOGGING_SEVERITY_THRESHOLD=DEBUG
```

### カメラリセット
カメラが応答しない場合：
```bash
# カメラプロセスを強制終了
sudo pkill -f nvargus
sudo pkill -f camera

# 少し待ってから再実行
sleep 2
```

### メモリ使用量確認
```bash
# GPU使用量確認
nvidia-smi

# メモリ使用量確認
free -h
```

## まとめ

このガイドに従うことで、A2RLプロジェクトのStep 1「カメラからの入力をROS2トピックとして配信する」を正常に実装できます。重要なポイントは：

1. 正しいワークスペースを使用する
2. 環境設定を確実に行う
3. 解像度の表示順序を理解する
4. エラーメッセージを正しく解釈する
5. トピック名を標準的な `/camera/image_raw` に設定する

これで、次のステップであるMAVROSを使ったIMU情報の配信に進む準備が整いました。
