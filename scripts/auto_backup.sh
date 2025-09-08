#!/bin/bash
# A2RL プロジェクト自動バックアップ・復元システム
# 使用方法: ./auto_backup.sh {create|restore|list|cleanup} [description|backup_name]

set -e

# 設定
PROJECT_DIR="/home/nonsaya/a2rl"
BACKUP_DIR="/home/nonsaya/a2rl_backups"
LOG_FILE="/home/nonsaya/a2rl_backups/backup.log"
DOCKER_IMAGES_DIR="/home/nonsaya/a2rl_docker_images"

# ディレクトリ作成
mkdir -p "$BACKUP_DIR"
mkdir -p "$DOCKER_IMAGES_DIR"

# ログ関数
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a "$LOG_FILE"
}

# ヘルプ表示
show_help() {
    cat << EOF
A2RL プロジェクト自動バックアップ・復元システム

使用方法:
  $0 create [description]     - 現在の状態をバックアップ
  $0 restore <backup_name>    - 指定したバックアップに復元
  $0 list                     - バックアップ一覧表示
  $0 cleanup                  - 古いバックアップを削除
  $0 docker-save <stage>      - Dockerイメージを保存
  $0 docker-load <backup_name> - Dockerイメージを復元
  $0 help                     - このヘルプを表示

例:
  $0 create "カメラ実装前"
  $0 restore "backup_20250127_140000_カメラ実装前"
  $0 docker-save "step1_camera"
  $0 docker-load "docker_step1_camera_20250127_140000"

EOF
}

# バックアップ作成
create_backup() {
    local description="${1:-manual_backup}"
    local timestamp=$(date +"%Y%m%d_%H%M%S")
    local backup_name="backup_${timestamp}_${description}"
    local backup_path="${BACKUP_DIR}/${backup_name}"
    
    log "バックアップ開始: $backup_name"
    
    # プロジェクト全体をコピー（除外ファイルあり）
    rsync -av --exclude='.git' \
          --exclude='node_modules' \
          --exclude='build' \
          --exclude='install' \
          --exclude='log' \
          --exclude='*.pyc' \
          --exclude='__pycache__' \
          --exclude='*.log' \
          "$PROJECT_DIR/" "$backup_path/"
    
    # メタデータ保存
    cat > "${backup_path}/metadata.json" << EOF
{
    "timestamp": "$timestamp",
    "description": "$description",
    "backup_path": "$backup_path",
    "project_dir": "$PROJECT_DIR",
    "created_by": "auto_backup.sh"
}
EOF
    
    # バックアップサイズ計算
    local size=$(du -sh "$backup_path" | cut -f1)
    
    log "バックアップ完了: $backup_name (サイズ: $size)"
    echo "バックアップ作成完了: $backup_name"
    return 0
}

