# SDV Paper Digest

車載ソフトウェアやコネクテッドサービスの設計者向けに、論文がどの設計判断に役立つかを調べる日本語の調査スキルです。

**[調査指示を開く](SKILL.md)** · [レポート例](examples/report.md) · [JSON例](examples/report.json) · [保存先の設定例](examples/handoff.md)

## まず試す

CopilotやGrokbotなど、利用するエージェントに **SKILL.md 全文** を添付または貼り付け、続けて次のように依頼します。

> 過去7日間に公開された、通信断に備えて推論処理をクラウドから車内に戻す研究を最大3件調べてください。判断に使った遅延指標と、実車で検証した範囲を比べてください。保存や通知は不要です。

新着検索にはWeb検索または論文検索の機能が必要です。検索が使えない環境では、公開してよい論文やURLを渡し、手元の資料に限定した比較を依頼できます。会社では利用を許可されたツールと公開情報だけを使ってください。

Agent Skills対応環境では、このフォルダを sdv-paper-digest という名前で利用先のスキルディレクトリに置きます。呼び出し方は利用先に合わせてください。特定のモデル、APIキー、常駐サーバーは不要です。利用先の検索機能やモデルの料金・制限は別途適用されます。

## 対象と評価

[検索キーワード](templates/topics.yaml) は次の6分野に絞っています。

| 分野 | 研究を読むときの問い |
|---|---|
| SDV・車載ソフトウェア | OTAが途中で止まったら、どの状態まで戻れるか |
| AI × SDV | 車載AIが操作した結果をどう確認するか |
| コネクテッドカー | V2Xで誤警報の拡散をどこまで抑えられるか |
| 車両クラウド・分散システム | 通信が切れても車内で何を継続できるか |
| 数理最適化・制御理論 | 計算資源が限られていても処理期限を守れるか |
| 数理的信頼性・安全性 | どの仮定が崩れると安全性の保証が失われるか |

既定は直近48時間、70点以上から最大5件。新規性25点、実用性25点、信頼性20点、影響度15点、関連性15点です。先行研究をたどり、証明・シミュレーション・実車試験の違いを明示します。点数はエージェントの評価です。導入前に原典を確認してください。

## 保存と履歴は利用者が管理

結果はMarkdownと[JSON](schemas/report.schema.json)で返します。調査側には保存先の認証情報を渡しません。NotionやOneDriveへの書き込み、通知、定期実行は各自の環境で接続してください。[引き渡し例](examples/handoff.md)にはプロパティ対応表と依頼文があります。

過去の同形式のJSONを渡した場合だけ、前回までの結果を除外できます。履歴を渡さなければ、今回の候補内で重複を確認します。個人の出力はリポジトリ外か、Gitの管理対象外にした local/ に置いてください。

## Pythonで検証する場合

Python 3.11以降を使います。調査自体にPythonは不要です。以下は架空のデータを使い、標準出力に結果を返します。

```sh
python -m pip install -r requirements.txt
python scripts/digest.py examples/report.json
python scripts/digest.py examples/report.json --markdown
python scripts/digest.py examples/report.json --history examples/report.json
python -m unittest discover -s tests -v
```

最後の履歴照合例では同じ論文を渡すため選出は0件です。--history は複数回指定できます。--limit で件数を調整できます。形式、期間、得点合計を検証し、ID・DOI・正規化した題名で重複を除きます。原典の実在や記載内容の正しさは自動判定しません。

## 参考にしたスキル

- [imozuru](https://github.com/MaryCache/imozuru/tree/65f9067be23a07a82dbcd70dbc9fc67b9100302b) の[探索ルート](references/search-routes.md)を同梱しています。[MITライセンス](references/imozuru-LICENSE)は当該資料に適用されます。資料内のコマンドやファイル名は上流プロジェクト向けです。
- [anti-ai-writing-ja](https://github.com/ds-consultants/anti-ai-writing-ja) は利用環境に導入済みの場合だけ仕上げに使います。スキル本体と推敲例は同梱していません。
