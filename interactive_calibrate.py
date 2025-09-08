#!/usr/bin/env python3
import cv2
import numpy as np
import gi
import argparse
import json
from datetime import datetime
import os
import sys

gi.require_version('Gst', '1.0')
from gi.repository import Gst

class GstCamera:
    def __init__(self, sensor_id=0, sensor_mode=4, width=1280, height=720, fps=60):
        Gst.init(None)
        self.pipeline_str = (
            f"nvarguscamerasrc sensor-id={sensor_id} sensor-mode={sensor_mode} ! "
            f"video/x-raw(memory:NVMM),width={width},height={height},framerate={fps}/1,format=NV12 ! "
            "nvvidconv ! video/x-raw,format=BGRx ! "
            "videoconvert ! video/x-raw,format=BGR ! "
            "appsink name=appsink emit-signals=true drop=true max-buffers=1 sync=false"
        )
        print(f"GStreamer Pipeline: {self.pipeline_str}")
        self.pipeline = Gst.parse_launch(self.pipeline_str)
        self.appsink = self.pipeline.get_by_name('appsink')
        self.appsink.connect("new-sample", self._on_new_sample)
        self.frame = None

    def _on_new_sample(self, sink):
        sample = sink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.OK
        buf = sample.get_buffer()
        caps = sample.get_caps()
        
        height = caps.get_structure(0).get_value("height")
        width = caps.get_structure(0).get_value("width")

        result, mapinfo = buf.map(Gst.MapFlags.READ)
        if result:
            numpy_frame = np.frombuffer(mapinfo.data, dtype=np.uint8)
            self.frame = numpy_frame.reshape(height, width, 3)
            buf.unmap(mapinfo)
        return Gst.FlowReturn.OK

    def start(self):
        self.pipeline.set_state(Gst.State.PLAYING)

    def get_frame(self):
        return self.frame

    def stop(self):
        self.pipeline.set_state(Gst.State.NULL)


def calibrate_camera(image_dir, pattern_size, square_size, min_images):
    print(f"キャリブレーションを開始します。画像ディレクトリ: {image_dir}")
    objp = np.zeros((pattern_size[0] * pattern_size[1], 3), np.float32)
    objp[:, :2] = np.mgrid[0:pattern_size[0], 0:pattern_size[1]].T.reshape(-1, 2)
    objp *= square_size

    objpoints = []
    imgpoints = []
    
    images = sorted([os.path.join(image_dir, f) for f in os.listdir(image_dir) if f.endswith('.jpg')])
    if len(images) < min_images:
        print(f"画像が{min_images}枚未満です({len(images)}枚)。キャリブレーションを中止します。")
        return None, None, None

    gray = None
    for fname in images:
        img = cv2.imread(fname)
        if img is None:
            print(f"画像の読み込みに失敗しました: {fname}")
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        ret, corners = cv2.findChessboardCorners(gray, pattern_size, None)
        if ret:
            objpoints.append(objp)
            corners2 = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1),
                                     (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001))
            imgpoints.append(corners2)
    
    if not objpoints or not imgpoints:
        print("有効なチェッカーボードが1枚も見つかりませんでした。")
        return None, None, None

    print(f"{len(objpoints)}枚の有効な画像を使用してキャリブレーションを実行します。")
    ret, mtx, dist, rvecs, tvecs = cv2.calibrateCamera(objpoints, imgpoints, gray.shape[::-1], None, None)
    
    if ret:
        print("キャリブレーションに成功しました。")
        mean_error = 0
        for i in range(len(objpoints)):
            imgpoints2, _ = cv2.projectPoints(objpoints[i], rvecs[i], tvecs[i], mtx, dist)
            error = cv2.norm(imgpoints[i], imgpoints2, cv2.NORM_L2) / len(imgpoints2)
            mean_error += error
        print(f"平均再投影誤差: {mean_error / len(objpoints)}")
        return mtx, dist, gray.shape[::-1]
    else:
        print("キャリブレーションに失敗しました。")
        return None, None, None


def main():
    parser = argparse.ArgumentParser(description="IMX219 対話式カメラキャリブレーション")
    parser.add_argument("--sensor-id", type=int, default=0)
    parser.add_argument("--sensor-mode", type=int, default=4)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--fps", type=int, default=60)
    parser.add_argument("--pattern", type=str, default="10x7", help="内角の数 (例: 10x7)")
    parser.add_argument("--square", type=float, default=0.021, help="正方形の一辺の長さ(m)")
    parser.add_argument("--min-images", type=int, default=15, help="キャリブレーションに必要な最低画像枚数")
    args = parser.parse_args()

    pattern_size = tuple(map(int, args.pattern.split('x')))
    output_dir = "calibration_images"
    os.makedirs(output_dir, exist_ok=True)

    camera = GstCamera(args.sensor_id, args.sensor_mode, args.width, args.height, args.fps)
    camera.start()
    
    print("\n--- 操作方法 ---")
    print("SPACE: チェッカーボード検出時に画像を保存")
    print("c: キャリブレーションを実行 (最低5枚)")
    print("q: 終了\n")

    count = 0
    while True:
        frame = camera.get_frame()
        if frame is None:
            cv2.waitKey(10)
            continue

        display_frame = frame.copy()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        ret, corners = cv2.findChessboardCorners(gray, pattern_size, cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_FAST_CHECK | cv2.CALIB_CB_NORMALIZE_IMAGE)
        
        if ret:
            cv2.drawChessboardCorners(display_frame, pattern_size, corners, ret)

        cv2.putText(display_frame, f"Saved: {count}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.imshow("Calibration", display_frame)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord(' ') and ret:
            img_path = os.path.join(output_dir, f"img_{count:02d}.jpg")
            cv2.imwrite(img_path, frame)
            print(f"画像を保存しました: {img_path}")
            count += 1
        elif key == ord('c'):
            if count < 5:
                print(f"最低5枚の画像が必要です。(現在: {count}枚)")
                continue
            
            camera.stop()
            cv2.destroyAllWindows()

            mtx, dist, (w, h) = calibrate_camera(output_dir, pattern_size, args.square, args.min_images)
            
            if mtx is not None:
                calib_data = {
                    'camera_matrix': mtx.tolist(),
                    'dist_coeffs': dist.tolist(),
                    'image_width': w,
                    'image_height': h,
                    'timestamp': datetime.now().isoformat()
                }
                with open('imx219_calibration.json', 'w') as f:
                    json.dump(calib_data, f, indent=4)
                print("キャリブレーションデータを 'imx219_calibration.json' に保存しました。")
                
                fs = cv2.FileStorage('imx219_calibration.xml', cv2.FileStorage_WRITE)
                fs.write('camera_matrix', mtx)
                fs.write('dist_coeffs', dist)
                fs.release()
                print("キャリブレーションデータを 'imx219_calibration.xml' に保存しました。")
            break

    camera.stop()
    cv2.destroyAllWindows()
    print("プログラムを終了します。")

if __name__ == '__main__':
    main()

