# Isaac ROS Docker環境への入り方

## 概要
Isaac ROSのDockerコンテナ環境に入る方法を説明します。

## 方法1: 新しいターミナルでコンテナに接続

### 手順
1. **新しいターミナルを開く**（現在のターミナルとは別に）

2. **実行中のコンテナを確認**
```bash
docker ps
```

3. **コンテナに接続**
```bash
docker exec -it <コンテナ名またはID> /bin/bash
```

### 例
```bash
# コンテナ一覧を確認
docker ps

# 出力例:
# CONTAINER ID   IMAGE                    COMMAND   CREATED   STATUS   PORTS   NAMES
# abc123def456   isaac_ros_dev-aarch64   "/bin/bash"   2 hours ago   Up 2 hours   isaac_ros_dev-aarch64-container

# コンテナに接続
docker exec -it isaac_ros_dev-aarch64-container /bin/bash
```

## 方法2: コンテナを再起動して入る

### 手順
1. **現在のコンテナから出る**
```bash
exit
```

2. **Isaac ROSコンテナを起動**
```bash
cd ~/workspaces/isaac_ros-dev/src/isaac_ros_common
./scripts/run_dev.sh
```

## 方法3: 永続的なコンテナを使用（推奨）

### 永続的なコンテナの作成
```bash
docker run -it --name isaac_ros_dev-persistent \
  -v ~/workspaces/isaac_ros-dev:/workspaces/isaac_ros-dev \
  --restart=unless-stopped \
  isaac_ros_dev-aarch64 /bin/bash
```

### 永続的なコンテナの使用方法
1. **コンテナを起動**
```bash
docker start isaac_ros_dev-persistent
```

2. **コンテナに接続**
```bash
docker exec -it isaac_ros_dev-persistent /bin/bash
```

3. **コンテナを停止**
```bash
docker stop isaac_ros_dev-persistent
```

### 利点
- **永続化**: インストールしたパッケージや設定が保存される
- **複数ターミナル対応**: 複数のターミナルから同時アクセス可能
- **自動再起動**: `--restart=unless-stopped`で自動再起動設定

## 方法4: 既存のコンテナがある場合

### 手順
1. **停止中のコンテナを確認**
```bash
docker ps -a
```

2. **コンテナを起動して接続**
```bash
docker start <コンテナ名またはID>
docker exec -it <コンテナ名またはID> /bin/bash
```

## 複数ターミナルからの同時アクセス

### 同時アクセス方法
```bash
# ターミナル1
docker exec -it isaac_ros_dev-persistent /bin/bash

# ターミナル2（別のターミナル）
docker exec -it isaac_ros_dev-persistent /bin/bash

# ターミナル3（さらに別のターミナル）
docker exec -it isaac_ros_dev-persistent /bin/bash
```

### 利点
- **並行作業**: 複数のターミナルで同時に作業可能
- **デバッグ**: 一つのターミナルでログ監視、もう一つでコマンド実行
- **開発効率**: 複数のプロセスを同時に実行可能

## 注意事項

- コンテナ内では`docker`コマンドは利用できません
- コンテナ内では`ROS_DISTRO=humble`が設定されています
- ワークスペースは`/workspaces/isaac_ros-dev/`にマウントされています
- ホストの`~/workspaces/isaac_ros-dev/`とコンテナ内の`/workspaces/isaac_ros-dev/`が同期されます
- 永続的なコンテナ（`isaac_ros_dev-persistent`）を使用することを推奨します

## 確認方法

コンテナ内にいることを確認するには：
```bash
echo $ROS_DISTRO
# 出力: humble

pwd
# 出力: /workspaces/isaac_ros-dev

ros2 --version
# ROS2のバージョンが表示される
```
