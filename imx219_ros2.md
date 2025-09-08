# IMX219 モノクロカメラ ROS2統合ガイド

## 概要
Jetson環境でIMX219モノクロカメラをROS2トピックとして配信するシステム。A2RL要件（1280x720、モノクロ）に対応し、60FPSでの配信を実現。

## システム要件
- **OS**: Ubuntu 20.04 + Jetpack 6.x
- **ROS**: ROS2 Humble
- **カメラ**: IMX219 CSIカメラ
- **解像度**: 1280x720（固定）
- **フレームレート**: 最大60FPS
- **エンコーディング**: mono8

## パッケージ構成
```
isaac_ros_ws/
└── src/
    └── imx219_mono_publisher/
        ├── package.xml
        ├── setup.py
        └── imx219_mono_publisher/
            └── camera_node.py
```

## インストール手順

### 1. パッケージ作成
```bash
cd ~/repo/isaac_ros_ws/src
mkdir -p imx219_mono_publisher/imx219_mono_publisher
```

### 2. package.xml
```xml
<?xml version="1.0"?>
<?xml-model href="http://download.ros.org/schema/package_format3.xsd" schematypens="http://www.w3.org/2001/XMLSchema"?>
<package format="3">
  <name>imx219_mono_publisher</name>
  <version>0.0.0</version>
  <description>IMX219 monochrome camera ROS2 publisher</description>
  <maintainer email="user@example.com">user</maintainer>
  <license>TODO</license>
  <buildtool_depend>ament_python</buildtool_depend>
  <depend>rclpy</depend>
  <depend>sensor_msgs</depend>
  <depend>cv_bridge</depend>
  <depend>std_msgs</depend>
  <depend>builtin_interfaces</depend>
  <export>
    <build_type>ament_python</build_type>
  </export>
</package>
```

### 3. setup.py
```python
from setuptools import setup
import os
from glob import glob

package_name = 'imx219_mono_publisher'

setup(
    name=package_name,
    version='0.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('lib/' + package_name, [os.path.join(package_name, 'camera_node.py')])
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='user',
    maintainer_email='user@example.com',
    description='IMX219 monochrome camera ROS2 publisher',
    license='TODO',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
        ],
    },
)
```

