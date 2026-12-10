# 第7回 解答

## 演習

<!-- アカウント ID・メールアドレス・トークン・パスワード・画面の URL は書かないでください。`aws sts get-caller-identity` の `Arn` にはメールアドレスが含まれるので貼りません。plan は、problem.md の STEP 3 の手順 5 のコマンド（`terraform show -no-color day7.tfplan | sed ...`）の結果から貼ります。終わらなかった STEP は、空欄のままでかまいません。 -->

- STEP 3 の plan の最後の行：
- STEP 3 の plan のうち、`aws_lambda_function.chat` のブロック（`# aws_lambda_function.chat will be created` の行から、対応する `}` まで）：

```text

```

- STEP 4 の apply の最後の行：
- STEP 4 の `cloudfront_distribution_id`：
- STEP 5 のログイン前の API の結果（`curl` の 1 行目）：
- STEP 5 の Lambda のログ（STEP 5 の手順 7 のコマンドで表示された行）：

```text

```

- 気づき・疑問：

## 宿題

<!-- 基礎・実装・発展1・発展2の順に進め、できたところまで書いて提出します。 -->

- どこまで進んだか：基礎 / 実装 
- やったこと：まず基礎としてデプロイした。
- 基礎の記録（動作・公開範囲・構成・月額試算。実装・発展1・発展2 は下の欄に書きます）：
- AI ツールを使った箇所と、自分で確かめた範囲：terraformのファイルを読んで、処理について学んだ。また、そのコードを読むためにgithub copilotを活用した。
- 気づき・疑問：権限の割り当てのところがどのように行われているかわからなかったが、基本的なresourceなどの意味を理解すれば意外に読めることに気づいた。

### 実装 の記録

<!-- 実装まで進んだら書きます。 -->

- 変更したところと理由：lambda/index.pyの返答の最大長を512から1024に変更した。理由としてはLoRAについての説明を求めたところ、回答が途中で途切れてしまったので、返答長を伸ばそうと考えたから。また、変化が定量的に計りやすいから。
- plan の差分（最後の行と、変わるリソース）：Saved the plan to: day7.tfplan　aws_lambda_function.chat
- 変更の前後の結果（同じ質問での違い）：返答トークン数が増え、さらに長い文章が返ってくるようになった。
- 戻し方と、戻した結果：コードを変更し、再度デプロイすれば戻る。その場合返答は短くなった。

### 発展1 の記録

<!-- 発展1 まで進んだら書きます。API キーは書きません。 -->

- 接続先と、使ったモデル：Google Gemini API（Generative Language API）に接続し、gemini-3.5-flash-lite を使用した。
- API の仕様（認証・リクエストとレスポンスの形）：REST APIを使用し、以下のエンドポイントにHTTP POSTリクエストを送信した。

https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent

認証にはAPIキーを使用した。リクエストはJSON形式で、contents にユーザーの入力と会話履歴、generationConfig に最大出力トークン数やtemperatureなどを指定した。レスポンスもJSON形式であり、candidates[0].content.parts 内のテキストを取り出して回答として使用した。
- API キーの渡し方：AWS Secrets ManagerにAPIキーを保存し、TerraformでシークレットのARNをLambdaの環境変数に設定した。Lambdaからboto3の get_secret_value() を使用してシークレットを取得し、JSONからAPIキーを抽出したうえで、HTTPリクエストの x-goog-api-key ヘッダーに設定した。APIキーをソースコードに直接記述しない構成とした。
- 観測した失敗と、その原因・修正の根拠：当初、チャット画面でHTTP 500エラーが発生した。CloudWatchで調査した結果、Gemini APIがHTTP 400を返していることが分かった。診断ログを追加したところ、Secrets ManagerにAPIキーがJSON形式で保存されており、JSON文字列全体をAPIキーとして送信していたことが判明した。

Gemini API key secret format: JSON
Gemini API error: HTTP 400, status=INVALID_ARGUMENT, message=Gemini rejected the API key.

また、JSONの解析処理を追加した際に、フィールド名の不一致によるKeyErrorが発生した。

Error: 'GEMINI_API_KEY'

これらのログを根拠として、JSONからAPIキー本体を正しく抽出するように修正した。
- 動作の結果（Lambda のログなど）：CloudWatchで以下のモデル使用ログを確認した。

Using Gemini model: gemini-3.5-flash-lite

修正後、チャット画面から「聞こえてますか？」と入力したところ、正常に回答が生成された。また、「あなたは」という質問に対して、Googleが開発したAIアシスタントであるという回答が返された。以上から、Gemini APIへの切り替え後にチャット機能が正常に動作することを確認した。
- 元に戻した結果（発展2 に進む場合。plan の最後の行と、ログの `Using model:`）：

### 発展2 の記録

<!-- 発展2 まで進んだら書きます。plan やログは、必要な部分を貼り付けてかまいません（アカウント ID・メールアドレスは伏せます。plan は STEP 3 の手順 5 のコマンドの結果から貼ります）。 -->

- 2-1 判断の基準（Green を出す前に決めたもの）：
- 2-1 Green の変更：
- 2-1 各段階の plan の最後の行（エイリアス化・カナリア・切り替え・切り戻し）：
- 2-1 カナリアの結果（バージョンごとの回数、ログで見た違い）：
- 2-1 切り替えたか、切り戻したか、その理由：
- 2-1 切り戻しにかかった時間：
- 2-1 Terraform を通さずに切り戻したときの plan と、どちらにそろえたか：
- 2-2 使った AI と、指示（貼り付け）：
- 2-2 ① デプロイの報告と、自分の判断：
- 2-2 ② カナリアの状況の報告と、自分の判断：
- 2-2 ③ 切り替えの報告と、自分の判断：
- 2-2 AI の誤り・ルールに反した動き、自分で行った 2-1 との違い：

## 片付け

<!-- 宿題まで書き終え、もう AWS を使わないと決めたときに片付けて、この欄を書いて push します。
     期限を過ぎても発展を続ける場合は「後で行う」を選んで予定の時期を書き、片付けたらこの欄を書き直して push します。 -->

- 片付けの状況：後で行う（時期：年末年始）
- `terraform destroy` の最後の行：
- state 用のバケットの削除（`delete-state-bucket.sh` の最後の行。バケット名に含まれるアカウント ID は伏せます）：
