


## 概要
- **目的**: PyCuVSLAMの軌跡を2D表示でリアルタイム確認
- **対象**: Jetson Orin + IMX219カメラ + PyCuVSLAM
- **表示内容**: X-Z平面の軌跡（左右・前後の移動）
- **座標系**: 右手系（X: 右方向、Z: 前方向、Y: 下方向）

## ファイル構成
```
/home/nonsaya/repo/examples/imx219/
├── run_pycuvslam_gi.py          # メインスクリプト（2D/3D表示対応）
├── sensor_config.py              # カメラ設定・リグ生成
├── imx219_calibration.json      # キャリブレーションパラメータ
└── traj.txt                     # TUM形式の軌跡データ
```

## 実行方法

### **基本実行（2D表示のみ）**
```bash
cd /home/nonsaya/repo/examples/imx219
python3 run_pycuvslam_gi.py \
  --sensor-id 0 --sensor-mode 4 --width 1280 --height 720 --fps 60 \
  --calib imx219_calibration.json --max-frames 600 --out traj.txtcd
```

### **2Dライブ表示**
```bash
python3 run_pycuvslam_gi.py \
  --sensor-id 0 --sensor-mode 4 --width 1280 --height 720 --fps 60 \
  --calib imx219_calibration.json --max-frames 600 --out traj.txt \
  --live-
```

### **2D表示 + PNG保存**
```bash
python3 run_pycuvslam_gi.py \
  --sensor-id 0 --sensor-mode 4 --width 1280 --height 720 --fps 60 \
  --calib imx219_calibration.json --max-frames 3000 --out traj.txt \
  --live-view --save-plot traj.png
```

## 表示内容

### **2D軌跡表示**
- **X軸**: 左右の移動（修正済み：右移動=右向き）
- **Z軸**: 前後の移動（前進=上向き）
- **軌跡線**: 青線（2px幅）
- **始点**: 緑丸（5px半径）
- **終点**: 赤丸（5px半径）
- **スケール**: 1mのスケールバー表示

### **座標系の説明**
- **X軸**: 右方向（+X）、左方向（-X）
- **Z軸**: 前方向（+Z）、後方向（-Z）
- **Y軸**: 下方向（+Y）、上方向（-Y）（非表示）

## パラメータ設定

### **カメラ設定**
- **センサーID**: 0（デフォルト）
- **センサーモード**: 4（1280x720 @ 60fps）
- **解像度**: 1280x720
- **フレームレート**: 60fps

### **トラッキング設定**
- **モード**: `cuvslam.Tracker.OdometryMode.Mono`（単眼）
- **最大フレーム数**: 600（デフォルト）
- **出力形式**: TUM（timestamp tx ty tz qx qy qz qw）

## 出力ファイル

### **traj.txt（TUM形式）**
```
timestamp tx ty tz qx qy qz qw
1.234567890 0.123 0.456 0.789 0.1 0.2 0.3 0.9
...
```

### **traj.png（2D軌跡画像）**
- 解像度: 800x800（デフォルト）
- 形式: PNG
- 内容: X-Z平面の軌跡表示

## トラブルシューティング

### **よくある問題**

#### **1. カメラリグ作成エラー**
```
ValueError: Failed to initialize rig. Check extrinsics/intrinsics.
```
**解決方法**: `sensor_config.py`の`create_rig()`メソッドで`rig_from_camera`を正しく設定済み

#### **2. 座標系の逆転**
- **X軸が逆**: スクリプト内で`-x`に修正済み
- **Z軸が逆**: 必要に応じて`-z`に修正可能

#### **3. フレーム取得失敗**
```
フレーム読み込み失敗
```
**原因**: GStreamerパイプラインの問題
**解決方法**: センサーモードや解像度の調整

### **デバッグ方法**
1. **フレームカウント確認**: `frame N: tracked/lost`
2. **軌跡データ確認**: `traj.txt`の内容確認
3. **画像保存確認**: `traj.png`の生成確認

## カスタマイズ

