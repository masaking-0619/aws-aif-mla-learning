# AWS資格 学習ワークベンチ

旧版HTMLを保持したまま開発する新しい学習アプリです。開発版は `rebuild/v0.1-foundation` ブランチにあります。

## 構成
- `backend/`: FastAPI + SQLAlchemy + SQLite
- `frontend/`: React + TypeScript + Vite
- `backend/legacy_seed.json`: 旧版から移行した115用語・46問
- 旧版 `AWS AIF・MLA 学習サイト.html` は削除・上書きしていません。

## Windowsでの起動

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
`backend/.env.example` を参考に、バックエンドを起動するPowerShellで環境変数を設定してください。APIキーをフロントエンドやGitHubへ登録しないでください。
```powershell
$env:AI_API_KEY="あなたのAPIキー"
$env:AI_MODEL="gpt-4o-mini"
$env:AI_BASE_URL="https://api.openai.com/v1"
```
AI生成問題は自動的に未承認で保存されます。APIキー未設定でも、手動作成と外部JSONインポートは利用できます。

## 現在の移行範囲と注意
- 旧版から用語115件とオリジナル問題46件を抽出し、再実行可能なseedとして保存しました。
- 旧版のlocalStorage/IndexedDBにある個人の解答履歴・メモはHTMLソースに含まれないため、このseedには含まれません。旧版HTMLとブラウザ保存データを消さないでください。履歴移行ウィザードは別途実装が必要です。
- 現在の演習画面は4択形式を中心に実装中です。旧版の並べ替え・組み合わせ・ケーススタディ、統合模試、間違いノートの全挙動はまだ移植完了ではありません。
- AIFを優先し、MLAデータは保持します。固定回数の出題周期は使わず、回答履歴に応じて復習間隔を調整します。

## テスト
```powershell
cd backend
pytest -q
```
