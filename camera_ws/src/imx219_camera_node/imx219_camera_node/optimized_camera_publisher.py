#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import Header
import cv2
import numpy as np
from cv_bridge import CvBridge
import time

class OptimizedCameraPublisher(Node):
    def __init__(self) -> None:
        super().__init__('optimized_camera_publisher')
        
        # パラメータの宣言
        self.declare_parameter('sensor_id', 0)
        self.declare_parameter('sensor_mode', 4)  # 720p 60fps
        self.declare_parameter('width', 1280)
        self.declare_parameter('height', 720)
        self.declare_parameter('fps', 60)
        self.declare_parameter('topic', 'camera/image_raw')
        
        # パラメータの取得
        sensor_id = int(self.get_parameter('sensor_id').value)
        sensor_mode = int(self.get_parameter('sensor_mode').value)
        width = int(self.get_parameter('width').value)
        height = int(self.get_parameter('height').value)
        fps = int(self.get_parameter('fps').value)
        topic = str(self.get_parameter('topic').value)
        
        self.get_logger().info(f'カメラ設定: sensor_id={sensor_id}, mode={sensor_mode}, 解像度={width}x{height}, FPS={fps}')
        
        # CV Bridgeの初期化
        self.bridge = CvBridge()
        
        # パブリッシャーの作成
        self.publisher = self.create_publisher(Image, topic, 10)
        
        # IMX219_monochrome.mdの最適化されたGStreamerパイプライン
        self.gst_pipeline = (
            f"nvarguscamerasrc sensor_id={sensor_id} sensor_mode={sensor_mode} ! "
            f"video/x-raw(memory:NVMM),width={width},height={height},framerate={fps}/1,format=NV12 ! "
            "queue max-size-buffers=1 max-size-time=0 ! "
            "nvvidconv ! video/x-raw,format=GRAY8 ! "
            "queue max-size-buffers=1 max-size-time=0 ! "
            "videoconvert ! video/x-raw,format=BGR ! "
            "queue max-size-buffers=1 max-size-time=0 ! "
            "appsink name=appsink emit-signals=false drop=true max-buffers=1 sync=false"
        )
        
        self.get_logger().info(f'GStreamerパイプライン: {self.gst_pipeline}')
        
        # カメラの初期化
        self.cap = None
        self.running = False
        
        # カメラを開始
        if self.start_camera():
            # タイマーで定期的に画像をパブリッシュ
            period = 1.0 / fps if fps > 0 else 1.0 / 60.0
            self.timer = self.create_timer(period, self.publish_image)
            self.get_logger().info('最適化されたカメラパブリッシャーが開始されました')
        else:
            self.get_logger().error('カメラの初期化に失敗しました')
    
    def start_camera(self):
        """カメラを開始する"""
        try:
            self.get_logger().info('GStreamerパイプラインでカメラを開始中...')
            self.cap = cv2.VideoCapture(self.gst_pipeline, cv2.CAP_GSTREAMER)
            
            if not self.cap.isOpened():
                self.get_logger().error('GStreamerパイプラインでカメラを開けませんでした')
                return False
            
            # バッファサイズを最小限に設定
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            
            # 実際の設定値を確認
            actual_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            actual_fps = self.cap.get(cv2.CAP_PROP_FPS)
            
            self.get_logger().info(f'カメラが正常に開かれました: {actual_width}x{actual_height}@{actual_fps}fps')
            
            # テストフレームを読み取り
            ret, test_frame = self.cap.read()
            if not ret:
                self.get_logger().error('テストフレームの読み取りに失敗')
                return False
            
            self.get_logger().info(f'テストフレーム取得成功: {test_frame.shape}')
            self.running = True
            return True
            
        except Exception as e:
            self.get_logger().error(f'カメラ初期化エラー: {str(e)}')
            return False
    
    def publish_image(self):
        """画像をパブリッシュする"""
        if not self.running or self.cap is None:
            return
        
        try:
            ret, frame = self.cap.read()
            if not ret:
                self.get_logger().warn('フレームの読み取りに失敗')
                return
            
            # フレームの形状を確認
            self.get_logger().debug(f'フレーム形状: {frame.shape}, データ型: {frame.dtype}')
            
            # 既にモノクロ（GRAY8）の場合はそのまま使用
            if len(frame.shape) == 2:
                gray_frame = frame
            else:
                # カラー画像の場合はモノクロに変換
                gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # モノクロ画像を3チャンネルに変換（ROS2のImageメッセージ用）
            mono_3ch = cv2.cvtColor(gray_frame, cv2.COLOR_GRAY2BGR)
            
            # OpenCV画像をROS2メッセージに変換
            image_msg = self.bridge.cv2_to_imgmsg(mono_3ch, "bgr8")
            image_msg.header = Header()
            image_msg.header.stamp = self.get_clock().now().to_msg()
            image_msg.header.frame_id = "camera_link"
            
            # 画像をパブリッシュ
            self.publisher.publish(image_msg)
            self.get_logger().debug(f'画像をパブリッシュしました: {image_msg.header.stamp}')
            
        except Exception as e:
            self.get_logger().error(f'画像処理エラー: {str(e)}')
    
    def destroy_node(self):
        """ノードの終了処理"""
        self.running = False
        if self.cap is not None:
            self.cap.release()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    
    try:
        camera_publisher = OptimizedCameraPublisher()
        rclpy.spin(camera_publisher)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"エラー: {e}")
    finally:
        if 'camera_publisher' in locals():
            camera_publisher.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
