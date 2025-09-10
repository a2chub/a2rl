# A2RL（Jetson Orin NX / IMX219 / ROS 2 Humble）

Jetson Orin NX で IMX219 モノクロ CSI カメラを 1280x720@60fps で配信する最小構成です。配信トピックは `/camera/image_raw`（mono8）と `/camera/camera_info`。

## 特徴
- IMX219 (mono8) を 1280x720@60fps で安定配信
- `/camera/image_raw` と `/camera/camera_info` をROS 2で提供
- JetPack 6.x 向け：CSIは Argus 経由（/dev/video* 直叩きは非推奨）
- 起動が簡単：`ros2 launch` で即配信

## クイックスタート（3分）
### 1) 依存
- JetPack 6.2.x（L4T r36.4）
- ROS 2 Humble

### 2) クローン
git clone git@github.com:nonsaya/a2rl.git
cd a2rl

### 3) キャリブレーションYAML
- `imx219_1280x720.yaml` を本リポジトリ直下に置く

### 4) 起動
source /opt/ros/humble/setup.bash
ros2 launch launch/a2rl_camera.launch.py \
  camera_info_url:=file://$PWD/imx219_1280x720.yaml \
  sensor_id:=0 fps:=60

### 5) 確認
ros2 topic hz /camera/image_raw
ros2 topic echo --once /camera/camera_info

## 到達目標とロードマップ
- 方針と詳細: `到達目標.md` を参照
- Step1（完了）: カメラ配信 1280x720@60fps
- Step2: MAVROS（IMU）
- Step3: PyCuVSLAM（SLAMノード化）
- Step4: SLAM→FC 連携（ホバリング）
- Step5: ジョイスティック
- Step6: 経路飛行

## ディレクトリ
- camera_node.py : カメラ配信ノード（mono8 / 60fps）
- launch/a2rl_camera.launch.py : 起動用最小launch
- imx219_1280x720.yaml : キャリブ（例）
- a2rl_NX_cameranode.md : Jetson Orin NX 運用ガイド

## FAQ
- GPU 使用率が 0% に見える → 画像取り出しは CPU メモリで行うため CUDA SM の使用率は 0%。VIC/ISP 等は別カウンタ。
- RViz で画像が黒い → QoS を Best Effort に。
- 60fps に届かない → nvpmodel -m 0 と jetson_clocks を適用、他プロセス停止。

## ライセンス
MIT（プロジェクト方針に合わせて記載）
