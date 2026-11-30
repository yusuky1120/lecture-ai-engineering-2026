# 第6回 解答

## 演習

<!-- [tool call] の行は、表示された行をそのまま貼り付けてください。終わらなかった STEP は、空欄のままでかまいません。 -->

- STEP 1 のツールの名前：glossary_search_glossary,glossary_make_quiz
- STEP 2 の [tool call]：glossary_search_glossary
- STEP 3 の [tool call]：fetch_fetch({'url': 'https://modelcontextprotocol.io/'})
- STEP 4 の [tool call]：aws_aws___search_documentation({'search_phrase': 'Amazon S3 Versioning overview', 'topics': ['general']})
- 気づき・疑問：外部との接続は意外に簡単に行える。

## 宿題

<!-- 基礎・実装・発展のどれか1つに取り組めば完了です。 -->

- 取り組んだレベル：実装
- やったこと：make_quizのツールを作成し、サーバーにも登録した。
- 結果："第三回に関するクイズを作成して"という質問に対しては、glossary_make_quizを用いてクイズを作成した。"第12回に関するクイズを作成して"という質問したいしては範囲外である（クイズは1-6回の間で作成する）と返答が返ってきた。
- 気づき・疑問："第2回について学習したいかも"と"第2回について確認したいかも"という二つの質問を投げたとき、前者はmake_quizが使われ、後者は使われなかったことから、make_quizのdocstring（指定した回の用語から1つを選び、確認問題と答えを返す。lecture は1〜6の整数。「第2回の確認問題を出して」のように、復習用の問題を求められたときに使う。）内の『確認』という単語がトリガーになってツールが用いられたと考察した。ここで、docstring内の確認、という語句を全て学習、と入れ替えて再度実行したところ、むしろ2回ともmake_quizが呼び出されなかた（代わりにglossary_search_glossaryが2回呼び出された）。このことからglossary_search_glossaryでは『学習』、make_quizでは『確認』がトリガーになったのではと考察した。なお、『問題を作成』など入れると明確にmake_quizが呼び出される。
