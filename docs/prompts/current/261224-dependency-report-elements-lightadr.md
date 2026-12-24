<!--
生成元: agree-before-implement スキル
文書種別: 簡易 ADR (lightadr)
最終更新日時: 2026-12-24 19:20:26 JST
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
| [LADR-002](#ladr-002-加える要素の種類) | 加える要素の種類 | 2026-12-24 | [Q-004](261224-dependency-report-elements-discussion.md#q-004-定数に含めるもの)、[Q-005](261224-dependency-report-elements-discussion.md#q-005-enum-の値の扱い)、[Q-006](261224-dependency-report-elements-discussion.md#q-006-typedef-の扱い)、[Q-007](261224-dependency-report-elements-discussion.md#q-007-struct-に含める型の範囲)、[Q-010](261224-dependency-report-elements-discussion.md#q-010-再-defineの意味) |
| [LADR-003](#ladr-003-関係の種類と表示) | 関係の種類と表示 | 2026-12-24 | [Q-008](261224-dependency-report-elements-discussion.md#q-008-関係の種類の見分け)、[Q-009](261224-dependency-report-elements-discussion.md#q-009-マクロを経由する呼び出しの表示)、[Q-011](261224-dependency-report-elements-discussion.md#q-011-関数の本体での型の使用) |
| [LADR-004](#ladr-004-種類の選択と一覧) | 種類の選択と一覧 | 2026-12-24 | [Q-012](261224-dependency-report-elements-discussion.md#q-012-種類の表示を選ぶ場所)、[Q-013](261224-dependency-report-elements-discussion.md#q-013-最初に表示する種類)、[Q-014](261224-dependency-report-elements-discussion.md#q-014-一覧の画面の構成)、[Q-015](261224-dependency-report-elements-discussion.md#q-015-グループの一覧の追加) |
| [LADR-005](#ladr-005-csv-の出力) | CSV の出力 | 2026-12-24 | [Q-017](261224-dependency-report-elements-discussion.md#q-017-csv-と-json-の出力) |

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
最終更新日: 2026-12-24

### 背景と課題

ファイルとグループの子に、関数以外の要素を加えます。

### 得られた事実

- struct と enum の多くは `typedef struct foo { ... } foo;` の形で定義され、Doxygen は本体と `typedef` を別々に出力します。
- 同じ名前のマクロを、複数の `.c` で定義している例が、cplat に 3 つ、porter に 4 つあります。

### 決定

- 加える種類は、マクロ、定数 (`const` 付きの変数)、変数 (`const` なしの変数)、enum、型 (struct、union、class、interface)、型の別名です。
- enum は 1 個の要素とし、値は詳細の欄に出します。
- struct、union、enum の `typedef` は本体にまとめ、ほかの `typedef` は「型の別名」とします。
- 型の種類の画面の名前は「型 (struct など)」とし、struct か union かなどは詳細の欄に出します。
- 「再 define」は、別の名前を付け直すマクロを指します。同じ名前で範囲の違うマクロは、ファイルの違う別々の要素とし、名前だけでまとめません。

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-004](261224-dependency-report-elements-discussion.md#q-004-定数に含めるもの) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-005](261224-dependency-report-elements-discussion.md#q-005-enum-の値の扱い) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-006](261224-dependency-report-elements-discussion.md#q-006-typedef-の扱い) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-007](261224-dependency-report-elements-discussion.md#q-007-struct-に含める型の範囲) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-010](261224-dependency-report-elements-discussion.md#q-010-再-defineの意味) | A | 各ファイルの define など、スコープが違う同名の define は同時に存在しうる。 | 新規に決定 |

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

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-008](261224-dependency-report-elements-discussion.md#q-008-関係の種類の見分け) | A | 表現が多くなるので、「凡例」ボタンを押したら、別ウインドウに凡例を表示できると良い。ページ内のドラッグ可能なエキスパンド部品のオーバーレイでもよい。 | 新規に決定 |
| 2026-12-24 19:18 | [Q-009](261224-dependency-report-elements-discussion.md#q-009-マクロを経由する呼び出しの表示) | A | 中継箇所は表示しているときはわかるとよい。 | 新規に決定 |
| 2026-12-24 19:18 | [Q-011](261224-dependency-report-elements-discussion.md#q-011-関数の本体での型の使用) | A | なし | 新規に決定 |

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

### 経緯

| 日時 (JST) | 源泉 | ユーザーの選択 | ユーザーのコメント | 決定への反映 |
| --- | --- | --- | --- | --- |
| 2026-12-24 19:18 | [Q-012](261224-dependency-report-elements-discussion.md#q-012-種類の表示を選ぶ場所) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-013](261224-dependency-report-elements-discussion.md#q-013-最初に表示する種類) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-014](261224-dependency-report-elements-discussion.md#q-014-一覧の画面の構成) | A | なし | 新規に決定 |
| 2026-12-24 19:18 | [Q-015](261224-dependency-report-elements-discussion.md#q-015-グループの一覧の追加) | A | なし | 新規に決定 |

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
