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
# a2rl ディレクトリで実行
python3 camera_node.py
```

#### 4.2 パラメータ指定実行（推奨）
```bash
python3 camera_node.py --ros-args -p topic:=/camera/another_topic -p frame_id:=custom_frame
```

#### 4.3 キャリブレーションYAMLを指定して実行（CameraInfo配信）
```bash
python3 camera_node.py --ros-args \
  -p camera_name:=left \
  -p camera_info_url:=file:///home/nonsaya/a2rl/imx219_1280x720.yaml
```

**重要なパラメータ**:
- `topic`: トピック名（デフォルト: `/camera/image_raw`）
- `frame_id`: TFフレームID（デフォルト: `imx219_mono`）
- `sensor_id`: カメラセンサーID（デフォルト: 0）
- `fps`: フレームレート（デフォルト: 60、最大60）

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
ros2 topic info /camera/camera_info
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
ros2 topic hz /camera/camera_info
```

**期待される出力**:
```
average rate: 59.999
	min: 0.016 max: 0.017 std dev: 0.000 period: 0.017
```

### 6. ログ出力の確認

正常に動作している場合、起動時に以下のようなログが表示されます：

```
[INFO] [timestamp] [imx219_mono_publisher]: GIベースのGStreamerでカメラ開始
```

**ログレベルについての注意**:
- パフォーマンス向上のため、フレームごとの詳細なログ（フレーム取得成功、トピック配信成功など）は`DEBUG`レベルに変更されました。
- 詳細ログを確認したい場合は、`248行`のトラブルシューティングを参照してログレベルを変更してください。

## よくある問題と解決方法

### 1. RVIZ2で映像が表示されない
**症状**: `ros2 topic hz`ではデータが来ているが、RVIZ2で映像が黒いまま・表示されない。

**原因**: QoS (Quality of Service)設定の不一致。カメラノードは低遅延な **`Best Effort`** で配信していますが、RVIZ2のデフォルト設定が **`Reliable`** になっているためです。

**解決方法**: RVIZ2側でImage Displayの設定を開き、`Reliability Policy` を `Reliable` から **`Best Effort`** に変更してください。

### 1.1 CameraInfoが表示されない / echoできない
**ポイント**:
- 画像 `/camera/image_raw` は Best Effort 配信
- カメラ情報 `/camera/camera_info` は Reliable 配信

**確認**:
```bash
ros2 topic echo --once /camera/camera_info
ros2 topic hz /camera/camera_info
```
（Best Effort/ReliableのQoS不一致時は受信できません。echo/hz側の`--qos-reliability`を調整してください）

### 2. カメラが認識されない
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

### 3. トピックが表示されない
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

### 4. フレームレートが低い
**症状**: 60fpsではなく30fps程度で動作

**原因**:
- fpsパラメータが60以外に設定されている
- システムリソース不足

**解決方法**:
```bash
# 60fpsで実行
python3 camera_node.py --ros-args -p fps:=60
```

### 5. 解像度の混乱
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
python3 camera_node.py &

# 3. 動作確認
sleep 3
ros2 topic list
ros2 topic info /camera/image_raw
ros2 topic hz /camera/image_raw
ros2 topic echo --once /camera/camera_info

# 4. 停止
pkill -f camera_node
```

## 次のステップ

Step 1が完了したら、以下のステップに進みます：

1. **Step 2**: MAVROSを使ったIMU情報の配信
2. **Step 3**: PyCuVSLAMのインストールとROS2ノード化
3. **Step 4**: SLAMデータをArduPilotに送信

### PyCuVSLAM (Isaac ROS cuVSLAM) との連携

PyCuVSLAM/cuVSLAMノードは、特定のトピック名で画像とカメラ情報を待ち受けます。
`camera_node.py` から配信されるトピックをリマップして接続します。

```bash
# camera_node.py をリマップして起動する例
python3 camera_node.py --ros-args \
  -p camera_info_url:='file:///home/nonsaya/a2rl/imx219_1280x720.yaml' \
  --remap /camera/image_raw:=/visual_slam/image_0 \
  --remap /camera/camera_info:=/visual_slam/camera_info_0
```

## 注意事項

1. **Docker環境**: カメラはDocker内では動作しないため、ホスト上で実行
2. **解像度固定**: A2RL要件により1280x720は変更不可
3. **FPS制限**: IMX219仕様により最大60FPS
4. **Jetson環境**: CSIカメラはArgus経由でアクセス
5. **GStreamer依存**: python3-gst-1.0パッケージが必要

## 付録: キャリブレーションYAML（ROS形式）の用意
- `a2rl_calibration.md` の対話式キャリブレーション出力（JSON/XML; OpenCV形式）は、そのままではROSで読み込めません。ROS2の `camera_info_manager` が読むYAML（下記形式）に変換してください。

**重要**: `rows`, `cols` を含まない、フラットな `data` 配列形式を使用してください。

YAMLの例（値は実測で置換）
```yaml
image_width: 1280
image_height: 720
camera_name: left
camera_matrix:
  data: [fx, 0.0, cx, 0.0, fy, cy, 0.0, 0.0, 1.0]
distortion_model: plumb_bob
distortion_coefficients:
  data: [k1, k2, p1, p2, k3]
rectification_matrix:
  data: [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
projection_matrix:
  data: [fx, 0.0, cx, 0.0, 0.0, fy, cy, 0.0, 0.0, 0.0, 1.0, 0.0]
```

起動時の指定例:
```