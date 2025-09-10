# A2RL Jetson Orin NX カメラノード運用ガイド（IMX219, 1280x720@60fps）

## 概要
Jetson Orin NX (JetPack 6.x) + ROS 2 Humble で IMX219 モノクロ CSI カメラを 1280x720@60fps で配信するための手順とトラブル対策をまとめます。
配信トピックは `/camera/image_raw`（mono8）と `/camera/camera_info` です。

## 前提条件
- JetPack 6.2.x（L4T r36.4 系）
- CSI カメラ IMX219 を CAM0/CAM1 に接続（Jetson-IO で有効化）
- ROS 2 Humble が導入済み
- 本リポジトリ `a2rl` を取得済み
- キャリブ YAML: `imx219_1280x720.yaml`（リポジトリ直下に配置）

## 推奨設定（性能）
- 電源/クロック最大化: `sudo /usr/sbin/nvpmodel -m 0`、`sudo /usr/bin/jetson_clocks`
- CPU governor が `performance` になっていることを確認

## 起動方法
### 1) launch で簡単起動（推奨）
source /opt/ros/humble/setup.bash
ros2 launch launch/a2rl_camera.launch.py \
  camera_info_url:=file:///home/nonsaya-j/repo/a2rl/imx219_1280x720.yaml \
  sensor_id:=0 fps:=60

- 出力トピック:
  - `/camera/image_raw` : sensor_msgs/msg/Image (mono8)
  - `/camera/camera_info` : sensor_msgs/msg/CameraInfo

### 2) 直接起動（参考）
source /opt/ros/humble/setup.bash
python3 camera_node.py --ros-args \
  -p camera_info_url:=file:///home/nonsaya-j/repo/a2rl/imx219_1280x720.yaml \
  -p sensor_id:=0 -p fps:=60

## 停止方法（1コマンド）
グレースフル停止（SIGINT → 2秒待機 → 残存時 SIGTERM）

```bash
pkill -u "$USER" -INT -f '(ros2 launch.*a2rl_camera\.launch\.py|camera_node\.py)'; \
sleep 2; \
pgrep -u "$USER" -f '(ros2 launch.*a2rl_camera\.launch\.py|camera_node\.py)' && \
pkill -u "$USER" -TERM -f '(ros2 launch.*a2rl_camera\.launch\.py|camera_node\.py)'
```

確認（残っていないか）:

```bash
pgrep -af '(ros2 launch.*a2rl_camera\.launch\.py|camera_node\.py)'
```

## 動作確認
ros2 topic hz /camera/image_raw
ros2 topic echo --once /camera/camera_info

## 実装の要点（内部構成）
- JetPack 6 では CSI は Argus 経由が基本。OpenCV の `/dev/video*` 直叩きは非推奨。
- GStreamer パイプライン（例）:
  - nvarguscamerasrc sensor-id=<id> sensor-mode=4 ! video/x-raw(memory:NVMM),width=1280,height=720,framerate=60/1,format=NV12 ! nvvidconv ! video/x-raw,format=GRAY8 ! appsink を GI 経由で制御。
- 画像は mono8 を numpy へ取り出し、cv_bridge で Image に変換して配信。
- QoS: `/camera/image_raw` は Best Effort、`/camera/camera_info` は Reliable。

## つまずきやすいポイントと対処
1. トピックが出ない/レートが 0
   - sudo systemctl restart nvargus-daemon
   - Jetson-IO で CAM 設定や配線を再確認
   - 疎通: gst-launch-1.0 -q -e nvarguscamerasrc sensor-id=0 ! fakesink
2. RViz で映像が出ない
   - Image Display の Reliability を Best Effort に変更（QoS不一致対策）
3. FPS が 60 に届かない
   - nvpmodel -m 0 + jetson_clocks を適用
   - 他プロセス/重いノードを停止、appsink の drop=true 等の設定を確認
4. CameraInfo が取れない
   - 起動引数 camera_info_url のパス先頭が file:// であることを確認
   - echo/hz 側 QoS を Reliable に合わせる
5. GPU 使用率が 0%
   - 画像取り出しは CPU メモリで行うため CUDA SM 使用率は 0% が普通（VIC/ISP 等の専用 HW は tegrastats の GPU% とは別）

## NITROS について（必要になったら）
- 複数ノードを同一プロセスの Composable で繋ぐと、NITROS によるゼロコピーや GPU/専用 HW パスを活かしやすい。
- 例: ArgusMonoNode → Rectify（isaac_ros_image_proc）→ エンコード/推論。
- 参考: https://nvidia-isaac-ros.github.io/concepts/nitros/index.html

## 運用メモ
- 変更時はブランチを切り、小さくコミット。安定化したらタグ（例: camera-stable-YYYYMMDD）。
- キャリブ更新時は YAML を差し替えて CameraInfo を再確認。
- 高負荷処理を追加する際は CPU を計測し、必要なら NITROS 化・Composable 化を検討。
