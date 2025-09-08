# A2RL Step 0: Isaac ROS環境構築

## 概要
A2RLプロジェクト用のIsaac ROS開発環境を構築する手順を説明します。

## 前提条件
- Jetson Orin Nano 8GB
- JetPack 6.2 インストール済み
- Ubuntu 20.04+

## 構築手順

### 1. 初期依存関係のインストール

```bash
# Python3とpipのインストール
sudo apt-get install python3-pip

# JetPack（既にインストール済み）
# sudo apt-get install nvidia-jetpack

# Jetson統計ツールのインストール
sudo pip3 install jetson-stats

# Git LFSのインストール
sudo apt-get install git-lfs
```

### 2. Docker環境の確認

JetPack 6.2にはDockerが含まれているため、追加インストールは不要です。

```bash
# Dockerのバージョン確認
docker --version

# Dockerサービスの状態確認
sudo systemctl status docker

# ユーザーをdockerグループに追加（既に完了済み）
groups $USER
```

### 3. Docker設定の更新

```bash
# Docker設定ファイルの更新
sudo tee /etc/docker/daemon.json > /dev/null <<EOF
{
    "runtimes": {
        "nvidia": {
            "args": [],
            "path": "nvidia-container-runtime"
        }
    },
    "default-runtime": "nvidia"
}
EOF

# Docker再起動
sudo systemctl restart docker
```

### 4. CDI設定の作成

JetPack 6.2では、NVIDIA Container ToolkitのCDI設定が必要です。

```bash
# CDIディレクトリの作成
sudo mkdir -p /etc/cdi

# CDI設定ファイルの生成
sudo nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml

# Docker再起動
sudo systemctl restart docker
```

### 5. Isaac ROSワークスペースの作成

```bash
# ワークスペースディレクトリの作成
mkdir -p ~/workspaces/isaac_ros-dev/src

# 環境変数の設定
echo "export ISAAC_ROS_WS=${HOME}/workspaces/isaac_ros-dev/" >> ~/.bashrc
source ~/.bashrc
```

### 6. Isaac ROS Common Packageのクローン

```bash
# ワークスペースに移動
cd ${ISAAC_ROS_WS}/src

# Isaac ROS Commonをクローン
git clone https://github.com/NVIDIA-ISAAC-ROS/isaac_ros_common.git
```

### 7. 永続的なDockerコンテナの作成

```bash
# 永続的なIsaac ROSコンテナを作成
docker run -it --name isaac_ros_dev-persistent \
  -v ~/workspaces/isaac_ros-dev:/workspaces/isaac_ros-dev \
  --restart=unless-stopped \
  isaac_ros_dev-aarch64 /bin/bash
```

## 使用方法

### コンテナの起動・停止

```bash
# コンテナを起動
docker start isaac_ros_dev-persistent

# コンテナに接続
docker exec -it isaac_ros_dev-persistent /bin/bash

# コンテナを停止
docker stop isaac_ros_dev-persistent
```

### 複数ターミナルからの同時アクセス

```bash
# ターミナル1
docker exec -it isaac_ros_dev-persistent /bin/bash

# ターミナル2（別のターミナル）
docker exec -it isaac_ros_dev-persistent /bin/bash

# ターミナル3（さらに別のターミナル）
docker exec -it isaac_ros_dev-persistent /bin/bash
```

## 動作確認

### コンテナ内での確認

```bash
# ROS2のバージョン確認
echo $ROS_DISTRO
# 出力: humble

# ワークスペースの確認
pwd
# 出力: /workspaces/isaac_ros-dev

# ROS2コマンドの確認
ros2 --version
```

### コンテナの状態確認

```bash
# 実行中のコンテナを確認
docker ps

# すべてのコンテナを確認
docker ps -a
```

## 利点

### 永続化
- インストールしたパッケージや設定が保存される
- コンテナを再起動しても設定が保持される

### 複数ターミナル対応
- 複数のターミナルから同時アクセス可能
- 並行作業やデバッグが効率的

### ワークスペース同期
- ホストとコンテナ間でファイルが自動同期
- エディタでの編集がコンテナ内に即座に反映

## トラブルシューティング

### コンテナが起動しない場合

```bash
# コンテナのログを確認
docker logs isaac_ros_dev-persistent

# コンテナを再作成
docker rm isaac_ros_dev-persistent
docker run -it --name isaac_ros_dev-persistent \
  -v ~/workspaces/isaac_ros-dev:/workspaces/isaac_ros-dev \
  --restart=unless-stopped \
  isaac_ros_dev-aarch64 /bin/bash
```

### CDIエラーが発生する場合

```bash
# CDI設定を再生成
sudo nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml

# Docker再起動
sudo systemctl restart docker
```

## 次のステップ

Isaac ROS環境が構築できたら、Step 1（カメラシステム実装）に進みます：

1. IMX219モノクロカメラのROS2統合
2. 1280x720 60fps配信
3. キャリブレーション対応

## 参考資料

- [Isaac ROS公式ドキュメント](https://nvidia-isaac-ros.github.io/)
- [Dockerの入り方.md](./dockerの入り方.md)
- [到達目標.md](./到達目標.md)
