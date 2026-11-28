# データサイエンスタイピング

データサイエンスのNotebookから抽出したPythonコードや日本語の説明文で、タイピングを練習する教材です。

## 使い方

`typing_practice.html`をブラウザで開くと練習できます。サーバーの起動やPythonのインストールは不要です。練習データはHTML内に含まれています。

種類や元のNotebookで問題を絞り込み、入力の正確さや速度を確認できます。

## ファイル構成

```text
.
├── README.md
├── .gitignore
├── typing_practice.html           # ブラウザで使う練習画面
├── make_typing_materials.py       # 教材の再生成スクリプト
├── notebooks/                    # 抽出元のNotebook（3ファイル）
├── data/
│   ├── typing_practice_data.json  # 抽出した練習データ
│   └── typing_practice_data.csv   # 表計算ソフト向けのデータ
└── docs/
    └── typing_practice_README.md  # 生成データの件数・内訳
```

## 教材の再生成

Python 3を使用します。スクリプトは標準ライブラリのみで動作するため、追加パッケージのインストールは不要です。元のNotebookを実行する必要もありません。

プロジェクトのフォルダで実行してください。

```sh
python3 make_typing_materials.py
```

`notebooks/`内の3つのNotebookを読み取り、練習画面、JSON、CSV、件数の説明書を更新します。生成ファイルもリポジトリに含めるため、ダウンロード後すぐに練習できます。

Notebook自体の実行に必要なライブラリや元の競技データは、この教材の再生成には使用しません。

## GitHubへのアップロード

GitHubで空のリポジトリを作成した後、このフォルダで次を実行してください。`YOUR_ACCOUNT`と`YOUR_REPOSITORY`は作成したリポジトリに置き換えます。

```sh
git init
git add .
git status
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/YOUR_ACCOUNT/YOUR_REPOSITORY.git
git push -u origin main
```

Pythonのキャッシュ、仮想環境、環境変数ファイルなどは`.gitignore`で除外しています。
