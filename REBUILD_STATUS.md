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


## 2026-12-03 追加実装
- 旧版RAWから115用語、OQから46問を抽出してseed化（既存IDをスキップするため再実行可能）。
- 旧版ブラウザデータ（aws_wrong / aws_memos / aws_hist / aws_intHist）のローカルJSON出力ヘルパーと、新DBへの安全なアーカイブAPIを追加。
- 問題承認API、復習対象API、間違いノートAPI、解答履歴APIを追加。
- フルバックアップ／復元APIを追加。問題・解答履歴・復習状態・用語・旧版アーカイブをJSONに含める。
- React画面に問題バンク、演習、手動作成、AI生成、外部JSON取込、用語検索、間違いノート、復習優先出題を追加。
- Windows用 `start-windows.ps1` を追加。
- GitHub Actions: 最新の確認済み実行でフロントエンドbuild成功、バックエンドpytest成功。

## なお未完了
- 旧版の並べ替え・組み合わせ・ケーススタディ問題形式の完全移植。
- 旧版の統合模擬試験・無限連鎖モードの完全移植。
- 旧版の個人履歴アーカイブを、復習履歴・個人メモとして新画面に再構成する処理（現在はデータを安全に保管）。
- AI生成問題の品質検査・類似問題検出・AWS公式情報に基づく検証フロー。
- ブラウザでの実利用テスト、配布用パッケージ作成。
