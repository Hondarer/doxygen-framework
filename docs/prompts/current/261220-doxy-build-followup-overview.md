<!--
生成元: agree-before-implement スキル
文書種別: 全体管理文書 (overview)
最終更新日時: 2026-12-20 12:33:33 JST
最終更新エージェント: claude code (Opus 5.5、セッション c-mod-main-wsl)
稼働 OS: Linux (WSL)
上流文書: `../../../../../app/general/docs/prompts/current/261211-public-header-doxygen-inventory-backlog.md` (削除あり)
下流文書: `261220-doxy-build-followup-discussion.md`、`261220-doxy-build-followup-lightadr.md`、`261220-doxy-build-followup-design.md`、`261220-doxy-build-followup-backlog.md` (未作成・削除あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。この文書と最新の検討用 Markdown、対象成果物の実態を照合し、作業 WBS の `← **CURRENT**` (並行待機時は `🔁️`) から再開します。
-->

# 261220 doxy 生成の残件 全体管理

## 案件の識別

検討 ID: 261220-doxy-build-followup

作成日: 2026-12-20

検討用 Markdown の版: 2

状態: 検討中

## 作業 WBS と進捗管理

凡例: ⏸️ 未着手、🔁️ 実施中、🚫 ブロック中、⚠️ 要注意、✅ 完了。現在取り組んでいる末端項目の末尾に `← **CURRENT**` を付けます。

- 🔁️ 1. 検討用 Markdown のための情報収集と質問の実施
    - ✅ 1.1. 残課題 BL-001、BL-002、BL-003、BL-005 と、着手時点のソース、推進計画の照合
    - ✅ 1.2. 課題・論点の抽出と確認項目 ([Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) から [Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app)) の作成
    - ✅ 1.3. ユーザー回答の受付と記録
    - ✅ 1.3.1. 版 2: 全 app で対称な最終形の観点で見直した確認項目 ([Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) から [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証)) の追記
    - 🔁️ 1.3.2. 版 2 のユーザー回答の受付と記録 ← **CURRENT**
    - ⏸️ 1.4. 回答検証、簡易 ADR (`261220-doxy-build-followup-lightadr.md`) 反映、作業 WBS の見直し
    - ✅ 1.5. 対策元の残課題一覧の開始時更新 (メタ情報、BL-001、BL-002、BL-003、BL-005 を検討中にし、下流文書へこの案件のパスを追記する)。まとめ役が 2026-12-20 12:05 に実施
- ⏸️ 2. 前提合意と残懸念の解消 (第 1 ゲート: 自動通過)
    - ⏸️ 2.1. 全 6 観点の根拠と、未解決事項・質問がないことの確認
    - ⏸️ 2.2. 方針確定、簡易 ADR の一致確認、検討用 Markdown の合意版の記録
- ⏸️ 3. 最終仕様 (`261220-doxy-build-followup-design.md`) の作成と承認の受付 (第 2 ゲート)
    - ⏸️ 3.1. 最終仕様 (`261220-doxy-build-followup-design.md`) の作成
    - ⏸️ 3.2. 受入条件、正本への反映計画、並行案件との照合
    - ⏸️ 3.3. 最終仕様の承認の受付 (第 2 ゲート)
- ⏸️ 4. 承認された最終仕様に従った作業の実施
    - ⏸️ 4.1. `framework/makefw/bin_internal/doxy_signature.py` の署名入力の更新 ([Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル)、[Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所))
    - ⏸️ 4.2. `framework/makefw/makefiles/__each_app_template.mk` の更新 ([Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所) が makefile の変更を選んだ場合)
    - ⏸️ 4.3. `framework/makefw/bin_test/` への署名テストの追加 (既存のテストはない)
    - ⏸️ 4.4. `framework/doxyfw/docs/makefile-usage.md` のスキップ判定と警告抽出の記述の更新
    - ⏸️ 4.5. `framework/doxyfw/docs/maintenance-verification.md` のスタンプ削除の記述の更新 ([Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) がテンプレートを署名へ含める場合)
    - ⏸️ 4.6. `framework/doxyfw/bin_internal/extract_doxy_warnings.sh` の続きの行の扱い ([Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方))
    - ⏸️ 4.7. `framework/doxyfw/bin_test/test_path_spaces.py` または同じ `bin_test/` の新しいテスト
    - ⏸️ 4.8. `framework/doxyfw/bin_internal/run_doxyfw_make.sh` の重複除去 ([Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位) が行単位以外を選んだ場合)
    - ⏸️ 4.9. `app/cjson/docs/README.md` の追加 ([Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形) が app の索引を選んだ場合)
    - ⏸️ 4.10. `app/subfolder-sample/docs/README.md` の追加 ([Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形) が app の索引を選んだ場合)
    - ⏸️ 4.11. `.vscode/pub_markdown.config.yaml` の `mergeSubfolderDocs` ([Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) が追加を選んだ場合)
    - ⏸️ 4.12. `app/struct-meta/docs/README.md` の追加 ([Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app) が struct-meta を含める場合)
    - ⏸️ 4.13. `app/cplat/bin_internal/string_catalog_gen.py` の文面の組み立て ([Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面)、[Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方))
    - ⏸️ 4.14. `app/cplat/bin_test/test_string_catalog_gen.py` の一致確認の追加
    - ⏸️ 4.15. `app/string-catalog-sample/prod/include/samplecatalog/samplecatalog_messages.h` の再生成 ([Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面) が文面の変更を選んだ場合)
    - ⏸️ 4.16. 正本への永続的知見の反映 (候補は `framework/doxyfw/docs/makefile-usage.md`、`framework/doxyfw/docs/maintenance-verification.md`、`app/cplat/prod/libsrc/cplat/string_catalog/README.md`)
    - ⏸️ 4.17. [Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認) と [Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) で選んだ局所検証
    - ⏸️ 4.18. 受入条件への適合確認
    - ⏸️ 4.19. 簡易 ADR (`261220-doxy-build-followup-lightadr.md`) の最終確認
    - ⏸️ 4.20. 残課題一覧 (`261220-doxy-build-followup-backlog.md`) の再構築と、対策元の最終状態の記録
- ⏸️ 5. 成果物の承認の受付 (第 3 ゲート)
    - ⏸️ 5.1. 成果物、検証結果、解消した課題と残課題の提示
    - ⏸️ 5.2. 成果物の承認の受付と終了処理 (第 3 ゲート)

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
| 範囲・境界 | 未解決 | BL-004 は依頼により対象外。[Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル)、[Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点) |
| 入力・根拠 | 確認済み | 2026-12-20 の作業ツリー、対策元 (2026-12-12)、推進計画 (2026-12-11)、Doxygen 1.18.0 の上記 2 ファイル。実行による再現は未実施 |
| 整合性・依存関係 | 未解決 | 規範が求める文書とテストの更新、推進計画の並行禁止、リポジトリをまたぐコミット。[Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方)、[Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方)、[Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方)、[Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点)、[Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認) |
| 実現性・例外 | 未解決 | 署名の渡し方、続きの行の境界、重複除去、文面の変更と組み立て。[Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所)、[Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方)、[Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位)、[Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面)、[Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方) |
| 受入条件・検証 | 未解決 | [Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認)、[Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app)。受入条件は未確定 |

## 質問一覧

Table: 版 1 の質問

| Q-ID | 論点 | 状態 | 依存・関連 | 反映先の決定 |
| --- | --- | --- | --- | --- |
| [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) | 署名に含める doxyfw のファイル | 回答済み (版 2 で見直し) | [Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所)、[Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) | 未決定 |
| [Q-002](261220-doxy-build-followup-discussion.md#q-002-署名を計算する場所) | 署名を計算する場所 | 回答済み (版 2 で見直し) | [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) | 未決定 |
| [Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方) | 警告の続きの行の残し方 | 回答済み (版 2 で見直し) | [Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位)、[Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認) | 未決定 |
| [Q-004](261220-doxy-build-followup-discussion.md#q-004-警告の重複を除く単位) | 警告の重複を除く単位 | 回答済み (版 2 で見直し) | [Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方) | 未決定 |
| [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app) | 索引を追加する app | 回答済み (版 2 で見直し) | [Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形)、[Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) | 未決定 |
| [Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形) | 各 app の索引の形 | 回答済み (版 2 で見直し) | [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) | 未決定 |
| [Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加) | 発行サイトへの subfolder-sample の追加 | 回答済み (版 2 で見直し) | [Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-006](261220-doxy-build-followup-discussion.md#q-006-各-app-の索引の形) | 未決定 |
| [Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面) | 生成するスレッド セーフの文面 | 回答済み (版 2 で見直し) | [Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方)、[Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) | 未決定 |
| [Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方) | 文面の組み立て方 | 回答済み (版 2 で見直し) | [Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面) | 未決定 |
| [Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) | コミットの分け方 | 回答済み (版 2 で見直し) | [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル)、[Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app)、[Q-007](261220-doxy-build-followup-discussion.md#q-007-発行サイトへの-subfolder-sample-の追加)、[Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面)、[Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点) | 未決定 |
| [Q-011](261220-doxy-build-followup-discussion.md#q-011-実装を始める時点) | 実装を始める時点 | 回答済み (版 2 で見直し) | [Q-010](261220-doxy-build-followup-discussion.md#q-010-コミットの分け方) | 未決定 |
| [Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認) | 局所検証で実行する確認 | 回答済み (版 2 で見直し) | [Q-003](261220-doxy-build-followup-discussion.md#q-003-警告の続きの行の残し方)、[Q-009](261220-doxy-build-followup-discussion.md#q-009-文面の組み立て方)、[Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) | 未決定 |
| [Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) | 見本にする app | 回答済み (版 2 で見直し) | [Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認)、[Q-005](261220-doxy-build-followup-discussion.md#q-005-索引を追加する-app) | 未決定 |

Table: 版 2 の質問

| Q-ID | 論点 | 状態 | 依存・関連 | 反映先の決定 |
| --- | --- | --- | --- | --- |
| [Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) | doxy の署名の範囲を定める場所 | 未回答 | | 未決定 |
| [Q-015](261220-doxy-build-followup-discussion.md#q-015-doxy-の署名に加える入力の種類) | doxy の署名に加える入力の種類 | 未回答 | | 未決定 |
| [Q-016](261220-doxy-build-followup-discussion.md#q-016-doxygen-の警告の取り込み方) | Doxygen の警告の取り込み方 | 未回答 | | 未決定 |
| [Q-017](261220-doxy-build-followup-discussion.md#q-017-生成単位の入口ページの保証) | 生成単位の入口ページの保証 | 未回答 | | 未決定 |
| [Q-018](261220-doxy-build-followup-discussion.md#q-018-各-app-の-docs-の索引の形) | 各 app の docs の索引の形 | 未回答 | | 未決定 |
| [Q-019](261220-doxy-build-followup-discussion.md#q-019-発行対象の-app-の決め方) | 発行対象の app の決め方 | 未回答 | | 未決定 |
| [Q-020](261220-doxy-build-followup-discussion.md#q-020-生成ヘッダーのスレッド-セーフの文面の正本) | 生成ヘッダーのスレッド セーフの文面の正本 | 未回答 | | 未決定 |
| [Q-021](261220-doxy-build-followup-discussion.md#q-021-生成器の宣言の組み立て方) | 生成器の宣言の組み立て方 | 未回答 | | 未決定 |
| [Q-022](261220-doxy-build-followup-discussion.md#q-022-版-2-の範囲のコミットの分け方) | 版 2 の範囲のコミットの分け方 | 未回答 | | 未決定 |
| [Q-023](261220-doxy-build-followup-discussion.md#q-023-版-2-の範囲の実装を始める時点) | 版 2 の範囲の実装を始める時点 | 未回答 | | 未決定 |
| [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証) | 版 2 の範囲の局所検証 | 未回答 | | 未決定 |

## 対象成果物と合意版

最終仕様の設計書: `261220-doxy-build-followup-design.md`

検討用 Markdown の合意版 (第 1 ゲート): 未確定

最終仕様の合意版 (第 2 ゲート): 未承認

更新予定の成果物: 未確定 (候補は作業 WBS の 4)

受入条件: 未確定 ([Q-012](261220-doxy-build-followup-discussion.md#q-012-局所検証で実行する確認)、[Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app))

## 経緯

Table: 案件の開始と質問の作成

| 日時 (JST) | 出来事 | 内容・参照先 |
| --- | --- | --- |
| 2026-12-20 12:00 | 案件の開始 | 全体管理文書を作成。対策元は BL-001、BL-002、BL-003、BL-005。BL-004 は依頼により対象外 |
| 2026-12-20 12:10 | 検討用 Markdown の版 1 の作成 | 確認項目 [Q-001](261220-doxy-build-followup-discussion.md#q-001-署名に含める-doxyfw-のファイル) から [Q-013](261220-doxy-build-followup-discussion.md#q-013-見本にする-app) を提示。対策元の開始時更新は 1.5 のまま |
| 2026-12-20 12:33 | 回答の確認と版 2 の作成 | 版 1 の全 Q を回答済みとした。[Q-008](261220-doxy-build-followup-discussion.md#q-008-生成するスレッド-セーフの文面) の補足と対話の指示 (局所対策に偏らず、全 app で対称な簡潔明解な最終形を優先) により、全 Q を見直して [Q-014](261220-doxy-build-followup-discussion.md#q-014-doxy-の署名の範囲を定める場所) から [Q-024](261220-doxy-build-followup-discussion.md#q-024-版-2-の範囲の局所検証) を追記 |

## 反映と検証の記録

未着手。作業後の対応箇所、検証結果、未完了項目を記録します。
