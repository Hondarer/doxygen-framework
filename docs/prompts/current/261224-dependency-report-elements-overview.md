<!--
生成元: agree-before-implement スキル
文書種別: 全体管理文書 (overview)
最終更新日時: 2026-12-25 08:41:23 JST
最終更新エージェント: claude code / セッション ID: session_01KJc53TUGH5Ji1XgS4Kgsn6
稼働 OS: Linux (WSL)
下流文書: `261224-dependency-report-elements-discussion.md`、`261224-dependency-report-elements-lightadr.md`、`261224-dependency-report-elements-design.md`、`261224-dependency-report-elements-backlog.md` (未作成・削除あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。この文書と最新の検討用 Markdown、対象成果物の実態を照合し、作業 WBS の `← **CURRENT**` (並行待機時は `🔁️`) から再開します。
-->

# 261224 依存関係レポートの高度化 全体管理

## 案件の識別

検討 ID: 261224-dependency-report-elements

検討用 Markdown の版: 8

状態: 作業中

## 作業 WBS と進捗管理

凡例: ⏸️ 未着手、🔁️ 実施中、🚫 ブロック中、⚠️ 要注意、✅ 完了。現在取り組んでいる末端項目の末尾に `← **CURRENT**` を付けます。

- ✅ 1. 検討用 Markdown のための情報収集と質問の実施
    - ✅ 1.1. 前提条件と要求事項の調査 (いまのレポートの文書とソース、cplat と porter の Doxygen の XML)
    - ✅ 1.2. 課題・論点の抽出と確認項目 ([Q-001](261224-dependency-report-elements-discussion.md#q-001-ファイルとグループの見せ方) から [Q-017](261224-dependency-report-elements-discussion.md#q-017-csv-と-json-の出力)) の作成
    - ✅ 1.3. ユーザー回答の受付と記録
    - ✅ 1.4. 回答検証、簡易 ADR (`lightadr.md`) 反映、WBS 見直し
    - ✅ 1.5. 版 2 の追加の質問 (Q-018 から Q-021) の回答の受付、検証、簡易 ADR への反映
    - ✅ 1.6. 版 4 の追加の質問 (Q-022 から Q-032) の回答の受付、検証、簡易 ADR への反映
    - ✅ 1.7. 版 5 の追加の質問 (Q-033 から Q-035) の回答の受付、検証、簡易 ADR への反映
    - ✅ 1.8. 版 7 の追加の質問 (Q-036 と Q-037) の回答の受付、検証、簡易 ADR への反映
- ✅ 2. 前提合意と残懸念の解消 (第 1 ゲート: 自動通過)
    - ✅ 2.1. 全論点の未解決事項・質問の解消確認
    - ✅ 2.2. 方針確定・簡易 ADR 一致確認・合意版記録
- ✅ 3. 最終仕様 (`design.md`) の作成と承認の受付 (第 2 ゲート)
    - ✅ 3.1. 最終仕様 (`261224-dependency-report-elements-design.md`) の作成
    - ✅ 3.2. 受入条件と整合性の確認
    - ✅ 3.3. 最終仕様の承認の受付 (第 2 ゲート)
- 🔁️ 4. 承認された最終仕様に従った作業の実施
    - 🔁️ 4.0. 文書の生成の設定 (`Doxyfile` の `INCLUDE_PATH`、`bin_internal/input-filter.py` の OS の条件の変換、cplat のコメントの重複の修正) と、全 app の文書の差分の確認
    - 🔁️ 4.1. データの生成 (`templates/generate-dependency-report.py` の要素、グループ、依存の収集) の変更
    - ⏸️ 4.2. 画面 (同じファイルの HTML と JavaScript) の変更
    - ⏸️ 4.3. テスト (`bin_test/test_generate_dependency_report.py` と、画面を動かして確かめる `bin_test/*_probe.js`) の追加と変更
    - ⏸️ 4.4. 正本ドキュメント (`docs/dependency-report.md`) への反映
    - ⏸️ 4.5. 実際のデータ (cplat、porter、calc.net) での表示と速さの確認
    - ⏸️ 4.6. 受入条件への適合確認
    - ⏸️ 4.7. 簡易 ADR (`lightadr.md`) の最終確認
    - ⏸️ 4.8. 残課題一覧 (`backlog.md`) の再構築と整理
- ⏸️ 5. 成果物の承認の受付 (第 3 ゲート)
    - ⏸️ 5.1. 成果物・検証結果・残課題の提示
    - ⏸️ 5.2. 成果物の承認の受付 (第 3 ゲート・終了処理)

## 対象と参照資料

対象成果物: 依存関係レポート (`framework/doxyfw/templates/generate-dependency-report.py` と、その出力)

今回の対象範囲: ユーザーの依頼 (2026-12-24、対話) の次の 4 点

- 全体マップの最上位に、いまの「ファイル」に加えて、Doxygen の「グループ」を加える。
- グループどうしの親子関係を表す。グループどうしの関連として表してもよい。
- 「ファイル」と「グループ」の子に、定数、enum、マクロ、struct を加え、種類ごとの表示と非表示を容易に選べるようにする。
- 定数、enum、マクロ、struct がほかの要素に内包されたり、再 define されたりする関係を、関数の呼び出し関係と同じように整理して可視化する。

前提として扱うこと:

- 依頼では docsfw のレポートとされていましたが、依存関係レポートは doxyfw が生成しているため、案件の文書を doxyfw に置きます。
- 対象は、いまと同じく、1 回の Doxygen の実行に含まれる要素だけです。ほかの app の要素への依存は出しません。

書き込み可能な検討文書: この文書、検討用 Markdown (`discussion.md`)、簡易 ADR (`lightadr.md`)、残課題一覧 (`backlog.md`、必要時)

参照資料と版:

- `framework/doxyfw/docs/dependency-report.md` と `templates/generate-dependency-report.py` (doxyfw ec50640)
- Doxygen 1.17.0 で、cplat 8e04c3e3 と porter 9cb27d2 (作業ツリーに説明だけの変更あり) から作った XML。リポジトリの外に生成し、件数を数えました。

Table: 調査で数えた件数 (内部向けの設定での XML)

| 対象 | 関数 | マクロ | enum (値) | struct と union | typedef | 関数の外の変数 | グループ (最大の段) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| cplat | 2,280 | 543 | 71 (379) | 152 | 238 | 62 | 25 (3 段) |
| porter | 1,392 | 402 | 44 (233) | 90 | 131 | 25 | 12 (2 段) |

関数の数は、XML の宣言と定義を別々に数えた値です。レポートは同じ関数をまとめるため、cplat は 1,554 個、porter は 947 個になります (2026-12-24 の時点の生成物)。

## 観点別の確認

| 観点 | 状態 | 根拠・関連 Q |
| --- | --- | --- |
| 目的・利用者 | 確認済み | ユーザーの依頼 (対象と参照資料の 4 点)。利用者は、いまのレポートと同じく、レビューとリファクタリングの担当 |
| 範囲・境界 | 確認済み | Q-004 から Q-007、Q-010、Q-011 |
| 入力・根拠 | 確認済み | 必要な情報は、いまの XML にある (調査で確認) |
| 整合性・依存関係 | 確認済み | Q-001 から Q-003、Q-008、Q-009、Q-016、Q-018 から Q-021 |
| 実現性・例外 | 確認済み | 要素と依存の増加による表示の速さは、最終仕様で目標を決め、実際のデータで確かめる |
| 受入条件・検証 | 確認済み | 回答の後に、最終仕様で決める |

## 質問一覧

| Q-ID | 論点 | 状態 | 依存・関連 | 反映先の決定 |
| --- | --- | --- | --- | --- |
| [Q-001](261224-dependency-report-elements-discussion.md#q-001-ファイルとグループの見せ方) | ファイルとグループの見せ方 | 解決済み | なし | LADR-001 |
| [Q-002](261224-dependency-report-elements-discussion.md#q-002-グループに属さない要素の置き場所) | グループに属さない要素の置き場所 | 解決済み | なし | LADR-001 |
| [Q-003](261224-dependency-report-elements-discussion.md#q-003-グループの親子の表し方) | グループの親子の表し方 | 解決済み | なし | LADR-001 |
| [Q-004](261224-dependency-report-elements-discussion.md#q-004-定数に含めるもの) | 「定数」に含めるもの | 解決済み | なし | LADR-002 |
| [Q-005](261224-dependency-report-elements-discussion.md#q-005-enum-の値の扱い) | enum の値の扱い | 解決済み | なし | LADR-002 |
| [Q-006](261224-dependency-report-elements-discussion.md#q-006-typedef-の扱い) | typedef の扱い | 解決済み | なし | LADR-002 |
| [Q-007](261224-dependency-report-elements-discussion.md#q-007-struct-に含める型の範囲) | struct に含める型の範囲 | 解決済み | なし | LADR-002 |
| [Q-008](261224-dependency-report-elements-discussion.md#q-008-関係の種類の見分け) | 関係の種類の見分け | 解決済み | なし | LADR-003 |
| [Q-009](261224-dependency-report-elements-discussion.md#q-009-マクロを経由する呼び出しの表示) | マクロを経由する呼び出しの表示 | 解決済み | なし | LADR-003 |
| [Q-010](261224-dependency-report-elements-discussion.md#q-010-再-defineの意味) | 「再 define」の意味 | 解決済み | なし | LADR-002 |
| [Q-011](261224-dependency-report-elements-discussion.md#q-011-関数の本体での型の使用) | 関数の本体での型の使用 | 解決済み | なし | LADR-003 |
| [Q-012](261224-dependency-report-elements-discussion.md#q-012-種類の表示を選ぶ場所) | 種類の表示を選ぶ場所 | 解決済み | なし | LADR-004 |
| [Q-013](261224-dependency-report-elements-discussion.md#q-013-最初に表示する種類) | 最初に表示する種類 | 解決済み | なし | LADR-004 |
| [Q-014](261224-dependency-report-elements-discussion.md#q-014-一覧の画面の構成) | 一覧の画面の構成 | 解決済み | なし | LADR-004 |
| [Q-015](261224-dependency-report-elements-discussion.md#q-015-グループの一覧の追加) | グループの一覧の追加 | 解決済み | なし | LADR-004 |
| [Q-016](261224-dependency-report-elements-discussion.md#q-016-level-と分類の対象) | level と分類の対象 | 解決済み | Q-018 から Q-021 | LADR-006 |
| [Q-017](261224-dependency-report-elements-discussion.md#q-017-csv-と-json-の出力) | CSV と JSON の出力 | 解決済み | なし | LADR-005 |
| [Q-018](261224-dependency-report-elements-discussion.md#q-018-影響しうる範囲の区分) | 影響しうる範囲の区分 | 解決済み | Q-016 | LADR-006 |
| [Q-019](261224-dependency-report-elements-discussion.md#q-019-level-の規則の一本化) | level の規則の一本化 | 解決済み | Q-016 | LADR-006 |
| [Q-020](261224-dependency-report-elements-discussion.md#q-020-影響しうる範囲の表示の方法) | 影響しうる範囲の表示の方法 | 解決済み | Q-016 | LADR-006 |
| [Q-021](261224-dependency-report-elements-discussion.md#q-021-実際の影響の数の表示) | 実際の影響の数の表示 | 解決済み | Q-016 | LADR-006 |
| [Q-022](261224-dependency-report-elements-discussion.md#q-022-依存の深さに数える依存) | 依存の深さに数える依存 | 解決済み | なし | LADR-006 |
| [Q-023](261224-dependency-report-elements-discussion.md#q-023-宣言に付いたマクロの扱い) | 宣言に付いたマクロの扱い | 解決済み | なし | LADR-003 |
| [Q-024](261224-dependency-report-elements-discussion.md#q-024-型のメンバーだけを使う関数の扱い) | 型のメンバーだけを使う関数の扱い | 解決済み | なし | LADR-003 |
| [Q-025](261224-dependency-report-elements-discussion.md#q-025-main-の影響しうる範囲) | main の影響しうる範囲 | 解決済み | なし | LADR-006 |
| [Q-026](261224-dependency-report-elements-discussion.md#q-026-c-の要素の影響しうる範囲) | C# の要素の影響しうる範囲 | 解決済み | なし | LADR-006 |
| [Q-027](261224-dependency-report-elements-discussion.md#q-027-c-の静的なメンバーの扱い) | C# の静的なメンバーの扱い | 解決済み | なし | LADR-002 |
| [Q-028](261224-dependency-report-elements-discussion.md#q-028-関係の種類の割り当て) | 関係の種類の割り当て | 解決済み | なし | LADR-003 |
| [Q-029](261224-dependency-report-elements-discussion.md#q-029-一覧の列の入れ替え) | 一覧の列の入れ替え | 解決済み | なし | LADR-004 |
| [Q-030](261224-dependency-report-elements-discussion.md#q-030-次に開いたときに使う設定) | 次に開いたときに使う設定 | 解決済み | なし | LADR-004 |
| [Q-031](261224-dependency-report-elements-discussion.md#q-031-以前の-url-の扱い) | 以前の URL の扱い | 解決済み | なし | LADR-004 |
| [Q-032](261224-dependency-report-elements-discussion.md#q-032-読み飛ばされるソースの扱い) | 読み飛ばされるソースの扱い | 解決済み | Q-033 から Q-035 | LADR-007 |
| [Q-033](261224-dependency-report-elements-discussion.md#q-033-doxygen-の定義を-os-の条件に効かせる方法) | DOXYGEN の定義を OS の条件に効かせる方法 | 解決済み | Q-032 | LADR-007 |
| [Q-034](261224-dependency-report-elements-discussion.md#q-034-1-つのファイルの中の-os-ごとの分岐) | 1 つのファイルの中の OS ごとの分岐 | 解決済み | Q-032 | LADR-007 |
| [Q-035](261224-dependency-report-elements-discussion.md#q-035-文書の生成の設定を変える案件) | 文書の生成の設定を変える案件 | 解決済み | Q-032 | LADR-007 |
| [Q-036](261224-dependency-report-elements-discussion.md#q-036-os-ごとのファイルに定義が分かれた関数の扱い) | OS ごとのファイルに定義が分かれた関数の扱い | 解決済み | Q-010、Q-034 | LADR-002 |
| [Q-037](261224-dependency-report-elements-discussion.md#q-037-多くの要素を表示するときの並べ方) | 多くの要素を表示するときの並べ方 | 解決済み | なし | LADR-008 |

## 対象成果物と合意版

最終仕様の設計書: `261224-dependency-report-elements-design.md`

検討用 Markdown の合意版 (第 1 ゲート): 版 8

最終仕様の合意版 (第 2 ゲート): 版 8 に基づく最終仕様を 2026-12-25 08:22 に Tetsuo Honda が承認 (対話)

更新予定の成果物: 最終仕様の「更新する成果物」のとおり (framework/doxyfw、app/cplat、app/porter、親リポジトリ)

受入条件: 最終仕様の「受入条件」の 18 項目

## 経緯

| 日時 (JST) | 出来事 | 内容・参照先 |
| --- | --- | --- |
| 2026-12-24 08:16 | 案件の開始 | ユーザーが対話で、依存関係レポートの高度化の案件の開始を依頼した。いまのレポートの文書とソースの調査を始めた |
| 2026-12-24 08:24 | 検討用 Markdown の版 1 | cplat と porter の XML で件数と参照の種類を調べ、Q-001 から Q-017 を作成した |
| 2026-12-24 19:20 | Q-001 から Q-017 の回答の確認と検討用 Markdown の版 2 | Q-016 は B、ほかはすべて A。Q-008、Q-009、Q-010、Q-016、Q-017 に補足があった。16 問を解決済みとし、LADR-001 から LADR-005 に記録した。Q-016 は、選択と補足の「規則の一本化」がそのままでは両立せず、「影響しうる範囲」の区別という新しい要求もあるため未解決とし、Q-018 から Q-021 で確認する |
| 2026-12-24 20:06 | 版 2 の回答の確認、第 1 ゲートの通過と検討用 Markdown の版 3 | Q-018 は B、Q-019 から Q-021 は A。補足はなかった。Q-016 も解決済みとし、LADR-006 に記録した。未回答の質問と残った懸念はないため、第 1 ゲートを通過した (合意版は版 3)。表示の速さの目標と受入条件の案は、最終仕様で示して承認を受ける |
| 2026-12-24 20:54 | 最終仕様の案の確認、第 1 ゲートの通過の取り消しと検討用 Markdown の版 4 | 最終仕様の案を作り、決定を cplat、porter、calc.net の実際のデータに当てはめて確かめた。要素は cplat で 2,423 個、porter で 1,587 個、依存は 9,727 件と 7,282 件。循環は最大 3 個の組。マクロを隠したときの関数の間の線は、いまのレポートと 1 件も違わない。決定といまの動作から決まらない 11 点が見つかったため、第 1 ゲートの通過を取り消し、Q-022 から Q-032 で確認する。Q-018 に書いた、`static` もヘッダーの宣言もない関数の数 (99 個と 63 個) は誤りで、正しくは 12 個と 5 個。Q-025 で訂正した |
| 2026-12-24 21:17 | 版 4 の回答の確認と検討用 Markdown の版 5 | Q-022 から Q-031 は A、Q-032 は C (その他) で「プラットフォームを横断しても包括的なドキュメントが出るよう、`DOXYGEN` の定義を加えるべき」。`DOXYGEN` は設定で定義済みで、`platform.h` もそれに応じて 2 つの OS のマクロを定義するが、`INCLUDE_PATH` が空のため読まれていないことが分かった。一時的な出力先で試すと、中身が 1 個も出ない cplat のソースが 50 個から 1 個に減った。実現の方法と、行う案件を、Q-033 から Q-035 で確認する |
| 2026-12-25 07:08 | 版 5 の回答の確認、第 1 ゲートの通過と検討用 Markdown の版 6 | Q-033 から Q-035 はすべて A。Q-034 に「この処理で Q-033 の効果が発生する機会がないように思うが、両方有効にすると理解した。」の補足があった。一時的な出力先で比べると、変換だけでは中身の出ない cplat のソースが 15 個残り、両方を有効にすると 0 個になったため、理解のとおり両方を有効にする。Q-032 も解決済みとし、LADR-007 に記録した。未回答の質問と残った懸念はないため、第 1 ゲートを通過した (合意版は版 6)。最終仕様の案を、Q-022 から Q-035 の決定に合わせて仕上げる |
| 2026-12-25 07:54 | 最終仕様の案の確認、第 1 ゲートの通過の取り消しと検討用 Markdown の版 7 | 決定に合わせて最終仕様の案を仕上げ、18 の生成単位の XML を変更の前後で比べた。中身の出ないソースは cplat で 50 個から 0 個、porter で 2 個から 0 個になり、文書から消える要素はなかった。内容が変わるのは 4 つの生成単位だけ。要素は cplat で 3,537 個、porter で 1,766 個になる。決定から 1 つに決まらない 2 点が見つかったため、第 1 ゲートの通過を取り消し、Q-036 と Q-037 で確認する。案は、推奨のとおりに書いてあり、リポジトリの外に置いている |
| 2026-12-25 08:19 | 版 7 の回答の確認、第 1 ゲートの通過と最終仕様の作成 | Q-036 と Q-037 はどちらも A で、補足はなかった。LADR-002 と LADR-008 に記録した。未回答の質問と残った懸念はないため、第 1 ゲートを通過した (合意版は版 8)。最終仕様を `261224-dependency-report-elements-design.md` に置いた。8 件の決定と照合し、食い違いがないことを確かめた。第 2 ゲートの承認を依頼する |
| 2026-12-25 08:22 | 第 2 ゲートの通過と着手 | ユーザーが「依存関係レポートの最終仕様を承認します。他の案件と並行できるところも多いと思うので、効率的に進めて」と回答した。文書の生成の設定 (4.0) と、レポートのデータと画面 (4.1 と 4.2) を、別の担当で並行して進める。後者は、試作で作った両方の OS の XML を使って複製で作り、コミットは仕様の段階の順に行う。全 app の文書の差分は、CI の成果物で比べる |
| 2026-12-25 08:41 | データの生成の差分の作成と、最終仕様の補足 | 複製で、データの生成の差分ができた。生成のテストは 43 件が成功し、OS ごとの定義の補いなどを除くと、関数の間の線は変更前と 1 件も違わなかった。実装の中で、OS ごとに定義が分かれた関数では、Doxygen が宣言の情報を片方の定義だけに付けることが分かった (cplat の 121 組のうち、グループは 50 組、宣言のマクロは 100 組)。宣言に付いたマクロも使用先に入れる決定 (LADR-003) と、使用元を両方の定義に付ける決定 (LADR-002) から、両方の定義に付ける扱いに決まるため、最終仕様に 1 項目を足した |

## 反映と検証の記録

未着手。作業後の対応箇所、検証結果、未完了項目を記録します。
