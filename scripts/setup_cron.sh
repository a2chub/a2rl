#!/bin/bash
# A2RL プロジェクト用 cronジョブ設定スクリプト

set -e

SCRIPT_DIR="/home/nonsaya/a2rl/scripts"
BACKUP_SCRIPT="$SCRIPT_DIR/auto_backup.sh"
CRON_FILE="/tmp/a2rl_cron"

echo "A2RL プロジェクト用 cronジョブ設定中..."

# 現在のcrontabをバックアップ
crontab -l > /tmp/crontab_backup_$(date +%Y%m%d_%H%M%S) 2>/dev/null || true

# A2RL用のcronジョブを作成
cat > "$CRON_FILE" << EOF
# A2RL プロジェクト自動バックアップ設定
# 毎時バックアップ（作業中の状態を保存）
0 * * * * $BACKUP_SCRIPT create "hourly_\$(date +\\%H)" >> /home/nonsaya/a2rl_backups/cron.log 2>&1

# 毎日深夜2時にクリーンアップ（7日分保持）
0 2 * * * $BACKUP_SCRIPT cleanup 7 >> /home/nonsaya/a2rl_backups/cron.log 2>&1

# 毎週日曜日深夜3時に週次バックアップ
0 3 * * 0 $BACKUP_SCRIPT create "weekly_\$(date +\\%Y\\%m\\%d)" >> /home/nonsaya/a2rl_backups/cron.log 2>&1

# 毎月1日深夜4時に月次バックアップ
0 4 1 * * $BACKUP_SCRIPT create "monthly_\$(date +\\%Y\\%m)" >> /home/nonsaya/a2rl_backups/cron.log 2>&1
EOF

# 既存のcrontabに追加
if crontab -l 2>/dev/null | grep -q "A2RL プロジェクト"; then
    echo "既存のA2RL cronジョブを更新中..."
    # 既存のA2RL関連のcronジョブを削除
    crontab -l 2>/dev/null | grep -v "A2RL プロジェクト" | grep -v "$BACKUP_SCRIPT" > /tmp/crontab_temp || true
    # 新しいcronジョブを追加
    cat /tmp/crontab_temp "$CRON_FILE" | crontab -
    rm -f /tmp/crontab_temp
else
    echo "新しいA2RL cronジョブを追加中..."
    # 既存のcrontabに新しいジョブを追加
    (crontab -l 2>/dev/null; cat "$CRON_FILE") | crontab -
fi

# 設定確認
echo "設定されたcronジョブ:"
crontab -l | grep -A 10 "A2RL プロジェクト"

echo ""
echo "cronジョブ設定完了！"
echo ""
echo "設定内容:"
echo "- 毎時: 作業中の状態をバックアップ"
echo "- 毎日深夜2時: 7日以上古いバックアップを削除"
echo "- 毎週日曜深夜3時: 週次バックアップ"
echo "- 毎月1日深夜4時: 月次バックアップ"
echo ""
echo "ログファイル: /home/nonsaya/a2rl_backups/cron.log"
echo ""
echo "手動バックアップ: $BACKUP_SCRIPT create \"説明\""
echo "復元: $BACKUP_SCRIPT restore \"バックアップ名\""
echo "一覧表示: $BACKUP_SCRIPT list"
