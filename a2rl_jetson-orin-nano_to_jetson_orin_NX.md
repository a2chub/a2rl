# Jetson Orin NanoからJetson Orin NXへの開発環境移行ガイド

## 1. 目的
このドキュメントは、A2RLプロジェクトの開発環境をJetson Orin Nanoから**Jetson Orin NX (16GB)**へ移行する手順をまとめたものである。Jetson Orin Nano上で安定動作が確認されたカメラノード（`camera_node.py`）の状態を、新しい**Jetson Orin NX**環境で完全に再現することを目的とする。

## 2.【最重要】移行元のOrin Nanoでの最終準備
新環境へ移行する前に、現在のOrin Nano上で行った全ての変更がリモートリポジトリに保存されていることを確実にします。

1.  **作業内容の確認**:
    ```bash
    cd ~/a2rl
    git status
    # "nothing to commit, working tree clean" と表示されることを確認
    ```
    もし変更が残っている場合は、コミットしてください。

2.  **ブランチのプッシュ**: 現在のブランチ (`feature/camera-info`) の最新の状態をリモートにプッシュします。
    ```bash
    git push origin feature/camera-info
    ```

3.  **タグのプッシュ**: 安定版として作成したタグ `camera-stable-20250908` をリモートにプッシュします。**この操作は非常に重要です。**
    ```bash
    git push --tags
    ```

## 3. 新環境 (Jetson Orin NX) でのセットアップ

### 3.1. OSとROS2環境の構築
1.  **JetPackの書き込み**: Jetson Orin NXに対応したJetPack (例: 5.x or 6.x) をストレージに書き込みます。
2.  **ROS2 Humbleのインストール**: 公式手順に従い、ROS2 Humble (desktop) をインストールします。
3.  **必須パッケージのインストール**: `camera_node.py`が依存するライブラリをインストールします。
    ```bash
    sudo apt-get update
    sudo apt-get install -y \
        python3-gst-1.0 \
        ros-humble-cv-bridge \
        python3-opencv \
        libopencv-dev \
        python3-colcon-common-extensions
    ```

### 3.2. プロジェクトリポジトリのセットアップ
1.  **Gitリポジトリのクローン**:
    ```bash
    mkdir -p ~/a2rl
    cd ~/a2rl
    git clone <リポジトリのURL> .
    ```
2.  **作業ブランチへの切り替え**:
    ```bash
    git checkout feature/camera-info
    ```
3.  **安定版タグの存在確認**:
    ```bash
    git tag
    # "camera-stable-20250908" が表示されることを確認
    ```

## 4. 復元と動作確認

### 4.1. ハードウェアの確認
1.  IMX219カメラをJetson Orin NXのCSIポートに確実に接続します。
2.  以下のコマンドでカメラがOSに認識されていることを確認します。
    ```bash
    ls /dev/video*
    # /dev/video0 のようなデバイスファイルが表示されることを確認
    ```

### 4.2. カメラノードの起動
ターミナルを開き、確立された最終的な起動コマンドを実行します。

```bash
cd ~/a2rl
# ROS2環境のセットアップ
source /opt/ros/humble/setup.bash

# ノードの起動
python3 camera_node.py --ros-args \
  -p camera_info_url:='file:///home/nonsaya/a2rl/imx219_1280x720.yaml' \
  --remap /camera/image_raw:=/visual_slam/image_0 \
  --remap /camera/camera_info:=/visual_slam/camera_info_0
```
**注意**: `camera_info_url`のパス (`/home/nonsaya/`) は、新環境のユーザー名・パスに合わせて修正してください。

### 4.3. トピック配信の総合確認
別のターミナルを開き、以下のコマンドで動作を多角的に確認します。

```bash
# ROS2環境のセットアップ
source /opt/ros/humble/setup.bash

# 1. ノードが起動しているか確認
ros2 node list
# /imx219_mono_publisher が表示されることを確認

# 2. ノードがトピックを配信しているか確認
ros2 node info /imx219_mono_publisher
# Publicationsセクションに /visual_slam/image_0 と /visual_slam/camera_info_0 があることを確認

# 3. 各トピックが60Hzで配信されているか確認
ros2 topic hz /visual_slam/image_0
ros2 topic hz /visual_slam/camera_info_0

# 4. CameraInfoの内容（キャリブレーション値）が正しいか確認
ros2 topic echo --once /visual_slam/camera_info_0
```

## 5. トラブルシューティング
- **カメラが認識されない (`/dev/video0` がない)**:
  - カメラの物理的な接続（リボンケーブルの向きや挿し込み）を再確認してください。
  - `dmesg | grep imx219` を実行し、カーネルレベルでエラーが出ていないか確認してください。

- **`CameraInfo`の読み込みに失敗する**:
  - 起動コマンド内の `camera_info_url` のパスが絶対に正しいか、`ls -l <パス>` で確認してください。
  - YAMLファイルの読み取り権限があるか `ls -l` で確認してください。

- **`ros2` コマンドが `command not found` となる**:
  - `source /opt/ros/humble/setup.bash` を実行し忘れています。

## 6. 次のステップ
上記の確認が全て完了すれば、開発環境の移行は完了です。ここから、Docker上でのPyCuVSLAM統合 (Step 3) を再開します。
