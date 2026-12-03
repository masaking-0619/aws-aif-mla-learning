# 問題JSON形式

外部AIで問題を作り、「AI・JSON取り込み」から読み込むときの仕様です。最上位は `{"questions":[...]}` としてください。取り込んだ問題は必ず未承認で保存されます。

## 共通項目
- `exam`: `A`（AIF）または `M`（MLA）
- `domain`: 分野名
- `topic`: 任意のトピック
- `kind`: `mc` / `ordering` / `matching` / `case`
- `prompt`: 問題文
- `answer`: 正解（形式別に `mc` は選択肢文字列、それ以外は `ordering` 等の識別文字列）
- `explanation`: 解説
- `difficulty`: 1〜5
- `approved`: インポート時は無視され、必ず false

## 4択
```json
{
  "exam": "A",
  "domain": "生成AI",
  "kind": "mc",
  "prompt": "RAGの主な目的はどれですか。",
  "options": ["外部情報を検索して回答に利用する", "モデルを量子化する"],
  "answer": "外部情報を検索して回答に利用する",
  "explanation": "検索結果をコンテキストとして生成モデルへ渡します。",
  "difficulty": 2
}
```

## 並べ替え
```json
{
  "exam": "A",
  "domain": "機械学習",
  "kind": "ordering",
  "prompt": "機械学習の工程を正しい順番に並べてください。",
  "options": [],
  "answer": "ordering",
  "explanation": "課題定義から始め、評価後にデプロイします。",
  "structure": {
    "items": ["課題定義", "データ準備", "学習", "評価", "デプロイ"],
    "correct_order": [0, 1, 2, 3, 4]
  }
}
```
`correct_order` は `items` の0始まりの添字で表します。

## 組み合わせ
```json
{
  "exam": "A",
  "domain": "AWS AI",
  "kind": "matching",
  "prompt": "用途とサービスを正しく組み合わせてください。",
  "options": [],
  "answer": "matching",
  "explanation": "各サービスの役割を確認してください。",
  "structure": {
    "pairs": [
      {"left": "音声の文字起こし", "right": "Amazon Transcribe"},
      {"left": "テキスト読み上げ", "right": "Amazon Polly"}
    ]
  }
}
```

## ケーススタディ
```json
{
  "exam": "A",
  "domain": "AWS AI",
  "kind": "case",
  "prompt": "次のシナリオに基づいて回答してください。",
  "options": [],
  "answer": "case",
  "explanation": "各設問の解説です。",
  "structure": {
    "scenario": "企業が社内文書を検索する生成AIアシスタントを構築します。",
    "subquestions": [
      {
        "prompt": "文書の更新をモデル再学習なしで反映する方法はどれですか。",
        "options": ["RAG", "モデルの量子化"],
        "answer": "RAG",
        "explanation": "外部文書を検索して回答時に参照します。"
      }
    ]
  }
}
```

## 外部AIに問題を作らせる指示例
次の要件で、AWS AIFのオリジナル学習問題をJSONで作成してください。実際の試験問題の再現・流出問題の転載はせず、AWS公式ドキュメントで確認できる内容を優先してください。共通項目と4種類の `kind` の構造に従い、問題文・正解・誤答選択肢・解説を整合させてください。最上位は `{"questions":[...]}` とし、MarkdownのコードフェンスやJSON以外の説明は付けないでください。
