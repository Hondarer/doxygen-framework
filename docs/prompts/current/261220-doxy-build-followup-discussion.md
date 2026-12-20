<!--
生成元: agree-before-implement スキル
文書種別: 検討用 Markdown (discussion)
最終更新日時: 2026-12-20 17:22:07 JST
最終更新エージェント: claude code (Opus 5.5) / セッション ID: session_01KJc53TUGH5Ji1XgS4Kgsn6
稼働 OS: Linux (WSL)
上流文書: `261220-doxy-build-followup-overview.md` (削除あり)
下流文書: `261220-doxy-build-followup-lightadr.md`、`261220-doxy-build-followup-design.md`、`261220-doxy-build-followup-backlog.md` (未作成・削除あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。最新版を読み直し、上流の `overview.md` がある場合はその `← **CURRENT**` から、なければ未回答・未解決の Q から再開します。
-->

# 261220 doxy 生成の残件 検討

## 明確化のための確認項目

### Q-001 署名に含める doxyfw のファイル

**Status**

解決済み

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

- ✅ A: (推奨) 生成結果か警告を変える doxyfw の入力を入れます。`bin_internal/` の 7 ファイル、`Doxyfile`、`doxybook2-config.json`、`makefile`、`templates/` の 53 ファイルです。`docs/`、`bin_test/`、`tests/`、`__pycache__` は入れません。
- ➖ B: 残課題の文面どおり、`bin_internal/` の 7 ファイルと `Doxyfile` だけを入れます。テンプレートは、手でスタンプを消す運用のままです。
- ➖ C: 案 A に加え、`bin/` の検査スクリプト 3 つも入れます。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 生成結果か警告が変わる doxyfw の入力を、同じスキップから外さないこと。  
理由: 残課題の失敗では、doxyfw を変えたあとのローカルな `make doxy` が古い結果を出します。テンプレートと `doxybook2-config.json` と doxyfw の `makefile` も、その結果を変えます。案 B は残課題の文面そのものですが、[保守と検証](../../maintenance-verification.md) が書く手作業の削除が残ります。案 C の 3 スクリプトは生成経路にありません。`docs/` を入れると、この案件の文書を変えるたびに全 app の doxy が再実行されます。一覧の更新漏れで古い成果物が残る、という失敗の説明は [list_signature_inputs.sh](../../../../../framework/makefw/bin_internal/list_signature_inputs.sh) の 8 から 11 行にあります。採用の理由は、あのスクリプトの形を写すことではありません。

**Assessment**

A を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-014](#q-014-doxy-の署名の範囲を定める場所) の回答で確定し、解決済みにしました (置き換え)。

**Related**

[Q-002](#q-002-署名を計算する場所)、[Q-010](#q-010-コミットの分け方)

### Q-002 署名を計算する場所

**Status**

解決済み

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

- ✅ A: (推奨) `doxy_signature.py` が export 済みの `DOXYFW_HOME` を読み、362 行の呼び出しは変えません。直接実行で変数が空のときは署名を失敗させ、make 側の既存の失敗時と同じくスキップしません。ラベルは `v1` のままです。
- ➖ B: makefile の 362 行が `DOXYFW_HOME` を必須の引数で渡します。ラベルは `v1` のままです。
- ➖ C: makefile のレシピが、python の出力へ doxyfw の行を足し、結合したファイルを比較します。ラベルは `v1` のままです。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 署名の入力を、いま署名を出している 1 つの処理に置くこと。  
理由: 362 行の子プロセスは、118 行で export された `DOXYFW_HOME` を継承します。make の通常経路では 352 から 354 行が空の変数を先に拒みます。案 B は同じファイルを python が見る点では案 A と同じであり、呼び出し引数だけが増えます。案 C は一覧の定義が 2 か所になり、片方の更新漏れで古いスタンプが残ります。81 から 87 行の編集は、このどれにもなりません。

**Assessment**

A を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-014](#q-014-doxy-の署名の範囲を定める場所) の回答で確定し、解決済みにしました (置き換え)。

**Related**

[Q-001](#q-001-署名に含める-doxyfw-のファイル)

### Q-003 警告の続きの行の残し方

**Status**

解決済み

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

- ✅ A: (推奨) 残した警告行の直後で、空白で始まる行を、空行か空白以外で始まる行まで残します。パスの切り出しは警告行だけに行い、続きは別行のままです。`makefile-usage.md` の抽出結果の説明も更新します。
- ➖ B: 行頭が半角空白 2 つと `parameter '` の行だけを残します。`makefile-usage.md` も更新します。
- ➖ C: 続きを警告行の末尾へ連結します。`makefile-usage.md` も更新します。
- ➖ D: 抽出も `makefile-usage.md` も変えません。
- ➖ E: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: `.warn` に欠けている引数名を残し、既存の 1 行警告のテキストは変えないこと。  
理由: 対策元が残すと書いたのは、警告に続く字下げされた行です。確認できた 1.18 の続きは半角空白 2 つの `parameter '` であり、案 B はその行だけを残します。ほかの字下げがあるかは未確認なので、案 B は未確認の続きを落とします。案 C は引数名を同じ行に残しますが、perl の切り出しと [Q-004](#q-004-警告の重複を除く単位) の行比較と、`is ambiguous` を含むかの検索の対象が 1 行に変わります。案 D は BL-002 を残します。文書を更新しない選択は、上に書いた AGENTS.md の入口と食い違います。

**Assessment**

A を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-016](#q-016-doxygen-の警告の取り込み方) の回答で確定し、解決済みにしました (置き換え)。

**Related**

[Q-004](#q-004-警告の重複を除く単位)、[Q-012](#q-012-局所検証で実行する確認)

### Q-004 警告の重複を除く単位

**Status**

解決済み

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

- ✅ A: (推奨) 警告のヘッダーと、その直後の続きを 1 かたまりにし、かたまり全体が通常側にあるときだけ欠落検出側を捨てます。
- ➖ B: 今の `grep -Fxv -f` の行単位のままにします。
- ➖ C: ヘッダー行だけを突き合わせ、続きは常に追加します。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 別の関数の、同じ引数名の続きを落とさないこと。  
理由: 上の `foo` と `bar` では、行単位の除去が `bar` の引数名を消します。対策元が取り戻したいのは、その引数名です。案 C は、通常側と欠落検出の両方に同じ関数があるとき、続きが 2 回残ります。案 A の実装は `run_doxyfw_make.sh` の 416 から 425 行です。[Q-003](#q-003-警告の続きの行の残し方) が抽出を変えない場合、この変更は入れません。

**Assessment**

A を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-016](#q-016-doxygen-の警告の取り込み方) の回答で確定し、解決済みにしました (置き換え)。

**Related**

[Q-003](#q-003-警告の続きの行の残し方)

### Q-005 索引を追加する app

**Status**

解決済み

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

- ➖ A: (推奨) cjson と subfolder-sample だけに索引を追加します。struct-meta の同じ欠落は、この案件では直しません。
- ✅ B: cjson、subfolder-sample、struct-meta に索引を追加します。
- ➖ C: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 依頼と残課題が名前を挙げた app に限ること。  
理由: 対策元が挙げる影響は、発行した一覧からこの 2 つの API 文書へたどれない状態です。struct-meta は同じ `docs/README.md` の欠落がありますが、残課題も依頼も名前を挙げていません。案 B は、その欠落をこの案件へ広げます。

**Assessment**

B を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-018](#q-018-各-app-の-docs-の索引の形) の回答で確定し、解決済みにしました (置き換え。回答 B の 3 app は全 12 app に含まれる)。

**Related**

[Q-006](#q-006-各-app-の索引の形)、[Q-007](#q-007-発行サイトへの-subfolder-sample-の追加)

### Q-006 各 app の索引の形

**Status**

解決済み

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

- ✅ A: (推奨) 選んだ各 app に `docs/README.md` を作り、実在する `doxybook2_public/Files/README.md` と、見本と同じ相対の HTML だけをリンクします。`\toc` は `doxybook2_public/*` を除外します。存在しない直下の README とグループ ページはリンクしません。
- ➖ B: 案 A に加え、生成されていない `doxybook2_public/README.md` もリンクします。
- ➖ C: `docs/README.md` は作らず、app 直下の `README.md` に箇条書きを 1 つ足します。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 作業ツリーに存在するページだけをリンクし、発行される `docs/` に索引を置くこと。  
理由: 直下の `README.md` とグループ ページは、この 2 つの app の生成物にありません。案 B はその欠けたリンクを見本から写します。案 C はリポジトリ内の入口にはなりますが、100 行が取り込む `docs/` には索引ができません。対策元が書く「発行した文書の一覧からたどれない」は、案 C だけでは残ります。

**Assessment**

A を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-018](#q-018-各-app-の-docs-の索引の形) の回答で確定し、解決済みにしました (置き換え (入口の保証は Q-017))。

**Related**

[Q-005](#q-005-索引を追加する-app)、[Q-007](#q-007-発行サイトへの-subfolder-sample-の追加)

### Q-007 発行サイトへの subfolder-sample の追加

**Status**

解決済み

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

- ✅ A: (推奨) `mergeSubfolderDocs` に `subfolder-sample=app/subfolder-sample/docs` を追加します。
- ➖ B: `.vscode/pub_markdown.config.yaml` は変えません。
- ➖ C: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 対策元が書く、発行した一覧から API 文書へたどれる状態にすること。  
理由: cjson は 100 行にすでにあるため、索引があれば一覧に出ます。subfolder-sample は、索引を作ってもこの行が無いと一覧に出ません。案 B は、その app について対策元の影響を残します。

**Assessment**

A を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-019](#q-019-発行対象の-app-の決め方) の回答で確定し、解決済みにしました (置き換え)。

**Related**

[Q-005](#q-005-索引を追加する-app)、[Q-006](#q-006-各-app-の索引の形)、[Q-010](#q-010-コミットの分け方)

### Q-008 生成するスレッド セーフの文面

**Status**

解決済み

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

- ➖ A: (推奨) 生成されるコメントのバイト列と、関数シグネチャは変えません。
- ➖ B: 段落を変えます。新しい全文は補足に書きます。シグネチャは変えません。
- ➖ C: その他
- ✅ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足: 変更量が多くても、全 app で理想的かつ対称にすることを意識してほしい。この案件のすべての回答に対してこの観点が欠けているように思える。

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 安全を先にし、依頼されていない契約の変更を加えないこと。  
理由: 対策元が防ぐのは、片方だけを直したときの食い違いです。文面の変更は求めていません。実装と段落の一致は未確認なので、より強い同時実行の約束は書けません。案 B は公開コメントの契約を変える破壊的な文書変更であり、全文が補足にあるときだけ文面が決まります。両 OS で段落を分ける案は、第 3 の優先順位に合いません。

**Assessment**

X (意図不明) を選択し、補足で「変更量が多くても、全 app で理想的かつ対称にすることを意識してほしい。この案件のすべての回答に対してこの観点が欠けているように思える」と示しました。この Q は回答済みとし、全 app で対称な理想の最終形の観点で詳しくした質問を、版 2 で新しい Q として出し直します。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-020](#q-020-生成ヘッダーのスレッド-セーフの文面の正本) の回答で確定し、解決済みにしました (再生成)。

**Related**

[Q-009](#q-009-文面の組み立て方)、[Q-010](#q-010-コミットの分け方)

### Q-009 文面の組み立て方

**Status**

解決済み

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

- ➖ A: (推奨) `FORMAT_WRAPPER_THREAD_SAFETY` を、trace と同じ連結で 3 つの宣言へ入れます。一致のテストを `bin_test/test_string_catalog_gen.py` に追加します。
- ➖ B: 1 本の `ACCESSOR_DECLARATIONS` に目印を残し、`expand` で定数へ置換します。一致のテストも追加します。
- ✅ C: 案 A に加え、無条件の「本関数はスレッド セーフです。」も共通の定数へまとめます。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 条件付き段落の出典を 1 つにし、対策元が指定した trace の組み立てに合わせること。  
理由: 将来に片方だけが直ると、ラッパーと 3 宣言の契約が分かれます。案 A は、その 4 か所が同じ定数の展開になります。案 B も出典は 1 つですが、trace とは別の置換が増えます。案 C の無条件の文は、条件付きの段落と文が違います。BL-005 は 3 つの条件付き段落だけを挙げています。[Q-008](#q-008-生成するスレッド-セーフの文面) が案 A なら、生成ヘッダーのバイト列は変わりません。

**Assessment**

C を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-021](#q-021-生成器の宣言の組み立て方) の回答で確定し、解決済みにしました (置き換え)。

**Related**

[Q-008](#q-008-生成するスレッド-セーフの文面)

### Q-010 コミットの分け方

**Status**

解決済み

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

- ✅ A: (推奨) Git リポジトリごとに、この案件の変更を 1 コミットにします。案件文書は doxyfw のコミットに含めます。親のファイルと gitlink は、サブモジュールのあとで親の 1 コミットにします。
- ➖ B: 残課題 1 件ごとにコミットします。1 件が複数リポジトリにまたがるときは、リポジトリの数だけコミットします。
- ➖ C: 同じリポジトリの中で、コードと文書を別のコミットにします。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 1 つの Git リポジトリをレビューするとき、そのリポジトリにおけるこの案件の変更が 1 つのコミットにそろっていること。  
理由: 作業ガイド 11 から 13 行のとおり、サブモジュールの中身と親の gitlink は別の差分です。案 A はその境界で分け、リポジトリの中ではコードと、その動作を説明する文書を同じコミットにします。案 B は BL-001 の署名のコードと、スキップ判定の説明を別リポジトリの別コミットにします。案 C は、同じリポジトリの中で説明と実装を分けます。件名は、コミットを許可されたときに決めます。

**Assessment**

A を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-022](#q-022-版-2-の範囲のコミットの分け方) の回答で確定し、解決済みにしました (引き継ぎ)。

**Related**

[Q-001](#q-001-署名に含める-doxyfw-のファイル)、[Q-005](#q-005-索引を追加する-app)、[Q-007](#q-007-発行サイトへの-subfolder-sample-の追加)、[Q-008](#q-008-生成するスレッド-セーフの文面)、[Q-011](#q-011-実装を始める時点)

### Q-011 実装を始める時点

**Status**

解決済み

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

- ➖ A: (推奨) 4 件は仕様に残します。makefw と cplat の編集は、同じサブモジュールを変更する実施中の案件の終了後にします。doxyfw と cjson と subfolder-sample は、第 2 ゲートのあとで着手します。
- ➖ B: 4 件すべての実装を、makefw と cplat の実施中の案件が終わるまで待ちます。
- ✅ C: 編集するファイルが重ならなければ、実施中の案件と同時に実装します。この案は推進計画 158 行と矛盾します。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足: 毎回の変更で 5 時間待つのは非効率である。他の案件と並行してもよい。

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 依頼された 4 件を仕様に残し、承認済みの計画が禁止する同じサブモジュールの並行編集はしないこと。  
理由: 検討の開始は、実装の並行を許可していません。BL-001 と BL-005 をこの案件から外す指示もありません。案 B は、重なっていない doxyfw と cjson と subfolder-sample まで待ちます。案 C は、ファイルが違っても同じサブモジュールを並行して変えるため、158 行と矛盾します。

**Assessment**

C を選択しました。補足は「毎回の変更で 5 時間待つのは非効率である。他の案件と並行してもよい。」です。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-023](#q-023-版-2-の範囲の実装を始める時点) の回答で確定し、解決済みにしました (引き継ぎ)。

**Related**

[Q-010](#q-010-コミットの分け方)

### Q-012 局所検証で実行する確認

**Status**

解決済み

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

- ➖ A: 各 AGENTS が指定する局所テストと、文書の `text_style_jp` だけを実行します。`make` は実行しません。
- ✅ B: (推奨) 案 A に加え、[Q-013](#q-013-見本にする-app) で選んだ app で `make doxy` を 1 回実行し、スタンプが一致しなくなることを確認します。続きの行は追加する `bin_test` の入力で確認します。全体の `make test` は実行しません。
- ➖ C: 案 B に加え、ワークスペース全体の `make test` を実行します。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: B  
優先した基準: 対策元が記録した失敗が、その失敗の出る出力で見えること。  
理由: スタンプのスキップは `make doxy` の出力です。続きの行が `.warn` に残ることは、追加する `bin_test` の入力で確認できます。どの公開ヘッダーが今その警告を出すかは、Doxygen を実行していないため未確認です。案 A は規範上の最小のテストであり、スキップの確認が残ります。案 C は全体テストであり、この失敗を見るために必要な範囲を超えます。選択すれば、全体テストの前に求める確認にはなります。実行する app は [Q-013](#q-013-見本にする-app) で決めます。

**Assessment**

B を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-024](#q-024-版-2-の範囲の局所検証) の回答で確定し、解決済みにしました (置き換え)。

**Related**

[Q-003](#q-003-警告の続きの行の残し方)、[Q-009](#q-009-文面の組み立て方)、[Q-013](#q-013-見本にする-app)

### Q-013 見本にする app

**Status**

解決済み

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

- ✅ A: (推奨) `app/cjson` で `make doxy` を 1 回実行します。
- ➖ B: `app/subfolder-sample` で `make doxy` を 1 回実行します。
- ➖ C: `app/cplat` で `make doxy` を 1 回実行します。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 12:20:19 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: この案件が索引の対象にした app で、実施中の別案件が変更すると書いたリポジトリを使わないこと。  
理由: cjson は BL-003 の対象であり、公開用の `Doxyfile.part.public` とスタンプがあります。subfolder-sample も同じ条件を満たします。cjson を先にするのは、発行設定にすでに `cjson=app/cjson/docs` があり、索引を足したあとの発行対象と確認対象が同じ app になるためです。案 C はスタンプの確認はできますが、実施中の `261213-windows-long-path-cplat` が変更する `app/cplat` で doxy を実行します。

**Assessment**

A を選択しました。補足はありません。ただし、[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と、対話での指示 (2026-12-20 12:20、「局所対策に偏っているように見える。破壊的な変更でも、最終像が簡潔明解で管理が容易であることを優先して検討してください」) により、この案件のすべての Q を、全 app で対称な理想の最終形の観点で見直します。そのため、この Q は回答済みとし、解決済みにはしません。見直しの結果は版 2 の新しい Q で確認し、そちらの回答で、この回答を引き継ぐか置き換えるかを決めます。

**History**

- 2026-12-20 13:22:44 JST: 版 2 の [Q-024](#q-024-版-2-の範囲の局所検証) の回答で確定し、解決済みにしました (引き継ぎ)。

**Related**

[Q-012](#q-012-局所検証で実行する確認)、[Q-005](#q-005-索引を追加する-app)

### Q-014 doxy の署名の範囲を定める場所

**Status**

解決済み

**Question**

`make doxy` の省略判定 (`make_doxy.stamp`) に入れる framework の入力を、どこで定義しますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-001](#q-001-署名に含める-doxyfw-のファイル) と [Q-002](#q-002-署名を計算する場所) を置き換えます。版 1 は、`doxy_signature.py` へ doxyfw のファイルを書き足す局所の修正でした。[Q-008](#q-008-生成するスレッド-セーフの文面) の補足と対話の指示 (2026-12-20 12:20) に従い、build と test の省略判定と同じ形にそろえる案を加えて比べます。署名へ加える入力の種類は [Q-015](#q-015-doxy-の署名に加える入力の種類) で決めます。
- **根拠資料**: [doxy_signature.py](../../../../../framework/makefw/bin_internal/doxy_signature.py) の 185 から 194 行、197 から 236 行、247 から 270 行。[__each_app_template.mk](../../../../../framework/makefw/makefiles/__each_app_template.mk) の 142 から 188 行 (build)、340 から 400 行 (doxy)。[resolve_app_deps.sh](../../../../../framework/makefw/bin_internal/resolve_app_deps.sh) の 531 から 658 行、924 から 976 行。[makefw の list_signature_inputs.sh](../../../../../framework/makefw/bin_internal/list_signature_inputs.sh) の 3 から 21 行。[testfw の list_signature_scripts.sh](../../../../../framework/testfw/bin_internal/list_signature_scripts.sh) の 3 から 18 行。[保守と検証](../../maintenance-verification.md) の 9 から 12 行。
- **現状の仕組みの違い**: build と test の署名は、`resolve_app_deps.sh --signature` が計算します。framework の入力は、各 framework が自分の一覧スクリプトで自己記述し、`collect_makefw_signature_files` と `collect_testfw_signature_files` がそれを読みます。makefw の一覧は「ディレクトリ単位ですべて」を規則にし、理由を「一覧の更新漏れで古い成果物や結果を残さないため」と書いています (11 行)。doxy の署名だけが別の Python で計算され、`prod/` の中しか見ません (185 から 194 行が `prod` の外を捨てます)。doxyfw には一覧スクリプトがありません。そのため、doxyfw の変更は、どの app の doxy も作り直しません。テンプレートについては、[保守と検証](../../maintenance-verification.md) の 9 から 12 行が、スタンプを手で消す運用を書いています。

```mermaid
flowchart LR
    subgraph build_test["build と test の署名"]
        R["resolve_app_deps.sh --signature"] --> M["makefw/bin_internal/list_signature_inputs.sh"]
        R --> T["testfw/bin_internal/list_signature_scripts.sh"]
    end
    subgraph doxy["doxy の署名 (現状)"]
        D["doxy_signature.py"] --> P["app/&lt;name&gt;/prod だけ"]
    end
```

Figure: 現状の署名の計算と、framework の入力の自己記述

- **各案の最終像**:

```text
案 A  (推奨) framework の自己記述にそろえる
framework/doxyfw/bin_internal/list_signature_inputs.sh   (新規。makefw と同じ名前と出力の約束)
    # doxyfw の生成と警告に関わる入力の絶対パスを、1 行に 1 つ名前順に出力する。
    # 対象は makefile、Doxyfile、doxybook2-config.json、bin_internal/ と templates/ の全ファイル。
    # __pycache__ だけを除く。docs/、bin_test/、tests/ は含めない。
framework/makefw/bin_internal/doxy_signature.py
    app の Doxygen 入力 (今の処理) と、framework の一覧スクリプトの出力を合わせて署名する。
    パスはワークスペース相対にそろえる (build の署名と同じ)。ラベルは v2 にする。

make_doxy.stamp の例:
    DOXY_SIGNATURE=v2:<sha256>
    app/cjson/prod/Doxyfile.part.public<TAB><sha256>
    app/cjson/prod/include/cjson/....h<TAB><sha256>
    framework/doxyfw/Doxyfile<TAB><sha256>
    framework/doxyfw/templates/postprocess.sh<TAB><sha256>
    ...

案 B  署名の計算を 1 つにまとめる
resolve_app_deps.sh --signature <app> doxy を加え、doxy_signature.py をなくす。
Doxyfile.part の INPUT と IMAGE_PATH の解析 (doxy_signature.py の 118 から 236 行) を bash へ移すか、
bash から Python の補助を呼ぶ。build、test、doxy のスタンプが同じ形式になる。

案 C  版 1 の回答 (Q-001 の A、Q-002 の A)
doxy_signature.py の中に、doxyfw の 7 スクリプト、3 ファイル、templates を書き並べる。
doxyfw にファイルを足したときは、makefw の doxy_signature.py も直す。

案 D  doxy の省略判定をやめ、make doxy は毎回生成する
make_doxy.stamp、doxy_signature.py、__each_app_template.mk の 360 から 372 行と 396 から 398 行を消す。
```

どの案も、署名の中身が変わるため、既存のスタンプは初回の比較で一致せず、全 app の doxy が 1 回作り直されます。案 A から案 C は、[保守と検証](../../maintenance-verification.md) の 9 から 12 行の手作業の削除を不要にします。案 D の所要時間は、この作業では make を実行していないため測っていません。

- **独立の見立てとの相違**: 別の調査役 (Fable) に、この結論を伝えずに同じ資料を読ませたところ、案 B を推奨しました。理由は次のとおりです。
    - 署名の計算が build、test、doxy で 1 つになり、形式もそろう。
    - app 側の入力は、`INPUT` の解析 (`doxy_signature.py` の 18 から 63 行、118 から 164 行。`FILE_PATTERNS` と `EXCLUDE` は見ておらず近似) をやめ、build と同じ `collect_tree_signature_files` で `prod/` 全体を取れば足りる。`prod/` の中の内部ソースの変更でも public の生成単位が作り直されるが、多めに作り直す側なので安全である。
    - あわせて、testfw の `list_signature_scripts.sh` を `list_signature_inputs.sh` へ改名し、全 framework で一覧の名前をそろえる。

  こちらは、Doxyfile の値の解析を bash へ移す負担を重く見て案 A を推奨しました。ただし、Fable の「`prod/` 全体を取る」案では解析そのものが不要になり、bash へ移す負担はなくなります。案 B を選ぶ場合は、この走査の仕方と testfw の改名を含める前提で、補足に書いてください。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) doxyfw に makefw と同じ名前と約束の `bin_internal/list_signature_inputs.sh` を置きます。`doxy_signature.py` は、app の入力と、framework の一覧の出力を合わせて署名します。パスはワークスペース相対、ラベルは `v2` にします。
- ➖ B: 署名の計算を `resolve_app_deps.sh --signature <app> doxy` へまとめ、`doxy_signature.py` をなくします。framework の入力は案 A と同じ一覧スクリプトで定義します。
- ➖ C: 版 1 の回答のとおり、`doxy_signature.py` に doxyfw のファイルを書き並べます。
- ➖ D: doxy の省略判定をやめ、`make doxy` は毎回生成します。
- ➖ E: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 全 framework で同じ規則 (入力は各 framework が自己記述する) にそろえること、次に最終像の簡潔さ。  
理由: build と test の判定は、すでに「framework が自分の一覧を持ち、署名の計算はそれを読むだけ」の形です。案 A は doxy をこの形に加えるだけで、doxyfw にファイルを足しても makefw を直す必要がありません。案 B は計算の入口が 1 つになりますが、Doxyfile の値の解析 (継続行、`+=`、引用符) を bash へ移すか、bash と Python の 2 段にする必要があり、今より読みにくくなります。案 C は、makefw の 11 行が避けている一覧の更新漏れを、doxyfw と makefw の間に作ります。案 D は最も簡潔ですが、署名を失う代わりに全 app の doxy が毎回走り、その時間をこの作業では測っていません。重要な制約: `prod` の外の入力を表すため、行のパスを `prod` 相対からワークスペース相対へ変えます。この形式の変更は、ラベルを `v2` に上げて示します。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-001 です。

**Related**

[Q-001](#q-001-署名に含める-doxyfw-のファイル)、[Q-002](#q-002-署名を計算する場所)、[Q-015](#q-015-doxy-の署名に加える入力の種類)、[Q-024](#q-024-版-2-の範囲の局所検証)

### Q-015 doxy の署名に加える入力の種類

**Status**

解決済み

**Question**

doxy の署名へ、今の `prod/` の入力のほかに、どの入力を加えますか。

**Context**

- **経緯と背景**: [Q-014](#q-014-doxy-の署名の範囲を定める場所) は定義する場所を決めます。この Q は、加える入力の種類を決めます。版 1 の [Q-001](#q-001-署名に含める-doxyfw-のファイル) は doxyfw のファイルだけを対象にしていました。着手時のソースを見直し、版 1 が扱わなかった抜けを 2 つ確認しました。
- **根拠資料**: [doxy_signature.py](../../../../../framework/makefw/bin_internal/doxy_signature.py) の 118 から 164 行 (読むのは `INPUT` と `IMAGE_PATH` だけ)、185 から 194 行。[__each_app_template.mk](../../../../../framework/makefw/makefiles/__each_app_template.mk) の 340 から 400 行。[makefw の list_signature_inputs.sh](../../../../../framework/makefw/bin_internal/list_signature_inputs.sh) の 8 から 11 行。`.github/workflows/ci.yml` の 35 から 36 行 (`DOXYGEN_VERSION: "1.18.0"`、`DOXYBOOK2_VERSION: "1.6.1"`)。
- **確認した抜け**:
    - **@INCLUDE の先**: cplat、override-sample、porter、struct-meta の `Doxyfile.part.public` と `Doxyfile.part.internal` は、`@INCLUDE = ../../cplat/prod/Doxyfile.cplat-attributes` を読みます (例: [struct-meta の Doxyfile.part.public](../../../../../app/struct-meta/prod/Doxyfile.part.public) の 113 行)。署名は `@INCLUDE` を読まないため、このファイルを変えても、cplat を含む 4 app の doxy は作り直されません。
    - **ツールの版**: 署名にツールの版はありません。手元の Doxygen を上げても、入力が同じなら古い生成物が残ります。
    - **makefw の doxy のレシピ**: doxy の手順は makefw の `__each_app_template.mk` 340 から 400 行にあり、警告ファイルの名前と再表示を決めています。今の署名は、ここを変えても一致します。
- **各案の具体例**: 加える行の例です。

```text
A  doxyfw の一覧           framework/doxyfw/makefile<TAB><sha256> ...
B  makefw の一覧           framework/makefw/makefiles/__each_app_template.mk<TAB><sha256> ...
                           (build と同じ list_signature_inputs.sh の出力全体)
C  @INCLUDE の先           app/cplat/prod/Doxyfile.cplat-attributes<TAB><sha256>
                           (Doxyfile.part から再帰的にたどり、ワークスペースの中に限る)
D  ツールの版              TOOL<TAB>doxygen<TAB>1.18.0
                           TOOL<TAB>doxybook2<TAB>1.6.1
```

案 B を入れると、makefw のどのスクリプトを変えても、全 app の doxy が作り直されます。build はすでに同じ規則で全 app を作り直します。案 D の版の取得に `doxybook2 --version` が使えるかは、この作業では実行して確かめていません。

案 D には、もう 1 つ根拠があります。`doxygen` がない環境では、[run_doxyfw_make.sh](../../../bin_internal/run_doxyfw_make.sh) の 292 から 296 行が生成物を消して `exit 0` で終わり、`__each_app_template.mk` の 396 から 398 行はこれを成功としてスタンプを書きます。あとで Doxygen を入れても「Doxygen inputs are unchanged」で省かれ続けます。版を項目に入れ、ないときは `absent` と書けば、導入後の初回に作り直されます (Fable の指摘をソースで確認しました)。

**Answer**

選択方式: 複数選択

- ✅ A: (推奨) doxyfw の一覧 ([Q-014](#q-014-doxy-の署名の範囲を定める場所) で決めた場所の出力)
- ✅ B: (推奨) makefw の一覧 (`list_signature_inputs.sh` の出力全体)
- ✅ C: (推奨) `Doxyfile.part` から `@INCLUDE` でたどれるファイル
- ✅ D: (推奨) `doxygen` と `doxybook2` の版
- ➖ E: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A、B、C、D  
優先した基準: 生成結果を変えうる入力を、手作業の列挙なしに漏らさないこと。全 framework で同じ「範囲は広めに取る」規則にそろえること。  
理由: 案 A は BL-001 そのものです。案 C は、4 app が共有する属性の定義を変えたときに、今と同じく古い生成物が残る抜けを閉じます。案 B は、makefw の一覧が 8 から 11 行で採っている「影響しないスクリプトも含める」規則と同じ扱いです。案 D は、CI と手元で版が違うときに、手元の古い生成物を残さないためです。重要な制約: 案 B は、makefw の変更のたびに全 app の doxy を 1 回作り直します。案 D は、版の取得に失敗したときの扱い (署名の失敗として省略しない) を、最終仕様で決めます。

**Assessment**

A、B、C、D (いずれも推奨) を選択しました。複数選択の Q で、補足はありません。B により、makefw の入力の変更でも全 app の doxy が作り直されることを受け入れた回答です。ほかの回答と矛盾しないことを確かめました。反映先は LADR-001 です。

**Related**

[Q-001](#q-001-署名に含める-doxyfw-のファイル)、[Q-014](#q-014-doxy-の署名の範囲を定める場所)

### Q-016 Doxygen の警告の取り込み方

**Status**

解決済み

**Question**

`.warn` へ、Doxygen の警告をどの仕組みで取り込みますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-003](#q-003-警告の続きの行の残し方) と [Q-004](#q-004-警告の重複を除く単位) を置き換えます。版 1 は、キーワードで行を拾う今の抽出に、続きの行を拾う規則を足す局所の修正でした。見直したところ、Doxygen の警告は、すでに警告だけのファイルへ出力されていました。
- **根拠資料**: [run_doxyfw_make.sh](../../../bin_internal/run_doxyfw_make.sh) の 253 から 259 行 (`WARN_LOGFILE` を一時ファイルへ書き換え)、302 から 315 行、355 から 361 行、415 から 426 行、440 から 443 行、463 から 501 行。[extract_doxy_warnings.sh](../../../bin_internal/extract_doxy_warnings.sh) の 18 から 29 行。[Doxyfile](../../../Doxyfile) の 966 行 (`WARN_FORMAT = "$file:$line: $text"`) と 985 行。[makefile](../../../makefile) の 232 から 248 行 (Doxybook2)。[test_path_spaces.py](../../../bin_test/test_path_spaces.py) の 20 から 45 行。`WARN_LOGFILE` の仕様は <https://www.doxygen.nl/manual/config.html#cfg_warn_logfile> です。
- **現状**: 警告の出どころは 4 つです。

Table: 警告の出どころと今の抽出

| 出どころ | 出力の形 | 今の抽出 |
| --- | --- | --- |
| Doxygen の通常の実行 | `WARN_LOGFILE` の専用ファイル。警告とエラーだけ | キーワードで行を選ぶ |
| Doxygen の欠落検出 | 同上 | キーワードで行を選び、行単位で重複を除く |
| Doxybook2 | 標準出力と標準エラーが混ざったログ | キーワードで行を選ぶ |
| 自前の Python (`normalize-function-references.py`、`generate-dependency-report.py`) | 標準エラー。`Info:` と `Warning:` が混ざる | キーワードで行を選ぶ |

Doxygen の 2 つは、ファイル自体が警告だけです。キーワードで行を選ぶ必要はなく、選ぶことで、字下げの続きの行 (`  parameter 'b'`) と、`warning` を含まない行 (例: `error:` の行) が落ちます。`WARN_FORMAT` は `$file:$line: $text` であり、行頭からパスが始まるため、パスを切り出す perl も不要です。1 つの警告は、字下げのない行で始まり、字下げの行が続く「レコード」です。

- **各案の最終像**:

```text
案 A  (推奨) Doxygen の 2 つは WARN_LOGFILE をレコード単位でそのまま取り込む
    Doxygen の通常の実行と欠落検出:
        CR と ANSI だけを除き、WARN_LOGFILE の全行を .warn へ入れる。
        欠落検出の重複除去は、レコード (ヘッダー行と続きの行) 単位で行う。
    Doxybook2 と自前の Python:
        今の extract_doxy_warnings.sh のキーワード抽出のまま。

.warn の例:
    include/sample.h:40: warning: The following parameter of sample(int a, int b) is not documented:
      parameter 'b'
    include/sample.h:52: warning: return type of member sample2 is not documented

案 B  案 A に加え、自前の Python も警告を専用ファイルへ書く
    normalize-function-references.py と generate-dependency-report.py は、
    警告だけを $file:$line: warning: $text の書式で、環境変数が指すファイルへ書く。
    標準エラーの Info: はそのまま表示する。
    キーワード抽出は、外部ツールの Doxybook2 のログだけに残る。

案 C  版 1 の回答 (Q-003 の A、Q-004 の A)
    今のキーワード抽出のまま、残した警告行の直後の字下げの行も残す。
    欠落検出の重複除去は、ヘッダー行と続きの行のかたまり単位にする。
```

- **独立の見立てとの相違**: Fable も、`WARN_LOGFILE` を正本にする点は同じでした。違いは置き場所です。Fable は、抽出、レコード単位の重複除去、`is ambiguous` の致命判定 (445 行)、`command not found` の除外を、1 つの Python モジュール (`bin_internal/collect_doxy_warnings.py`) にまとめる案を推奨しました。入力の種類は `--format doxygen-logfile` と `--format mixed` で指定します。また、5 か所の呼び出しにある `[ -x "$EXTRACT_DOXY_WARNINGS" ]` の検査は、実行ビットが落ちると警告を無言ですべて捨てるため、削除して、ないときはエラーにする案です。この 2 点は、案 A と案 B のどちらにも足せます。採る場合は補足に書いてください。
- **`.warn` の利用者**: CI は `doxy*.warn` のファイルを一覧にして保存し (`.github/workflows/ci.yml` の 800 行と 864 行)、tree-checks は `doxy*.warn` を表示の対象から外しています (`.github/actions/tree-checks/action.yml` の 53 行)。行数を警告の件数として数える処理は見つかっていません。`WARN_LOGFILE` の全行を取り込むと、今は落ちている `error:` の行が新たに `.warn` に現れる可能性があります。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) Doxygen の通常の実行と欠落検出は、`WARN_LOGFILE` の全行を、CR と ANSI だけを除いて取り込みます。重複除去はレコード単位です。Doxybook2 と自前の Python は、今のキーワード抽出のままです。
- ➖ B: 案 A に加え、自前の Python 2 本も警告を専用ファイルへ同じ書式で書き、キーワード抽出は Doxybook2 だけに残します。
- ➖ C: 版 1 の回答のとおり、キーワード抽出に続きの行の規則を足し、重複除去をかたまり単位にします。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 構造化された出力があるものは、文字列の推測でなく構造で扱うこと。次に変更の範囲を BL-002 の出どころに絞ること。  
理由: Doxygen は警告だけを `WARN_LOGFILE` へ書いており、今の抽出はその構造を捨ててから推測し直しています。案 A は推測をやめるだけで、続きの行もエラーの行も残ります。字下げの続きが引数一覧以外にあるか (版 1 の未確認点) にも左右されません。案 B は自前の Python の出力の形も変えますが、今そこで落ちている警告は見つかっていません。案 C は推測の規則を増やし、`warning` を含まない行が落ちる問題を残します。重要な制約: `makefile-usage.md` の 177 行と、`test_path_spaces.py` の期待 (1 行の警告 5 件) は、Doxygen の取り込みと Doxybook2 などの抽出を分けて書き直します。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-002 です。

**Related**

[Q-003](#q-003-警告の続きの行の残し方)、[Q-004](#q-004-警告の重複を除く単位)、[Q-024](#q-024-版-2-の範囲の局所検証)

### Q-017 生成単位の入口ページの保証

**Status**

解決済み

**Question**

Markdown 版の各生成単位 (`docs/doxybook2*/`) の入口ページ `README.md` を、どの仕組みで全 app に用意しますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-006](#q-006-各-app-の索引の形) のうち「どのページへリンクできるか」の前提を置き換えます。版 1 は、入口ページがない cjson と subfolder-sample では、実在する `Files/README.md` だけをリンクする案でした。これでは、どのページが生成されるかを、索引の書き手が app ごとに知る必要があります。索引の形そのものは [Q-018](#q-018-各-app-の-docs-の索引の形) で決めます。
- **根拠資料**: [postprocess.sh](../../../templates/postprocess.sh) の 1231 から 1263 行 (mainpage を `README.md` にする処理)、1284 から 1305 行 (`Files`、`Modules`、`Classes`、`Namespaces`、`Examples` の一覧のうち、空でないものを各フォルダーの `README.md` にする処理)。[Doxyfile](../../../Doxyfile) の 997 行 (`INPUT = ./README.md ...`) と 1209 行 (`USE_MDFILE_AS_MAINPAGE = ./README.md`)。[cjson の Doxyfile.part.public](../../../../../app/cjson/prod/Doxyfile.part.public) と [subfolder-sample の Doxyfile.part.public](../../../../../app/subfolder-sample/prod/Doxyfile.part.public) の `USE_MDFILE_AS_MAINPAGE =`。
- **現状**: 入口ページの `README.md` は、`prod/README.md` (mainpage) があるときだけ作られます。中身は mainpage の本文だけで、一覧へのリンクはありません。そのため、既存の 9 app の索引は、`Files/README.md` や `Modules/group__*.md` を app ごとに書き分けています。Doxygen を使う 12 app のうち、`prod/README.md` がないのは cjson と subfolder-sample だけです。この 2 つは `USE_MDFILE_AS_MAINPAGE` を空にし、ベースの既定を打ち消しています。HTML 版の `index.html` は、mainpage がなくても Doxygen が作ります。
- **各案の最終像**:

```text
案 A  (推奨) doxyfw が入口ページを必ず作り、一覧へのリンクを付ける
    postprocess.sh の最後に、docs/doxybook2_<sub>/README.md を必ず置く。
        mainpage があれば、その本文 (今と同じ)。
        なければ、PROJECT_NAME の見出しだけ。
        末尾に、実在する一覧だけへのリンクを生成する。

    生成例 (cjson の public。mainpage なし):
        # Document of cjson (public)

        ## 一覧

        - [ファイルの一覧](Files/README.md)

    生成例 (calc の public。mainpage あり):
        # Document of calc (public)

        これは、c-modernization-kit を利用した計算機能の ... サンプルです。
        ...
        ## 一覧

        - [ファイルの一覧](Files/README.md)
        - [カテゴリの一覧](Modules/README.md)

案 B  入力の規約で保証する
    Doxyfile.part* を持つ app には prod/README.md を必須にする。
    run_doxyfw_make.sh は、mainpage のファイルがなければエラーで止める。
    cjson と subfolder-sample に prod/README.md を足し、全 app の part から
    USE_MDFILE_AS_MAINPAGE の再指定と空指定を消す (ベースの既定に任せる)。
    入口ページの中身は mainpage の本文だけのまま。一覧へのリンクは各 app の索引に書く。

案 C  保証しない (版 1 の Q-006 の A)
    入口ページの有無は app ごとに違うまま。索引は実在するページだけをリンクする。
```

案 A では、mainpage を持つ 10 app の入口ページにも「一覧」の節が加わり、生成物が変わります。生成物は Git 管理外です。

- **独立の見立てとの相違**: Fable は案 B を推奨しました。理由は、入口ページを作る経路が「mainpage を移す」と「合成する」の 2 本になるのを避け、「`Doxyfile.part*` があれば `prod/README.md` が必須」の 1 本の規則にして、doxyfw がエラーで強制できるためです。リスクとして、cjson の `prod/README.md` は、外部由来の cJSON の説明と混同されない内容にする必要がある、と挙げています。こちらが案 A を推した理由は、案 B では入口ページから一覧へのリンクがなく、索引の書き手が `Modules` の有無などを app ごとに知る必要が残るためです。2 つは排他ではなく、案 B の規則に案 A の「一覧」の節の生成を足す形もとれます。その場合は補足に書いてください。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) doxyfw の `postprocess.sh` が、全生成単位に入口ページを必ず作り、実在する一覧へのリンクを末尾に生成します。mainpage がなければ `PROJECT_NAME` の見出しだけにします。
- ➖ B: `Doxyfile.part*` を持つ app に `prod/README.md` を必須にし、ないときは doxyfw がエラーで止めます。cjson と subfolder-sample に足します。入口ページの中身は今のままです。
- ➖ C: 保証しません。索引は実在するページだけをリンクします。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: どの app の索引も同じ 2 つのリンクで済むよう、生成物の形を framework が保証すること。  
理由: 案 A では、どの生成単位にも入口ページがあり、そこから実在する一覧へたどれます。索引の書き手は、`Modules` が生成されるかなどを知る必要がなくなります。一覧の有無は、`postprocess.sh` がすでに 1284 から 1305 行で判定しています。案 B は入口ページの有無をそろえ、規則も 1 本で明快ですが、一覧へのリンクは app ごとの手書きに残ります。cjson と subfolder-sample の mainpage に書く内容も新たに要ります。案 C は app ごとの違いを残します。重要な制約: 案 A は doxyfw の出力変換の変更であり、[保守と検証](../../maintenance-verification.md) の 3 から 7 行に従って、変更前後の生成 Markdown を比べます。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-003 です。

**Related**

[Q-006](#q-006-各-app-の索引の形)、[Q-018](#q-018-各-app-の-docs-の索引の形)

### Q-018 各 app の docs の索引の形

**Status**

解決済み

**Question**

Doxygen を使う app の `docs/README.md` で、API 仕様書とモジュール仕様書の節を、どの形にそろえますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-005](#q-005-索引を追加する-app) と [Q-006](#q-006-各-app-の索引の形) を置き換えます。版 1 は、索引がない app に新しく書き足すだけで、既存の 9 app の書き方の違いは残る案でした。[Q-005](#q-005-索引を追加する-app) の回答 B (struct-meta も含める) は、この Q の対象 (Doxygen を使う全 app) に含まれます。
- **根拠資料**: Doxygen を使う 12 app (`prod/Doxyfile.part*` がある app) は、calc、calc.net、cjson、cplat、doxygen-sample、override-sample、porter、process-orchestration-sample、service-sample、string-catalog-sample、struct-meta、subfolder-sample です。`docs/README.md` がないのは、cjson、struct-meta、subfolder-sample です。既存の例は [calc](../../../../../app/calc/docs/README.md) の 7 から 47 行、[calc.net](../../../../../app/calc.net/docs/README.md) の 7 から 25 行、[cplat](../../../../../app/cplat/docs/README.md) の 80 から 110 行、[process-orchestration-sample](../../../../../app/process-orchestration-sample/docs/README.md) の 7 から 26 行です。
- **現状の違い**: 既存の 9 app の節は同じ手本から書かれていますが、細部が分かれています。

Table: 既存の索引の書き方の違い

| 違い | 例 |
| --- | --- |
| 見出しの構成 | calc.net は「Doxygen (API 仕様書、モジュール仕様書)」の 1 節。ほかは API 仕様書とモジュール仕様書の 2 節 |
| 子項目 | calc、cplat、porter、override-sample は `group__*` のページ。service-sample などは `files.html`。doxygen-sample はなし |
| リンクの名前 | doxygen-sample は「doxygen」。ほかは app 名 |
| `\toc` の除外 | process-orchestration-sample だけ `exclude="doxybook2/*,prompts/*"` の 1 引数 |

- **各案の最終像**: 案 A の cjson の例です。生成単位が public と internal の 2 つの app は、節が 2 つになります。

```markdown
# cjson

<app の説明 (app ごとの手書き)>

## API 仕様書

<!-- docsfw の仕上がりパスに対する相対リンク。この Markdown からの相対パスではない -->

- [cjson (public) の Doxygen](../../../doxygen/cjson_public/index.html)
- [cjson (public) の単一ファイル版](doxybook2_public/README.md)

## 関連ドキュメント

\toc depth=-1 exclude-basedir=true exclude="doxybook2_public/*"
```

```text
案 A  (推奨) 全 12 app を、上の固定形に手書きでそろえる
    生成単位ごとに 2 行 (HTML の index.html と、Q-017 の入口ページ)。
    見出しは public が「API 仕様書」、internal と分割しない Doxyfile.part が「モジュール仕様書」。
    group__* や files.html の子項目は消す (入口ページの一覧が代わる)。
    app 固有のページ (例: cplat の hashtable の管理方式) は、2 行の下の子項目に残してよい。
    cjson、struct-meta、subfolder-sample は新しく作る。

案 B  案 A に、機械の検査を加える
    doxyfw に bin/check-docs-index.py を置く。走査の根は引数で受け取り、
    */prod/Doxyfile.part* から期待する 2 行を求め、docs/README.md にないとエラーにする。
    tree-checks から呼ぶ。

案 C  節を make doxy が生成する
    make doxy が、生成単位の一覧から docs/api-index.md (Git 管理外) を生成する。
    各 docs/README.md は、そのページへの 1 行だけを持つ。

案 D  版 1 の回答 (Q-005 の B、Q-006 の A)
    cjson、subfolder-sample、struct-meta に新しく書く。既存の 9 app は変えない。
```

- **独立の見立てとの相違**: Fable は案 B を推奨しました。手で保つ形は、機械の検査で漏れを止めなければ、やがてずれる、という理由です。こちらも、`docs/README.md` は手書きの文章と混ざるため生成しない、という点は同じ見立てです。こちらが案 A を推したのは、検査のスクリプトとその置き場所 (framework から `app/` を走査する) が新たな管理対象になるためです。[Q-019](#q-019-発行対象の-app-の決め方) で発行対象を自動検出にすると、索引の漏れは発行サイトで目に見えるようになります。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) Doxygen を使う全 12 app の節を、生成単位ごとに 2 行の固定形に手書きでそろえます。`group__*` などの子項目は消し、app 固有のページだけを子項目に残してよいことにします。
- ➖ B: 案 A に加え、固定形の 2 行があるかを確かめる検査を doxyfw に置き、tree-checks から呼びます。
- ➖ C: `make doxy` が索引のページを生成し、各 `docs/README.md` はそのページへの 1 行だけを持ちます。
- ➖ D: 版 1 の回答のとおり、3 app に新しく書き、既存の 9 app は変えません。
- ➖ E: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 全 app で同じ形にし、app ごとの知識を索引から除くこと。次に、読み手がたどる段数と、管理するスクリプトを増やさないこと。  
理由: [Q-017](#q-017-生成単位の入口ページの保証) の案 A があれば、どの生成単位も同じ 2 行でたどれます。手書きの部分は生成単位の数だけになり、`Doxyfile.part.*` を足したときは 2 行を足すだけです。案 B は漏れを機械で止めますが、検査のスクリプトが増えます。漏れが続く場合に足せば足ります。案 C は手書きをなくしますが、読み手はホームから生成ページを経て入口ページへ進むため、1 段増えます。案 D は既存の違いを残します。重要な制約: 案 A から案 C は、[Q-017](#q-017-生成単位の入口ページの保証) が案 C (保証しない) だと、cjson などの入口ページへのリンクが切れます。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-003 です。

**Related**

[Q-005](#q-005-索引を追加する-app)、[Q-006](#q-006-各-app-の索引の形)、[Q-017](#q-017-生成単位の入口ページの保証)、[Q-019](#q-019-発行対象の-app-の決め方)

### Q-019 発行対象の app の決め方

**Status**

解決済み

**Question**

発行サイトに載せる app の `docs/` を、どの仕組みで決めますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-007](#q-007-発行サイトへの-subfolder-sample-の追加) を置き換えます。版 1 は、手で保つ一覧に subfolder-sample を 1 つ足す案でした。
- **根拠資料**: [pub_markdown.config.yaml](../../../../../.vscode/pub_markdown.config.yaml) の 97 から 100 行。docsfw はこの一覧を、Pandoc の経路 ([pub_markdown_core.sh](../../../../docsfw/bin_internal/pub_markdown_core.sh) の 1029 行、1366 から 1391 行、1436 から 1450 行) と、MkDocs の経路 ([stage_livedocs.py](../../../../docsfw/livedocs/bin/stage_livedocs.py) の 243 から 269 行と 1697 行、[livedocs_autostage_hook.py](../../../../docsfw/livedocs/bin/livedocs_autostage_hook.py) の 48 行) の 2 か所で解析します。[サブフォルダーの統合の設計](../../../../docsfw/docs/subfolder-docs-merge-design.md) の 150 から 153 行は、項目を `alias=path` に限っています。
- **現状**: 100 行の一覧にある app は 12 個で、名前順です。`docs/` を持つのに一覧にない app は、subfolder-sample と process-orchestration-sample です。process-orchestration-sample は `docs/README.md` を持ちますが、`git log -S` で確かめた範囲では、一覧に一度も載っていません。意図して外したのか、足し忘れかは、記録から分かりません。`docs/` がない app (lua、zlib、sqlite、openssl、tutorial、empty-lib) は、どの案でも対象外です。
- **各案の最終像**:

```yaml
# 案 A (推奨) の 100 行
mergeSubfolderDocs: *=app/*/docs skills=.agents/skills docsfw=${DOCSFW_HOME}/docs doxyfw=${DOXYFW_HOME}/docs makefw=${MAKEFW_HOME}/docs testfw=${TESTFW_HOME}/docs
```

```text
案 A  docsfw に、別名とパスの両方に * を 1 つずつ書く項目を加える
    * に当たるディレクトリ名を別名にし、実在するディレクトリだけへ名前順に展開する。
    Pandoc と MkDocs の 2 つの解析に同じ展開を実装し、両方にテストを足す。
    発行対象は 14 app になる (subfolder-sample と process-orchestration-sample が加わる)。

案 B  一覧を手で保ち、subfolder-sample と process-orchestration-sample を足す

案 C  版 1 の回答 (Q-007 の A)。subfolder-sample だけを足す
```

- **独立の見立て**: Fable も案 A を推奨しました。追加のリスクとして、`docs/README.md` を持たない `docs/` (例: `prompts/` だけ) も発行サイトに載る点を挙げています。今の 14 app の `docs/` は、すべて `docs/README.md` を持つか、[Q-018](#q-018-各-app-の-docs-の索引の形) で作る対象です。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) docsfw の `mergeSubfolderDocs` に `*=app/*/docs` の形の項目を加え、Pandoc と MkDocs の両方で展開します。process-orchestration-sample も発行対象になります。
- ➖ B: 一覧を手で保ち、subfolder-sample と process-orchestration-sample を足します。
- ➖ C: 版 1 の回答のとおり、subfolder-sample だけを足します。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 新しい app を足したときに、設定を直さなくても発行される形にすること。Pandoc と MkDocs を対称に直すこと。  
理由: 手で保つ一覧では、すでに 2 つの app が漏れています。案 A では `docs/` を持つ app が自動で載り、展開の順も今の一覧と同じ名前順です。案 B は今の漏れを直しますが、次の app で同じ漏れが起きます。案 C は process-orchestration-sample の漏れを残します。重要な制約: 案 A は docsfw の 2 つの解析を変えるため、変更先に docsfw のサブモジュールが加わります。発行したくない app を外す書き方は、この案に含めていません。process-orchestration-sample を発行しない意図がある場合は、補足に書いてください。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-003 です。

**Related**

[Q-007](#q-007-発行サイトへの-subfolder-sample-の追加)、[Q-018](#q-018-各-app-の-docs-の索引の形)、[Q-022](#q-022-版-2-の範囲のコミットの分け方)

### Q-020 生成ヘッダーのスレッド セーフの文面の正本

**Status**

解決済み

**Question**

生成ヘッダーの条件付きスレッド セーフの段落と、cplat のライブラリの手書きヘッダーの同じ意味の段落との関係を、どう保ちますか。

**Context**

- **経緯と背景**: この Q は、[Q-008](#q-008-生成するスレッド-セーフの文面) で X (意図不明) が選ばれたことによる再生成です。補足は「変更量が多くても、全 app で理想的かつ対称にすることを意識してほしい」でした。版 1 は、生成器の中の 4 か所 (宣言 3 つと `FORMAT_WRAPPER_THREAD_SAFETY`) だけを見て、文面を変えるかを問いました。見直したところ、同じ意味の段落は、生成器の外のライブラリのヘッダーにもありました。生成器の中での組み立て方は [Q-021](#q-021-生成器の宣言の組み立て方) で決めます。
- **用語**: ここでの「正本」は、文面を直すときに最初に直す 1 か所を指します。
- **根拠資料**: [string_catalog_gen.py](../../../../../app/cplat/bin_internal/string_catalog_gen.py) の 1343 から 1350 行、1364 から 1371 行、1410 から 1417 行、1442 から 1450 行。[string_catalog.h](../../../../../app/cplat/prod/include/cplat/string_catalog/string_catalog.h) の 89 から 95 行、155 から 161 行、181 から 187 行、298 から 304 行。[filter.h](../../../../../app/cplat/prod/include/cplat/string_catalog/filter.h) の 893 から 898 行、952 から 957 行、984 から 989 行。[Doxygen コメントの規範](../../../../../app/general/docs/doxygen-comment-guideline.md) の 83 行。[@copydoc の活用ガイド](../../copydoc.md) の 7 から 14 行。
- **現状**: 生成される `<prefix>_format` などは、ライブラリの `cplat_string_catalog_format` などへ委譲するだけです。生成器のコメント (1440 から 1441 行) も、「同関数と同じ条件を記載する」と書いています。段落の意味はライブラリと同じですが、表記が 1 か所違います。

```text
ライブラリ (string_catalog.h の 93 行)
     *  cplat_string_catalog_set_language() で言語を設定しておらず、言語がまだ決まっていない場合は、
生成器 (1347 行。生成後は @c cplat_string_catalog_set_language)
     *  @c @LIBRARY@_set_language で言語を設定しておらず、言語がまだ決まっていない場合は、
```

生成ヘッダーは string-catalog-sample などの別の生成単位に入るため、規範の 83 行に従い、cplat のシンボルはコード表記 (`@c`) にしています。この差は規範どおりであり、バイト列を共有することはできません。ライブラリの段落と生成器の段落が一致しているかを確かめる仕組みはなく、片方だけを直すと、利用者が読む 2 つの契約が分かれます。

- **各案の最終像**:

```text
案 A  (推奨) 文面は変えない。ライブラリとの一致をテストで保つ
    生成器の段落は今のバイト列のまま (生成ヘッダーの差分は 0)。
    app/cplat/bin_test/test_string_catalog_gen.py に、次のテストを足す。
        ライブラリのヘッダーから、委譲先の関数 (format、vformat、get_note) の段落を読む。
        "名前()" を "@c 名前" に読み替えたものが、生成器の段落と一致することを確かめる。
        対応 (生成の関数とライブラリの関数) は、テストの中の小さな表で持つ。

案 B  全文の代わりに参照だけを書く
     *  @par            スレッド セーフ
     *  @c cplat_string_catalog_format と同じです。
    生成ヘッダーの文面が変わる。VS Code のホバーなどでは条件が読めなくなる (copydoc.md の 7 から 14 行と同じ問題)。

案 C  版 1 の Q-008 の A。文面は変えず、ライブラリとの一致も確かめない
```

- **独立の見立て**: Fable も案 A と同じ推奨でした (生成器からライブラリのヘッダーを書き換えず、正規化したうえでの一致をテストで確かめる)。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) 生成される文面は変えません。ライブラリのヘッダーの委譲先の段落と、表記を読み替えたうえで一致することを、`bin_test/test_string_catalog_gen.py` で確かめます。
- ➖ B: 生成ヘッダーには全文を書かず、「`@c cplat_string_catalog_format` と同じです」の参照だけを書きます。
- ➖ C: 文面を変えず、ライブラリとの一致も確かめません。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 利用者が読む契約が、手書きのライブラリと生成物のあいだで分かれないこと。次に、ヘッダーだけで契約が読めること。  
理由: 案 A は、生成器の中の重複 ([Q-021](#q-021-生成器の宣言の組み立て方)) と、生成器とライブラリの間の重複の両方で、食い違いを機械で止めます。生成ヘッダーのバイト列は変わらないため、string-catalog-sample などの利用側の差分もありません。案 B は重複を消しますが、[@copydoc の活用ガイド](../../copydoc.md) が挙げるホバーと LLM の制限と同じ問題が出ます。案 C は版 1 の範囲のままです。重要な制約: 実装がこの段落の条件と一致するかは、この作業では読み直していません (版 1 の [Q-008](#q-008-生成するスレッド-セーフの文面) と同じ)。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-004 です。

**Related**

[Q-008](#q-008-生成するスレッド-セーフの文面)、[Q-021](#q-021-生成器の宣言の組み立て方)

### Q-021 生成器の宣言の組み立て方

**Status**

解決済み

**Question**

`string_catalog_gen.py` のスレッド セーフの段落を、どの仕組みで各宣言へ入れますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-009](#q-009-文面の組み立て方) を置き換えます。版 1 の回答 C は、条件付きの段落と無条件の文を定数にし、trace と同じ連結で入れる案でした。見直したところ、組み立て方が生成器の中で 3 種類に分かれていました。
- **根拠資料**: [string_catalog_gen.py](../../../../../app/cplat/bin_internal/string_catalog_gen.py) の 863 行と 949 行 (ラッパーで定数を行の並びへ展開)、992 から 1004 行 (`expand`)、1195 から 1197 行、1255 から 1437 行 (`ACCESSOR_DECLARATIONS`。段落を直書き)、1455 から 1466 行、1469 から 1607 行 (`TRACE_WRITE_DECLARATION`。定数を連結)。[test_string_catalog_gen.py](../../../../../app/cplat/bin_test/test_string_catalog_gen.py) の 260 から 279 行、775 から 786 行。
- **現状**: 生成器には `@par            スレッド セーフ` が 21 か所あり、中身は次の種類です。

Table: 生成器のスレッド セーフの段落

| 種類 | 箇所 | 今の書き方 |
| --- | --- | --- |
| 無条件 (本関数はスレッド セーフです。) | 12 | 直書き |
| 言語設定の条件付き | 3 と、ラッパーの定数 1 | 直書きと定数 |
| trace の write の条件付き | 定数 1 (宣言とラッパーが共有) | 定数の連結 |
| スレッド セーフでない (set_tracer、set_filter) | 2 | 直書き (文は少し違う) |
| 出力先や接続の条件付き (get_tracer、get_filter) | 2 | 直書き (文は少し違う) |

trace の write の段落 (1457 から 1462 行) の、言語と環境変数の 3 行は、言語設定の条件付きの段落 (1444 から 1449 行) と同じ文です。

- **各案の最終像**:

```python
# 案 A (推奨): 種類の表を 1 つ置き、宣言は目印で参照する
THREAD_SAFETY = {
    "safe": "本関数はスレッド セーフです。",
    "language": (... 言語設定の条件付きの段落 ...),
    "trace_write": (... 出力先と条件式の文 ... + 言語の 3 行 (language から合成) + ...),
    ...
}

ACCESSOR_DECLARATIONS = """\
    /**
     *  @brief          本カタログ定義を使用して、文字列を組み立てます。
     ...
     *  @THREAD_SAFETY:language@
     */
    @EXPORT@int @API@@MODULE@_format(char *dest, size_t dest_size, int string_key, ...);
"""
# expand() が @THREAD_SAFETY:<種類>@ を、@par の見出しを含む段落へ置き換える。
# 未定義の種類と、展開されずに残った目印は、生成時にエラーにする。
# ラッパー (863 行、949 行) も同じ表を引く。TRACE_WRITE_DECLARATION の連結はなくす。
```

```text
案 B  宣言を表 (データ) にする
    各宣言を brief、param、return、本文、スレッド セーフの種類、シグネチャの組で持ち、
    1 つの描画関数が Doxygen コメントを作る。約 350 行の文面を書き換える。

案 C  版 1 の回答 (Q-009 の C)
    条件付きの段落と無条件の文を定数にし、ACCESSOR_DECLARATIONS を定数ごとに分けて連結する。
    TRACE_WRITE_DECLARATION と同じ書き方になる。
```

どの案も、生成ヘッダーのバイト列は変えません。移行の前後で生成ヘッダーを比べれば、差分 0 で確かめられます。テストは、「生成器のテンプレートに、表の外の `@par            スレッド セーフ` がないこと」と、「各宣言に段落が 1 つずつあること」を確かめます。

- **独立の見立て**: Fable も案 A を推奨しました。案 C は 1 つの宣言の文字列を定数ごとに分断して全体が読めなくなり、案 B はスレッド セーフをそろえるだけのために全面の書き換えになり過剰である、という理由です。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) スレッド セーフの種類の表を 1 つ置き、すべての宣言とラッパーは `@THREAD_SAFETY:<種類>@` の目印で参照して、`expand` で展開します。trace の連結もこの形にそろえます。
- ➖ B: 宣言を表 (データ) にし、1 つの描画関数で Doxygen コメントを作ります。
- ➖ C: 版 1 の回答のとおり、定数を連結します。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 段落の正本を種類ごとに 1 か所にし、組み立て方を生成器の中で 1 種類にそろえること。次に、1 つの宣言をテンプレートの上で通して読めること。  
理由: 案 A は、messages、trace、ラッパーの 3 つの書き方を 1 つにし、21 か所の段落をすべて表から出します。宣言のテンプレートは 1 本の文字列のままです。案 B は最も構造的ですが、スレッド セーフ以外の文面まで書き換えるため、BL-005 に対して変更が大き過ぎます。案 C は版 1 の回答であり、連結の境目が定数の数だけ増えます。重要な制約: 目印の展開は、今の `expand` の置換 (992 から 1004 行) に足します。`str.format` は使いません (995 行のコメントの理由)。[Q-020](#q-020-生成ヘッダーのスレッド-セーフの文面の正本) のテストは、この表の `language` を照合の対象にします。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-004 です。

**Related**

[Q-009](#q-009-文面の組み立て方)、[Q-020](#q-020-生成ヘッダーのスレッド-セーフの文面の正本)

### Q-022 版 2 の範囲のコミットの分け方

**Status**

解決済み

**Question**

版 2 の回答で変更先が広がった場合も、[Q-010](#q-010-コミットの分け方) の回答 A (Git リポジトリごとに 1 コミット) をそのまま適用しますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-010](#q-010-コミットの分け方) を引き継ぐかを確かめます。版 2 の推奨をすべて採ると、変更先は次のリポジトリに広がります。この Q の回答は、いまのコミットを許可しません。
- **根拠資料**: `.gitmodules` (doxyfw、testfw、makefw、docsfw、porter、cjson、cplat などがサブモジュール)。[ワークスペース作業ガイド](../../../../../app/general/docs/workspace-agent-workflow.md) の 10 から 14 行。
- **推奨をすべて採ったときの変更先**:

Table: 版 2 の推奨を採ったときの変更先

| リポジトリ | 変更の例 | 関係する Q |
| --- | --- | --- |
| framework/makefw | `doxy_signature.py`、`bin_test/` | [Q-014](#q-014-doxy-の署名の範囲を定める場所)、[Q-015](#q-015-doxy-の署名に加える入力の種類) |
| framework/doxyfw | `list_signature_inputs.sh`、警告の取り込み、`postprocess.sh`、文書、案件文書 | [Q-014](#q-014-doxy-の署名の範囲を定める場所)、[Q-016](#q-016-doxygen-の警告の取り込み方)、[Q-017](#q-017-生成単位の入口ページの保証) |
| framework/docsfw | `mergeSubfolderDocs` の展開 (Pandoc と MkDocs) | [Q-019](#q-019-発行対象の-app-の決め方) |
| app/cplat | `string_catalog_gen.py`、`bin_test/`、`docs/README.md` | [Q-018](#q-018-各-app-の-docs-の索引の形)、[Q-020](#q-020-生成ヘッダーのスレッド-セーフの文面の正本)、[Q-021](#q-021-生成器の宣言の組み立て方) |
| app/cjson、app/porter | `docs/README.md` | [Q-018](#q-018-各-app-の-docs-の索引の形) |
| 親リポジトリ | 親の 9 app の `docs/README.md`、`.vscode/pub_markdown.config.yaml`、gitlink | [Q-018](#q-018-各-app-の-docs-の索引の形)、[Q-019](#q-019-発行対象の-app-の決め方) |

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) 引き継ぎます。Git リポジトリごとに、この案件の変更を 1 コミットにします。親のファイルと gitlink は、サブモジュールのあとで親の 1 コミットにします。
- ➖ B: 仕組みの単位 (署名、警告、索引と発行、生成器の文面) ごとにコミットします。1 つの仕組みが複数のリポジトリにまたがるときは、リポジトリの数だけコミットします。
- ➖ C: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 版 1 の回答を変える理由がない点は、そのまま引き継ぐこと。  
理由: 変更先が増えても、サブモジュールの中身と親の gitlink は別の差分であり、[Q-010](#q-010-コミットの分け方) の推奨の理由は変わりません。案 B は、仕組みごとのレビューはしやすくなりますが、makefw と doxyfw のように 1 つのリポジトリに複数のコミットが並びます。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-005 です。

**Related**

[Q-010](#q-010-コミットの分け方)、[Q-023](#q-023-版-2-の範囲の実装を始める時点)

### Q-023 版 2 の範囲の実装を始める時点

**Status**

解決済み

**Question**

版 2 で加わった変更先 (docsfw、cplat 以外の app の `docs/README.md` など) にも、[Q-011](#q-011-実装を始める時点) の回答 C (ファイルが重ならなければ実施中の案件と同時に実装する) を適用しますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-011](#q-011-実装を始める時点) を引き継ぐかを確かめます。回答 C の補足は「毎回の変更で 5 時間待つのは非効率である。他の案件と並行してもよい」でした。回答 C は、[推進計画](../../../../../app/general/docs/prompts/current/261211-remaining-backlog-plan-design.md) の 158 行 (同じサブモジュールを変更する案件は並行させない) と矛盾することを示したうえでの選択です。
- **現状**: 版 2 で加わる変更先のうち、docsfw と、親リポジトリの app の `docs/README.md` は、版 1 の確認範囲になかったリポジトリです。実施中の案件が、これらのファイルを変更するかは、この作業では確かめていません。同時に実装する場合の「ファイルが重ならない」の確認は、着手の直前に、実施中の案件の対象成果物と照らして行います。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) 引き継ぎます。版 2 で加わった変更先も、ファイルが重ならなければ実施中の案件と同時に実装します。着手の直前に、重なりを確かめます。
- ➖ B: 版 1 で示したリポジトリ (makefw、doxyfw、cplat、cjson、subfolder-sample) だけに回答 C を適用し、版 2 で加わったリポジトリは、同じサブモジュールを変更する実施中の案件の終了を待ちます。
- ➖ C: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 回答 C の補足に示された意図 (待ち時間をなくす) を、版 2 の範囲にも同じに当てはめること。  
理由: 補足の理由は、リポジトリの種類によりません。案 B は、版 2 で加わったリポジトリだけを待たせる理由がありません。重要な制約: 同時に実装しても、同じファイルを変更する場合は、どちらかの終了を待ちます。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-005 です。

**Related**

[Q-011](#q-011-実装を始める時点)、[Q-022](#q-022-版-2-の範囲のコミットの分け方)

### Q-024 版 2 の範囲の局所検証

**Status**

解決済み

**Question**

版 2 の推奨を採った場合、実装後の正しさを、どの確認で判断しますか。

**Context**

- **経緯と背景**: この Q は、版 1 の [Q-012](#q-012-局所検証で実行する確認) を置き換え、[Q-013](#q-013-見本にする-app) の回答 A (`app/cjson`) を引き継ぎます。版 2 の推奨は、署名、警告、入口ページ、索引、発行、生成器にまたがり、版 1 より確認の対象が増えます。全体テストは、ルートの AGENTS.md に従い、コストを説明してから確認します。
- **根拠資料**: [doxyfw の AGENTS.md](../../../AGENTS.md) の 17 から 18 行 (生成結果を変更前後で比べ、抽出された警告も確かめる)。[保守と検証](../../maintenance-verification.md) の 3 から 7 行。[cplat の AGENTS.md](../../../../../app/cplat/AGENTS.md) の 62 行。docsfw の Pandoc と MkDocs の両方のテスト (`framework/docsfw/bin_internal/test-generate-nav-tree.py`、`framework/docsfw/livedocs/bin_test/`)。
- **各案の具体例**:

```text
案 A  (推奨) 仕組みごとの局所の確認
  署名:   makefw の bin_test に署名のテストを足して実行する。
          app/cjson で make doxy を 2 回実行し、2 回目が省かれること、
          doxyfw のファイルを一時的に変えると省かれないことを見る。
  警告:   doxyfw の bin_test に、続きの行と error: の行を含む WARN_LOGFILE の入力を足して実行する。
  入口:   app/cjson と app/calc で、変更前後の docs/doxybook2_*/ を diff -ru で比べる。
  発行:   docsfw の Pandoc と MkDocs の展開のテストを実行し、make docs を 1 回実行して、
          subfolder-sample の索引から API 文書へたどれることを見る。
  生成器: cplat の python3 -m unittest test_string_catalog_gen を実行し、
          string-catalog-sample の生成ヘッダーの差分が 0 であることを見る。
  文書:   変更した Markdown に text_style_jp を実行する。
  全体の make test はしない。

案 B  案 A のうち make doxy と make docs をせず、bin_test と unittest と text_style_jp だけを実行する

案 C  案 A に加え、ワークスペース全体の make test を実行する
```

`make docs` の所要時間は、この作業では実行していないため測っていません。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) 仕組みごとの局所の確認を行います。`make doxy` は `app/cjson` (入口の比較は `app/calc` も) で行い、`make docs` を 1 回実行します。全体の `make test` は実行しません。
- ➖ B: `bin_test`、`unittest`、`text_style_jp` だけを実行し、`make doxy` と `make docs` は実行しません。
- ➖ C: 案 A に加え、ワークスペース全体の `make test` を実行します。
- ➖ D: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 13:22:44 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 対策元が記録した失敗と、版 2 で作り替える仕組みのそれぞれが、その失敗が出る出力で見えること。  
理由: 省略判定は `make doxy` の出力で、入口ページは生成 Markdown で、発行は `make docs` の結果で見えます。案 B ではこの 3 つが見えません。案 C は、この案件の変更を見るために必要な範囲を超えます。`app/calc` を比較に加えるのは、mainpage と `Modules` を持つ生成単位で、入口ページの「一覧」の節を見るためです。重要な制約: 省略判定の確認で doxyfw のファイルを一時的に変える場合は、確認のあとで元に戻し、差分が残らないことを確かめます。

**Assessment**

A を選択しました (推奨の案です)。補足はありません。ほかの回答と矛盾しないことを確かめました。反映先は LADR-005 です。

**Related**

[Q-012](#q-012-局所検証で実行する確認)、[Q-013](#q-013-見本にする-app)、[Q-014](#q-014-doxy-の署名の範囲を定める場所)、[Q-016](#q-016-doxygen-の警告の取り込み方)、[Q-017](#q-017-生成単位の入口ページの保証)

### Q-025 Windows での局所検証の要否

**Status**

解決済み

**Question**

この案件の変更を、コミットの前に Windows でも局所検証しますか。

**Context**

- **経緯と背景**: 第 1 ゲートの通過後、最終仕様の確認で、局所検証の手順に Windows の手順がないことが分かりました。[Q-024](#q-024-版-2-の範囲の局所検証) の案 A と最終仕様の「局所検証の手順と受入条件」(最終仕様の 266 から 300 行) は、すべて Linux での実行を前提にしています。ルートの [AGENTS.md](../../../../../AGENTS.md) の 98 行は、Linux/GCC と Windows/MSVC の双方で動作する構成の維持を求めます。
- **CI で確かめられる範囲**: [ci.yml](../../../../../.github/workflows/ci.yml) の `docs` ジョブ (712 から 713 行) は `ubuntu-latest` で動き、`make doxy && make docs` (789 行) を実行します。Windows で `make doxy` を実行するジョブはありません。一方、`windows-script` ジョブ (655 から 697 行) は Windows で `make bin-test` を実行するため、makefw、doxyfw、docsfw の `bin_test/` のテストは、push の後の CI で Windows でも実行されます。
- **Windows で経路が分かれる箇所**: [run_doxyfw_make.sh](../../../bin_internal/run_doxyfw_make.sh) は、47 から 48 行で Windows を判定し、99 から 106 行で `taskkill.exe` による子プロセスの停止、150 から 158 行と 225 から 237 行で `cygpath` によるパスの変換 (8.3 形式の短い名前から長い形式への統一を含む) を行います。この案件の変更のうち、次の 3 点は Windows で結果が変わり得ます。
    - 署名に記録するワークスペース相対パス (最終仕様の 100 から 102 行)。パスの表記が実行ごとにそろわないと、入力が同じでも生成が省略されません。
    - `PATH` にある `doxygen` (Windows では `doxygen.exe`) の `--version` の 1 行目の取得 (最終仕様の 104 から 113 行)。行末の CR の扱いによって、版の行が変わるか、取得の失敗として扱われるおそれがあります。
    - `WARN_LOGFILE` からの CR の除去 (最終仕様の 125 行)。
- **確認できないことの影響**: 省略の判定が Windows で働かない場合も、`make doxy` は毎回の再生成になるだけで失敗しません。そのため、CI でも利用時でも誤りとして表に出ません。
- **各案の具体例**:

```text
案 A (推奨) コミットの前に、Windows のセッションへ次の確認を依頼する
  1. makefw と doxyfw の bin_test を実行する
  2. app/cjson で make doxy を 2 回続けて実行し、
     2 回目だけが Skipping doxy (Doxygen inputs are unchanged) と表示されること
     (ワークスペース相対パスと doxygen.exe の版の行が実行ごとに一致すること) を確かめる
  3. 内容のある doxy*.warn に CR が残っていないことを確かめる
  doxyfw のファイルの一時変更による確認、app/calc の比較、make docs は Linux だけで行う

案 B Windows では局所検証しない
  bin_test は push の後の CI (windows-script) に任せ、Windows の make doxy は確かめない
```

Windows での `make doxy` の所要時間は、この作業では実行していないため測っていません。

**Answer**

選択方式: 単一選択

- ✅ A: (推奨) コミットの前に、Windows のセッションで makefw と doxyfw の `bin_test` を実行し、`app/cjson` で `make doxy` を 2 回実行して、省略の判定と版の取得を確かめる。
- ➖ B: Windows では局所検証しない (`bin_test` は push の後の CI に任せる)。
- ➖ C: その他
- ➖ X: 意図不明 (詳細な質問内容に再生成すること)

その他の回答 / 補足:

回答者: Tetsuo Honda  
回答日時: 2026-12-20 17:21:31 JST 以前 (エージェントが回答を確認した時刻)

**Recommendation**

推奨: A  
優先した基準: 両 OS で動作する構成を維持すること、CI で見えない経路を局所検証で補うこと、確認の範囲を OS で結果が変わる箇所に限ること。  
理由: Windows の `make doxy` を実行する CI はなく、省略の判定が働かなくても失敗にならないため、案 B では Windows の誤りに気付く機会がありません。案 A の `make doxy` の 2 回の実行で、ワークスペース相対パス、`doxygen.exe` の版の行、CR の除去の 3 点をまとめて確かめられます。`bin_test` は CI でも Windows で実行されますが、コミットの前に実行すれば、push の後の CI の失敗を避けられます。入口ページの生成と発行の展開は、`bin_test` のテスト (CI では Windows でも実行) で確かめられるため、`make docs` と `app/calc` の比較は Linux だけにします。  
重要な制約: Windows のセッションには、取り込みの対象のコミット、`make` の範囲、コミットと push をしないこと、失敗は直さず報告することを明示して依頼します。

**Assessment**

推奨の A が選ばれ、補足はありません。[Q-024](#q-024-版-2-の範囲の局所検証) の A (Linux での仕組みごとの局所の確認と `make docs` の 1 回) に、コミットの前の Windows の確認を加える形で両立し、矛盾はありません。Windows の確認は makefw と doxyfw の `bin_test`、`app/cjson` での `make doxy` の 2 回の実行 (2 回目だけが省略されること)、内容のある `doxy*.warn` に CR が残らないことの 3 点です。doxyfw のファイルの一時変更、`app/calc` の比較、`make docs` は Linux だけで行います。残懸念はありません。LADR-005 の局所検証の決定と、最終仕様の局所検証の手順と受入条件へ反映します。

**Related**

[Q-024](#q-024-版-2-の範囲の局所検証)、[Q-014](#q-014-doxy-の署名の範囲を定める場所)、[Q-015](#q-015-doxy-の署名に加える入力の種類)、[Q-016](#q-016-doxygen-の警告の取り込み方)