# 復元
restore_backup() {
    local backup_name="$1"
    local backup_path="${BACKUP_DIR}/${backup_name}"
    
    if [ -z "$backup_name" ]; then
        echo "エラー: バックアップ名を指定してください"
        echo "使用可能なバックアップ:"
        list_backups
        return 1
    fi
    
    if [ ! -d "$backup_path" ]; then
        log "エラー: バックアップが見つかりません: $backup_name"
        echo "エラー: バックアップが見つかりません: $backup_name"
        return 1
    fi
    
    log "復元開始: $backup_name"
    
    # 現在の状態をバックアップ
    current_backup=$(create_backup "before_restore_$(date +%H%M%S)")
    
    # プロジェクトを削除して復元
    rm -rf "$PROJECT_DIR"/*
    cp -r "$backup_path"/* "$PROJECT_DIR/"
    
    log "復元完了: $backup_name (復元前: $current_backup)"
    echo "復元完了: $backup_name"
    echo "復元前の状態は保存済み: $current_backup"
    return 0
}

# バックアップ一覧表示
list_backups() {
    echo "利用可能なバックアップ:"
    echo "=========================================="
    
    if [ ! -d "$BACKUP_DIR" ] || [ -z "$(ls -A "$BACKUP_DIR")" ]; then
        echo "バックアップが見つかりません"
        return 0
    fi
    
    # バックアップをタイムスタンプ順でソートして表示
    for backup_dir in "$BACKUP_DIR"/backup_*; do
        if [ -d "$backup_dir" ]; then
            local backup_name=$(basename "$backup_dir")
            local metadata_file="${backup_dir}/metadata.json"
            
            if [ -f "$metadata_file" ]; then
                local timestamp=$(jq -r '.timestamp' "$metadata_file" 2>/dev/null || echo "unknown")
                local description=$(jq -r '.description' "$metadata_file" 2>/dev/null || echo "unknown")
                local size=$(du -sh "$backup_dir" | cut -f1)
                
                printf "%-40s | %s | %s | %s\n" \
                    "$backup_name" \
                    "$timestamp" \
                    "$description" \
                    "$size"
            else
                local size=$(du -sh "$backup_dir" | cut -f1)
                printf "%-40s | %s | %s | %s\n" \
                    "$backup_name" \
                    "unknown" \
                    "legacy" \
                    "$size"
            fi
        fi
    done | sort -k2 -r
}

# 古いバックアップ削除
cleanup_old_backups() {
    local days=${1:-7}
    
    log "古いバックアップ削除開始 (${days}日以上前)"
    
    # 指定日数より古いバックアップを削除
    find "$BACKUP_DIR" -name "backup_*" -type d -mtime +$days -exec rm -rf {} \;
    
    # 空のディレクトリを削除
    find "$BACKUP_DIR" -type d -empty -delete
    
    log "古いバックアップ削除完了"
    echo "古いバックアップを削除しました (${days}日以上前)"
}

# Dockerイメージ保存
docker_save() {
    local stage="$1"
    local timestamp=$(date +"%Y%m%d_%H%M%S")
    local image_name="a2rl_${stage}"
    local backup_name="docker_${stage}_${timestamp}"
    local image_file="${DOCKER_IMAGES_DIR}/${backup_name}.tar"
    
    if [ -z "$stage" ]; then
        echo "エラー: Dockerステージを指定してください"
        echo "利用可能なステージ: base, step1_camera, step2_imu, step3_slam, step4_control, step5_pathfinding, final"
        return 1
    fi
    
    log "Dockerイメージ保存開始: $stage"
    
    # Dockerイメージをビルド
    docker build --target "$stage" -t "$image_name" .
    
    # Dockerイメージをファイルに保存
    docker save "$image_name" -o "$image_file"
    
    # メタデータ保存
    cat > "${DOCKER_IMAGES_DIR}/${backup_name}_metadata.json" << EOF
{
    "timestamp": "$timestamp",
    "stage": "$stage",
    "image_name": "$image_name",
    "image_file": "$image_file"
}
EOF
    
    local size=$(du -sh "$image_file" | cut -f1)
    log "Dockerイメージ保存完了: $backup_name (サイズ: $size)"
    echo "Dockerイメージ保存完了: $backup_name"
}

# Dockerイメージ復元
docker_load() {
    local backup_name="$1"
    local image_file="${DOCKER_IMAGES_DIR}/${backup_name}.tar"
    local metadata_file="${DOCKER_IMAGES_DIR}/${backup_name}_metadata.json"
    
    if [ -z "$backup_name" ]; then
        echo "エラー: バックアップ名を指定してください"
        echo "利用可能なDockerバックアップ:"
        ls -la "$DOCKER_IMAGES_DIR"/*.tar 2>/dev/null | awk '{print $9}' | sed 's/.*\///' | sed 's/\.tar$//'
        return 1
    fi
    
    if [ ! -f "$image_file" ]; then
        log "エラー: Dockerイメージファイルが見つかりません: $image_file"
        echo "エラー: Dockerイメージファイルが見つかりません: $image_file"
        return 1
    fi
    
    log "Dockerイメージ復元開始: $backup_name"
    
    # Dockerイメージを読み込み
    docker load -i "$image_file"
    
    # メタデータからイメージ名を取得
    if [ -f "$metadata_file" ]; then
        local image_name=$(jq -r '.image_name' "$metadata_file")
        echo "Dockerイメージ復元完了: $image_name"
        echo "使用例: docker run -it $image_name"
    else
        echo "Dockerイメージ復元完了: $backup_name"
    fi
    
    log "Dockerイメージ復元完了: $backup_name"
}

# メイン処理
case "${1:-help}" in
    "create")
        create_backup "$2"
        ;;
    "restore")
        restore_backup "$2"
        ;;
    "list")
        list_backups
        ;;
    "cleanup")
        cleanup_old_backups "$2"
        ;;
    "docker-save")
        docker_save "$2"
        ;;
    "docker-load")
        docker_load "$2"
        ;;
    "help"|*)
        show_help
        ;;
esac






