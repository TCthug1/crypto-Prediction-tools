# AI価格予測ツール セットアップ手順

## 構成
- backend/ → Python FastAPI（Renderにデプロイ）
- frontend/ → HTML（Netlifyにデプロイ）

---

## STEP 1: バックエンドをRenderにデプロイ

1. https://github.com にアクセスしてアカウント作成
2. 新しいリポジトリを作成（例：crypto-predictor-api）
3. backendフォルダの中身をアップロード
4. https://render.com にアクセスしてアカウント作成
5. 「New Web Service」→ GitHubリポジトリを選択
6. 以下を設定:
   - Build Command: pip install -r requirements.txt
   - Start Command: uvicorn main:app --host 0.0.0.0 --port $PORT
7. デプロイ完了後、URLをメモ（例：https://crypto-predictor-api.onrender.com）

---

## STEP 2: フロントエンドのAPI URLを設定

frontend/index.html の以下の行を書き換える:

```
const API_BASE = "YOUR_API_URL_HERE";
```

↓

```
const API_BASE = "https://crypto-predictor-api.onrender.com";
```

---

## STEP 3: フロントエンドをNetlifyにデプロイ

1. https://netlify.com にアクセスしてアカウント作成
2. frontendフォルダをドラッグ&ドロップ
3. URLが発行されて完成

---

## 動作確認

ブラウザで以下にアクセス:
https://your-api-url.onrender.com/predict/XRP

正常なJSONが返ってくればOK

---

## 次のステップ（オプション）

- ログイン機能: Supabase
- 決済機能: Stripe
- ドメイン設定: Cloudflare
