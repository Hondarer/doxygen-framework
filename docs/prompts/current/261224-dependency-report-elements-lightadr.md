<!--
生成元: agree-before-implement スキル
文書種別: 簡易 ADR (lightadr)
最終更新日時: 2026-12-26 09:48:17 JST
最終更新エージェント: claude code / セッション ID: session_01KJc53TUGH5Ji1XgS4Kgsn6
稼働 OS: Linux (WSL)
上流文書: `261224-dependency-report-elements-overview.md`、`261224-dependency-report-elements-discussion.md` (削除あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。上流の `overview.md` がある場合はそこから進行位置を確認し、なければ単体の決定事項の記録として扱います。
-->

# 261224 依存関係レポートの高度化 簡易 ADR

## 決定事項一覧

| 決定 ID | 題名 | 最終更新日 | 源泉 |
| --- | --- | --- | --- |
| [LADR-001](#ladr-001-ファイルとグループの見せ方) | ファイルとグループの見せ方 | 2026-12-24 | [Q-001](261224-dependency-report-elements-discussion.md#q-001-ファイルとグループの見せ方)、[Q-002](261224-dependency-report-elements-discussion.md#q-002-グループに属さない要素の置き場所)、[Q-003](261224-dependency-report-elements-discussion.md#q-003-グループの親子の表し方) |
| [LADR-002](#ladr-002-加える要素の種類) | 加える要素の種類 | 2026-12-25 | [Q-004](261224-dependency-report-elements-discussion.md#q-004-定数に含めるもの)、[Q-005](261224-dependency-report-elements-discussion.md#q-005-enum-の値の扱い)、[Q-006](261224-dependency-report-elements-discussion.md#q-006-typedef-の扱い)、[Q-007](261224-dependency-report-elements-discussion.md#q-007-struct-に含める型の範囲)、[Q-010](261224-dependency-report-elements-discussion.md#q-010-再-defineの意味)、[Q-027](261224-dependency-report-elements-discussion.md#q-027-c-の静的なメンバーの扱い)、[Q-036](261224-dependency-report-elements-discussion.md#q-036-os-ごとのファイルに定義が分かれた関数の扱い) |
| [LADR-003](#ladr-003-関係の種類と表示) | 関係の種類と表示 | 2026-12-24 | [Q-008](261224-dependency-report-elements-discussion.md#q-008-関係の種類の見分け)、[Q-009](261224-dependency-report-elements-discussion.md#q-009-マクロを経由する呼び出しの表示)、[Q-011](261224-dependency-report-elements-discussion.md#q-011-関数の本体での型の使用)、[Q-023](261224-dependency-report-elements-discussion.md#q-023-宣言に付いたマクロの扱い)、[Q-024](261224-dependency-report-elements-discussion.md#q-024-型のメンバーだけを使う関数の扱い)、[Q-028](261224-dependency-report-elements-discussion.md#q-028-関係の種類の割り当て) |
| [LADR-004](#ladr-004-種類の選択と一覧) | 種類の選択と一覧 | 2026-12-24 | [Q-012](261224-dependency-report-elements-discussion.md#q-012-種類の表示を選ぶ場所)、[Q-013](261224-dependency-report-elements-discussion.md#q-013-最初に表示する種類)、[Q-014](261224-dependency-report-elements-discussion.md#q-014-一覧の画面の構成)、[Q-015](261224-dependency-report-elements-discussion.md#q-015-グループの一覧の追加)、[Q-029](261224-dependency-report-elements-discussion.md#q-029-一覧の列の入れ替え)、[Q-030](261224-dependency-report-elements-discussion.md#q-030-次に開いたときに使う設定)、[Q-031](261224-dependency-report-elements-discussion.md#q-031-以前の-url-の扱い) |
| [LADR-005](#ladr-005-csv-の出力) | CSV の出力 | 2026-12-24 | [Q-017](261224-dependency-report-elements-discussion.md#q-017-csv-と-json-の出力) |
| [LADR-006](#ladr-006-影響しうる範囲と-level) | 影響しうる範囲と level | 2026-12-24 | [Q-016](261224-dependency-report-elements-discussion.md#q-016-level-と分類の対象)、[Q-018](261224-dependency-report-elements-discussion.md#q-018-影響しうる範囲の区分)、[Q-019](261224-dependency-report-elements-discussion.md#q-019-level-の規則の一本化)、[Q-020](261224-dependency-report-elements-discussion.md#q-020-影響しうる範囲の表示の方法)、[Q-021](261224-dependency-report-elements-discussion.md#q-021-実際の影響の数の表示)、[Q-022](261224-dependency-report-elements-discussion.md#q-022-依存の深さに数える依存)、[Q-025](261224-dependency-report-elements-discussion.md#q-025-main-の影響しうる範囲)、[Q-026](261224-dependency-report-elements-discussion.md#q-026-c-の要素の影響しうる範囲) |
| [LADR-007](#ladr-007-os-を横断した文書の生成) | OS を横断した文書の生成 | 2026-12-25 | [Q-032](261224-dependency-report-elements-discussion.md#q-032-読み飛ばされるソースの扱い)、[Q-033](261224-dependency-report-elements-discussion.md#q-033-doxygen-の定義を-os-の条件に効かせる方法)、[Q-034](261224-dependency-report-elements-discussion.md#q-034-1-つのファイルの中の-os-ごとの分岐)、[Q-035](261224-dependency-report-elements-discussion.md#q-035-文書の生成の設定を変える案件) |
| [LADR-008](#ladr-008-多くの要素の並べ方) | 多くの要素の並べ方 | 2026-12-25 | [Q-037](261224-dependency-report-elements-discussion.md#q-037-多くの要素を表示するときの並べ方)、[Q-038](261224-dependency-report-elements-discussion.md#q-038-多くの要素を選んだときの箱の重なり)、[Q-039](261224-dependency-report-elements-discussion.md#q-039-並べ直した箱の名前の見せ方)、[Q-040](261224-dependency-report-elements-discussion.md#q-040-並べ直したときのマップの拡大率) |
| [LADR-009](#ladr-009-コントラスト比の基準の対象) | コントラスト比の基準の対象 | 2026-12-25 | [Q-041](261224-dependency-report-elements-discussion.md#q-041-薄く表示した箱とコントラスト比の基準) |
| [LADR-010](#ladr-010-以前からある問題の修正の範囲) | 以前からある問題の修正の範囲 | 2026-12-26 | [Q-042](261224-dependency-report-elements-discussion.md#q-042-確認中に見つかった以前からの問題のうちこの案件で直すもの)、[Q-043](261224-dependency-report-elements-discussion.md#q-043-porter-の図に載せる要素の上限) |
| [LADR-011](#ladr-011-線の矢印の向き) | 線の矢印の向き | 2026-12-26 | [Q-044](261224-dependency-report-elements-discussion.md#q-044-呼び出し以外の線の矢印の向き)、[Q-045](261224-dependency-report-elements-discussion.md#q-045-関数を呼び出すマクロへの線の向き)、[Q-046](261224-dependency-report-elements-discussion.md#q-046-箱の間の線の矢印の向き) |

## LADR-001 ファイルとグループの見せ方

決定者: Tetsuo Honda  
最終更新日: 2026-12-24

### 背景と課題

全体マップの最上位に、ファイルに加えて Doxygen のグループを表示します。

### 得られた事実

- マップの部品 (Cytoscape.js) では、1 つの要素を入れられる箱は 1 つだけです。
- cplat の 25 グループのうち 13 グループは、複数のファイルにまたがります。porter では、1 ファイルに 9 グループがあります。
- 内部の関数の多くは、どのグループにも属しません。

### 決定

- 全体マップの箱の「分け方」を、ファイルとグループで切り替えます。
- グループで分けたとき、グループに属さない要素は、ファイルの箱に置きます。
- グループの親子は、箱を入れ子にせず、依存の線とは見た目の違う線で表します。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-001](261224-dependency-report-elements-discussion.md#q-001-ファイルとグループの見せ方) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-002](261224-dependency-report-elements-discussion.md#q-002-グループに属さない要素の置き場所) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-003](261224-dependency-report-elements-discussion.md#q-003-グループの親子の表し方) | A | なし | 新規に決定 |

## LADR-002 加える要素の種類

決定者: Tetsuo Honda  
最終更新日: 2026-12-25

### 背景と課題

ファイルとグループの子に、関数以外の要素を加えます。

### 得られた事実

- struct と enum の多くは `typedef struct foo { ... } foo;` の形で定義され、Doxygen は本体と `typedef` を別々に出力します。
- 同じ名前のマクロを、複数の `.c` で定義している例が、cplat に 3 つ、porter に 4 つあります。
- 両方の OS のソースを読むと、1 つの宣言に対して Linux 用と Windows 用のファイルに定義が 1 つずつある関数が、cplat に 121 組あります。Doxygen の出力では、使用元が片方の定義だけに付きます。 ([Q-036](261224-dependency-report-elements-discussion.md#q-036-os-ごとのファイルに定義が分かれた関数の扱い) の Context)

### 決定

- 加える種類は、マクロ、定数 (`const` 付きの変数)、変数 (`const` なしの変数)、enum、型 (struct、union、class、interface)、型の別名です。
- enum は 1 個の要素とし、値は詳細の欄に出します。
- struct、union、enum の `typedef` は本体にまとめ、ほかの `typedef` は「型の別名」とします。
- 型の種類の画面の名前は「型 (struct など)」とし、struct か union かなどは詳細の欄に出します。
- 「再 define」は、別の名前を付け直すマクロを指します。同じ名前で範囲の違うマクロは、ファイルの違う別々の要素とし、名前だけでまとめません。
- C# では、`static` のメンバー変数を定数か変数とします。プロパティは、クラスの一部とします。
- OS ごとのファイルに定義が分かれた関数は、定義ごとに要素とし、使用元を両方の定義に付けます。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-004](261224-dependency-report-elements-discussion.md#q-004-定数に含めるもの) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-005](261224-dependency-report-elements-discussion.md#q-005-enum-の値の扱い) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-006](261224-dependency-report-elements-discussion.md#q-006-typedef-の扱い) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-007](261224-dependency-report-elements-discussion.md#q-007-struct-に含める型の範囲) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-010](261224-dependency-report-elements-discussion.md#q-010-再-defineの意味) | A | 各ファイルの define など、スコープが違う同名の define は同時に存在しうる。 | 新規に決定 |
| 2026-12-24 21:09 | [Q-027](261224-dependency-report-elements-discussion.md#q-027-c-の静的なメンバーの扱い) | A | なし | C# の静的なメンバーの扱いを追加 |
| 2026-12-25 08:19 | [Q-036](261224-dependency-report-elements-discussion.md#q-036-os-ごとのファイルに定義が分かれた関数の扱い) | A | なし | OS ごとに定義が分かれた関数の扱いを追加 |

## LADR-003 関係の種類と表示

決定者: Tetsuo Honda  
最終更新日: 2026-12-24

### 背景と課題

関数の呼び出しに加えて、使用、内包、定義の関係を表示します。

### 得られた事実

- いまのレポートは、マクロを表示せず、マクロの先の関数を直接呼んでいるとみなします。

### 決定

- 呼び出し、使用、内包、定義の 4 種類を、線の見た目と詳細の欄で見分けます。
- 「凡例」のボタンを置き、ページ内の、ドラッグで動かせて開閉できる重ね表示で、線と要素の見た目の意味を示します。
- マクロを表示しているときは、途中のマクロを通る線だけにします。途中のマクロには印を付け、詳細の欄に、どこからどこへの中継かを出します。マクロを表示していないときは、いまと同じ直接の線にします。
- 型の使用は、引数と戻り値に加えて、関数の本体での使用も表示します。
- `CPLAT_EXPORT` など、関数の宣言に付いたマクロも、使用先に入れます。
- 型の名前を書かずにメンバーだけを使う関数も、その型の使用元に数えます。
- 関係の種類は、使う側と使われる側の種類の組で決めます。関数から関数、マクロから関数は「呼び出し」、関数からほかの種類と、定数と変数から型への参照は「使用」、型から型への参照は「内包」、残りは「定義」です。派生クラスから基底クラスは「内包」とします。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-008](261224-dependency-report-elements-discussion.md#q-008-関係の種類の見分け) | A | 表現が多くなるので、「凡例」ボタンを押したら、別ウインドウに凡例を表示できると良い。ページ内のドラッグ可能なエキスパンド部品のオーバーレイでもよい。 | 新規に決定 |
| 2026-12-24 19:18 | [Q-009](261224-dependency-report-elements-discussion.md#q-009-マクロを経由する呼び出しの表示) | A | 中継箇所は表示しているときはわかるとよい。 | 新規に決定 |
| 2026-12-24 19:18 | [Q-011](261224-dependency-report-elements-discussion.md#q-011-関数の本体での型の使用) | A | なし | 新規に決定 |
| 2026-12-24 21:09 | [Q-023](261224-dependency-report-elements-discussion.md#q-023-宣言に付いたマクロの扱い) | A | なし | 宣言に付いたマクロの扱いを追加 |
| 2026-12-24 21:09 | [Q-024](261224-dependency-report-elements-discussion.md#q-024-型のメンバーだけを使う関数の扱い) | A | なし | メンバーだけを使う関数の扱いを追加 |
| 2026-12-24 21:09 | [Q-028](261224-dependency-report-elements-discussion.md#q-028-関係の種類の割り当て) | A | なし | 関係の割り当てを追加 |

## LADR-004 種類の選択と一覧

決定者: Tetsuo Honda  
最終更新日: 2026-12-24

### 背景と課題

種類ごとの表示と非表示を、容易に選べるようにします。

### 得られた事実

- いまの画面には「関数一覧」「ファイル一覧」「全体マップ」の 3 つのタブがあり、絞り込みは一覧のタブごとに別々です。

### 決定

- 種類の表示を選ぶボタンを、すべてのタブに共通のものとして、タブの上に置きます。
- 最初は関数だけを表示し、次に開いたときは前回の選択を使います。
- 「関数一覧」を、種類の列を持つ 1 つの「要素一覧」にまとめます。
- 「グループ一覧」を加え、親のグループ、要素の数 (種類ごと)、またがるファイルの数を列に持たせます。
- 要素一覧では、「export」「呼び出し先」「呼び出し元」などの列を、「範囲」「使用先」「使用元」などの列に入れ替え、12 列とします。
- 種類、範囲、分け方の選択を、すべてのレポートで共通に覚え、次に開いたときに使います。
- 以前の URL の項目名は読みません。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-012](261224-dependency-report-elements-discussion.md#q-012-種類の表示を選ぶ場所) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-013](261224-dependency-report-elements-discussion.md#q-013-最初に表示する種類) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-014](261224-dependency-report-elements-discussion.md#q-014-一覧の画面の構成) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-015](261224-dependency-report-elements-discussion.md#q-015-グループの一覧の追加) | A | なし | 新規に決定 |
| 2026-12-24 21:09 | [Q-029](261224-dependency-report-elements-discussion.md#q-029-一覧の列の入れ替え) | A | なし | 列の入れ替えを追加 |
| 2026-12-24 21:09 | [Q-030](261224-dependency-report-elements-discussion.md#q-030-次に開いたときに使う設定) | A | なし | 覚える設定を追加 |
| 2026-12-24 21:09 | [Q-031](261224-dependency-report-elements-discussion.md#q-031-以前の-url-の扱い) | A | なし | 以前の URL の扱いを追加 |

## LADR-005 CSV の出力

決定者: Tetsuo Honda  
最終更新日: 2026-12-24

### 背景と課題

画面と同じ内容を CSV でも出力します。

### 得られた事実

- リポジトリの中に、いまの CSV を読む処理はありません。

### 決定

- `dependency-functions.csv` を、種類の列を持つ `dependency-elements.csv` に替えます。依存の一覧 `dependency-edges.csv` と、`dependency-groups.csv` を加えます。
- いまの形式との互換性は保ちません。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-017](261224-dependency-report-elements-discussion.md#q-017-csv-と-json-の出力) | A | CSV フォーマットは破壊的に変更してよい。 | 新規に決定 |

## LADR-006 影響しうる範囲と level

決定者: Tetsuo Honda  
最終更新日: 2026-12-24

### 背景と課題

依存関係レポートは、変更の影響する範囲を可視化するためのものです。要素をどこで宣言したかによって、影響しうる範囲が変わります。

### 得られた事実

- いまのレポートには、置き場所を示す「領域」の列 (`include`、`include_internal`、`libsrc`、`src`) があります。level の計算では、`include` と `include_internal` を同じに扱っています。
- いまの level は、関数の呼び出し先の場所などから決まり、関数以外には使えません。
- cplat と porter の `libsrc` と `src` の中には、合わせて 44 個のヘッダーがあります。

### 決定

- 影響しうる範囲を、4 つに分けます。
    - 公開: `include` のヘッダーで宣言または定義したもの。ほかの app にも影響しえます。
    - app 内: `include_internal` のヘッダーで宣言または定義したもの。`static` がなく、どのヘッダーにも宣言がない関数も含めます。
    - モジュール内: `libsrc` と `src` の中のヘッダーで宣言または定義したもの。
    - ファイル内: `.c` の中だけで使うもの。
- level を、すべての種類で共通の「範囲の基準 + 依存の深さ」に変えます。基準は、ファイル内 0、モジュール内 1000、app 内 2000、公開 3000 です。循環は 9000 + 循環の大きさです。関数の level の数字も変わります。
- いまの関数の分類は、「呼び出しの分類」として、関数の列に残します。
- 範囲は、すべてのタブに共通のボタン、一覧の列、詳細の欄、マップの枠線の太さで示します。
- 一覧に、間接を含む使用元の数と、影響を受けるファイルの数を加えます。
- 依存の深さには、マクロや型の使用も含めて、すべての種類への依存を数えます。
- `main` も規則のとおり app 内とします。
- C# の要素の範囲は、アクセス修飾子で決めます。`public` は公開、`internal` は app 内、`private` はファイル内です。`src` の下は、`public` でも app 内とします。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-016](261224-dependency-report-elements-discussion.md#q-016-level-と分類の対象) | B | 定数が公開 include にあるか、include_internal にあるか、各ファイルにあるかで影響しうる範囲が変わる。依存関係レポートはその影響範囲を可視化するためにある。ルールが一本化できるなら一本化したほうがいい。include_internal の概念がないなら導入したい。 | 選択と補足が両立しないため、次の 4 問で確認 |
| 2026-12-24 20:04 | [Q-018](261224-dependency-report-elements-discussion.md#q-018-影響しうる範囲の区分) | B | なし | 4 つの区分に決定 |
| 2026-12-24 20:04 | [Q-019](261224-dependency-report-elements-discussion.md#q-019-level-の規則の一本化) | A | なし | level を共通の規則に決定 |
| 2026-12-24 20:04 | [Q-020](261224-dependency-report-elements-discussion.md#q-020-影響しうる範囲の表示の方法) | A | なし | 表示の方法を決定 |
| 2026-12-24 20:04 | [Q-021](261224-dependency-report-elements-discussion.md#q-021-実際の影響の数の表示) | A | なし | 実際の影響の数の追加を決定 |
| 2026-12-24 21:09 | [Q-022](261224-dependency-report-elements-discussion.md#q-022-依存の深さに数える依存) | A | なし | 深さの数え方を追加 |
| 2026-12-24 21:09 | [Q-025](261224-dependency-report-elements-discussion.md#q-025-main-の影響しうる範囲) | A | なし | `main` の扱いを追加 |
| 2026-12-24 21:09 | [Q-026](261224-dependency-report-elements-discussion.md#q-026-c-の要素の影響しうる範囲) | A | なし | C# の扱いを追加 |

## LADR-007 OS を横断した文書の生成

決定者: Tetsuo Honda  
最終更新日: 2026-12-25

### 背景と課題

OS ごとの条件で囲まれたソースを Doxygen が読み飛ばすため、レポートと文書に出ない要素があります。

### 得られた事実

- Doxygen の設定では `DOXYGEN` を定義していますが、`INCLUDE_PATH` が空のため、`cplat/base/platform.h` の `DOXYGEN` の部分 (2 つの OS のマクロの定義) が読まれていません。 ([Q-033](261224-dependency-report-elements-discussion.md#q-033-doxygen-の定義を-os-の条件に効かせる方法) の Context)
- 1 つのファイルで `#if` と `#elif` に OS を分けている場合は、2 つの OS のマクロが両方とも定義されていても、先に書いた側だけが読まれます。 ([Q-034](261224-dependency-report-elements-discussion.md#q-034-1-つのファイルの中の-os-ごとの分岐) の Context)
- cplat の内部向けの文書で、中身が 1 個も出ないソースは、変換だけでは 153 個のうち 15 個、`INCLUDE_PATH` の設定も合わせると 0 個でした。OS 以外の条件が混ざる箇所 (cplat で 16 か所) は、変換の対象にならないためです。 ([Q-034](261224-dependency-report-elements-discussion.md#q-034-1-つのファイルの中の-os-ごとの分岐) の Assessment)

### 決定

- 文書は、OS を横断して包括的に出します。そのために `DOXYGEN` の定義を使います。
- `INCLUDE_PATH` を設定し、`platform.h` の `DOXYGEN` の部分を効かせます。ソースの条件と `PREDEFINED` は変えません。
- 入力の変換の処理で、OS だけを調べる `#if`、`#elif`、`#endif` の行を空行に置き換え、両方の中身を Doxygen に渡します。ほかの条件が混ざる場合は変えません。
- この 2 つの設定を、両方とも有効にします。
- この案件の最初の段階として行い、設定の変更、全 app の文書の差分の確認、レポートの変更の順に進めます。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 21:09 | [Q-032](261224-dependency-report-elements-discussion.md#q-032-読み飛ばされるソースの扱い) | C | プラットフォームを横断しても包括的なドキュメントが出るよう、`DOXYGEN` の定義を加えるべき。 | 新規に決定 (方針) |
| 2026-12-25 06:59 | [Q-033](261224-dependency-report-elements-discussion.md#q-033-doxygen-の定義を-os-の条件に効かせる方法) | A | なし | 実現の方法を追加 |
| 2026-12-25 06:59 | [Q-034](261224-dependency-report-elements-discussion.md#q-034-1-つのファイルの中の-os-ごとの分岐) | A | この処理で Q-033 の効果が発生する機会がないように思うが、両方有効にすると理解した。 | 変換の処理と、両方を有効にすることを追加 |
| 2026-12-25 06:59 | [Q-035](261224-dependency-report-elements-discussion.md#q-035-文書の生成の設定を変える案件) | A | なし | 行う案件と順序を追加 |

## LADR-008 多くの要素の並べ方

決定者: Tetsuo Honda  
最終更新日: 2026-12-25

### 背景と課題

要素の種類を増やすと、使用元が非常に多い要素が現れ、全体マップの位置の計算に時間がかかります。

### 得られた事実

- cplat で最も多い `CPLAT_OK` は、880 個の要素から使われています。1 つ先の要素が 300 個を超えるのは、3,537 個のうち 5 個です。 ([Q-037](261224-dependency-report-elements-discussion.md#q-037-多くの要素を表示するときの並べ方) の Context)
- 試作では、`CPLAT_OK` の選択に、位置を計算すると 6.3 秒から 8.9 秒、計算しないと 3.8 秒から 4.6 秒かかりました。 ([Q-037](261224-dependency-report-elements-discussion.md#q-037-多くの要素を表示するときの並べ方) の Context)
- 箱は選ぶ前の位置のまま大きくなるため、`CPLAT_OK` を選ぶと、マップの中央で多くの箱が重なり、どのファイルから使われているかを読み取れません。 ([Q-038](261224-dependency-report-elements-discussion.md#q-038-多くの要素を選んだときの箱の重なり) の Context)

### 決定

- 全体マップで 300 個を超える要素を表示するときは、要素の位置を計算せず、箱ごとに格子状に並べます。300 個以下の場合は、これまでと同じ並べ方です。
- 300 個を超える要素を表示するときは、表示中の箱を、画面の縦横の比に合わせて、重ならないように並べ直します。選択を解除するか、300 個以下の要素を選ぶと、箱を元の位置へ戻します。
- 並べ直している間は、要素を入れた箱の名前を大きくし、名前と箱を線より手前に表示します。
- 並べ直しても、マップの拡大率と表示位置は変えません。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-25 08:19 | [Q-037](261224-dependency-report-elements-discussion.md#q-037-多くの要素を表示するときの並べ方) | A | なし | 新規に決定 |
| 2026-12-25 14:01 | [Q-038](261224-dependency-report-elements-discussion.md#q-038-多くの要素を選んだときの箱の重なり) | C | なし | 箱の並べ直しと、元の位置へ戻す動作を追加 |
| 2026-12-25 15:17 | [Q-039](261224-dependency-report-elements-discussion.md#q-039-並べ直した箱の名前の見せ方) | A | なし | 箱の名前の見せ方を追加 |
| 2026-12-25 15:17 | [Q-040](261224-dependency-report-elements-discussion.md#q-040-並べ直したときのマップの拡大率) | A | なし | 拡大率と表示位置を変えないことを追加 |

## LADR-009 コントラスト比の基準の対象

決定者: Tetsuo Honda  
最終更新日: 2026-12-25

### 背景と課題

受入条件 18 のコントラスト比の基準を、薄く表示した箱と線にも当てはめるかどうかが決まっていませんでした。

### 得られた事実

- 選択と関係がないために薄くした箱の名前の比は約 2、枠線の比は 1.2 から 1.4、箱の間の線と件数の比は 1.0 から 1.1 です。以前からの表示です。 ([Q-041](261224-dependency-report-elements-discussion.md#q-041-薄く表示した箱とコントラスト比の基準) の Context)

### 決定

- 選択と関係がないために薄く表示した箱と線は、基準の対象から外し、いまの薄さのままとします。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-25 17:21 | [Q-041](261224-dependency-report-elements-discussion.md#q-041-薄く表示した箱とコントラスト比の基準) | A | なし | 新規に決定 |

## LADR-010 以前からある問題の修正の範囲

決定者: Tetsuo Honda  
最終更新日: 2026-12-26

### 背景と課題

受入条件の確認中に、この案件の変更とは関係のない、以前からある問題が 5 つ見つかりました。

### 得られた事実

- 名前が `index` で始まるソースの要素がレポートから抜けます。struct-meta で、14 個の要素と 50 件の依存が抜けています。 ([Q-042](261224-dependency-report-elements-discussion.md#q-042-確認中に見つかった以前からの問題のうちこの案件で直すもの) の Context)
- 全体マップの要素が動いている間に操作すると、配置が完了せず、ほかのタブから戻るとマップが空白のままになります。 ([Q-042](261224-dependency-report-elements-discussion.md#q-042-確認中に見つかった以前からの問題のうちこの案件で直すもの) の Context)
- 使われていない関数が 2 つ、cplat の説明の表記の崩れが文書の 5 ページ、porter の `DOT_GRAPH_MAX_NODES` の重複した設定があります。 ([Q-042](261224-dependency-report-elements-discussion.md#q-042-確認中に見つかった以前からの問題のうちこの案件で直すもの) の Context)

### 決定

- 5 つとも、この案件で直します。
- porter の図に載せる要素の上限は、200 とします。文書の大きさと生成の時間が増えることを受け入れます。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-25 17:21 | [Q-042](261224-dependency-report-elements-discussion.md#q-042-確認中に見つかった以前からの問題のうちこの案件で直すもの) | A、B、C、D、E | なし | 新規に決定 |
| 2026-12-26 00:14 | [Q-043](261224-dependency-report-elements-discussion.md#q-043-porter-の図に載せる要素の上限) | A | なし | 200 にすることを、影響を確かめたうえで決定 |

## LADR-011 線の矢印の向き

決定者: Tetsuo Honda  
最終更新日: 2026-12-26

### 背景と課題

すべての線の矢印を、使われる側に付けていました。関数の呼び出しでは呼び出し先に付くため自然ですが、マクロ、定数、enum では、宣言の側に矢印が集まり、感覚的に逆向きに見えました。

### 得られた事実

- 対話で「矢印の方向を、宣言→利用者にしたい。関数は呼び出し元→呼び出し先になっているので定数や enum の方向が感覚的に逆向き」との指示がありました (2026-12-26)。
- 1 組の箱の間に、呼び出しとそれ以外が混ざるのは、ファイルの箱では cplat の 1,449 組のうち 77 組、porter の 883 組のうち 65 組です。 ([Q-046](261224-dependency-report-elements-discussion.md#q-046-箱の間の線の矢印の向き) の Context)

### 決定

- 呼び出しの線は、呼び出し元から呼び出し先へ向けます。使用と定義の線は、宣言 (使われる側) から使う側へ向けます。内包の線は、使う側のひし形だけにし、矢印を付けません。
- 中で関数を呼び出す中継のマクロへの線は、使う側からマクロへ向けます。
- 箱の間の線は、呼び出しとそれ以外を別の線に分け、件数も別々に出します。矢印の向きは要素の間の線と同じにし、中継のマクロの使用は、呼び出しの線に含めます。
- 変えるのは画面に描く向きだけです。使用元と使用先の一覧、影響の数、CSV と JSON は変えません。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-26 09:48 | [Q-044](261224-dependency-report-elements-discussion.md#q-044-呼び出し以外の線の矢印の向き) | A | なし | 新規に決定 |
| 2026-12-26 09:48 | [Q-045](261224-dependency-report-elements-discussion.md#q-045-関数を呼び出すマクロへの線の向き) | A | なし | 中継のマクロの扱いを追加 |
| 2026-12-26 09:48 | [Q-046](261224-dependency-report-elements-discussion.md#q-046-箱の間の線の矢印の向き) | A | なし | 箱の間の線の扱いを追加 |