### 4. camera_node.py
```python
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import Header
import cv2
import numpy as np
from cv_bridge import CvBridge
from typing import Optional

try:
    import gi
    gi.require_version('Gst', '1.0')
    gi.require_version('GstApp', '1.0')
    from gi.repository import Gst, GstApp
    _GST_AVAILABLE = True
except Exception:
    _GST_AVAILABLE = False


def build_gst_pipeline(sensor_id: int, width: int, height: int, fps: int) -> str:
    # sensor-mode=4 は 1280x720@60fps に対応（IMX219_monochrome.md 参照）
    pipeline = (
        f"nvarguscamerasrc sensor-id={sensor_id} sensor-mode=4 ! "
        f"video/x-raw(memory:NVMM),width={width},height={height},framerate={fps}/1,format=NV12 ! "
        "queue max-size-buffers=1 max-size-time=0 ! "
        "nvvidconv ! video/x-raw,format=GRAY8 ! "
        "queue max-size-buffers=1 max-size-time=0 ! "
        "appsink name=appsink emit-signals=false drop=true max-buffers=1 sync=false"
    )
    return pipeline


class Imx219MonoPublisher(Node):
    def __init__(self) -> None:
        super().__init__('imx219_mono_publisher')
        self.declare_parameter('sensor_id', 0)
        self.declare_parameter('width', 1280)
        self.declare_parameter('height', 720)
        self.declare_parameter('fps', 60)
        self.declare_parameter('topic', 'camera/image_mono')

        sensor_id = int(self.get_parameter('sensor_id').value)
        width = int(self.get_parameter('width').value)
        height = int(self.get_parameter('height').value)
        fps = int(self.get_parameter('fps').value)
        topic = str(self.get_parameter('topic').value)

        if width != 1280 or height != 720:
            self.get_logger().warn('A2RL要件により 1280x720 に固定します。指定値は無視します。')
            width, height = 1280, 720
        if fps > 60:
            self.get_logger().warn('IMX219仕様により最大60FPSです。fpsを60に調整します。')
            fps = 60

        self.bridge = CvBridge()
        self.publisher = self.create_publisher(Image, topic, 10)

        self._width = width
        self._height = height

        pipeline = build_gst_pipeline(sensor_id, width, height, fps)
        self.get_logger().info(f"GStreamer pipeline (OpenCV path): {pipeline}")

        self.cap: Optional[cv2.VideoCapture] = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)
        self.appsink = None
        self.gst_pipeline = None

        if not self.cap or not self.cap.isOpened():
            self.get_logger().warn('OpenCV経由のパイプラインを開けませんでした。GIベースにフォールバックします。')
            if not _GST_AVAILABLE:
                self.get_logger().error('GStreamer GI (python3-gst-1.0) が未導入のためフォールバック不可。')
                raise RuntimeError('Failed to open camera')
            try:
                Gst.init(None)
                self.gst_pipeline = Gst.parse_launch(pipeline)
                appsink_elem = self.gst_pipeline.get_by_name('appsink')
                if appsink_elem is None:
                    raise RuntimeError('appsink not found in pipeline')
                # GstApp.AppSink 型として扱う
                self.appsink = appsink_elem
                self.gst_pipeline.set_state(Gst.State.PLAYING)
                self.get_logger().info('GIベースのGStreamerでカメラ開始')
                # OpenCVパスは使わない
                if self.cap:
                    try:
                        self.cap.release()
                    except Exception:
                        pass
                self.cap = None
            except Exception as e:
                self.get_logger().error(f'GIパイプライン初期化失敗: {e}')
                raise RuntimeError('Failed to open camera')

        period = 0.0 if fps <= 0 else 1.0 / float(fps)
        self.timer = self.create_timer(period if period > 0.0 else 0.0, self._on_timer)

    def _on_timer(self) -> None:
        try:
            if self.cap is not None:
                ok, gray = self.cap.read()
                if not ok or gray is None:
                    self.get_logger().warn('フレーム取得失敗(OpenCV)')
                    return
                if gray.ndim == 3 and gray.shape[2] == 3:
                    gray = cv2.cvtColor(gray, cv2.COLOR_BGR2GRAY)
                if gray.dtype != np.uint8:
                    gray = gray.astype(np.uint8, copy=False)
                self.get_logger().info(f'OpenCV経由でフレーム取得成功: {gray.shape}')
            else:
                # GI appsinkからサンプルを引く（ノンブロッキング）
                # timeout はナノ秒。1ms 程度でノンブロッキング相当
                sample = self.appsink.try_pull_sample(1_000_000)
                if sample is None:
                    self.get_logger().debug('appsinkからサンプルが取得できません')
                    return
                buf = sample.get_buffer()
                ok, mapinfo = buf.map(Gst.MapFlags.READ)
                if not ok:
                    self.get_logger().warn('バッファマップに失敗')
                    return
                try:
                    # dataはbytes。1280x720 mono8に整形
                    arr = np.frombuffer(mapinfo.data, dtype=np.uint8)
                    expected = self._width * self._height
                    if arr.size < expected:
                        self.get_logger().warn(f'データサイズ不足: {arr.size} < {expected}')
                        return
                    gray = arr[:expected].reshape((self._height, self._width))
                    self.get_logger().info(f'GI経由でフレーム取得成功: {gray.shape}')
                finally:
                    buf.unmap(mapinfo)

            msg: Image = self.bridge.cv2_to_imgmsg(gray, encoding='mono8')
            msg.header = Header()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = 'imx219_mono'
            self.publisher.publish(msg)
            self.get_logger().info(f'トピック配信成功: {msg.header.stamp}')

        except Exception as e:
            self.get_logger().error(f'フレーム処理中にエラー: {e}')

    def destroy_node(self) -> None:
        try:
            if hasattr(self, 'cap') and self.cap is not None:
                self.cap.release()
            if hasattr(self, 'gst_pipeline') and self.gst_pipeline is not None:
                try:
                    self.gst_pipeline.set_state(Gst.State.NULL)
                except Exception:
                    pass
        finally:
            super().destroy_node()


def main() -> None:
    try:
        rclpy.init()
        node = Imx219MonoPublisher()

        # エラーハンドリング付きのspin
        try:
            rclpy.spin(node)
        except Exception as e:
            node.get_logger().error(f'Spin中にエラーが発生: {e}')
        except KeyboardInterrupt:
            node.get_logger().info('キーボード割り込みを受信')
        finally:
            node.destroy_node()

    except Exception as e:
        print(f'ノード初期化エラー: {e}')
    finally:
        try:
            rclpy.shutdown()
        except Exception:
            pass  # 既にシャットダウン済みの場合は無視


if __name__ == '__main__':
    main()
```

