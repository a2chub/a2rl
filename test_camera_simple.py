#!/usr/bin/env python3
"""
IMX219カメラのシンプルなテストスクリプト
"""

import cv2
import time

def test_camera():
    # GStreamerパイプライン（最適化版）
    gst_pipeline = (
        "nvarguscamerasrc sensor_id=0 sensor_mode=4 ! "
        "video/x-raw(memory:NVMM),width=1280,height=720,framerate=60/1,format=NV12 ! "
        "queue max-size-buffers=1 max-size-time=0 ! "
        "nvvidconv ! "
        "video/x-raw,format=GRAY8 ! "
        "queue max-size-buffers=1 max-size-time=0 ! "
        "videoconvert ! "
        "video/x-raw,format=BGR ! "
        "queue max-size-buffers=1 max-size-time=0 ! "
        "appsink"
    )
    
    print(f"GStreamerパイプライン: {gst_pipeline}")
    
    # カメラを開く
    cap = cv2.VideoCapture(gst_pipeline, cv2.CAP_GSTREAMER)
    
    if not cap.isOpened():
        print("エラー: カメラを開けませんでした")
        return False
    
    print("カメラが正常に開きました")
    
    # フレーム取得テスト
    for i in range(5):
        ret, frame = cap.read()
        if ret:
            print(f"フレーム {i+1}: サイズ={frame.shape}, タイプ={frame.dtype}")
        else:
            print(f"フレーム {i+1}: 取得に失敗")
        time.sleep(0.1)
    
    cap.release()
    print("テスト完了")
    return True

if __name__ == "__main__":
    test_camera()
