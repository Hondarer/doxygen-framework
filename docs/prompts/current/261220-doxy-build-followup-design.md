<!--
生成元: agree-before-implement スキル
文書種別: 最終仕様 (design)
最終更新日時: 2026-12-20 17:22:37 JST
最終更新エージェント: claude code (Opus 5.5) / セッション ID: session_01KJc53TUGH5Ji1XgS4Kgsn6
稼働 OS: Linux (WSL)
上流文書: `261220-doxy-build-followup-overview.md`、`261220-doxy-build-followup-discussion.md`、`261220-doxy-build-followup-lightadr.md` (削除あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。上流の `overview.md` がある場合はそこから進行位置を確認し、なければ単体の最終仕様として扱います。
-->

# 261220 doxy 生成の残件 最終仕様

## 再生成の判定から文書の発行までの変更範囲

`make doxy` は生成処理やツールの版が変わった場合にも文書を再生成し、Doxygen の警告を続きの行まで記録します。  
Doxygen を使う 12 app では、`prod/Doxyfile.part*` の 1 ファイルが 1 生成単位に対応します。  
全 18 生成単位に Markdown の入口ページを用意し、各 app の索引から HTML 版と単一ファイル版を参照できるようにします。  
Pandoc と MkDocs の発行対象は、`docs/` がある 14 app です。

cplat の文字列カタログ生成器では、スレッド セーフの段落を種類ごとに一元管理します。  
生成ヘッダーの内容は変更しません。

## Git リポジトリごとの変更ファイル

各パスは所属する Git リポジトリのルートを基準とします。

### framework/makefw

- `bin_internal/doxy_signature.py` で app と framework の入力、取り込む設定ファイル、ツールの版から署名を計算します。
- `makefiles/__each_app_template.mk` の `doxy` ターゲットで、新しい署名を使って生成の省略とスタンプの更新を判定します。
- `bin_test/test_doxy_signature.py` を新設し、署名の入力範囲と変更検知を検証します。

### framework/doxyfw

- `bin_internal/list_signature_inputs.sh` を新設し、doxyfw の署名対象を列挙します。
- `bin_internal/run_doxyfw_make.sh` で通常の生成と説明の欠落検出の警告を取り込みます。
- `templates/postprocess.sh` で入口ページを生成し、一覧へのリンクを追加します。
- `bin_test/test_signature_inputs.py` を新設し、`list_signature_inputs.sh` の出力を検証します (makefw の同名のテストと同じ構成)。
- `bin_test/test_path_spaces.py` ではログの種類ごとに期待値を分け、`bin_test/test_undocumented_check.py` では欠落検出の警告を検証します。
- `bin_test/test_postprocess.py` に入口ページと一覧のテストを追加します。
- `docs/makefile-usage.md` と `docs/maintenance-verification.md` を更新します。

### framework/docsfw

- `bin_internal/pub_markdown_core.sh` の Pandoc 用の解析と `livedocs/bin/stage_livedocs.py` の MkDocs 用の解析で、同じ規則に従って発行対象を展開します。
- Pandoc の経路は `bin_test/test_merge_subfolder_docs.py` を新設し、MkDocs の経路は既存の `livedocs/bin_test/test_stage_livedocs.py` に `parse_merge_subfolder_docs` のテストを追加します。両者は同じディレクトリ構成と設定を入力にします。
- `docs/subfolder-docs-merge-design.md` に設定の記法と展開規則を追加します。

### app/cplat

- `docs/README.md` の public と internal の索引を更新します。
- `bin_internal/string_catalog_gen.py` で宣言とラッパーに共通の段落を展開します。
- `bin_test/test_string_catalog_gen.py` で段落の展開結果とライブラリの公開ヘッダーとの一致を検証します。

### app/cjson

`docs/README.md` を新設し、public の索引を記載します。

### app/porter

`docs/README.md` の public と internal の索引を更新します。

### 親リポジトリ

`.vscode/pub_markdown.config.yaml` の `mergeSubfolderDocs` で app の列挙を自動化します。  
親リポジトリで管理する索引は次の 9 ファイルです。

Table: 親リポジトリで新設または更新する索引と生成単位

| ファイル | 操作 | 生成単位 |
| --- | --- | --- |
| `app/calc/docs/README.md` | 更新 | public、internal |
| `app/calc.net/docs/README.md` | 更新 | 分割なし |
| `app/doxygen-sample/docs/README.md` | 更新 | public、internal |
| `app/override-sample/docs/README.md` | 更新 | public、internal |
| `app/process-orchestration-sample/docs/README.md` | 更新 | 分割なし |
| `app/service-sample/docs/README.md` | 更新 | 分割なし |
| `app/string-catalog-sample/docs/README.md` | 更新 | 分割なし |
| `app/struct-meta/docs/README.md` | 新設 | public、internal |
| `app/subfolder-sample/docs/README.md` | 新設 | public |

親リポジトリでは、上記 6 サブモジュールのコミットを指す gitlink も更新します。

## app 単位の署名で再生成を判定する

### 各 framework が署名対象を列挙する

doxyfw の `bin_internal/list_signature_inputs.sh` は、makefw の同名スクリプトと同じ形式で絶対パスを名前順に 1 行に 1 件ずつ出力します。  
対象は直下の `makefile`、`Doxyfile`、`doxybook2-config.json` と、`bin_internal/`、`templates/` 配下の全ファイルです。  
両ディレクトリの走査では `__pycache__` だけを除外します。  
`docs/`、`bin_test/`、`tests/` は対象外です。

`doxy_signature.py` は、両 framework の一覧の出力をすべて使用します。  
app 側では従来どおり `prod/Doxyfile.part*` と、`INPUT`、`IMAGE_PATH` で指定した `prod/` 配下のソースや画像を対象とします。  
さらに、各設定ファイルから `@INCLUDE` を再帰的にたどり、ワークスペース内の参照先を加えます。  
例えば `app/cplat/prod/Doxyfile.cplat-attributes` の変更は、これを参照する cplat、override-sample、porter、struct-meta の署名に反映されます。

### スタンプにファイルの内容とツールの版を記録する

`make_doxy.stamp` の先頭行は `DOXY_SIGNATURE=v2:<sha256>` とします。  
ファイルごとにワークスペース相対パスと内容の SHA-256 をタブで区切って記録します。  
ツールの行には `TOOL`、ツール名、版をタブ区切りで記録し、`doxygen` と `doxybook2` の版を署名に含めます。

ツールは、`run_doxyfw_make.sh` が `command -v` で探すのと同じく、`PATH` から `doxygen` と `doxybook2` の名前で探します。  
版は各ツールの `--version` の出力の 1 行目を、前後の空白を除いて記録します (例: `TOOL<TAB>doxygen<TAB>1.17.0`、`TOOL<TAB>doxybook2<TAB>v1.6.1`)。

Table: ツールの状態と版の行

| ツールの状態 | 版の行 | 生成の省略とスタンプ |
| --- | --- | --- |
| `PATH` にある。`--version` が終了コード 0 で、空でない 1 行目を出力する | 1 行目の文字列 | 通常どおり判定する |
| `PATH` にない | `absent` | 通常どおり判定する。ツールを導入した後の初回は版の行が変わるため、再生成する |
| `PATH` にあるが、`--version` が 0 以外で終わる、または出力が空 | 記録しない | 署名の計算の失敗として扱い、生成を省略せず、スタンプも保存しない |

スタンプは app ごとに 1 つです。  
署名の計算に成功し、スタンプと一致した場合だけ生成を省略します。  
署名を計算できなければ省略せず、全生成単位の処理と署名の計算がともに成功した場合だけスタンプを保存します。

> [!NOTE]
> 旧形式のスタンプは初回の比較で一致しないため、各 app の次回の実行時に再生成します。
> makefw の一覧には doxy に直接関係しないスクリプトも含まれるため、その変更でも全 app が再生成の対象になります。

## Doxygen の警告をレコード単位で取り込む

通常の生成と公開ヘッダーの説明の欠落検出では、Doxygen の `WARN_LOGFILE` から CR と ANSI エスケープ シーケンスだけを除去します。  
`warning` を含まない `error:` の行や、引数名を示す字下げ行も含めて全行を取り込みます。

字下げのない先頭行と、それに続く字下げ行を 1 レコードとします。  
欠落検出の結果を追記するときは、通常の生成で記録したレコードと全体が一致するものだけを除外します。  
先頭行が同じでも引数名が異なる場合や、別の警告で同じ引数名が続く場合は、両方のレコードを全文残します。

警告の出力先は分割時が `doxy_<生成単位>.warn`、分割しない場合が `doxy.warn` です。  
Doxybook2 の混在ログと、`normalize-function-references.py`、`generate-dependency-report.py` の標準エラーには、引き続き `extract_doxy_warnings.sh` のキーワード抽出を使用します。

## 生成単位ごとの入口ページと各 app の索引

### 入口ページから実在する一覧へリンクする

`postprocess.sh` は、各生成単位の Markdown 出力ディレクトリ直下に必ず `README.md` を生成します。  
Doxygen のメイン ページ (mainpage) がある場合は、従来の本文と相対リンクの補正を維持します。  
mainpage がない場合は、`PROJECT_NAME` を使ったレベル 1 の見出しだけを用意します。

各フォルダーの一覧を作成した後、入口ページの末尾の「一覧」節からリンクします。  
対象は `Files`、`Modules`、`Classes`、`Namespaces`、`Examples` のうち、一覧の `README.md` が実在するフォルダーだけです。

### 各 app の索引は生成単位ごとに 2 行で統一する

各 app の `docs/README.md` に、HTML 版と単一ファイル版へのリンクをこの順に 1 行ずつ手動で記載します。  
HTML 版には docsfw で発行した後の位置を基準とする相対パスを使用します。  
単一ファイル版には索引から Markdown の入口ページへの相対パスを使用します。

Table: 設定ファイル別の見出しとリンク先

| `prod/` の設定ファイル | 節の見出し | HTML 版 | 単一ファイル版 |
| --- | --- | --- | --- |
| `Doxyfile.part.public` | API 仕様書 | `../../../doxygen/<app>_public/index.html` | `doxybook2_public/README.md` |
| `Doxyfile.part.internal` | モジュール仕様書 | `../../../doxygen/<app>_internal/index.html` | `doxybook2_internal/README.md` |
| `Doxyfile.part` | モジュール仕様書 | `../../../doxygen/<app>/index.html` | `doxybook2/README.md` |

リンク名には app 名を使用し、分割時は `(public)` または `(internal)` を添えます。  
例えば cjson の索引では、次の 2 行を「API 仕様書」節に記載します。

```markdown
- [cjson (public) の Doxygen](../../../doxygen/cjson_public/index.html)
- [cjson (public) の単一ファイル版](doxybook2_public/README.md)
```

`group__*` や `files.html` などへの子項目は削除します。  
子項目として残せるのは app 固有のページだけです。  
「関連ドキュメント」の `\toc` では、該当する生成ディレクトリの配下を除外します。

## Pandoc と MkDocs で同じ app を発行する

`mergeSubfolderDocs` に、別名とパスにそれぞれ 1 個の `*` を指定する形式を追加します。  
親リポジトリの設定では、app を個別に列挙していた部分を `*=app/*/docs` に置き換えます。  
`skills`、`docsfw`、`doxyfw`、`makefw`、`testfw` の個別指定は維持します。

両経路とも、実在する `app/<app>/docs` ディレクトリだけを app 名のバイト順 (C ロケールの順) に展開し、`<app>` を別名とします。  
ロケールに依存するシェルのグロブの順は使いません。現在の一覧と同じく、`calc` は `calc.net` より前になります。  
例えば `app/calc.net/docs` は `calc.net=app/calc.net/docs` と同じ扱いです。  
新たに subfolder-sample と process-orchestration-sample を発行します。  
発行対象は Doxygen を使う 12 app と、c-modernization-kit、general の計 14 app です。

Pandoc では展開結果を文書の収集、目次、ナビゲーション ツリーに使用します。  
MkDocs では `parse_merge_subfolder_docs` の結果を、文書の配置と `livedocs_autostage_hook.py` による監視対象の選択に使用します。

## 文字列カタログの宣言とラッパーで段落を共有する

`string_catalog_gen.py` では、スレッド セーフの段落を種類別に 1 つの表にまとめます。  
messages と trace の全宣言とラッパーから `@THREAD_SAFETY:<種類>@` で参照し、`expand` で `@par` の見出しを含む段落に展開します。  
未定義の種類を指定した場合や目印が展開後も残った場合は、生成時にエラーとします。

- 無条件にスレッド セーフな関数では共通の文を使用します。
- `_format`、`_vformat`、`_note` と messages の型付きラッパーでは、言語設定に関する条件を共有します。
- trace の `_write` とラッパーでは、出力先や条件式フィルターの条件を含む同じ段落を使用します。言語と環境変数に関する 3 行は言語設定の段落と共有し、`TRACE_WRITE_DECLARATION` での文字列の連結を廃止します。
- `_set_tracer` と `_set_filter`、`_get_tracer` と `_get_filter` は、それぞれの文面の違いを維持します。

## 追加・更新するテストと期待結果

### 署名の変更検知

同じ入力からは同じ署名を得られることを確認します。  
doxyfw の一覧では、対象ファイルの追加、絶対パスの順序、除外対象を検証します。  
署名では app のソースと画像、両 framework の一覧にあるファイル、再帰的な `@INCLUDE` の参照先、各ツールの版を個別に変更します。  
いずれの変更でも署名が変わり、除外したファイルだけの変更では変わらないことを確認します。  
ツールを `PATH` から外した場合は版の行が `absent` になって署名が変わること、`--version` が失敗する偽のツールを置いた場合は署名の計算が失敗することも確認します。

### 警告の保持と重複除去

`WARN_LOGFILE` の入力に、空白を含むパス、CR、ANSI エスケープ シーケンス、複数の引数名が続く警告、`error:` の行を含めます。  
CR と ANSI だけが除去され、パス、字下げ、行の順序が保たれることを確認します。  
通常の生成と欠落検出で同一のレコードは 1 件だけ残し、先頭行または続きの行だけが一致するレコードは両方残します。  
混在ログのテストでは、通常の出力やコマンド未検出の通知を除外し、従来の警告 5 行を保持します。

### 入口ページと発行対象

mainpage の有無を変えて入口ページを生成し、本文の保持または `PROJECT_NAME` の見出しと、末尾のリンク先を検証します。  
一覧があるフォルダーとないフォルダーを混在させ、存在しない一覧へのリンクがないことを確認します。

Pandoc と MkDocs のテストには、同じディレクトリ構成と設定を使用します。  
名前順と異なる順で作成した app、`docs/` がない app、通常の `alias=path` 指定を含めます。  
両経路で別名、対応する実ディレクトリ、展開順が一致し、通常の指定が維持されれば合格です。

### スレッド セーフの段落と公開ヘッダーの照合

生成器の表以外に段落の見出しを直接記述せず、生成後の各宣言とラッパーに段落が 1 つずつあることを確認します。  
未定義の種類と未展開の目印では生成が失敗し、正常な出力には目印が残らないことを確認します。  
messages と trace の各ラッパーでは、対応する宣言と段落の内容が一致し、出力位置が従来どおりであることを確認します。

`test_string_catalog_gen.py` に生成関数とライブラリ関数の対応表を用意します。  
照合元は `app/cplat/prod/include/cplat/string_catalog/string_catalog.h` です。

Table: 言語設定に関する段落の照合対象

| 生成関数 | 公開ヘッダーの関数 |
| --- | --- |
| `<prefix>_format` | `cplat_string_catalog_format` |
| `<prefix>_vformat` | `cplat_string_catalog_vformat` |
| `<prefix>_note` | `cplat_string_catalog_get_note` |

テストでは公開ヘッダーの段落中の `cplat_string_catalog_set_language()` を、生成ヘッダーで使用する `@c cplat_string_catalog_set_language` に変換します。  
この表記差を除き、各段落が生成器の言語設定の段落と一致すれば合格です。

## 正本文書とコード コメントへの反映計画

Table: 案件の完了後も参照する規則と理由の記載先

| 反映先 | 記載内容 |
| --- | --- |
| `framework/doxyfw/docs/makefile-usage.md` | app 単位の署名の入力と再生成条件 (ツールがない場合の `absent` と、版を取得できない場合に省略しないことを含む)、専用ログと混在ログの扱い、レコード単位の重複除去、入口ページと索引の 2 行の形式 |
| `framework/doxyfw/docs/maintenance-verification.md` | テンプレートの変更を署名で検知するためスタンプの手動削除が不要になる点と、mainpage の有無に応じた出力比較の手順 |
| `framework/docsfw/docs/subfolder-docs-merge-design.md` | `alias=path` と併用できる `*` の記法、別名の決定方法、実在するディレクトリの展開順、静的発行と動的発行に共通の規則 |
| `framework/doxyfw/bin_internal/list_signature_inputs.sh` | ファイル追加時の列挙漏れを防ぐため、ディレクトリ単位で署名対象を定義する理由 |
| `framework/makefw/bin_internal/doxy_signature.py` | app 外の入力を区別するため、パスの基準をワークスペースに統一する理由 |
| `app/cplat/bin_internal/string_catalog_gen.py` | 宣言とラッパーが同じ条件を共有する理由と、別の生成単位の関数名をコード表記にする理由 |

## 実装の順序とコミットの単位

1. 最終仕様の承認後、実装の直前に並行案件の変更予定ファイルと作業ツリーの差分を照合します。同じサブモジュールでも変更ファイルが重ならなければ並行して進めます。同じファイルを変更する場合は、先行する作業の終了を待ちます。
2. 出力比較のため、変更前の cjson と calc の生成 Markdown と、string-catalog-sample の 6 つのカタログ定義から生成したヘッダーを退避します。
3. doxyfw の入力一覧と makefw の署名を更新し、Doxygen の警告の取り込み、入口ページの生成の順に変更します。
4. 12 app の索引を整え、Pandoc と MkDocs の展開処理と親リポジトリの発行設定を更新します。
5. cplat の生成器で段落を共通化します。各変更に対応するテストと正本文書、コード コメントを反映し、Linux で局所検証を行います。
6. コミットの前に、Windows のセッションへ Windows での局所検証を依頼し、結果を確認します。
7. コミットはユーザーの個別の指示を受けて行います。この案件の変更を各サブモジュールで 1 コミットずつにまとめ、案件文書は doxyfw に含めます。その後、親リポジトリのファイルと gitlink を親の 1 コミットにまとめます。

## 局所検証の手順と受入条件

### 再生成と警告を確認する

makefw の `bin_test/test_doxy_signature.py`、doxyfw の `bin_test/test_signature_inputs.py`、`test_path_spaces.py`、`test_undocumented_check.py`、`test_postprocess.py` を実行します。  
各テストの期待結果を満たしたうえで、次の手順で実際の生成結果を確認します。

1. `app/cjson` で `make doxy` を 2 回続けて実行します。初回は新しい署名で生成し、入力が同じ 2 回目だけが `Skipping doxy (Doxygen inputs are unchanged)` と表示されれば合格です。
2. doxyfw の署名対象ファイルを一時的に変更し、同じ app で再度 `make doxy` を実行します。生成が省略されないことを確認し、一時変更を元に戻して検証による差分が残っていないことを確かめます。
3. `app/calc` でも `make doxy` を実行します。両 app の標準出力と、内容のある `doxy*.warn` を確認します。警告の続きやエラー行の欠落、重複除去による別の警告の欠落がないことを確認します。

### 入口ページの差分と発行後のリンクを確認する

両 app の `docs/doxybook2_*/` を同じ入力で生成し、退避した変更前の出力と `diff -ru` で比較します。  
cjson の public では `Document of cjson (public)` の見出しと `Files/README.md` へのリンクがある入口ページが新設されます。  
calc の public と internal では mainpage の本文が維持され、末尾に `Files/README.md` と `Modules/README.md` へのリンクが加わります。  
これらの入口ページ以外に生成 Markdown の差分がなければ合格です。

12 app の `prod/Doxyfile.part*` と索引を照合し、18 生成単位の見出しと各 2 行のリンクが設定に対応していることを確認します。  
docsfw の `bin_test/test_merge_subfolder_docs.py` と `livedocs/bin_test/test_stage_livedocs.py` を実行し、両経路の展開結果が一致することを確かめます。  
`make docs` は Markdown の入口ページを生成しないため、その前に `app/subfolder-sample` で `make doxy` を実行し、新しい `postprocess.sh` で `docs/doxybook2_public/README.md` を生成します。  
この入口ページは Git の管理外の生成物で、変更前の生成では mainpage がないため作られていません。  
続けて、ワークスペースのルートで `make docs` を 1 回実行し、14 app が発行対象に含まれ、subfolder-sample の索引から HTML 版と単一ファイル版の API 文書に到達できれば合格です。

### 生成ヘッダーの同一性と Markdown の整形を確認する

`app/cplat/bin_test` で `python3 -m unittest test_string_catalog_gen` を実行し、全件の成功を確認します。  
string-catalog-sample の `makepart.mk` が生成する 6 つのカタログ定義 (`sample_messages`、`sample_metrics`、`sample_trace`、`sample_worker_trace`、`samplecatalog_messages`、`samplecatalog_trace`) について、同じ引数で出力先だけを一時ディレクトリに変えて `string_catalog_gen.py` を実行します。  
生成したヘッダーが、変更前に退避したヘッダーとすべてバイト単位で一致すれば合格です。

変更した Markdown のパスを 1 ファイルずつ変数 `file` に設定し、ワークスペースのルートから次のコマンドを実行します。  
最初のコマンドで変換内容を確認し、意味や記法を損なう変換がなければ 2 番目のコマンドで反映します。

```bash
python3 framework/docsfw/bin/text_style_jp.py --dry-run "$file"
python3 framework/docsfw/bin/text_style_jp.py --in-place "$file"
```

### Windows で省略の判定と版の取得を確認する

Windows では、パスの変換、`doxygen.exe` の版の出力の行末、`WARN_LOGFILE` の CR により、署名と警告の結果が Linux と変わる可能性があります。  
Windows で `make doxy` を実行する CI はなく、省略の判定が働かなくても生成が毎回行われるだけで失敗しません。  
そのため、コミットの前に Windows のセッションで次の手順を実行します。

1. makefw と doxyfw の `bin_test` を実行し、全件の成功を確認します。
2. `app/cjson` で `make doxy` を 2 回続けて実行します。入力が同じ 2 回目だけが `Skipping doxy (Doxygen inputs are unchanged)` と表示されれば合格です。これにより、スタンプのワークスペース相対パスと `doxygen.exe` の版の行が、実行ごとに一致することを確かめます。
3. 内容のある `doxy*.warn` に CR が残っていなければ合格です。

doxyfw のファイルの一時変更による確認、`app/calc` の出力比較、`make docs` は Linux だけで行います。

Windows のセッションへの依頼には、取り込む対象のコミット、`make` を実行するディレクトリ、コミットと push を行わないこと、失敗は修正せずに報告することを明記します。

ワークスペース全体の `make test` は、Linux と Windows のどちらでも実行しません。
