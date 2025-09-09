import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, QoSReliabilityPolicy, QoSHistoryPolicy
from sensor_msgs.msg import Image, CameraInfo
# from camera_info_manager import CameraInfoManager # <- 使わないのでコメントアウト
from std_msgs.msg import Header
import cv2
import numpy as np
import yaml  # <- 追加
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
        "nvvidconv ! video/x-raw(memory:NVMM),format=GRAY8 ! "
        "queue max-size-buffers=1 max-size-time=0 ! "
        "nvvidconv ! video/x-raw,format=GRAY8 ! "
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
        self.declare_parameter('topic', '/camera/image_raw')
        self.declare_parameter('frame_id', 'imx219_mono')
        self.declare_parameter('camera_name', 'left')
        self.declare_parameter('camera_info_url', '')  # e.g. file:///home/nonsaya/a2rl/imx219_1280x720.yaml

        sensor_id = int(self.get_parameter('sensor_id').value)
        width = int(self.get_parameter('width').value)
        height = int(self.get_parameter('height').value)
        fps = int(self.get_parameter('fps').value)
        topic = str(self.get_parameter('topic').value)
        self._frame_id = str(self.get_parameter('frame_id').value)
        camera_name = str(self.get_parameter('camera_name').value)
        camera_info_url = str(self.get_parameter('camera_info_url').value)

        if width != 1280 or height != 720:
            self.get_logger().warn('A2RL要件により 1280x720 に固定します。指定値は無視します。')
            width, height = 1280, 720
        if fps > 60:
            self.get_logger().warn('IMX219仕様により最大60FPSです。fpsを60に調整します。')
            fps = 60

        self.bridge = CvBridge()
        qos_profile = QoSProfile(
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1
        )
        self.publisher = self.create_publisher(Image, topic, qos_profile)
        # CameraInfoは可観測性重視でReliableにする（rviz/echo/hzが受け取りやすい）
        cinfo_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=5
        )
        self.camerainfo_pub = self.create_publisher(CameraInfo, '/camera/camera_info', cinfo_qos)

        # CameraInfo 手動読み込み
        self.cinfo_msg: Optional[CameraInfo] = None
        if camera_info_url.startswith('file://'):
            yaml_path = camera_info_url[7:]
            self.get_logger().info(f"Manually loading CameraInfo from: {yaml_path}")
            try:
                with open(yaml_path, 'r') as f:
                    calib = yaml.safe_load(f)
                    self.cinfo_msg = CameraInfo()
                    self.cinfo_msg.width = calib['image_width']
                    self.cinfo_msg.height = calib['image_height']
                    self.cinfo_msg.k = calib['camera_matrix']['data']
                    self.cinfo_msg.d = calib['distortion_coefficients']['data']
                    self.cinfo_msg.r = calib['rectification_matrix']['data']
                    self.cinfo_msg.p = calib['projection_matrix']['data']
                    self.cinfo_msg.distortion_model = calib['distortion_model']
                    self.get_logger().info("CameraInfoの手動読み込みに成功しました。")
            except Exception as e:
                self.get_logger().error(f"CameraInfoの手動読み込みに失敗: {e}")
        else:
            self.get_logger().warn("camera_info_urlが指定されていないか、形式が不正です。")

        self._width = width
        self._height = height

        pipeline = build_gst_pipeline(sensor_id, width, height, fps)
        self._initialize_camera(pipeline)

        period = 0.0 if fps <= 0 else 1.0 / float(fps)
        self.timer = self.create_timer(period if period > 0.0 else 0.0, self._on_timer)

    def _initialize_camera(self, pipeline: str) -> None:
        self.get_logger().info(f"GStreamer pipeline: {pipeline}")

        # self.cap: Optional[cv2.VideoCapture] = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)
        self.cap = None  # ★ OpenCV を強制的にスキップ
        self.appsink = None
        self.gst_pipeline = None

        # if not self.cap or not self.cap.isOpened():
        if True:  # ★ 常にGIベースにフォールバック
            self.get_logger().info('GIベースのGStreamerを直接使用します。')
            # self.get_logger().warn('OpenCV経由のパイプラインを開けませんでした。GIベースにフォールバックします。')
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

    def _on_timer(self) -> None:
        try:
            gray: Optional[np.ndarray] = None
            if self.cap is not None:
                ok, frame = self.cap.read()
                if not ok or frame is None:
                    self.get_logger().warn('フレーム取得失敗(OpenCV)')
                    return
                # GStreamerパイプラインでGRAY8に変換済みのはずだが念のため
                if frame.ndim == 3 and frame.shape[2] == 3:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                else:
                    gray = frame
                self.get_logger().debug(f'OpenCV経由でフレーム取得成功: {gray.shape}')
            elif self.appsink is not None:
                # GI appsinkからサンプルを引く（ノンブロッキング）
                # timeout はナノ秒。1ms 程度でノンブロッキング相当
                sample = self.appsink.try_pull_sample(1_000_000)
                if sample is None:
                    # self.get_logger().debug('appsinkからサンプルが取得できません')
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
                    self.get_logger().debug(f'GI経由でフレーム取得成功: {gray.shape}')
                finally:
                    buf.unmap(mapinfo)
            
            if gray is None:
                return

            msg: Image = self.bridge.cv2_to_imgmsg(gray, encoding='mono8')
            msg.header = Header()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = self._frame_id
            self.publisher.publish(msg)
            self.get_logger().debug(f'トピック配信成功: {msg.header.stamp}')

            # CameraInfo を同期配信
            if self.cinfo_msg is not None:
                cinfo = self.cinfo_msg
                cinfo.header = msg.header
                self.camerainfo_pub.publish(cinfo)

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
