<!--
生成元: agree-before-implement スキル
文書種別: 簡易 ADR (lightadr)
最終更新日時: 2026-12-21 02:33:00 JST
最終更新エージェント: claude code (Opus 5.5) / セッション ID: session_01KJc53TUGH5Ji1XgS4Kgsn6
稼働 OS: Linux (WSL)
上流文書: `261220-doxy-build-followup-overview.md`、`261220-doxy-build-followup-discussion.md` (削除あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。上流の `overview.md` がある場合はそこから進行位置を確認し、なければ単体の決定事項の記録として扱います。
-->

# 261220 doxy 生成の残件 簡易 ADR

## 決定事項一覧

| 決定 ID | 題名 | 最終更新日 | 源泉 |
| --- | --- | --- | --- |
| [LADR-001](#ladr-001-doxy-の省略判定の署名) | doxy の省略判定の署名 | 2026-12-20 | [Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所)、[Q-015](261220-doxy-build-followup-discussion.md#q-015-doxy-の署名に加える入力の種類) |
| [LADR-002](#ladr-002-doxygen-の警告の取り込み) | Doxygen の警告の取り込み | 2026-12-20 | [Q-016](261220-doxy-build-followup-discussion.md#q-016-doxygen-の警告の取り込み方) |
| [LADR-003](#ladr-003-入口ページ索引発行対象) | 入口ページ、索引、発行対象 | 2026-12-20 | [Q-017](261220-doxy-build-followup-discussion.md#q-017-生成単位の入口ページの保証)、[Q-018](261220-doxy-build-followup-discussion.md#q-018-各-app-の-docs-の索引の形)、[Q-019](261220-doxy-build-followup-discussion.md#q-019-発行対象の-app-の決め方) |
| [LADR-004](#ladr-004-生成器のスレッド-セーフの文面) | 生成器のスレッド セーフの文面 | 2026-12-20 | [Q-020](261220-doxy-build-followup-discussion.md#q-020-生成ヘッダーのスレッド-セーフの文面の正本)、[Q-021](261220-doxy-build-followup-discussion.md#q-021-生成器の宣言の組み立て方) |
| [LADR-005](#ladr-005-コミット着手の時点局所検証) | コミット、着手の時点、局所検証 | 2026-12-21 | [Q-022](261220-doxy-build-followup-discussion.md#q-022-版-2-の範囲のコミットの分け方)、[Q-023](261220-doxy-build-followup-discussion.md#q-023-版-2-の範囲の実装を始める時点)、[Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証)、[Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否) |

## LADR-001 doxy の省略判定の署名

決定者: Tetsuo Honda  
最終更新日: 2026-12-20

### 背景と課題

doxy のスタンプの署名が、doxyfw のスクリプトや取り込む設定ファイル、ツールの版の変更を検知しません。

### 得られた事実

- [Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) は、版 1 の [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) と [Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所) を置き換えます。 ([Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) の Context)
- [Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) は定義する場所を決めます。 ([Q-015](261220-doxy-build-followup-discussion.md#q-015-doxy-の署名に加える入力の種類) の Context)

### 決定

- doxy の署名の範囲を定める場所: doxyfw に makefw と同じ名前と約束の `bin_internal/list_signature_inputs.sh` を置きます。`doxy_signature.py` は、app の入力と、framework の一覧の出力を合わせて署名します。パスはワークスペース相対、ラベルは `v2` にします。
- doxy の署名に加える入力の種類: doxyfw の一覧 ([Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) で決めた場所の出力)、makefw の一覧 (`list_signature_inputs.sh` の出力全体)、`Doxyfile.part` から `@INCLUDE` でたどれるファイル、`doxygen` と `doxybook2` の版

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-20 12:20 | [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル)、[Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所) | 版 1 の回答 | Q-008 の補足 (全 app で理想的かつ対称に) と対話の指示 (局所対策に偏らない) | 全 app で対称な最終形の観点で見直すため、決定にせず版 2 へ |
| 2026-12-20 13:23 | [Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) | A | なし | 新規に決定 |
| 2026-12-20 13:23 | [Q-015](261220-doxy-build-followup-discussion.md#q-015-doxy-の署名に加える入力の種類) | A、B、C、D | なし | 新規に決定 |

## LADR-002 Doxygen の警告の取り込み

決定者: Tetsuo Honda  
最終更新日: 2026-12-20

### 背景と課題

警告の抽出が、混在ログ向けの文字列の判定で Doxygen の続きの行や error の行を落とします。

### 得られた事実

- [Q-016](261220-doxy-build-followup-discussion.md#q-016-doxygen-の警告の取り込み方) は、版 1 の [Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方) と [Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位) を置き換えます。 ([Q-016](261220-doxy-build-followup-discussion.md#q-016-doxygen-の警告の取り込み方) の Context)

### 決定

- Doxygen の警告の取り込み方: Doxygen の通常の実行と欠落検出は、`WARN_LOGFILE` の全行を、CR と ANSI だけを除いて取り込みます。重複除去はレコード単位です。Doxybook2 と自前の Python は、今のキーワード抽出のままです。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-20 12:20 | [Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方)、[Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位) | 版 1 の回答 | Q-008 の補足 (全 app で理想的かつ対称に) と対話の指示 (局所対策に偏らない) | 全 app で対称な最終形の観点で見直すため、決定にせず版 2 へ |
| 2026-12-20 13:23 | [Q-016](261220-doxy-build-followup-discussion.md#q-016-doxygen-の警告の取り込み方) | A | なし | 新規に決定 |

## LADR-003 入口ページ、索引、発行対象

決定者: Tetsuo Honda  
最終更新日: 2026-12-20

### 背景と課題

生成単位の入口ページ、各 app の docs の索引、発行対象の一覧が app ごとに手で保たれ、漏れがあります。

### 得られた事実

- [Q-017](261220-doxy-build-followup-discussion.md#q-017-生成単位の入口ページの保証) は、版 1 の [Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形) のうち「どのページへリンクできるか」の前提を置き換えます。 ([Q-017](261220-doxy-build-followup-discussion.md#q-017-生成単位の入口ページの保証) の Context)
- [Q-018](261220-doxy-build-followup-discussion.md#q-018-各-app-の-docs-の索引の形) は、版 1 の [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app) と [Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形) を置き換えます。 ([Q-018](261220-doxy-build-followup-discussion.md#q-018-各-app-の-docs-の索引の形) の Context)
- [Q-019](261220-doxy-build-followup-discussion.md#q-019-発行対象の-app-の決め方) は、版 1 の [Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) を置き換えます。 ([Q-019](261220-doxy-build-followup-discussion.md#q-019-発行対象の-app-の決め方) の Context)

### 決定

- 生成単位の入口ページの保証: doxyfw の `postprocess.sh` が、全生成単位に入口ページを必ず作り、実在する一覧へのリンクを末尾に生成します。mainpage がなければ `PROJECT_NAME` の見出しだけにします。
- 各 app の docs の索引の形: Doxygen を使う全 12 app の節を、生成単位ごとに 2 行の固定形に手書きでそろえます。`group__*` などの子項目は消し、app 固有のページだけを子項目に残してよいことにします。
- 発行対象の app の決め方: docsfw の `mergeSubfolderDocs` に `*=app/*/docs` の形の項目を加え、Pandoc と MkDocs の両方で展開します。process-orchestration-sample も発行対象になります。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-20 12:20 | [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形)、[Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) | 版 1 の回答 | Q-008 の補足 (全 app で理想的かつ対称に) と対話の指示 (局所対策に偏らない) | 全 app で対称な最終形の観点で見直すため、決定にせず版 2 へ |
| 2026-12-20 13:23 | [Q-017](261220-doxy-build-followup-discussion.md#q-017-生成単位の入口ページの保証) | A | なし | 新規に決定 |
| 2026-12-20 13:23 | [Q-018](261220-doxy-build-followup-discussion.md#q-018-各-app-の-docs-の索引の形) | A | なし | 新規に決定 |
| 2026-12-20 13:23 | [Q-019](261220-doxy-build-followup-discussion.md#q-019-発行対象の-app-の決め方) | A | なし | 新規に決定 |

## LADR-004 生成器のスレッド セーフの文面

決定者: Tetsuo Honda  
最終更新日: 2026-12-20

### 背景と課題

string catalog の生成器のスレッド セーフの文面が、宣言ごとに重複しています。

### 得られた事実

- [Q-020](261220-doxy-build-followup-discussion.md#q-020-生成ヘッダーのスレッド-セーフの文面の正本) は、[Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面) で X (意図不明) が選ばれたことによる再生成です。 ([Q-020](261220-doxy-build-followup-discussion.md#q-020-生成ヘッダーのスレッド-セーフの文面の正本) の Context)
- [Q-021](261220-doxy-build-followup-discussion.md#q-021-生成器の宣言の組み立て方) は、版 1 の [Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方) を置き換えます。 ([Q-021](261220-doxy-build-followup-discussion.md#q-021-生成器の宣言の組み立て方) の Context)

### 決定

- 生成ヘッダーのスレッド セーフの文面の正本: 生成される文面は変えません。ライブラリのヘッダーの委譲先の段落と、表記を読み替えたうえで一致することを、`bin_test/test_string_catalog_gen.py` で確かめます。
- 生成器の宣言の組み立て方: スレッド セーフの種類の表を 1 つ置き、すべての宣言とラッパーは `@THREAD_SAFETY:<種類>@` の目印で参照して、`expand` で展開します。trace の連結もこの形にそろえます。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-20 12:20 | [Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面)、[Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方) | 版 1 の回答 | Q-008 の補足 (全 app で理想的かつ対称に) と対話の指示 (局所対策に偏らない) | 全 app で対称な最終形の観点で見直すため、決定にせず版 2 へ |
| 2026-12-20 13:23 | [Q-020](261220-doxy-build-followup-discussion.md#q-020-生成ヘッダーのスレッド-セーフの文面の正本) | A | なし | 新規に決定 |
| 2026-12-20 13:23 | [Q-021](261220-doxy-build-followup-discussion.md#q-021-生成器の宣言の組み立て方) | A | なし | 新規に決定 |

## LADR-005 コミット、着手の時点、局所検証

決定者: Tetsuo Honda  
最終更新日: 2026-12-21

### 背景と課題

実装の進め方を決める必要があります。

### 得られた事実

- [Q-022](261220-doxy-build-followup-discussion.md#q-022-版-2-の範囲のコミットの分け方) は、版 1 の [Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) を引き継ぐかを確かめます。 ([Q-022](261220-doxy-build-followup-discussion.md#q-022-版-2-の範囲のコミットの分け方) の Context)
- [Q-023](261220-doxy-build-followup-discussion.md#q-023-版-2-の範囲の実装を始める時点) は、版 1 の [Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点) を引き継ぐかを確かめます。 ([Q-023](261220-doxy-build-followup-discussion.md#q-023-版-2-の範囲の実装を始める時点) の Context)
- [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証) は、版 1 の [Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認) を置き換え、[Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) の回答 A (`app/cjson`) を引き継ぎます。 ([Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証) の Context)
- CI の `docs` ジョブは `ubuntu-latest` で `make doxy && make docs` を実行し、Windows で `make doxy` を実行するジョブはありません。`windows-script` ジョブは Windows で `make bin-test` を実行します。 ([Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否) の Context)
- `run_doxyfw_make.sh` は Windows を判定し、`taskkill.exe` による子プロセスの停止と、`cygpath` によるパスの変換を行います。署名のワークスペース相対パス、`doxygen.exe` の版の行、`WARN_LOGFILE` からの CR の除去は、Windows で結果が変わり得ます。 ([Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否) の Context)

### 決定

- 版 2 の範囲のコミットの分け方: 引き継ぎます。Git リポジトリごとに、この案件の変更を 1 コミットにします。案件文書は doxyfw のコミットに含めます。親のファイルと gitlink は、サブモジュールのあとで親の 1 コミットにします。
- 版 2 の範囲の実装を始める時点: 引き継ぎます。版 2 で加わった変更先も、ファイルが重ならなければ実施中の案件と同時に実装します。着手の直前に、重なりを確かめます。
- 版 2 の範囲の局所検証: 仕組みごとの局所の確認を行います。`make doxy` は `app/cjson` (入口の比較は `app/calc` も) で行い、`make docs` を 1 回実行します。全体の `make test` は実行しません。
- Windows での局所検証: コミットの前に、Windows のセッションで makefw と doxyfw の `bin_test` を実行し、`app/cjson` で `make doxy` を 2 回実行して、省略の判定と版の取得、内容のある `doxy*.warn` に CR が残っていないことを確かめます。doxyfw のファイルの一時変更による確認、`app/calc` の比較、`make docs` は Linux だけで行います。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-20 12:20 | [Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方)、[Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点)、[Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認)、[Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) | 版 1 の回答 | Q-008 の補足 (全 app で理想的かつ対称に) と対話の指示 (局所対策に偏らない) | 全 app で対称な最終形の観点で見直すため、決定にせず版 2 へ |
| 2026-12-20 13:23 | [Q-022](261220-doxy-build-followup-discussion.md#q-022-版-2-の範囲のコミットの分け方) | A | なし | 新規に決定 |
| 2026-12-20 13:23 | [Q-023](261220-doxy-build-followup-discussion.md#q-023-版-2-の範囲の実装を始める時点) | A | なし | 新規に決定 |
| 2026-12-20 13:23 | [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証) | A | なし | 新規に決定 |
| 2026-12-20 17:21 | [Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否) | A | なし | Windows での局所検証を新規に決定 |
| 2026-12-21 | [Q-022](261220-doxy-build-followup-discussion.md#q-022-版-2-の範囲のコミットの分け方) (簡易 ADR の最終確認) | A (版 1 の [Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) の回答 A の引き継ぎ) | なし | 引き継いだ回答のうち、案件文書を doxyfw のコミットに含める点を決定に明記。決定の内容は変えない |
