#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import cv2
import numpy as np

class ImageViewer(Node):
    def __init__(self):
        super().__init__('image_viewer')
        
        # CV Bridgeの初期化
        self.bridge = CvBridge()
        
        # 画像サブスクライバーの作成
        self.image_subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10
        )
        
        self.get_logger().info('Image viewer started - waiting for images...')
    
    def image_callback(self, msg):
        """画像メッセージを受信した時のコールバック"""
        try:
            # ROS2メッセージをOpenCV画像に変換
            cv_image = self.bridge.imgmsg_to_cv2(msg, "bgr8")
            
            # 画像サイズとフレームレート情報を表示
            height, width = cv_image.shape[:2]
            self.get_logger().info(f'Received image: {width}x{height}')
            
            # 画像を表示
            cv2.imshow('IMX219 Camera Feed', cv_image)
            cv2.waitKey(1)
            
        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')

def main(args=None):
    rclpy.init(args=args)
    
    try:
        image_viewer = ImageViewer()
        rclpy.spin(image_viewer)
    except KeyboardInterrupt:
        pass
    finally:
        cv2.destroyAllWindows()
        if 'image_viewer' in locals():
            image_viewer.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()

