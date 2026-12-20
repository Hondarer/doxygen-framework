<!--
生成元: agree-before-implement スキル
文書種別: 検討用 Markdown (discussion)
最終更新日時: 2026-12-20 12:10:18 JST
最終更新エージェント: grok / セッション ID: 01a29159-6ff5-7ab3-8110-881a5a90dff7
稼働 OS: Linux (WSL)
上流文書: `261220-doxy-build-followup-overview.md` (削除あり)
下流文書: `261220-doxy-build-followup-lightadr.md`、`261220-doxy-build-followup-design.md`、`261220-doxy-build-followup-backlog.md` (未作成・削除あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。最新版を読み直し、上流の `overview.md` がある場合はその `← **CURRENT**` から、なければ未回答・未解決の Q から再開します。
-->

# 261220 doxy 生成の残件 検討

## 明確化のための確認項目

### Q-001 署名に含める doxyfw のファイル

**Status**

未回答

**Question**

`make doxy` のスタンプへ、doxyfw のどのファイルを入れますか。

**Context**

- **経緯と背景**: 対策元の BL-001 は、doxyfw のスクリプトを変えても各 app の `make doxy` が「Doxygen inputs are unchanged」と出して生成を省く、と記録しています。対策元は、署名へ `bin_internal/` のスクリプトと `Doxyfile` を加えるよう推奨しています。依頼は、この現象と推奨を着手時点のソースで確かめ直すよう求めています。81 から 87 行だけを編集しても、比較する中身は変わりません。
- **根拠資料**: [__each_app_template.mk](../../../../../framework/makefw/makefiles/__each_app_template.mk) の 81 から 87 行、362 行、368 から 371 行。[doxy_signature.py](../../../../../framework/makefw/bin_internal/doxy_signature.py) の 247 から 270 行。[makefile の利用方法](../../makefile-usage.md) の 167 行。[保守と検証](../../maintenance-verification.md) の 9 から 12 行。[list_signature_inputs.sh](../../../../../framework/makefw/bin_internal/list_signature_inputs.sh) の 8 から 11 行。
- **現状**: 81 から 87 行は `DOXY_SIGNATURE_GENERATOR` と `DOXY_STAMP` などの変数です。362 行が `doxy_signature.py` を呼び、368 から 371 行がファイル全体を `cmp -s` してスキップします。署名は `prod/` 相対のパスと sha256 だけで、先頭は `DOXY_SIGNATURE=v1:` です。`app/cplat`、`app/cjson`、`app/subfolder-sample` のスタンプを確認し、doxyfw のパスはありませんでした。一覧を読む処理は、この `cmp -s` 以外には見つかっていません。行を足せば、古いスタンプは比較に失敗します。

```text
DOXY_SIGNATURE=v1:<prod の入力だけの sha256>
Doxyfile.part.public<TAB><sha256>
include/....h<TAB><sha256>
```

doxyfw の生成経路にあるファイルは、次のとおりです。`bin_internal/` は `check-input-filenames.py`、`doxybook2-decolorize-output.sh`、`doxygen-colorize-output.sh`、`doxygen-warning-colorize-output.sh`、`extract_doxy_warnings.sh`、`input-filter.py`、`run_doxyfw_make.sh` の 7 つです。ルートには `Doxyfile`、`doxybook2-config.json`、`makefile` があります。`templates/` は `__pycache__` を除いて 53 ファイルでした。`bin/` の `check-doxygen-code-span-backslash.py`、`check-doxygen-indent.py`、`check-doxygen-separators.py` は、`run_doxyfw_make.sh` から呼ばれていません。

[保守と検証](../../maintenance-verification.md) の 9 から 12 行は、テンプレートの変更がスタンプに含まれないため、対象 app のスタンプを手で消して再生成する、と書いています。残課題の推奨はこのテンプレートを含みません。`docs/` やこの案件の Markdown を署名へ入れると、文書の変更のたびに各 app の `make doxy` が再実行されます。

- **各案の具体例**: いずれも `prod/` の行は残し、doxyfw の行を足します。パスの付け方は [Q-002](#q-002-署名を計算する場所) です。

```text
案 A  bin_internal の 7 ファイル、Doxyfile、doxybook2-config.json、makefile、templates (53)
案 B  bin_internal の 7 ファイルと Doxyfile だけ
案 C  案 A に bin の検査スクリプト 3 つを加える
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) 生成結果か警告を変える doxyfw の入力を入れます。`bin_internal/` の 7 ファイル、`Doxyfile`、`doxybook2-config.json`、`makefile`、`templates/` の 53 ファイルです。`docs/`、`bin_test/`、`tests/`、`__pycache__` は入れません。
- [ ] B: 残課題の文面どおり、`bin_internal/` の 7 ファイルと `Doxyfile` だけを入れます。テンプレートは、手でスタンプを消す運用のままです。
- [ ] C: 案 A に加え、`bin/` の検査スクリプト 3 つも入れます。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 生成結果か警告が変わる doxyfw の入力を、同じスキップから外さないこと。  
理由: 残課題の失敗では、doxyfw を変えたあとのローカルな `make doxy` が古い結果を出します。テンプレートと `doxybook2-config.json` と doxyfw の `makefile` も、その結果を変えます。案 B は残課題の文面そのものですが、[保守と検証](../../maintenance-verification.md) が書く手作業の削除が残ります。案 C の 3 スクリプトは生成経路にありません。`docs/` を入れると、この案件の文書を変えるたびに全 app の doxy が再実行されます。一覧の更新漏れで古い成果物が残る、という失敗の説明は [list_signature_inputs.sh](../../../../../framework/makefw/bin_internal/list_signature_inputs.sh) の 8 から 11 行にあります。採用の理由は、あのスクリプトの形を写すことではありません。

**Related**

[Q-002](#q-002-署名を計算する場所)、[Q-010](#q-010-コミットの分け方)

### Q-002 署名を計算する場所

**Status**

未回答

**Question**

doxyfw のファイルを、どの処理が署名へ加え、`DOXYFW_HOME` をどう受け取りますか。

**Context**

- **経緯と背景**: [Q-001](#q-001-署名に含める-doxyfw-のファイル) が選んだファイルを、スタンプの中身へ入れる場所が未定です。依頼が指した 81 から 87 行は変数定義であり、ハッシュを計算しません。
- **根拠資料**: [doxy_signature.py](../../../../../framework/makefw/bin_internal/doxy_signature.py) の 88 から 93 行と 247 から 270 行。[__each_app_template.mk](../../../../../framework/makefw/makefiles/__each_app_template.mk) の 118 行、352 から 354 行、362 から 371 行、396 から 397 行。
- **現状**: `parse_args` は app のディレクトリだけを受け取ります。`emit_signature` は `prod/` だけを歩き、ドメイン文字列 `doxy-signature-v1` のあとに `prod` 相対パスと sha256 を積んで、`DOXY_SIGNATURE=v1:` と一覧を出します。118 行は `DOXYFW_HOME` を export します。352 から 354 行は、空なら python を呼ぶ前にエラー終了します。362 行の失敗時は、スキップせずに doxy を実行します。成功時だけ 396 から 397 行がスタンプをコピーします。`prod` 相対の行では、`prod` の外にある doxyfw のファイルを表せません。

```text
# 362 行の現状
python3 "$(DOXY_SIGNATURE_GENERATOR)" "$(CURDIR)"
```

- **各案の具体例**: どの案も、選んだファイルの行を足しただけで古いスタンプは `cmp -s` に失敗します。一覧を `v1` 以外のラベルで読む処理は見つかっていないため、各案はラベルを `v1` のままにします。ラベルを変える場合は、補足へ書いてください。

```text
案 A  doxy_signature.py が環境変数 DOXYFW_HOME を読む。362 行は変えない。
      出力例:
      DOXY_SIGNATURE=v1:<prod と doxyfw を合わせた sha256>
      Doxyfile.part.public<TAB><sha256>
      doxyfw/Doxyfile<TAB><sha256>
      doxyfw/bin_internal/run_doxyfw_make.sh<TAB><sha256>

案 B  362 行を次へ変える。未設定は 352 行で既に終了する。
      python3 "$(DOXY_SIGNATURE_GENERATOR)" "$(CURDIR)" "$(DOXYFW_HOME)"

案 C  python の prod の出力のあと、makefile が doxyfw の行を足してから cmp する。
      入力の一覧が python と makefile の 2 か所になる。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) `doxy_signature.py` が export 済みの `DOXYFW_HOME` を読み、362 行の呼び出しは変えません。直接実行で変数が空のときは署名を失敗させ、make 側の既存の失敗時と同じくスキップしません。ラベルは `v1` のままです。
- [ ] B: makefile の 362 行が `DOXYFW_HOME` を必須の引数で渡します。ラベルは `v1` のままです。
- [ ] C: makefile のレシピが、python の出力へ doxyfw の行を足し、結合したファイルを比較します。ラベルは `v1` のままです。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 署名の入力を、いま署名を出している 1 つの処理に置くこと。  
理由: 362 行の子プロセスは、118 行で export された `DOXYFW_HOME` を継承します。make の通常経路では 352 から 354 行が空の変数を先に拒みます。案 B は同じファイルを python が見る点では案 A と同じであり、呼び出し引数だけが増えます。案 C は一覧の定義が 2 か所になり、片方の更新漏れで古いスタンプが残ります。81 から 87 行の編集は、このどれにもなりません。

**Related**

[Q-001](#q-001-署名に含める-doxyfw-のファイル)

### Q-003 警告の続きの行の残し方

**Status**

未回答

**Question**

`.warn` に、Doxygen の警告の続きの行をどの形で残しますか。

**Context**

- **経緯と背景**: 対策元の BL-002 は、Doxygen が「The following parameters of f(...) are not documented:」の次の行に `parameter 'b'` を出し、抽出が 1 行目だけを `.warn` に残す、と記録しています。対策元は、警告の行に続く字下げされた行を、同じ警告の一部として残すよう推奨しています。
- **根拠資料**: [extract_doxy_warnings.sh](../../../bin_internal/extract_doxy_warnings.sh) の 22 から 28 行。[run_doxyfw_make.sh](../../../bin_internal/run_doxyfw_make.sh) の 369 から 393 行、416 から 425 行、441 から 446 行。[Doxyfile](../../../Doxyfile) の 913 行と 966 行。[doxygen-warning-colorize-output.sh](../../../bin_internal/doxygen-warning-colorize-output.sh) の 9 から 21 行。[test_path_spaces.py](../../../bin_test/test_path_spaces.py) の 19 から 45 行。[doxyfw の AGENTS.md](../../../AGENTS.md) の 9 から 18 行。Doxygen 1.18.0 は `.github/workflows/ci.yml` の `DOXYGEN_VERSION` です。
- **現状**: 抽出は、CR と ANSI を除いたあと、`: warning:`、`: 警告:`、`[warning]`、行頭の `Warning:`、`warning:`、`警告:` に合う行だけを残します。続く perl は、その行からパス付きの警告を切り出します。空なら警告ファイルを消します。字下げだけの行はこの正規表現に合いません。着色スクリプトは空でない行をすべて着色し、行の選別はしません。したがって、生成中の端末には続きが出て、`.warn` と、makefile が `.warn` を黄で再表示する箇所からは落ちます。

Doxygen 1.18.0 の `src/docparser.cpp` 383 から 401 行は、`WARN_IF_INCOMPLETE_DOC` が有効なとき、1 つの `warn_incomplete_doc` へ改行を含む文字列を渡します。1 行目は `The following parameter of <名前><引数リスト> is not documented:` で、複数のときは `parameters` と `are` です。続きは改行のあと、半角空白 2 つと `parameter '<名前>'` です。ベースの `Doxyfile` は `WARN_IF_INCOMPLETE_DOC = YES` であり、欠落検出の上書き (369 から 393 行) はこの設定を変えていません。`WARN_FORMAT` は `"$file:$line: $text"` です。

同じリリースの `src/memberdef.cpp` 4217 から 4246 行の `warnIfUndocumentedParams` は、別の 1 行です。文言は `parameters of member {} are not documented` であり、引数名は並べません。戻り値の欠落も 1 行です。

`message.cpp` が、埋め込まれた改行の後ろにも `$file:$line:` を付けるかは、書式の出力処理を読んでいません。対策元が観察した「続きに接頭辞がない」形と、この埋め込み改行は一致します。この作業では Doxygen を実行していません。引数一覧以外に字下げの続きがあるかも、一覧にしてはいません。

既存の `test_warning_extraction_preserves_absolute_paths` は、1 行の警告 5 件だけを期待します。入力に字下げの続きはありません。続きを別行で残す変更は、この 5 件の期待を変えません。続きを警告行へ連結すると、この 5 件も期待は変わりませんが、パスを切り出す perl と、行全体で比べる重複除去の対象が 1 行にまとまります。

`.warn` の中身の説明は [makefile の利用方法](../../makefile-usage.md) の 177 行にあります。doxyfw の AGENTS.md 9 行は、実行方法や出力先を変えるときの入口を、makefile とこの文書にしています。警告抽出の変更先は 12 行の `extract_doxy_warnings.sh` です。生成処理を変えた場合は 17 から 18 行が、出力比較と、抽出された警告の確認を求めています。文書を更新しない案は、177 行が今の 1 行抽出のまま残るため、この入口と食い違います。

- **各案の具体例**: 入力ログの形は次です。

```text
include/sample.h:40: warning: The following parameter of sample(int a, int b) is not documented:
  parameter 'b'
ordinary output
```

```text
案 A  .warn は 2 行。perl は 1 行目だけ。2 行目はそのまま。
      include/sample.h:40: warning: The following parameter of sample(int a, int b) is not documented:
        parameter 'b'

案 B  .warn に残す続きは、行頭が半角空白 2 つと parameter ' の行だけ。
      ほかの字下げは落とす。

案 C  続きを空白 1 つで警告行へ連結する。
      include/sample.h:40: warning: The following parameter of sample(int a, int b) is not documented: parameter 'b'

案 D  抽出は変えない。parameter 'b' は .warn に残らない。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) 残した警告行の直後で、空白で始まる行を、空行か空白以外で始まる行まで残します。パスの切り出しは警告行だけに行い、続きは別行のままです。`makefile-usage.md` の抽出結果の説明も更新します。
- [ ] B: 行頭が半角空白 2 つと `parameter '` の行だけを残します。`makefile-usage.md` も更新します。
- [ ] C: 続きを警告行の末尾へ連結します。`makefile-usage.md` も更新します。
- [ ] D: 抽出も `makefile-usage.md` も変えません。
- [ ] E: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: `.warn` に欠けている引数名を残し、既存の 1 行警告のテキストは変えないこと。  
理由: 対策元が残すと書いたのは、警告に続く字下げされた行です。確認できた 1.18 の続きは半角空白 2 つの `parameter '` であり、案 B はその行だけを残します。ほかの字下げがあるかは未確認なので、案 B は未確認の続きを落とします。案 C は引数名を同じ行に残しますが、perl の切り出しと [Q-004](#q-004-警告の重複を除く単位) の行比較と、`is ambiguous` を含むかの検索の対象が 1 行に変わります。案 D は BL-002 を残します。文書を更新しない選択は、上に書いた AGENTS.md の入口と食い違います。

**Related**

[Q-004](#q-004-警告の重複を除く単位)、[Q-012](#q-012-局所検証で実行する確認)

### Q-004 警告の重複を除く単位

**Status**

未回答

**Question**

欠落検出の警告を、通常の抽出結果とどの単位で突き合わせますか。

**Context**

- **経緯と背景**: [Q-003](#q-003-警告の続きの行の残し方) が続きを残すと、いまの行単位の除去が別の関数の続きを落とすことがあります。[Q-003](#q-003-警告の続きの行の残し方) が案 D のときは、この質問の変更は不要です。案 C で 1 行に連結したときは、行単位の比較がその 1 行全体になります。
- **根拠資料**: [run_doxyfw_make.sh](../../../bin_internal/run_doxyfw_make.sh) の 416 から 425 行。コメントは「通常の生成と同じ内容の警告は重複させない」です。実装は `grep -Fxv -f` で、行全体の完全一致です。
- **現状**: 通常側に同じ行があると、欠落検出側のその行は追加されません。ヘッダーが違っていても、続きの `  parameter 'b'` がすでにあれば、その続きだけが落ちます。

```text
通常の .warn に既にある行:
include/sample.h:10: warning: The following parameter of foo(int a, int b) is not documented:
  parameter 'b'

欠落検出が新たに出す行:
include/sample.h:20: warning: The following parameter of bar(int b) is not documented:
  parameter 'b'
```

- **各案の具体例**:

```text
案 A  ヘッダーと続きを 1 かたまりにし、かたまり全体が通常側にないときだけ残す。
      bar のヘッダーと parameter 'b' の両方が残る。

案 B  今の grep -Fxv のまま。bar のヘッダーは残り、parameter 'b' は落ちる。

案 C  ヘッダー行だけを除去し、続きは常に追加する。
      foo の続きが通常側に既にあるとき、欠落検出の foo の続きがもう 1 度残る。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) 警告のヘッダーと、その直後の続きを 1 かたまりにし、かたまり全体が通常側にあるときだけ欠落検出側を捨てます。
- [ ] B: 今の `grep -Fxv -f` の行単位のままにします。
- [ ] C: ヘッダー行だけを突き合わせ、続きは常に追加します。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 別の関数の、同じ引数名の続きを落とさないこと。  
理由: 上の `foo` と `bar` では、行単位の除去が `bar` の引数名を消します。対策元が取り戻したいのは、その引数名です。案 C は、通常側と欠落検出の両方に同じ関数があるとき、続きが 2 回残ります。案 A の実装は `run_doxyfw_make.sh` の 416 から 425 行です。[Q-003](#q-003-警告の続きの行の残し方) が抽出を変えない場合、この変更は入れません。

**Related**

[Q-003](#q-003-警告の続きの行の残し方)

### Q-005 索引を追加する app

**Status**

未回答

**Question**

公開文書の索引を、どの app に追加しますか。

**Context**

- **経緯と背景**: 対策元の BL-003 と依頼は、cjson と subfolder-sample を挙げています。struct-meta は残課題にありません。着手時に、同じ `docs/README.md` の欠落があることを確認しました。
- **根拠資料**: [cjson の Doxyfile.part.public](../../../../../app/cjson/prod/Doxyfile.part.public) の 36 行、44 から 48 行、65 から 66 行。[subfolder-sample の Doxyfile.part.public](../../../../../app/subfolder-sample/prod/Doxyfile.part.public) の 36 行と 48 行。[pub_markdown.config.yaml](../../../../../.vscode/pub_markdown.config.yaml) の 100 行。[cjson の AGENTS.md](../../../../../app/cjson/AGENTS.md) の 16 行。
- **現状**: 両方の `PROJECT_NAME` は public です。`INPUT = include` です。出力名のコメントは空なら `docs/doxybook2` と書き、`# DOXYFW_DOXYBOOK2_OUTPUT_DIR_NAME =` は空です。[makefile の利用方法](../../makefile-usage.md) の 164 行では、SUBCATEGORY の既定出力は `docs/doxybook2_{SUBCATEGORY}/` です。作業ツリーの実ディレクトリは `docs/doxybook2_public/` で、中にあるのは `Files/` だけでした。直下の `README.md` と `Modules/` はありません。cjson は `include/cJSON.h` と `include/cJSON_Utils.h` を `EXCLUDE` しています。どちらの app にも `docs/README.md` はなく、追跡されている Markdown から `doxybook2_public` へのリンクはありませんでした。生成物は Git 管理外です。生成物を直接編集する案は、リポジトリの自動生成物の規則と矛盾するため、選択肢にしません。`docs/README.md` は第一者の文書であり、cjson の AGENTS.md 16 行が禁止する展開済み cJSON 本体ではありません。

struct-meta の `docs/` には `architecture.md` と生成物があり、`docs/README.md` はありません。生成物 `doxybook2_public/` には直下の `README.md`、`Files/`、`Modules/`、`Classes/` があります。100 行の `mergeSubfolderDocs` には `struct-meta=app/struct-meta/docs` がすでにあります。

- **各案の具体例**:

```text
案 A  cjson と subfolder-sample だけ。struct-meta はこの案件の対象外のまま。
案 B  案 A に struct-meta を加える。リンクの形は Q-006 の規則を、実在するページへ適用する。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) cjson と subfolder-sample だけに索引を追加します。struct-meta の同じ欠落は、この案件では直しません。
- [ ] B: cjson、subfolder-sample、struct-meta に索引を追加します。
- [ ] C: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 依頼と残課題が名前を挙げた app に限ること。  
理由: 対策元が挙げる影響は、発行した一覧からこの 2 つの API 文書へたどれない状態です。struct-meta は同じ `docs/README.md` の欠落がありますが、残課題も依頼も名前を挙げていません。案 B は、その欠落をこの案件へ広げます。

**Related**

[Q-006](#q-006-各-app-の索引の形)、[Q-007](#q-007-発行サイトへの-subfolder-sample-の追加)

### Q-006 各 app の索引の形

**Status**

未回答

**Question**

[Q-005](#q-005-索引を追加する-app) で選んだ app の索引を、どのファイルに、どのリンクで書きますか。

**Context**

- **経緯と背景**: 対策元は、ほかの app の `docs/README.md` に合わせて索引を設けるか、発行サイトの一覧に加えるか、と書いています。索引の形と、発行設定への追加は別の判断です。発行設定は [Q-007](#q-007-発行サイトへの-subfolder-sample-の追加) です。
- **根拠資料**: [doxygen-sample の docs/README.md](../../../../../app/doxygen-sample/docs/README.md) の 9 から 18 行と 35 行。[makefile の利用方法](../../makefile-usage.md) の 144 行と 164 行。[pub_markdown.config.yaml](../../../../../.vscode/pub_markdown.config.yaml) の 100 行。
- **現状**: doxygen-sample は、HTML を `../../../doxygen/doxygen-sample_public/index.html` とし、コメントで、docsfw の仕上がりからの相対パスであり Markdown ファイルからの相対パスではない、と書いています。単一ファイル版は `doxybook2_public/README.md` と `doxybook2_public/Files/README.md` の両方です。`\toc` は `doxybook2_public` と `doxybook2_internal` を除外します。作業ツリーに `doxygen/` ディレクトリはありませんでした。HTML のリンクは、この見本の書き方です。

cjson と subfolder-sample の生成物に、直下の `README.md` と `Modules/` はありません。calc のような `group__*_PUBLIC__API.md` もありません。cjson の追跡文書には `docs/integer-extension-design.md` があります。subfolder-sample の `docs/` には、生成物以外の追跡文書はありません。発行サイトが取り込むのは `mergeSubfolderDocs` の `docs/` であり、app 直下の `README.md` ではありません。app 直下の README だけを変えても、発行した一覧には索引が現れません。

struct-meta を [Q-005](#q-005-索引を追加する-app) に含める場合、実在するのは直下の `README.md`、`Files/`、`Modules/group__STRUCT__META__PUBLIC__API.md`、HTML の `../../../doxygen/struct-meta_public/index.html` です。存在しないページはリンクしません。

- **各案の具体例**: 案 A の cjson は次の形です。subfolder-sample は名前だけを置き換えます。`\toc` は、cjson の `integer-extension-design.md` を残します。

```markdown
# cjson

## API 仕様書

<!-- docsfw の仕上がりパスに対する相対リンク。この Markdown からの相対パスではない -->

- [doxygen](../../../doxygen/cjson_public/index.html)
- [ファイルの一覧](doxybook2_public/Files/README.md)

## 関連ドキュメント

\toc depth=-1 exclude-basedir=true exclude="doxybook2_public/*"
```

```text
案 B  上に加え、存在しない doxybook2_public/README.md も doxygen-sample と同じくリンクする。
案 C  app 直下の README.md に、公開文書への箇条書きを 1 つ足す。docs/README.md は作らない。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) 選んだ各 app に `docs/README.md` を作り、実在する `doxybook2_public/Files/README.md` と、見本と同じ相対の HTML だけをリンクします。`\toc` は `doxybook2_public/*` を除外します。存在しない直下の README とグループ ページはリンクしません。
- [ ] B: 案 A に加え、生成されていない `doxybook2_public/README.md` もリンクします。
- [ ] C: `docs/README.md` は作らず、app 直下の `README.md` に箇条書きを 1 つ足します。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 作業ツリーに存在するページだけをリンクし、発行される `docs/` に索引を置くこと。  
理由: 直下の `README.md` とグループ ページは、この 2 つの app の生成物にありません。案 B はその欠けたリンクを見本から写します。案 C はリポジトリ内の入口にはなりますが、100 行が取り込む `docs/` には索引ができません。対策元が書く「発行した文書の一覧からたどれない」は、案 C だけでは残ります。

**Related**

[Q-005](#q-005-索引を追加する-app)、[Q-007](#q-007-発行サイトへの-subfolder-sample-の追加)

### Q-007 発行サイトへの subfolder-sample の追加

**Status**

未回答

**Question**

`mergeSubfolderDocs` に、subfolder-sample の `docs/` を追加しますか。

**Context**

- **経緯と背景**: [Q-006](#q-006-各-app-の索引の形) が `docs/README.md` を作っても、発行設定に無い app は発行サイトの一覧へ出ません。この質問は、その設定だけを決めます。
- **根拠資料**: [pub_markdown.config.yaml](../../../../../.vscode/pub_markdown.config.yaml) の 100 行。
- **現状**: 100 行には `cjson=app/cjson/docs` と `struct-meta=app/struct-meta/docs` があります。`subfolder-sample` はありません。cjson は、`docs/README.md` を作れば既存の設定で発行対象になります。

```text
案 A  100 行の列へ subfolder-sample=app/subfolder-sample/docs を足す。cjson の行は変えない。
案 B  yaml は変えない。subfolder-sample の docs/README.md はリポジトリに残り、発行サイトの一覧には出ない。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) `mergeSubfolderDocs` に `subfolder-sample=app/subfolder-sample/docs` を追加します。
- [ ] B: `.vscode/pub_markdown.config.yaml` は変えません。
- [ ] C: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 対策元が書く、発行した一覧から API 文書へたどれる状態にすること。  
理由: cjson は 100 行にすでにあるため、索引があれば一覧に出ます。subfolder-sample は、索引を作ってもこの行が無いと一覧に出ません。案 B は、その app について対策元の影響を残します。

**Related**

[Q-005](#q-005-索引を追加する-app)、[Q-006](#q-006-各-app-の索引の形)、[Q-010](#q-010-コミットの分け方)

### Q-008 生成するスレッド セーフの文面

**Status**

未回答

**Question**

messages の条件付きスレッド セーフの、生成される文面を変えますか。

**Context**

- **経緯と背景**: 対策元の BL-005 は、ラッパーが使う `FORMAT_WRAPPER_THREAD_SAFETY` と、`<prefix>_format`、`<prefix>_vformat`、`<prefix>_note` に直接書かれた文面が重複している、と記録しています。出力は一致しているため、宣言側のまとめ直しを見送りました。対策元は、3 つの宣言を定数から組み立て、出力は変えないよう推奨しています。文面を書き換える指示は、依頼にありません。組み立て方は [Q-009](#q-009-文面の組み立て方) です。
- **根拠資料**: [string_catalog_gen.py](../../../../../app/cplat/bin_internal/string_catalog_gen.py) の 949 行、1343 から 1350 行、1364 から 1370 行、1410 から 1416 行、1442 から 1449 行。[samplecatalog_messages.h](../../../../../app/string-catalog-sample/prod/include/samplecatalog/samplecatalog_messages.h) の 152 から 158 行、175 から 180 行、221 から 227 行。[cplat の AGENTS.md](../../../../../app/cplat/AGENTS.md) の 20 から 23 行。
- **現状**: 定数と 3 つの宣言と、生成済みヘッダーの 3 か所は、次の段落で一致しています。`set_language` の実装がこの段落の条件と一致するかは、この作業では読み直していません。

```text
@par            スレッド セーフ
本関数は条件付きスレッド セーフです。
言語設定を同時に変更しない場合は、同時に実行できます。
他スレッドが言語設定を変更する場合は、呼び出し側で同期してください。
cplat_string_catalog_set_language で言語を設定しておらず、言語がまだ決まっていない場合は、
環境変数から言語を決定します。
このとき、他スレッドが環境変数を同時に変更する場合は、呼び出し側で同期してください。
```

公開ヘッダーに出る契約です。関数シグネチャは `<prefix>_format(char *dest, size_t dest_size, int string_key, ...)`、`<prefix>_vformat(..., va_list args)`、`<prefix>_note(int string_key)` と、キーごとの `static inline` ラッパーです。優先順位は、安全、C 標準と同じ使い勝手、世間の事例に近い両 OS 共通の基盤、の順です。理想は、シグネチャを維持し、実装より広い同時実行をコメントが約束しないことです。C 標準の printf ファミリーは、この日本語の段落を定義していません。文言の根拠にはしません。両 OS で 1 つの段落にします。より強い「無条件にスレッド セーフ」は、実装を確認していない状態では安全側の契約になりません。シグネチャを変える破壊的変更は、BL-005 の重複とは別の変更です。

cplat の AGENTS.md 22 行は、公開 API のシグネチャやラッパーの利用方針を変える場合に `docs/api-cheatsheet.md` を同じ変更で合わせる、と定めています。案 A はバイト列もシグネチャも変えないため、この同期の条件には入りません。案 B は生成される公開コメントの契約が変わるため、チート シートに同じ段落があるかを実装時に確認します。

- **各案の具体例**:

```text
案 A  生成後のコメントのバイト列は変えない。関数シグネチャも変えない。
      samplecatalog_messages.h の再生成差分は、文面については空である。

案 B  段落を書き換える。補足に、新しい段落の全文を書く。
      シグネチャは変えない。生成ヘッダーは作り直し、string-catalog-sample の差分になる。
      全文の指定がない案 B は、文面をこちらで補えない。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) 生成されるコメントのバイト列と、関数シグネチャは変えません。
- [ ] B: 段落を変えます。新しい全文は補足に書きます。シグネチャは変えません。
- [ ] C: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 安全を先にし、依頼されていない契約の変更を加えないこと。  
理由: 対策元が防ぐのは、片方だけを直したときの食い違いです。文面の変更は求めていません。実装と段落の一致は未確認なので、より強い同時実行の約束は書けません。案 B は公開コメントの契約を変える破壊的な文書変更であり、全文が補足にあるときだけ文面が決まります。両 OS で段落を分ける案は、第 3 の優先順位に合いません。

**Related**

[Q-009](#q-009-文面の組み立て方)、[Q-010](#q-010-コミットの分け方)

### Q-009 文面の組み立て方

**Status**

未回答

**Question**

3 つの宣言の条件付き段落を、どの形で 1 つの定数から出しますか。

**Context**

- **経緯と背景**: [Q-008](#q-008-生成するスレッド-セーフの文面) が文面を変えても変えなくても、出典を 1 つにする方法は別です。対策元は、trace の `TRACE_WRITE_DECLARATION` と同じ書き方を指定しています。
- **根拠資料**: [string_catalog_gen.py](../../../../../app/cplat/bin_internal/string_catalog_gen.py) の 863 行、992 から 1004 行、1255 から 1437 行、1442 から 1449 行、1469 行、1602 行。[test_string_catalog_gen.py](../../../../../app/cplat/bin_test/test_string_catalog_gen.py) の 270 から 279 行と 775 から 786 行。[cplat の AGENTS.md](../../../../../app/cplat/AGENTS.md) の 62 行。[string_catalog の README](../../../../../app/cplat/prod/libsrc/cplat/string_catalog/README.md) の 353 から 356 行。
- **現状**: `ACCESSOR_DECLARATIONS` は 1 本の三重引用符です。3 つの条件付き段落はその中に直接書かれています。`expand` は `@MODULE@`、`@LIBRARY@`、export の目印を置換し、`str.format` は使いません。trace は `TRACE_WRITE_THREAD_SAFETY` を `TRACE_WRITE_DECLARATION` の連結で `<prefix>_write` へ入れ、ラッパーは 863 行で同じ定数を展開します。テスト `test_wrapper_shares_thread_safety_with_write_declaration` は、その共有を確かめています。messages のラッパーは 949 行で定数を展開し、テストは先頭行と 1 つの句を見ますが、3 つの宣言と定数の一致は見ていません。無条件の「本関数はスレッド セーフです。」は、条件付きの段落と別の文です。

テストを省く案は、cplat の AGENTS.md 62 行と README の 353 から 356 行が定める `cd bin_test && python3 -m unittest test_string_catalog_gen` と矛盾するため、選択肢にしません。スクリプトのテストを `bin_test/` 以外へ置く案は、ルートの AGENTS.md と矛盾するため、選択肢にしません。

- **各案の具体例**:

```text
案 A  TRACE_WRITE_DECLARATION と同じ連結。段落のバイト列は定数だけが持つ。

ACCESSOR の format 部分 =
    """... @return の説明まで ..."""
    + FORMAT_WRAPPER_THREAD_SAFETY
    + """     */\n    @EXPORT@int @API@@MODULE@_format(...);\n"""

vformat と note も同じ定数を連結する。
テストは 270 行と同じ形で、ラッパーと 3 宣言に展開後の定数があることを確かめる。

案 B  1 本の文字列に目印を残し、expand の前か expand の中で定数へ置換する。
      出典は 1 つになるが、trace の連結とは別の仕組みになる。

案 C  案 A に加え、無条件の「本関数はスレッド セーフです。」も 1 つの定数へまとめる。
      対象は BL-005 が挙げた 3 宣言より広い。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) `FORMAT_WRAPPER_THREAD_SAFETY` を、trace と同じ連結で 3 つの宣言へ入れます。一致のテストを `bin_test/test_string_catalog_gen.py` に追加します。
- [ ] B: 1 本の `ACCESSOR_DECLARATIONS` に目印を残し、`expand` で定数へ置換します。一致のテストも追加します。
- [ ] C: 案 A に加え、無条件の「本関数はスレッド セーフです。」も共通の定数へまとめます。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 条件付き段落の出典を 1 つにし、対策元が指定した trace の組み立てに合わせること。  
理由: 将来に片方だけが直ると、ラッパーと 3 宣言の契約が分かれます。案 A は、その 4 か所が同じ定数の展開になります。案 B も出典は 1 つですが、trace とは別の置換が増えます。案 C の無条件の文は、条件付きの段落と文が違います。BL-005 は 3 つの条件付き段落だけを挙げています。[Q-008](#q-008-生成するスレッド-セーフの文面) が案 A なら、生成ヘッダーのバイト列は変わりません。

**Related**

[Q-008](#q-008-生成するスレッド-セーフの文面)

### Q-010 コミットの分け方

**Status**

未回答

**Question**

実装を許可されたあと、変更をどの単位でコミットしますか。

**Context**

- **経緯と背景**: 変更先は framework/doxyfw、framework/makefw、app/cplat にまたがり、質問の結果では app/cjson、親リポジトリの subfolder-sample、`.vscode/pub_markdown.config.yaml`、struct-meta、string-catalog-sample も変わります。この質問は分け方だけを決めます。件名の文言は決めません。この質問の回答は、いまのコミットを許可しません。
- **根拠資料**: [ワークスペース作業ガイド](../../../../../app/general/docs/workspace-agent-workflow.md) の 10 から 14 行。`.gitmodules` では doxyfw、makefw、cplat、cjson がサブモジュールです。subfolder-sample、struct-meta、string-catalog-sample と `.vscode/pub_markdown.config.yaml` は親リポジトリです。この案件の 2 ファイルは doxyfw の中にあります。`[skip ci]` の規則は `app/general/docs/prompts/` だけのコミット向けであり、この 2 ファイルのパスには当たりません。
- **現状**: 作業ガイド 11 から 13 行は、サブモジュール内の差分と、親から見たサブモジュールの状態を分けて確認する、と定めています。サブモジュール境界が影響するのは、コミット単位と作業ツリーの扱いです。関係のない作業ツリーの変更を、この 4 件のコミットへ混ぜる案は採りません。混ぜる範囲は補足で指定してください。

ファイルの対応は次です。BL-001 は makefw の `doxy_signature.py`、質問が選ぶなら `__each_app_template.mk` と `bin_test/`、doxyfw の `makefile-usage.md` と、テンプレートを含めるなら `maintenance-verification.md` です。BL-002 は doxyfw の `extract_doxy_warnings.sh`、`bin_test/`、質問が選ぶなら `run_doxyfw_make.sh`、および `makefile-usage.md` です。案件の Markdown も doxyfw です。BL-003 は cjson の `docs/README.md`、親の `app/subfolder-sample/docs/README.md`、質問が選ぶなら親の yaml と `app/struct-meta/docs/README.md` です。BL-005 は cplat の `string_catalog_gen.py` と `bin_test/test_string_catalog_gen.py` です。文面を変えるなら、親の `app/string-catalog-sample` の生成ヘッダーも変わります。親の gitlink は、サブモジュールのコミットのあとで親が記録します。

- **各案の具体例**:

```text
案 A  リポジトリごとに 1 コミット。
      makefw、doxyfw (案件文書を含む)、cjson、cplat を先に分け、
      親は subfolder-sample と、選ばれた yaml や生成ヘッダーと、gitlink を 1 コミットにする。

案 B  BL ごとにコミットする。
      BL-001 は makefw のコミットと doxyfw の文書コミットに分かれる。

案 C  同じリポジトリの中で、コードと文書を別コミットにする。
      doxyfw では抽出スクリプトと makefile-usage.md が分かれる。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) Git リポジトリごとに、この案件の変更を 1 コミットにします。案件文書は doxyfw のコミットに含めます。親のファイルと gitlink は、サブモジュールのあとで親の 1 コミットにします。
- [ ] B: 残課題 1 件ごとにコミットします。1 件が複数リポジトリにまたがるときは、リポジトリの数だけコミットします。
- [ ] C: 同じリポジトリの中で、コードと文書を別のコミットにします。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 1 つの Git リポジトリをレビューするとき、そのリポジトリにおけるこの案件の変更が 1 つのコミットにそろっていること。  
理由: 作業ガイド 11 から 13 行のとおり、サブモジュールの中身と親の gitlink は別の差分です。案 A はその境界で分け、リポジトリの中ではコードと、その動作を説明する文書を同じコミットにします。案 B は BL-001 の署名のコードと、スキップ判定の説明を別リポジトリの別コミットにします。案 C は、同じリポジトリの中で説明と実装を分けます。件名は、コミットを許可されたときに決めます。

**Related**

[Q-001](#q-001-署名に含める-doxyfw-のファイル)、[Q-005](#q-005-索引を追加する-app)、[Q-007](#q-007-発行サイトへの-subfolder-sample-の追加)、[Q-008](#q-008-生成するスレッド-セーフの文面)、[Q-011](#q-011-実装を始める時点)

### Q-011 実装を始める時点

**Status**

未回答

**Question**

第 2 ゲートのあと、4 件の実装をいつ始めますか。

**Context**

- **経緯と背景**: 依頼は、この 4 件の検討を始めることです。4 件を案件から外す指示はありません。推進計画は、同時に進める案件を 2 件までとし、同じライブラリ (サブモジュール) を変更する案件は並行させない、と定めています。ファイルが違っても、同じサブモジュールなら並行しない、という文言です。
- **根拠資料**: [推進計画](../../../../../app/general/docs/prompts/current/261211-remaining-backlog-plan-design.md) の 158 行。計画の最終更新は 2026-12-11 07:46:26 JST であり、この残課題一覧 (2026-12-12) の 5 件は割り当て表にありません。`261213-windows-long-path-cplat` は実施中で、対象成果物に `app/cplat`、`framework/makefw`、`app/string-catalog-sample` を含みます。`261215-cplat-scan-fields` は実装中で、対象成果物は未確認です。`261216-cplat-utility-macros` は実施中で、候補は `compiler.h` と公開ヘッダーであり、`string_catalog_gen.py` は挙がっていません。cplat の current には、検討中の案件がほかにもあります。doxyfw の `docs/prompts/current/` に進行中の全体管理文書はなく、cjson の current も空でした。現行の current には、計画の「同時に 2 件まで」を超える案件がすでにあります。その事実は、158 行の規則を狭めません。
- **各案の具体例**:

```text
案 A  4 件はすべてこの案件の仕様に残す。
      makefw (BL-001) と cplat (BL-005) の編集は、
      それらを対象に含む実施中の案件が終わるまで始めない。
      doxyfw (BL-002) と cjson、subfolder-sample (BL-003) は、
      第 2 ゲートのあとで着手できる。

案 B  4 件とも、makefw と cplat の実施中の案件が終わるまで着手しない。

案 C  ファイルが重ならなければ、実施中の案件と同時に編集する。
      この案は、推進計画 158 行の「同じサブモジュールは並行させない」と矛盾する。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) 4 件は仕様に残します。makefw と cplat の編集は、同じサブモジュールを変更する実施中の案件の終了後にします。doxyfw と cjson と subfolder-sample は、第 2 ゲートのあとで着手します。
- [ ] B: 4 件すべての実装を、makefw と cplat の実施中の案件が終わるまで待ちます。
- [ ] C: 編集するファイルが重ならなければ、実施中の案件と同時に実装します。この案は推進計画 158 行と矛盾します。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: 依頼された 4 件を仕様に残し、承認済みの計画が禁止する同じサブモジュールの並行編集はしないこと。  
理由: 検討の開始は、実装の並行を許可していません。BL-001 と BL-005 をこの案件から外す指示もありません。案 B は、重なっていない doxyfw と cjson と subfolder-sample まで待ちます。案 C は、ファイルが違っても同じサブモジュールを並行して変えるため、158 行と矛盾します。

**Related**

[Q-010](#q-010-コミットの分け方)

### Q-012 局所検証で実行する確認

**Status**

未回答

**Question**

実装後の正しさは、どの確認で判断しますか。

**Context**

- **経緯と背景**: 受入条件は未確定です。今回の依頼は make とテストを禁止しています。これは調査中の条件であり、第 2 ゲート後の確認そのものではありません。ルートの AGENTS.md は、振る舞いを変えたときは影響範囲の局所テストを実行し、全体テストはコストを説明してから確認する、と定めています。
- **根拠資料**: [doxyfw の AGENTS.md](../../../AGENTS.md) の 12 行と 17 から 18 行。[cplat の AGENTS.md](../../../../../app/cplat/AGENTS.md) の 62 行。[string_catalog の README](../../../../../app/cplat/prod/libsrc/cplat/string_catalog/README.md) の 353 から 356 行。ルートの AGENTS.md は、スクリプトのテストを同じ階層の `bin_test/` に置く、と定めています。[テスト方法](../../../../../framework/testfw/docs/how-to-test.md) の 421 行は、省略時に `bin_test/` が走らないことを書いています。署名の失敗は `make doxy` のスキップ文言で見え、続きの行の失敗は `.warn` で見えます。関数単位のテストだけでは、その 2 つの出力は出ません。
- **現状**: `framework/makefw/bin_test/` に `doxy_signature.py` のテストはありません。doxyfw の既存テストは、空白を含む 1 行警告のパスを期待しています。cplat の指定コマンドは `cd bin_test && python3 -m unittest test_string_catalog_gen` です。生成処理を変えた場合、doxyfw の AGENTS.md 17 から 18 行は、変更前後の生成結果と抽出された警告の比較を求めています。警告だけの変更が Markdown を変えない場合、全文の再生成と比較が必要かは、この質問で決めます。スクリプトのテストを `bin_test/` 以外へ置く案は、ルートの AGENTS.md と矛盾するため、選択肢にしません。

- **各案の具体例**:

```text
案 A  次だけを実行する。make はしない。
      makefw の bin_test に追加する署名のテスト
      doxyfw の bin_test の抽出テスト
      cplat の unittest test_string_catalog_gen
      変更した Markdown の text_style_jp

案 B  案 A に加え、Q-013 で選んだ app で make doxy を 1 回実行する。
      doxyfw の入力を変えたとき、スタンプが一致しなくなることを見る。
      続きの行は、bin_test の入力で残ることを見る。
      その app の公開ヘッダーが今、不完全な引数説明の警告を出すかは未確認である。
      出している場合だけ、その .warn にも続きが残ることを見る。
      ワークスペース全体の make test はしない。
      生成物の比較は、doxyfw の AGENTS が求める範囲で、その app に対して行う。

案 C  案 B に加え、ワークスペース全体の make test を実行する。
      この選択が、全体テストの前に求める確認になる。
```

**Answer**

選択方式: 単一選択

- [ ] A: 各 AGENTS が指定する局所テストと、文書の `text_style_jp` だけを実行します。`make` は実行しません。
- [ ] B: (推奨) 案 A に加え、[Q-013](#q-013-見本にする-app) で選んだ app で `make doxy` を 1 回実行し、スタンプが一致しなくなることを確認します。続きの行は追加する `bin_test` の入力で確認します。全体の `make test` は実行しません。
- [ ] C: 案 B に加え、ワークスペース全体の `make test` を実行します。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: B  
優先した基準: 対策元が記録した失敗が、その失敗の出る出力で見えること。  
理由: スタンプのスキップは `make doxy` の出力です。続きの行が `.warn` に残ることは、追加する `bin_test` の入力で確認できます。どの公開ヘッダーが今その警告を出すかは、Doxygen を実行していないため未確認です。案 A は規範上の最小のテストであり、スキップの確認が残ります。案 C は全体テストであり、この失敗を見るために必要な範囲を超えます。選択すれば、全体テストの前に求める確認にはなります。実行する app は [Q-013](#q-013-見本にする-app) で決めます。

**Related**

[Q-003](#q-003-警告の続きの行の残し方)、[Q-009](#q-009-文面の組み立て方)、[Q-013](#q-013-見本にする-app)

### Q-013 見本にする app

**Status**

未回答

**Question**

[Q-012](#q-012-局所検証で実行する確認) が `make doxy` を選んだとき、どの app で実行しますか。

**Context**

- **経緯と背景**: [Q-012](#q-012-局所検証で実行する確認) の案 B と案 C は、スタンプの不一致を 1 つの app の `make doxy` で見ます。どの app かは依頼にありません。案 A を選んだ場合、この質問の app では `make doxy` を実行しません。
- **根拠資料**: 2026-12-20 の作業ツリーで、`app/cjson/make_doxy.stamp`、`app/subfolder-sample/make_doxy.stamp`、`app/cplat/make_doxy.stamp` はあり、いずれも `prod/` の入力だけでした。cjson と subfolder-sample は BL-003 の対象です。`261213-windows-long-path-cplat` の対象成果物は `app/cplat` と `framework/makefw` を含み、cjson と subfolder-sample は含みません。cjson と subfolder-sample の公開ヘッダーが、不完全な引数説明の警告を今出すかは未確認です。
- **各案の具体例**:

```text
案 A  app/cjson で make doxy を 1 回実行する。
案 B  app/subfolder-sample で make doxy を 1 回実行する。
案 C  app/cplat で make doxy を 1 回実行する。
      この app は、実施中の別案件の対象成果物に含まれる。
```

**Answer**

選択方式: 単一選択

- [ ] A: (推奨) `app/cjson` で `make doxy` を 1 回実行します。
- [ ] B: `app/subfolder-sample` で `make doxy` を 1 回実行します。
- [ ] C: `app/cplat` で `make doxy` を 1 回実行します。
- [ ] D: その他
- [ ] X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

**Recommendation**

推奨: A  
優先した基準: この案件が索引の対象にした app で、実施中の別案件が変更すると書いたリポジトリを使わないこと。  
理由: cjson は BL-003 の対象であり、公開用の `Doxyfile.part.public` とスタンプがあります。subfolder-sample も同じ条件を満たします。cjson を先にするのは、発行設定にすでに `cjson=app/cjson/docs` があり、索引を足したあとの発行対象と確認対象が同じ app になるためです。案 C はスタンプの確認はできますが、実施中の `261213-windows-long-path-cplat` が変更する `app/cplat` で doxy を実行します。

**Related**

[Q-012](#q-012-局所検証で実行する確認)、[Q-005](#q-005-索引を追加する-app)
