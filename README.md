# AWS資格 学習ワークベンチ

旧版HTMLを保持したまま開発する新しい学習アプリです。開発版は `rebuild/v0.1-foundation` ブランチにあります。

## 構成
- `backend/`: FastAPI + SQLAlchemy + SQLite
- `frontend/`: React + TypeScript + Vite
- `backend/legacy_seed.json`: 旧版から移行した115用語・145問（4択／並べ替え／組み合わせ／ケーススタディ）
- 旧版 `AWS AIF・MLA 学習サイト.html` は削除・上書きしていません。

## Windowsでの起動

最も簡単なのは、リポジトリ直下の `start-windows.ps1` をPowerShellから実行する方法です。初回はPython仮想環境・依存関係・問題データを準備し、APIと画面を別ウィンドウで起動します。AI問題生成を使う場合は、先に `backend/.env.example` を `backend/.env` にコピーしてAPIキーを設定してください。`.env` はGit管理対象外で、起動スクリプトが読み込みます。

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\start-windows.ps1
```

手動で起動する場合は以下の手順です。手動起動では `.env` は自動読込されないため、AI機能を使う場合は `uvicorn` を実行する同じPowerShellで `AI_API_KEY` / `AI_PROVIDER` / `AI_MODEL` / `AI_BASE_URL` を環境変数として設定してください。

### 1. バックエンド（PowerShell）
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python seed_legacy.py
uvicorn app.main:app --reload
```
API仕様: http://localhost:8000/docs

### 2. フロントエンド（別のPowerShell）
```powershell
cd frontend
npm install
npm run dev
```
ブラウザ: http://localhost:5173

## AI問題生成
`backend/.env.example` を `backend/.env` にコピーし、`AI_API_KEY` を自分のプロバイダーキーに置き換えてください。APIキーをフロントエンドやGitHubへ登録しないでください。`.env` は `.gitignore` で除外されています。
```dotenv
AI_PROVIDER=openai
AI_API_KEY=あなたのAPIキー
AI_MODEL=gpt-4o-mini
AI_BASE_URL=https://api.openai.com/v1

# Claudeを使う場合
# AI_PROVIDER=anthropic
# AI_MODEL=claude-sonnet-4-5
# AI_BASE_URL=https://api.anthropic.com/v1
```
AI生成問題は自動的に未承認で保存されます。APIキー未設定でも、手動作成と外部JSONインポートは利用できます。

## 現在の移行範囲と注意
- 旧版から用語115件と問題145件（OQ・XQ・INT、ケーススタディの各小問を含む）を抽出し、再実行可能なseedとして保存しました。統合模擬試験は旧版仕様どおり全65問（採点対象50問＋調査用15問）。INTの調査問題15件とXQの代替調査候補15件を区別して保持し、直近2回の出題をできるだけ避けます。
- 旧版のブラウザ履歴はHTMLソースに含まれないため、別途エクスポートが必要です。旧版HTMLを開いた状態でブラウザの開発者ツール(Console)に `tools/export_legacy_browser_data.js` の内容を貼り付けて実行すると、`aws_wrong`・`aws_memos`・`aws_hist`・`aws_intHist` をJSONに保存できます。そのJSONを新アプリの「AI・JSON取り込み」画面から選ぶと、誤答ノートと個人メモは新しいメモ画面にも移行し、元データもアーカイブします。旧版の `aws_hist` / `aws_intHist` は原形を保ってアーカイブし、旧版の履歴には時刻や正誤が含まれないため、正確な解答履歴としては再構成しません。旧版HTMLとブラウザ保存データは削除しないでください。
- 4択・並べ替え・組み合わせ・ケーススタディ、範囲別演習、50/100問模擬試験、分野配分付き統合模試、無限連鎖、用語検索、間違いノート、個人メモ、解答履歴・受験履歴を移植しています。
- AIFを優先し、MLAデータは保持します。固定回数の出題周期は使わず、回答履歴に応じて復習間隔を調整します。

## 追加ドキュメント
- [外部AI問題のJSON形式](docs/question-format.md)
- [旧版ブラウザデータの安全な移行](docs/legacy-migration.md)

## テスト
```powershell
cd backend
pytest -q
```