### **座標軸の修正**
```python
# X軸を反転（現在の実装）
px = int((-x - cx) * scale + size / 2)

# Z軸を反転（必要に応じて）
py = int((z - cz) * scale + size / 2)
```

### **表示サイズの変更**
```python
# 2D表示サイズ（デフォルト）
canvas = _render_traj_2d(traj_xyz, size=800, margin=40)

# PNG保存サイズ（より高解像度）
canvas = _render_traj_2d(traj_xyz, size=1200, margin=60)
```

### **色の変更**
```python
# 軌跡線の色（BGR形式）
cv2.line(canvas, path[i-1], path[i], (0, 120, 255), 2)

# 始点・終点の色
cv2.circle(canvas, path[0], 5, (0, 200, 0), -1)    # 緑
cv2.circle(canvas, path[-1], 5, (0, 0, 255), -1)   # 赤
```

## 次のステップ

### **ROS 2統合**
- **トピック**: `/odom`, `/tf`, `/path`
- **可視化**: RViz2での3D軌跡表示
- **利点**: より高機能な可視化、インタラクティブ操作

### **3D表示**
- **matplotlib**: NumPy 2.x互換性問題で現在非対応
- **代替**: ROS 2 + RViz2で3D表示実現

### **IMU統合**
- **モード**: `OdometryMode.Inertial`（Visual-Inertial）
- **精度**: カメラ+IMUで精度向上

## 技術仕様

### **PyCuVSLAM設定**
```python
odo_cfg = cuvslam.Tracker.OdometryConfig(
    async_sba=False,
    enable_observations_export=False,
    enable_final_landmarks_export=False,
    horizontal_stereo_camera=False,
    odometry_mode=cuvslam.Tracker.OdometryMode.Mono,
)
```

### **カメラリグ構成**
```python
cam = cuvslam.Camera()
cam.size = [width, height]
cam.focal = [fx, fy]
cam.principal = [cx, cy]
cam.distortion = cuvslam.Distortion()
cam.distortion.model = cuvslam.Distortion.Model.Brown
cam.distortion.parameters = [k1, k2, 0.0, p1, p2]
cam.rig_from_camera = cuvslam.Pose3D()  # 単眼カメラ用
```

### **GStreamerパイプライン**
```bash
nvarguscamerasrc sensor_id=0 sensor_mode=4 ! \
video/x-raw(memory:NVMM), width=1280, height=720, framerate=60/1 ! \
nvvidconv ! video/x-raw, format=BGRx ! \
videoconvert ! video/x-raw, format=BGR ! \
appsink name=appsink emit-signals=true drop=true max-buffers=1 sync=false
```

## 参考情報

### **関連ドキュメント**
- `imx219キャリブレーション.md`: カメラキャリブレーション手順
- `sensor_config.py`: カメラ設定クラスの詳細
- `run_pycuvslam_gi.py`: メインスクリプトの実装

### **外部ツール**
- **evo**: TUM軌跡データの可視化・評価
  ```bash
  evo_traj tum traj.txt -p --plot_mode xyz
  ```

### **座標系参考**
- **PyCuVSLAM**: 右手系（X: 右、Y: 下、Z: 前）
- **ROS**: 右手系（X: 前、Y: 左、Z: 上）
- **注意**: 座標系の違いに注意が必要

## 動作確認済み機能

### **✅ 完了済み**
- IMX219カメラからのフレーム取得（GStreamer gi）
- カメラキャリブレーションパラメータの読み込み
- PyCuVSLAM単眼トラッキング
- 2D軌跡のリアルタイム表示
- TUM形式での軌跡データ出力
- PNG形式での軌跡画像保存

### **⚠️ 制限事項**
- 3D表示（matplotlib）: NumPy 2.x互換性問題で非対応
- ヘッドレス環境: ライブ表示はGUI環境が必要

---

**作成日**: 2025年1月27日  
**最終更新**: 2025年1月27日  
**対象バージョン**: PyCuVSLAM 0.2.0  
**環境**: Jetson Orin Nano Super (JetPack 6.2.1)
