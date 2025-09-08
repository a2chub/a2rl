#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import cv2
import numpy as np
import threading
import time

class IMX219CameraPublisher(Node):
    def __init__(self):
        super().__init__('imx219_camera_publisher')
        
        # ROS2パブリッシャーの作成
        self.image_publisher = self.create_publisher(Image, '/camera/image_raw', 10)
        
        # CV Bridgeの初期化
        self.bridge = CvBridge()
        
        # カメラ設定
        self.width = 1280
        self.height = 720
        self.fps = 30  # まず30fpsで安定動作を確認
        
        # GStreamerパイプラインの設定（モノクロ用）- IMX219_monochrome.mdを参考
        self.gst_pipeline = (
            f"nvarguscamerasrc sensor_id=0 sensor_mode=4 ! "
            f"video/x-raw(memory:NVMM),width={self.width},height={self.height},"
            f"framerate={self.fps}/1,format=NV12 ! "
            f"queue max-size-buffers=1 max-size-time=0 ! "
            f"nvvidconv ! video/x-raw,format=GRAY8 ! "
            f"queue max-size-buffers=1 max-size-time=0 ! "
            f"videoconvert ! video/x-raw,format=BGR ! "
            f"queue max-size-buffers=1 max-size-time=0 ! "
            f"appsink"
        )
        
        # カメラの初期化
        self.cap = None
        self.camera_thread = None
        self.running = False
        
        # カメラの開始
        self.start_camera()
        
        # タイマーで定期的に画像をパブリッシュ
        self.timer = self.create_timer(1.0/self.fps, self.publish_image)
        
        self.get_logger().info('IMX219 Camera Publisher started')
    
    def start_camera(self):
        """カメラを開始する"""
        try:
            # GStreamerパイプラインを優先して試行
            self.get_logger().info(f'Starting camera with GStreamer pipeline: {self.gst_pipeline}')
            self.cap = cv2.VideoCapture(self.gst_pipeline, cv2.CAP_GSTREAMER)
            
            if not self.cap.isOpened():
                self.get_logger().error('Failed to open camera with GStreamer pipeline')
                # フォールバック: 直接的なカメラアクセスを試行
                self.get_logger().info('Trying direct camera access as fallback...')
                self.cap = cv2.VideoCapture(0)
                if not self.cap.isOpened():
                    self.get_logger().error('Failed to open camera with direct access')
                    return False
                else:
                    # 直接アクセスの場合はプロパティを設定
                    self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                    self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                    self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            
            # バッファサイズを小さく設定（遅延を減らす）
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            
            # 実際の設定値を確認
            actual_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            actual_fps = self.cap.get(cv2.CAP_PROP_FPS)
            
            # テストフレームを読み取り
            ret, test_frame = self.cap.read()
            if not ret:
                self.get_logger().error('Failed to read test frame from camera')
                return False
            
            self.running = True
            self.get_logger().info(f'Camera opened successfully: {actual_width}x{actual_height}@{actual_fps}fps')
            self.get_logger().info(f'Test frame shape: {test_frame.shape}')
            return True
            
        except Exception as e:
            self.get_logger().error(f'Error starting camera: {str(e)}')
            return False
    
    def publish_image(self):
        """画像をパブリッシュする"""
        if not self.running or self.cap is None:
            return
        
        ret, frame = self.cap.read()
        if not ret:
            self.get_logger().warn('Failed to read frame from camera')
            return
        
        try:
            # フレームの形状を確認
            self.get_logger().debug(f'Frame shape: {frame.shape}, dtype: {frame.dtype}')
            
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
            image_msg.header.stamp = self.get_clock().now().to_msg()
            image_msg.header.frame_id = "camera_link"
            
            # 画像をパブリッシュ
            self.image_publisher.publish(image_msg)
            
        except Exception as e:
            self.get_logger().error(f'Error processing/publishing image: {str(e)}')
    
    def destroy_node(self):
        """ノードの終了処理"""
        self.running = False
        if self.cap is not None:
            self.cap.release()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    
    try:
        camera_publisher = IMX219CameraPublisher()
        rclpy.spin(camera_publisher)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Error: {e}")
    finally:
        if 'camera_publisher' in locals():
            camera_publisher.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
