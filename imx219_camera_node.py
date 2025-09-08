#!/usr/bin/env python3
"""
IMX219 モノクロカメラ ROS2ノード
1280x720 60fps モノクロ映像をROS2トピックとして配信
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, CameraInfo
from camera_info_manager import CameraInfoManager
from cv_bridge import CvBridge
import cv2
import numpy as np
import threading
import time

class IMX219CameraNode(Node):
    def __init__(self):
        super().__init__('imx219_camera_node')
        
        # ROS2パラメータ
        self.declare_parameter('camera_id', 0)
        self.declare_parameter('width', 1280)
        self.declare_parameter('height', 720)
        self.declare_parameter('framerate', 60)
        self.declare_parameter('sensor_mode', 4)
        self.declare_parameter('camera_name', 'left')
        self.declare_parameter('camera_info_url', '')  # e.g. file:///home/nonsaya/a2rl/imx219_1280x720.yaml
        
        # パラメータ取得
        self.camera_id = self.get_parameter('camera_id').value
        self.width = self.get_parameter('width').value
        self.height = self.get_parameter('height').value
        self.framerate = self.get_parameter('framerate').value
        self.sensor_mode = self.get_parameter('sensor_mode').value
        
        # 追加パラメータ取得
        self.camera_name = self.get_parameter('camera_name').value
        self.camera_info_url = self.get_parameter('camera_info_url').value

        # CameraInfoManager 準備
        self.cinfo_manager = CameraInfoManager(cname=self.camera_name, url=self.camera_info_url)
        if self.camera_info_url:
            if self.cinfo_manager.validateURL(self.camera_info_url):
                if not self.cinfo_manager.loadCameraInfo():
                    self.get_logger().warn(f"CameraInfoの読み込みに失敗: {self.camera_info_url}")
                else:
                    self.get_logger().info(f"CameraInfoを読み込みました: {self.camera_info_url}")
            else:
                self.get_logger().warn(f"無効なcamera_info_url: {self.camera_info_url}")

        # パブリッシャー
        self.image_pub = self.create_publisher(Image, '/camera/image_raw', 10)
        self.camerainfo_pub = self.create_publisher(CameraInfo, '/camera/camera_info', 10)
        
        # CV Bridge
        self.bridge = CvBridge()
        
        # カメラ初期化
        self.cap = None
        self.is_running = False
        self.capture_thread = None
        
        # GStreamerパイプライン（IMX219_monochrome.mdの最適化版をベースにappsink追加）
        # 元の最適化版: nveglglessink -> appsinkに変更してROS2で使用
        self.gst_pipeline = (
            f"nvarguscamerasrc sensor_id={self.camera_id} sensor_mode={self.sensor_mode} ! "
            f"video/x-raw(memory:NVMM),width={self.width},height={self.height},"
            f"framerate={self.framerate}/1,format=NV12 ! "
            f"queue max-size-buffers=1 max-size-time=0 ! "
            f"nvvidconv ! "
            f"video/x-raw,format=GRAY8 ! "
            f"queue max-size-buffers=1 max-size-time=0 ! "
            f"videoconvert ! "
            f"video/x-raw,format=BGR ! "
            f"queue max-size-buffers=1 max-size-time=0 ! "
            f"appsink"
        )
        
        self.get_logger().info(f"GStreamerパイプライン: {self.gst_pipeline}")
        
        # カメラ開始
        self.start_camera()
        
        # タイマーで定期的にフレームを取得・配信
        self.timer = self.create_timer(1.0/self.framerate, self.publish_frame)
        
    def start_camera(self):
        """カメラを開始（Jetpack6 Argus経由）"""
        try:
            # Jetpack6ではArgus経由でGStreamerパイプラインを使用
            self.cap = cv2.VideoCapture(self.gst_pipeline, cv2.CAP_GSTREAMER)
            
            if not self.cap.isOpened():
                self.get_logger().error("Argus経由でカメラを開けませんでした")
                self.get_logger().error("GStreamerパイプラインを確認してください")
                return False
                
            # フレーム取得テスト
            ret, test_frame = self.cap.read()
            if not ret:
                self.get_logger().error("初期フレーム取得に失敗")
                return False
                
            self.is_running = True
            self.get_logger().info(f"IMX219カメラ開始（Argus経由）: {self.width}x{self.height}@{self.framerate}fps")
            self.get_logger().info(f"初期フレームサイズ: {test_frame.shape}")
            return True
            
        except Exception as e:
            self.get_logger().error(f"カメラ開始エラー: {e}")
            return False
    
    def publish_frame(self):
        """フレームを取得してROS2トピックに配信"""
        if not self.is_running or self.cap is None:
            return
            
        try:
            ret, frame = self.cap.read()
            
            if not ret:
                self.get_logger().warn("フレーム取得に失敗")
                return
                
            # フレームサイズ確認
            if frame.shape[:2] != (self.height, self.width):
                self.get_logger().warn(f"予期しないフレームサイズ: {frame.shape}")
                return
            
            # ROS2 Imageメッセージに変換
            try:
                image_msg = self.bridge.cv2_to_imgmsg(frame, "bgr8")
                image_msg.header.stamp = self.get_clock().now().to_msg()
                image_msg.header.frame_id = "camera_link"
                
                # パブリッシュ
                self.image_pub.publish(image_msg)

                # CameraInfo を作成・パブリッシュ
                camera_info: CameraInfo = self.cinfo_manager.getCameraInfo()
                # 幅高さ未設定のYAML対策として、取得フレームのサイズで補完
                if camera_info.width == 0 or camera_info.height == 0:
                    camera_info.width = int(self.width)
                    camera_info.height = int(self.height)
                camera_info.header.stamp = image_msg.header.stamp
                camera_info.header.frame_id = image_msg.header.frame_id
                self.camerainfo_pub.publish(camera_info)
                
            except Exception as e:
                self.get_logger().error(f"メッセージ変換エラー: {e}")
                
        except Exception as e:
            self.get_logger().error(f"フレーム処理エラー: {e}")
    
    def stop_camera(self):
        """カメラを停止"""
        self.is_running = False
        
        if self.cap is not None:
            self.cap.release()
            self.cap = None
            
        self.get_logger().info("カメラを停止しました")
    
    def destroy_node(self):
        """ノード破棄時の処理"""
        self.stop_camera()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    
    try:
        node = IMX219CameraNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"エラー: {e}")
    finally:
        if 'node' in locals():
            node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
