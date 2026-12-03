# 冷静な移行計画 / Rebuild status

## 方針
- 既存 `AWS AIF・MLA 学習サイト.html` は削除・上書きしない。
- 開発は `rebuild/v0.1-foundation` ブランチで実施し、main には直接変更を入れない。
- 最初はローカルPC + FastAPI + SQLite。後から PostgreSQL / AWS に移行可能な構造にする。
- AIFを優先し、MLAの既存データは保持する。
- 5周期など固定回数のローテーションは採用しない。正誤・連続正解・最終出題日時・難易度を使って復習間隔を調整する。
- AI生成問題は初期状態で未承認とし、確認後に演習対象へ追加する。

## 実装済み（基盤）
- SQLAlchemyによるSQLite永続化
- 問題登録・一覧・JSONインポート/エクスポートAPI
- 解答履歴と可変復習間隔の記録
- ヘルスチェックと学習統計API

## 未実装
- 旧HTMLの全機能移植（模擬試験、範囲別、用語検索、統合模試、間違いノート、無限連鎖、複数問題形式）
- 旧localStorage / IndexedDBの安全な移行ウィザード
- React画面
- AIプロバイダー連携（サーバー側のAPIキー設定、生成、検証、承認）
- 自動テスト・Windows起動スクリプト

## 起動（バックエンドのみ）
`cd backend` → `python -m venv .venv` → 仮想環境を有効化 → `pip install -r requirements.txt` → `uvicorn app.main:app --reload`

API: `http://localhost:8000/docs`