## ビルド手順

### 1. パッケージビルド
```bash
cd ~/repo/isaac_ros_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select imx219_mono_publisher
```

### 2. 環境設定
```bash
source /opt/ros/humble/setup.bash
source ~/repo/isaac_ros_ws/install/setup.bash
```

## 実行方法

### 1. 基本実行
```bash
python3 ~/repo/isaac_ros_ws/install/imx219_mono_publisher/lib/imx219_mono_publisher/camera_node.py
```

### 2. パラメータ指定実行
```bash
python3 ~/repo/isaac_ros_ws/install/imx219_mono_publisher/lib/imx219_mono_publisher/camera_node.py --ros-args -p sensor_id:=0 -p fps:=60 -p topic:=/camera/image_mono
```

### 3. ROS2経由実行
```bash
ros2 run imx219_mono_publisher camera_node
```

## トピック情報

### 配信トピック
- **名前**: `/camera/image_mono`
- **型**: `sensor_msgs/msg/Image`
- **エンコーディング**: `mono8`
- **解像度**: 1280x720
- **フレームレート**: 最大60FPS

### パラメータ
- `sensor_id`: カメラセンサーID（デフォルト: 0）
- `width`: 幅（固定1280）
- `height`: 高さ（固定720）
- `fps`: フレームレート（最大60）
- `topic`: トピック名（デフォルト: camera/image_mono）

## 動作確認

### 1. トピック一覧確認
```bash
ros2 topic list
```

### 2. トピック情報確認
```bash
ros2 topic info /camera/image_mono
```

### 3. 画像データ確認
```bash
ros2 topic echo /camera/image_mono --once
```

### 4. フレームレート確認
```bash
ros2 topic hz /camera/image_mono
```

## トラブルシューティング

### 1. カメラ認識エラー
```bash
# Argusデーモン状態確認
systemctl is-active nvargus-daemon

# カメラデバイス確認
v4l2-ctl --list-devices
media-ctl -p -d /dev/media0
```

### 2. GStreamerエラー
```bash
# GStreamer要素確認
gst-inspect-1.0 nvarguscamerasrc
gst-inspect-1.0 nvvidconv
```

### 3. ビルドエラー
```bash
# クリーンアップ
rm -rf build/imx219_mono_publisher install/imx219_mono_publisher

# 再ビルド
colcon build --symlink-install --packages-select imx219_mono_publisher
```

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

### フォールバック機能
1. **OpenCV経由**: `cv2.VideoCapture`でGStreamerパイプラインを開く
2. **GI経由**: GObject Introspectionで直接GStreamerを制御
3. **エラーハンドリング**: 両方失敗時は適切なエラーメッセージ

## パフォーマンス

### 実測値
- **初期FPS**: 10Hz程度
- **安定FPS**: 55-56FPS
- **目標FPS**: 60FPS
- **解像度**: 1280x720（固定）
- **エンコーディング**: mono8

### 最適化ポイント
- **バッファサイズ**: 最小限に設定
- **キュー管理**: ドロップ機能でレイテンシー削減
- **ハードウェアアクセラレーション**: Jetson GPU活用

## 注意事項

1. **解像度固定**: A2RL要件により1280x720は変更不可
2. **FPS制限**: IMX219仕様により最大60FPS
3. **Jetson環境**: CSIカメラはArgus経由でアクセス
4. **GStreamer依存**: python3-gst-1.0パッケージが必要

## ライセンス
TODO
