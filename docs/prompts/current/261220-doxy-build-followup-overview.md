<!--
生成元: agree-before-implement スキル
文書種別: 全体管理文書 (overview)
最終更新日時: 2026-12-26 15:31:30 JST
最終更新エージェント: claude code (Opus 5.5) / セッション ID: session_01KJc53TUGH5Ji1XgS4Kgsn6
稼働 OS: Linux (WSL)
上流文書: `../../../../../app/general/docs/prompts/current/261211-public-header-doxygen-inventory-backlog.md` (削除あり)
下流文書: `261220-doxy-build-followup-discussion.md`、`261220-doxy-build-followup-lightadr.md`、`261220-doxy-build-followup-design.md`、`261220-doxy-build-followup-backlog.md` (削除されている場合あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。この文書と最新の検討用 Markdown、対象成果物の実態を照合し、作業 WBS の `← **CURRENT**` (並行待機時は `🔁️`) から再開します。
-->

# 261220 doxy 生成の残件 全体管理

## 案件の識別

検討 ID: 261220-doxy-build-followup

作成日: 2026-12-20

検討用 Markdown の版: 5

状態: 完了

## 作業 WBS と進捗管理

凡例: ⏸️ 未着手、🔁️ 実施中、🚫 ブロック中、⚠️ 要注意、✅ 完了。現在取り組んでいる末端項目の末尾に `← **CURRENT**` を付けます。

- ✅ 1. 検討用 Markdown のための情報収集と質問の実施
    - ✅ 1.1. 残課題 BL-001、BL-002、BL-003、BL-005 と、着手時点のソース、推進計画の照合
    - ✅ 1.2. 課題・論点の抽出と確認項目 ([Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) から [Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app)) の作成
    - ✅ 1.3. ユーザー回答の受付と記録
    - ✅ 1.3.1. 版 2: 全 app で対称な最終形の観点で見直した確認項目 ([Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) から [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証)) の追記
    - ✅ 1.3.2. 版 2 のユーザー回答の受付と記録
    - ✅ 1.4. 回答検証、簡易 ADR (`261220-doxy-build-followup-lightadr.md`) 反映、作業 WBS の見直し
    - ✅ 1.5. 対策元の残課題一覧の開始時更新 (メタ情報、BL-001、BL-002、BL-003、BL-005 を検討中にし、下流文書へこの案件のパスを追記する)。まとめ役が 2026-12-20 12:05 に実施
    - ✅ 1.6. 版 4: 第 1 ゲート後の追加確認 ([Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否)) の追記と回答の受付
- ✅ 2. 前提合意と残懸念の解消 (第 1 ゲート: 自動通過)
    - ✅ 2.1. 全 6 観点の根拠と、未解決事項・質問がないことの確認
    - ✅ 2.2. 方針確定、簡易 ADR の一致確認、検討用 Markdown の合意版の記録
    - ✅ 2.3. 版 4 の回答の検証、簡易 ADR への反映と、第 1 ゲートの再確認 ([Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否))
- ✅ 3. 最終仕様 (`261220-doxy-build-followup-design.md`) の作成と承認の受付 (第 2 ゲート)
    - ✅ 3.1. 最終仕様 (`261220-doxy-build-followup-design.md`) の作成 (版 5 の決定まで反映)
    - ✅ 3.2. 受入条件、正本への反映計画、並行案件との照合 (最終仕様の「正本文書とコード コメントへの反映計画」、「実装の順序とコミットの単位」、「局所検証の手順と受入条件」)
    - ✅ 3.3. 最終仕様の承認の受付 (第 2 ゲート)。承認済み (2026-12-20 17:37)
- ✅ 4. 承認された最終仕様に従った作業の実施
    - ✅ 4.1. 省略判定の署名: doxyfw の `bin_internal/list_signature_inputs.sh`、`doxy_signature.py` の v2 の署名と、そのテスト ([Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所)、[Q-015](261220-doxy-build-followup-discussion.md#q-015-doxy-の署名に加える入力の種類))
    - ✅ 4.2. 警告の取り込み: Doxygen の `WARN_LOGFILE` のレコード単位の取り込みと重複除去、そのテスト ([Q-016](261220-doxy-build-followup-discussion.md#q-016-doxygen-の警告の取り込み方))
    - ✅ 4.3. 入口ページ: doxyfw の `postprocess.sh` による全生成単位の入口ページの生成と、そのテスト ([Q-017](261220-doxy-build-followup-discussion.md#q-017-生成単位の入口ページの保証))
    - ✅ 4.4. 索引: Doxygen を使う全 12 app の `docs/README.md` の固定形への書き直し ([Q-018](261220-doxy-build-followup-discussion.md#q-018-各-app-の-docs-の索引の形))
    - ✅ 4.5. 発行対象: docsfw の `mergeSubfolderDocs` の `*=app/*/docs` 展開 (Pandoc と MkDocs の両方) と、そのテスト ([Q-019](261220-doxy-build-followup-discussion.md#q-019-発行対象の-app-の決め方))
    - ✅ 4.6. 生成器の文面: string catalog の生成器のスレッド セーフの種類の表と `@THREAD_SAFETY:<種類>@` の展開、ライブラリのヘッダーとの一致のテスト ([Q-020](261220-doxy-build-followup-discussion.md#q-020-生成ヘッダーのスレッド-セーフの文面の正本)、[Q-021](261220-doxy-build-followup-discussion.md#q-021-生成器の宣言の組み立て方))
    - ✅ 4.7. 正本への永続的知見の反映 (対象は最終仕様で確定)
    - ✅ 4.8. 局所検証 ([Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証)。`app/cjson` と `app/calc` の `make doxy`、`make docs` を 1 回。コミットの前に Windows のセッションで makefw と doxyfw の `bin_test` と `app/cjson` の `make doxy` の 2 回の実行 ([Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否))) と、Git リポジトリごとのコミット ([Q-022](261220-doxy-build-followup-discussion.md#q-022-版-2-の範囲のコミットの分け方))
    - ✅ 4.9. 受入条件への適合確認 (21 件のうち 19 件は適合。5 の変更前の出力との diff -ru と、15 の Windows の doxy*.warn の CR は未確認のままとし、ユーザーがその旨を承知のうえで承認した)
    - ✅ 4.10. 簡易 ADR (`261220-doxy-build-followup-lightadr.md`) の最終確認
    - ✅ 4.11. 残課題一覧 (`261220-doxy-build-followup-backlog.md`) の再構築と、対策元の最終状態の記録
- ✅ 5. 成果物の承認の受付 (第 3 ゲート)
    - ✅ 5.1. 成果物、検証結果、解消した課題と残課題の提示
    - ✅ 5.2. 成果物の承認の受付と終了処理 (第 3 ゲート)

## 対象と参照資料

対象成果物: doxy のスタンプ、警告の抽出、cjson と subfolder-sample の公開文書の索引、string catalog の生成器のスレッド セーフの文面。ファイルは作業 WBS の 4 に列挙し、採否は質問の回答で決まります。

今回の対象範囲: 対策元の BL-001、BL-002、BL-003、BL-005 です。  
BL-004 (長い文字列の UTF-8 の検査の高速化) は対象外です。依頼が、必要になるまで保留すると定めています。現在の利用は短い文字列であり、ライセンスと MSVC の制約は対策元に記録済みです。  
struct-meta に同じ索引の欠落があるかは [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app) で確認します。依頼が名前を挙げたのは cjson と subfolder-sample だけです。  
コミットの分け方は [Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方)、実装を始める時点は [Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点) です。  
この依頼では Git の書き込み、make、テストを実行しません。この制限は今回の調査の条件であり、後の受入条件そのものではありません。受入条件は未確定です。

書き込み可能な検討文書: この全体管理文書と `261220-doxy-build-followup-discussion.md` だけです。  
今回の依頼は、簡易 ADR、最終仕様、この案件の残課題一覧、対策元の残課題一覧、コード、正本の変更を禁止しています。  
対策元の開始時更新は、作業 WBS の 1.5 に残します。

参照資料と版:

- 2026-12-20 の依頼と、対策元 [261211 公開ヘッダーの Doxygen 総棚卸し 残課題一覧](../../../../../app/general/docs/prompts/current/261211-public-header-doxygen-inventory-backlog.md) (最終更新 2026-12-12 19:53:23 JST、整理状態は整理済み、BL-001 から BL-005 は未着手)
- [261211 残件の推進計画 最終仕様](../../../../../app/general/docs/prompts/current/261211-remaining-backlog-plan-design.md) (最終更新 2026-12-11 07:46:26 JST)。この 5 件の割り当てはありません
- 2026-12-20 の作業ツリー。署名は [doxy_signature.py](../../../../../framework/makefw/bin_internal/doxy_signature.py) と [__each_app_template.mk](../../../../../framework/makefw/makefiles/__each_app_template.mk)。警告は [extract_doxy_warnings.sh](../../../bin_internal/extract_doxy_warnings.sh) と [run_doxyfw_make.sh](../../../bin_internal/run_doxyfw_make.sh)。索引は cjson、subfolder-sample、struct-meta の `docs/` と [pub_markdown.config.yaml](../../../../../.vscode/pub_markdown.config.yaml)。文面は [string_catalog_gen.py](../../../../../app/cplat/bin_internal/string_catalog_gen.py)
- CI の Doxygen は 1.18.0 (`.github/workflows/ci.yml` の `DOXYGEN_VERSION`)。続きの行の根拠は Release_1_18_0 の `src/docparser.cpp` 383 から 401 行と、`src/memberdef.cpp` 4217 から 4246 行です。この作業では Doxygen を実行していません
- [doxyfw の AGENTS.md](../../../AGENTS.md)、[makefile の利用方法](../../makefile-usage.md)、[保守と検証](../../maintenance-verification.md)、[cplat の AGENTS.md](../../../../../app/cplat/AGENTS.md)、[cjson の AGENTS.md](../../../../../app/cjson/AGENTS.md)、[ワークスペース作業ガイド](../../../../../app/general/docs/workspace-agent-workflow.md)、[コーディング規範](../../../../../app/general/docs/coding-guideline.md)、[テスト方法](../../../../../framework/testfw/docs/how-to-test.md)、[文章規範](../../../../../framework/docsfw/docs/japanese-technical-writing-guideline.md)

### 着手時の照合結果

行番号は 2026-12-20 の作業ツリーのものです。実行による再現はしていません。

BL-001 の現象は残っています。`app/cplat`、`app/cjson`、`app/subfolder-sample` の `make_doxy.stamp` は `prod/` 配下の入力だけで、doxyfw のファイルはありません。スキップの文言は「Doxygen inputs are unchanged」です。  
依頼と残課題が指す `__each_app_template.mk` の 81 から 87 行は、生成器とスタンプの変数定義です。署名の中身は `doxy_signature.py` の 247 から 270 行、比較は makefile の 368 から 371 行です。  
残課題の推奨は `bin_internal/` と `Doxyfile` です。[保守と検証](../../maintenance-verification.md) の 9 から 12 行は、テンプレートの変更がスタンプに含まれず、対象 app のスタンプを手で消すと書いています。

BL-002 の抜けは残っています。抽出は警告行だけを残し、字下げの続きを残しません。  
Doxygen 1.18.0 の不完全な引数説明は、1 つの警告に改行を埋め込み、続きは半角空白 2 つと `parameter '` です。引数名を並べない別の 1 行警告もあります。  
欠落検出の重複除去は行全体の完全一致です。続きを残すと、この除去の結果が変わります。

BL-003 の欠落は残っています。cjson と subfolder-sample に `docs/README.md` はなく、追跡されている Markdown から公開文書へのリンクもありません。  
生成物 `docs/doxybook2_public/` は `Files/` だけで、直下の `README.md` と `Modules/` はありません。Doxyfile のコメントは空の出力名を `docs/doxybook2` と書き、SUBCATEGORY の実出力は `docs/doxybook2_public/` です。  
cjson は発行設定の `mergeSubfolderDocs` にあり、subfolder-sample はありません。struct-meta も `docs/README.md` がなく、生成物には直下の `README.md` と `Modules/` があり、発行設定にはすでにあります。残課題は struct-meta を挙げていません。

BL-005 の重複は残っています。3 つの宣言と `FORMAT_WRAPPER_THREAD_SAFETY` の文面は、いまは一致しています。  
trace は共通の定数を連結し、テストがあります。messages の 3 宣言は 1 本の文字列の中に直接書かれ、一致を確かめるテストはありません。  
無条件の「本関数はスレッド セーフです。」は別の文です。生成済みの `samplecatalog_messages.h` は、条件付きの 3 か所で定数の展開結果と一致しています。

推進計画は 2026-12-11 時点の 70 件を対象とし、この残課題一覧は 2026-12-12 に更新されています。計画は同じサブモジュールを変更する案件の並行を禁止しています。  
`261213-windows-long-path-cplat` は実施中で、変更先に `framework/makefw` と `app/cplat` を含みます。cplat のほかの案件も current に残っています。doxyfw と cjson の current には、進行中の全体管理文書はありません。

## 観点別の確認

Table: 残件の前提と未解決の判断

| 観点 | 状態 | 根拠・関連 Q |
| --- | --- | --- |
| 目的・利用者 | 確認済み | `make doxy` の利用者が doxyfw の変更後に古い生成を見ないこと、`.warn` の読者が欠けている引数名を読むこと、公開文書の読者が cjson と subfolder-sample の API 文書へたどれること、生成器の保守者が messages の条件付き文面を 1 か所で直すこと。依頼と対策元の 4 件 |
| 範囲・境界 | 確認済み | BL-004 は依頼により対象外。[Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル)、[Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点) |
| 入力・根拠 | 確認済み | 2026-12-20 の作業ツリー、対策元 (2026-12-12)、推進計画 (2026-12-11)、Doxygen 1.18.0 の上記 2 ファイル。実行による再現は未実施 |
| 整合性・依存関係 | 確認済み | 規範が求める文書とテストの更新、推進計画の並行禁止、リポジトリをまたぐコミット。[Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方)、[Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方)、[Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方)、[Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点)、[Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認) |
| 実現性・例外 | 確認済み | 署名の渡し方、続きの行の境界、重複除去、文面の変更と組み立て。[Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所)、[Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方)、[Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位)、[Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面)、[Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方) |
| 受入条件・検証 | 確認済み | Linux での仕組みごとの局所検証と、コミットの前の Windows での局所検証 ([Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否))。[Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認)、[Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app)。受入条件は最終仕様の「局所検証の手順と受入条件」 |

## 質問一覧

Table: 版 1 の質問

| Q-ID | 論点 | 状態 | 依存・関連 | 反映先の決定 |
| --- | --- | --- | --- | --- |
| [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) | 署名に含める doxyfw のファイル | 解決済み | [Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所)、[Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) | [LADR-001](261220-doxy-build-followup-lightadr.md#ladr-001-doxy-の省略判定の署名) |
| [Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所) | 署名を計算する場所 | 解決済み | [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) | [LADR-001](261220-doxy-build-followup-lightadr.md#ladr-001-doxy-の省略判定の署名) |
| [Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方) | 警告の続きの行の残し方 | 解決済み | [Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位)、[Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認) | [LADR-002](261220-doxy-build-followup-lightadr.md#ladr-002-doxygen-の警告の取り込み) |
| [Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位) | 警告の重複を除く単位 | 解決済み | [Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方) | [LADR-002](261220-doxy-build-followup-lightadr.md#ladr-002-doxygen-の警告の取り込み) |
| [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app) | 索引を追加する app | 解決済み | [Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形)、[Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) | [LADR-003](261220-doxy-build-followup-lightadr.md#ladr-003-入口ページ索引発行対象) |
| [Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形) | 各 app の索引の形 | 解決済み | [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) | [LADR-003](261220-doxy-build-followup-lightadr.md#ladr-003-入口ページ索引発行対象) |
| [Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) | 発行サイトへの subfolder-sample の追加 | 解決済み | [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形) | [LADR-003](261220-doxy-build-followup-lightadr.md#ladr-003-入口ページ索引発行対象) |
| [Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面) | 生成するスレッド セーフの文面 | 解決済み | [Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方)、[Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) | [LADR-004](261220-doxy-build-followup-lightadr.md#ladr-004-生成器のスレッド-セーフの文面) |
| [Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方) | 文面の組み立て方 | 解決済み | [Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面) | [LADR-004](261220-doxy-build-followup-lightadr.md#ladr-004-生成器のスレッド-セーフの文面) |
| [Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) | コミットの分け方 | 解決済み | [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル)、[Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加)、[Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面)、[Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点) | [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) |
| [Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点) | 実装を始める時点 | 解決済み | [Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) | [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) |
| [Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認) | 局所検証で実行する確認 | 解決済み | [Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方)、[Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方)、[Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) | [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) |
| [Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) | 見本にする app | 解決済み | [Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認)、[Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app) | [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) |

Table: 版 2 の質問

| Q-ID | 論点 | 状態 | 依存・関連 | 反映先の決定 |
| --- | --- | --- | --- | --- |
| [Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) | doxy の署名の範囲を定める場所 | 解決済み | | [LADR-001](261220-doxy-build-followup-lightadr.md#ladr-001-doxy-の省略判定の署名) |
| [Q-015](261220-doxy-build-followup-discussion.md#q-015-doxy-の署名に加える入力の種類) | doxy の署名に加える入力の種類 | 解決済み | | [LADR-001](261220-doxy-build-followup-lightadr.md#ladr-001-doxy-の省略判定の署名) |
| [Q-016](261220-doxy-build-followup-discussion.md#q-016-doxygen-の警告の取り込み方) | Doxygen の警告の取り込み方 | 解決済み | | [LADR-002](261220-doxy-build-followup-lightadr.md#ladr-002-doxygen-の警告の取り込み) |
| [Q-017](261220-doxy-build-followup-discussion.md#q-017-生成単位の入口ページの保証) | 生成単位の入口ページの保証 | 解決済み | | [LADR-003](261220-doxy-build-followup-lightadr.md#ladr-003-入口ページ索引発行対象) |
| [Q-018](261220-doxy-build-followup-discussion.md#q-018-各-app-の-docs-の索引の形) | 各 app の docs の索引の形 | 解決済み | | [LADR-003](261220-doxy-build-followup-lightadr.md#ladr-003-入口ページ索引発行対象) |
| [Q-019](261220-doxy-build-followup-discussion.md#q-019-発行対象の-app-の決め方) | 発行対象の app の決め方 | 解決済み | | [LADR-003](261220-doxy-build-followup-lightadr.md#ladr-003-入口ページ索引発行対象) |
| [Q-020](261220-doxy-build-followup-discussion.md#q-020-生成ヘッダーのスレッド-セーフの文面の正本) | 生成ヘッダーのスレッド セーフの文面の正本 | 解決済み | | [LADR-004](261220-doxy-build-followup-lightadr.md#ladr-004-生成器のスレッド-セーフの文面) |
| [Q-021](261220-doxy-build-followup-discussion.md#q-021-生成器の宣言の組み立て方) | 生成器の宣言の組み立て方 | 解決済み | | [LADR-004](261220-doxy-build-followup-lightadr.md#ladr-004-生成器のスレッド-セーフの文面) |
| [Q-022](261220-doxy-build-followup-discussion.md#q-022-版-2-の範囲のコミットの分け方) | 版 2 の範囲のコミットの分け方 | 解決済み | | [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) |
| [Q-023](261220-doxy-build-followup-discussion.md#q-023-版-2-の範囲の実装を始める時点) | 版 2 の範囲の実装を始める時点 | 解決済み | | [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) |
| [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証) | 版 2 の範囲の局所検証 | 解決済み | | [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) |

Table: 版 4 の質問

| Q-ID | 論点 | 状態 | 依存・関連 | 反映先の決定 |
| --- | --- | --- | --- | --- |
| [Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否) | Windows での局所検証の要否 | 解決済み | [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証) | [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) |

## 対象成果物と合意版

最終仕様の設計書: `261220-doxy-build-followup-design.md`

検討用 Markdown の合意版 (第 1 ゲート): 版 5 (2026-12-20 17:23)。版 3 (2026-12-20 13:24) の通過後、版 4 で追加した [Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否) の回答を反映して再確認

最終仕様の合意版 (第 2 ゲート): 2026-12-20 17:37 に Tetsuo Honda が承認 (対話の発言「3 つの最終仕様を承認します。」)

更新予定の成果物: 最終仕様の「変更するファイル」のとおり。Windows の失敗の修正で、doxyfw の 3 ファイルを追加で変更した (反映と検証の記録を参照)

受入条件: 最終仕様の「局所検証の手順と受入条件」(Linux での確認と、コミットの前の Windows での確認)

## 経緯

Table: 案件の開始と質問の作成

| 日時 (JST) | 出来事 | 内容・参照先 |
| --- | --- | --- |
| 2026-12-20 12:00 | 案件の開始 | 全体管理文書を作成。対策元は BL-001、BL-002、BL-003、BL-005。BL-004 は依頼により対象外 |
| 2026-12-20 12:10 | 検討用 Markdown の版 1 の作成 | 確認項目 [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) から [Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) を提示。対策元の開始時更新は 1.5 のまま |
| 2026-12-20 12:33 | 回答の確認と版 2 の作成 | 版 1 の全 Q を回答済みとした。[Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面) の補足と対話の指示 (局所対策に偏らず、全 app で対称な簡潔明解な最終形を優先) により、全 Q を見直して [Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) から [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証) を追記 |
| 2026-12-20 13:23 | 版 2 の回答の確認 | Q-014 から Q-024 にすべて回答があり、補足はなし。版 1 の Q-001 から Q-013 も、版 2 の回答で確定して解決済みにした。簡易 ADR に LADR-001 から LADR-005 を記録 |
| 2026-12-20 13:24 | 第 1 ゲートの通過 | 6 観点がすべて確認済みで、未解決の Q がないことを確かめた。合意版は版 3。作業 WBS のフェーズ 4 を版 2 の決定に合わせて見直し、最終仕様の作成を委譲 |
| 2026-12-20 17:15 | 第 1 ゲート後の追加確認 (検討用 Markdown の版 4) | 最終仕様の確認で、局所検証に Windows の手順がない未決の点が見つかったため、[Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否) を追記。受入条件・検証の観点を未解決に戻した。回答の後に最終仕様を更新し、第 2 ゲートへ進む |
| 2026-12-20 17:22 | 版 4 の回答の確認 (検討用 Markdown の版 5) | [Q-025](261220-doxy-build-followup-discussion.md#q-025-windows-での局所検証の要否) は推奨の A で、補足はなし。解決済みにし、簡易 ADR の [LADR-005](261220-doxy-build-followup-lightadr.md#ladr-005-コミット着手の時点局所検証) に Windows での局所検証を追記 |
| 2026-12-20 17:23 | 第 1 ゲートの再確認 | 6 観点がすべて確認済みで、未解決の Q がないことを確かめた。合意版は版 5 |
| 2026-12-20 17:23 | 最終仕様の更新 | 局所検証の手順と受入条件に Windows での確認の節を加え、実装の順序にコミットの前の Windows での確認を加えた。第 2 ゲートの承認待ち |
| 2026-12-20 17:37 | 第 2 ゲートの通過 | ユーザーが対話で最終仕様を承認 (「3 つの最終仕様を承認します。」)。作業 4 に着手する |
| 2026-12-20 22:24 | 実装と両 OS の局所検証の完了 | agy の実装 (4.1〜4.7) を受け取った。Linux は bin_test の全件と make doxy、make docs が成功。Windows で見つかった 4 件 (版の取得の失敗の扱い、想定外のスキップ、入口ページ、警告の空行) を agy が、ドライブをまたぐ相対パスの失敗をまとめ役が直し、makefw、doxyfw、cplat の bin_test が全件成功した。app/cjson の make doxy の 2 回目の省略も確かめた |
| 2026-12-21 02:36 | 4.9 から 4.11 の確認 | CI (ルート 1cc689fb、実行 50630940194) は全ジョブ成功。受入条件の照合で記録のなかった検証のうち、修正後の Linux での cjson の make doxy の 2 回実行 (2 回目だけ省略) と、doxyfw の一時変更で省略されないこと (戻した後の差分なし) を確かめた。変更前の出力との diff -ru と、Windows の doxy*.warn の CR は記録がなく、第 3 ゲートで扱いを相談する。簡易 ADR を直し (決定は不変)、残課題一覧を作った (対策元 BL-004 の転記 1 件) |
| 2026-12-26 15:31 | 成果物の承認 (第 3 ゲート) | ユーザーが対話で「成果を承認します。」と回答し、24 件をまとめて承認した。受入条件の 5 と 15 は、未確認のままの承認である。案件を完了とした |

## 反映と検証の記録

| 日時 (JST) | 対象 | 結果 |
| --- | --- | --- |
| 2026-12-20 22:24 | コミット | makefw 03deeef、doxyfw ec50640 (と整形の b8ed237)、docsfw 36aab06、cplat 5b1cc622、cjson 8d9b48f、porter 0df6909、ルート 1cc689fb |
| 2026-12-21 02:36 | CI | 実行 50630940194 の 26 ジョブが成功。注釈は Pages の成果物の大きさの警告 (既知) だけ |
| 2026-12-21 02:36 | 受入条件 | 21 件のうち 19 件は適合。5 (変更前の出力との diff -ru) と 15 (Windows の doxy*.warn の CR) は記録がない。15 は、内容のある doxy*.warn がどの app にもないため実データでは確かめられず、bin_test (CI の windows-script を含む) で確かめた |
| 2026-12-21 02:36 | 一覧外の変更 | doxyfw の 3 ファイル (Windows の失敗の修正: templates/copy-markdown-from-input.sh、templates/inject-source-origin.py、bin_test/test_inject_source_origin.py) |
