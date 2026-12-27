# 依存関係レポート

依存関係レポートは、Doxygen の XML から関数、マクロ、型などの間の依存を集め、ある要素を変えたときに影響しうる範囲と、確認する順番を示します。  
このドキュメントは、レポートの仕様の正本です。

## 目的

リファクタリングやレビューで、次の 2 つを調べるために使います。

- **影響範囲**: ある要素を変えたときに、どの要素とどのファイルに影響しうるか。
- **確認の順番**: 範囲が狭く、ほかの要素を使っていないものから確認するには、どの順に進めるか。

対象は、1 回の Doxygen の実行で生成した XML に含まれる要素です。  
Linux 用と Windows 用に分かれたソースも、両方を対象に含めます。  
両方のソースを Doxygen に読ませる方法は、[OS の条件で分かれたソースの文書化](os-conditional-sources.md) を参照してください。

このレポートは、変更の安全性を保証しません。  
関数ポインターを通る呼び出しのように、XML に現れない依存があるためです (「制限事項」を参照)。

## 用語

Table: このドキュメントで使う用語

| 用語 | 意味 |
| --- | --- |
| 要素 | 関数、マクロ、定数、変数、enum、型、型の別名の 1 個 |
| 依存 | ある要素が、ほかの要素をソースの中で参照している関係。向きは「使う側 → 使われる側」 |
| 使用先、使用元 | ある要素が使っている要素が使用先、ある要素を使っている要素が使用元 |
| 箱 | 全体マップで要素を入れる枠。ファイルの箱とグループの箱がある |
| グループ | Doxygen の `@defgroup` で定義したグループ |
| 範囲 | 要素を変えたときに影響しうる範囲。公開、app 内、モジュール内、ファイル内の 4 つ |
| 中継のマクロ | 関数が使っていて、その中身から別の関数を呼び出しているマクロ |

## 生成タイミング

レポートの生成は、doxyfw の make の処理に組み込まれています。

```text
Doxygen 実行
関数参照の正規化
dependency report 生成
merge-member-docs.py
extract-graphs.py
materialize-group-members.py
preprocess.sh
doxybook2
inject-groups.py
postprocess.sh
```

`generate-dependency-report.py` は、Doxygen の XML がある段階で実行されます。  
`materialize-group-members.py` は後に実行されるため、ソース ファイルの XML へ複製したグループのメンバーは、要素の数や依存に影響しません。  
doxybook2 がない環境でも、Doxygen の XML があればレポートを生成します。

## 出力先

出力先は、Doxygen の HTML の出力ディレクトリの下です。

Table: 実行条件ごとの出力先

| 実行条件 | 出力先 |
| --- | --- |
| `CATEGORY` なし | `pages/doxygen/dependency/` |
| `CATEGORY=calc` | `pages/doxygen/calc/dependency/` |
| `CATEGORY=calc SUBCATEGORY=internal` | `pages/doxygen/calc_internal/dependency/` |

Table: 生成するファイル

| ファイル | 用途 |
| --- | --- |
| `index.html` | ブラウザーで閲覧するレポート |
| `dependency-data.js` | `index.html` が読み込むデータ |
| `dependency-data.json` | ダウンロード用のデータ |
| `dependency-elements.csv` | 要素の一覧 |
| `dependency-edges.csv` | 依存の一覧 |
| `dependency-groups.csv` | グループの一覧 |
| `dependency-files.csv` | ファイルの一覧 |
| `cytoscape.min.js`、`webcola.min.js`、`cytoscape-cola.js` | 全体マップの表示に使うライブラリと、それぞれのライセンス (`*.LICENSE.txt`) |

`cytoscape-cola.js` には、独自の変更を加えています。  
変更の目的と上流との差分は、[同梱した JavaScript への変更の記録](../patches/README.md) を参照してください。

4 つの CSV は、`dependency-elements-utf8-bom.csv` のような名前で、BOM 付きの UTF-8 の版も生成します。

`dependency-data.js` は `window.DoxyfwDependencyData = ...;` の形です。  
`index.html` を `file://` で直接開いた場合でも、ブラウザーの `fetch()` の制限を受けずに表示できます。

## 入力データ

### 要素の種類

要素は、次の表の規則で XML から作ります。

Table: 要素の種類と XML の対応

| 種類 | データの値 | XML の情報 |
| --- | --- | --- |
| 関数 | `function` | `memberdef kind="function"`。本体の場所が見つからないものと、名前が C のキーワードのものを除く |
| マクロ | `macro` | `memberdef kind="define"` |
| 定数 | `constant` | `memberdef kind="variable"` のうち、変数自身が `const` か `constexpr` のもの |
| 変数 | `variable` | `memberdef kind="variable"` のうち、定数でないもの。定義の場所がない `extern` の宣言だけのものを除く |
| enum | `enum` | `memberdef kind="enum"`。値も含めて 1 個とする |
| 型 | `type` | `compounddef` の `kind` が `struct`、`union`、`class`、`interface` のもの |
| 型の別名 | `alias` | `memberdef kind="typedef"` のうち、本体の要素にまとめないもの |

変数自身が `const` かどうかは、型の文字列で判定します。  
`*` を含む型では最後の `*` より後ろに、含まない型では全体のどこかに `const` があれば定数です。

```c
static const int table[2];            /* 定数 */
static const char *const name;        /* 定数 */
static const char *message;           /* 変数 (指す先だけが const) */
static int (*const handlers[])(void); /* 定数 */
```

型の中のメンバーは、型の一部です。  
`static` のメンバー変数だけは、型ごとに 1 個しか存在しないため、関数の外の変数と同じく定数か変数の要素にします。

名前のない enum は、`(名前なし: 最初の値の名前 …)` の形で表示します。

### typedef の扱い

`struct`、`union`、`enum` の本体に名前を付けるだけの `typedef` は、本体の要素にまとめます。

Table: typedef の扱い

| ソースの形 | 要素 |
| --- | --- |
| `typedef struct foo { ... } foo;` | 型 `foo` |
| `typedef struct bar_tag { ... } bar;` | 型 `bar_tag`。`bar` は別の名前 |
| `typedef enum color { ... } color;` | enum `color` |
| `typedef struct { ... } anon;` | 型 `anon` |
| `typedef struct handle handle;` (本体は別のファイル) | 型 `handle`。場所は本体のファイル |
| `typedef struct opaque opaque;` (本体が XML にない) | 型 `opaque`。詳細の欄に「本体は対象範囲外」と表示する |
| `typedef void (*callback)(int value);` | 型の別名 `callback` |
| `typedef uint64_t id;`、`typedef struct foo *foo_ptr;` | 型の別名 |

### 同じ名前の要素

C のソースでは、違うファイルにある同じ名前のマクロや `static` の関数を、それぞれ別の要素にします。  
1 つのファイルに同じ種類、同じ名前の定義が 2 つある場合は、1 個にまとめ、行は先に書かれた定義の行とします。

関数の `memberdef` は、ファイルのページとグループのページに重ねて出力されることがあります。  
名前、本体のファイル、行が同じ `memberdef` は、1 個の関数とみなします。

### OS ごとに定義が分かれる要素

1 つの宣言に、違うファイルの定義が 2 つ以上ある場合は、定義ごとの要素にします。  
例えば、`account_linux.c` と `account_windows.c` に定義がある関数は、2 個の要素になります。  
同じ宣言の定義とみなす条件は、名前が同じで、`static` がなく、同じヘッダーに宣言があることです。

Doxygen は、使用元とヘッダーの宣言を片方の定義だけに結び付け、`references` には両方の本体の参照を混ぜて出力します。  
そこで、次の規則で補います。

- **使用元**: 組のどれかへの参照を、次の順で最初に当てはまる定義への依存にする。使う側と同じファイルの定義、使う側とファイル名の OS の部分 (`_linux.` か `_windows.`) が同じ定義、組のすべての定義。
- **使用先**: `references` のうち、自分の本体の行に同じ名前の参照があるものだけを採用する。
- **宣言の情報**: 宣言が属するグループ、宣言に付いたマクロ、引数と戻り値の型は、組のすべての定義に付ける。

違うファイルに分かれた同じ名前の `struct` は、Doxygen が 1 個にまとめて出力するため、1 個の要素になります。

### C++ と C#

- 関数のテンプレートとクラスのテンプレートは、それぞれ 1 個の要素とする。型引数を当てはめただけの使用は、元のテンプレートへの依存とする。
- `using` による別名は、型の別名とする。
- 名前空間は要素にしない。一覧には名前の最後の部分を表示し、詳細の欄と CSV に全体の名前を出力する。
- メソッドは関数の要素とし、詳細の欄に所属する型を表示する。

### 関数の定義の場所

ヘッダーで宣言した関数は、Doxygen の `location` がヘッダーを指すことがあります。  
この場合は、ソース ファイルの `programlisting` から定義の行を探します。

候補が複数ある場合は、`libsrc`、`include_internal`、`src`、そのほかの順に優先します。  
同じ順位では、`_linux`、`_windows`、それ以外の順、続けてファイル名と行番号の順で決めます。

`include` か `include_internal` で宣言した関数の定義が `src` でしか見つからない場合は、次の警告を出力します。  
多くは、Doxygen の `INPUT` に `libsrc` が含まれていない設定の誤りです。

```text
Warning: include function definition fallback to src: cplat_foo (src/cmd/sample/sample.c:401)
```

`programlisting` には、定義の行と呼び出しの行の区別がありません。  
そのため、関数名の直前が「型名や修飾子の並びと、任意のポインター記号」の形になっている行だけを、定義の行とみなします。

Table: 定義の行と呼び出しの行の判定例

| 行 | 判定 | 関数名の直前 |
| --- | --- | --- |
| `int cplat_foo(cplat_screen *s,` | 定義 | `int` |
| `CPLAT_EXPORT int CPLAT_API cplat_foo(` | 定義 | `CPLAT_EXPORT int CPLAT_API` |
| `(void)cplat_foo(s, POSITION_TOP,` | 呼び出し | `(void)` |
| `rc = cplat_foo(a,` | 呼び出し | `rc =` |
| `bar(baz, cplat_foo(a,` | 呼び出し | `bar(baz,` |

直前が識別子の並びでも、`if`、`return`、`case` などのキーワードを含む行は、定義とみなしません。

### グループ

要素が属するグループは、`memberdef` か `innerclass` を含む Doxygen のグループです。  
2 つ以上のグループに属する要素は、グループの id の文字順で最初のグループに入れ、`Warning: element-in-multiple-groups` で始まる警告を出力します。

## 影響しうる範囲

範囲は、要素の宣言と定義の場所から決めます。

Table: 範囲の区分

| 範囲 | データの値 | 条件 | 影響しうる相手 |
| --- | --- | --- | --- |
| 公開 | `public` | `include` のヘッダーで宣言または定義した要素 | ほかの app を含む |
| app 内 | `app` | `include_internal` のヘッダーで宣言または定義した要素、およびヘッダーに宣言がなく `static` も付いていない関数、定数、変数 | 同じ app の全体 |
| モジュール内 | `module` | `libsrc` または `src` の中のヘッダーで宣言または定義した要素 | そのヘッダーを取り込むソース |
| ファイル内 | `file` | 上のどれにも当たらない要素 | 定義したファイルだけ |

### C と C++ の判定

1. 要素を宣言または定義しているヘッダーを集める。関数、定数、変数では、同じ名前で `static` のない宣言があるヘッダーを含める。型では、`struct 名前` の形があるヘッダーを含める。
2. ヘッダーごとに、置き場所から範囲を決める。どの区分の名前にも当たらない場所のヘッダーは、app 内とする。
3. ヘッダーが 2 個以上あれば、最も広い範囲を採用する。
4. ヘッダーがなければ、`static` のない関数、定数、変数は app 内、そのほかはファイル内とする。

本体が `.c` にあっても、`typedef struct handle handle;` が `include` のヘッダーにある型は公開です。

### C# の判定

`public` と `protected` は公開、`internal` は app 内、`private` はファイル内とします。  
メソッドとメンバーは、所属する型の範囲より広くなりません。  
`src` の `public` の型は、ほかから参照されない実行ファイルのものなので、app 内とします。

## 依存関係の扱い

### 関係の種類

関係の種類は、使う側と使われる側の種類の組で決まります。  
2 つの要素の間の依存は、参照が何回あっても 1 本です。

Table: 使う側と使われる側の種類で決まる関係

| 使う側 | 関数へ | マクロ、定数、変数へ | enum、型、型の別名へ |
| --- | --- | --- | --- |
| 関数 | 呼び出し | 使用 | 使用 |
| マクロ | 呼び出し | 定義 | 定義 |
| 定数、変数 | 定義 | 定義 | 使用 |
| enum | 定義 | 定義 | 定義 |
| 型 | 定義 | 定義 | 内包 |
| 型の別名 | 定義 | 定義 | 定義 |

Table: 関係の意味

| 関係 | データの値 | 意味 |
| --- | --- | --- |
| 呼び出し | `call` | 処理の中で関数を呼び出す |
| 使用 | `use` | 処理や宣言の中で使う |
| 内包 | `contain` | メンバーの型、または基底の型にする |
| 定義 | `define` | 定義の中身がほかの要素を参照する。例えば、関数の表と、表に載せた関数 |

Doxygen は、関数の名前が現れた参照と実際の呼び出しを区別しません。  
関数のアドレスを変数に入れただけの場合も「呼び出し」になります。

### 参照を読み取る場所

依存は、XML の参照の情報と、ソースの行 (`programlisting`) に付いた参照の両方から作ります。

Table: 使う側の種類と、参照を読み取る場所

| 使う側 | XML の参照の情報 | ソースの行 |
| --- | --- | --- |
| 関数 | `references`、`type` と `param` の `ref` | 本体の行にある、型、enum、型の別名、型のメンバーへの参照 |
| マクロ | `initializer` の `ref` | 定義の行 |
| 定数、変数 | `type` と `initializer` の `ref` | 定義の行 |
| enum | なし | 本体の行 |
| 型 | メンバーの `type` と `initializer` の `ref`、`basecompoundref` | 本体の行 |
| 型の別名 | `type` の `ref` | 定義の行 |

- ソースの行が 2 つ以上の要素の定義に入る場合は、行数が最も少ない要素のものとする。
- 型のメンバーへの参照は、その型への依存とみなす。C では、名前の直前に `.` か `->` がある場合だけ採用する。Doxygen が、同じ名前の引数やローカル変数も、メンバーへの参照として出力するためである。
- enum の値への参照は、enum への依存とみなす。
- 自分自身への参照と、型からその型のメソッドへの参照は、依存にしない。

### 誤った参照の補正

Doxygen は、同じ名前の要素が複数の `.c` にあると、参照をすべて 1 つのファイルの要素に向けます。  
`.c` の中だけで定義された要素が別のファイルから参照されている場合は、次の順に補正します。

1. 参照元のファイルに、同じ種類で同じ名前の要素が 1 個だけあれば、その要素への依存に付け替える。
2. なければ依存から除く。

次の参照は正しいため、補正しません。

- 参照元のファイルに `struct 名前` の形がある型と enum、およびメンバーや引数の型にあるもの
- 参照元のファイルが、`#include` で定義のあるファイルを取り込んでいる場合
- C# のファイルの参照

結果は、`Info: cross-file-reference remapped` または `Info: cross-file-reference removed` で始まる行に、件数を付けて出力します。

`static` の関数を指す `references` と `referencedby` は、レポートの生成より前に `normalize-function-references.py` が XML の段階で補正します。  
こちらは、補正に成功すると `Info: static-cross-file-reference remapped` などの行を、候補を 1 つに決められないと `Warning: static-cross-file-reference` などで始まる警告を出力します。

### マクロを隠したときの補い

マクロを表示しているときは、ソースのとおり、マクロを通る線を引きます。  
種類のボタンでマクロを隠したときは、途中が途切れないように、マクロの先にある要素への直接の線で補います。

```text
#define CPLAT_ABORT(message) cplat_abort_at(CPLAT_ABORT_KIND_REQUESTED, ...)

マクロを表示:  hmac_sha256 --使用--> CPLAT_ABORT --呼び出し--> cplat_abort_at
マクロを隠す:  hmac_sha256 --呼び出し--> cplat_abort_at
```

- 多段のマクロも、最後までたどる。
- 同じ 2 つの要素の間に、マクロを通らない依存があれば、補う線は引かない。
- 範囲のボタンで一部のマクロだけが隠れた場合は補わない。
- マクロ同士が循環している経路は補わず、`Warning: macro-reference-cycle detected` で始まる警告を出力する。

## 深さ、level、影響の数

### 深さと level

依存の深さ (`depth`) は、対象範囲のすべての要素とすべての関係を使って計算します。  
画面で隠している種類があっても、値は変わりません。

- 何も使っていない要素の深さは 0 とする。
- ほかの要素を使う要素の深さは、使用先の深さの最大に 1 を加えた値とする。
- 循環に含まれる要素の組は、1 個の要素とみなして計算し、組の全員に同じ深さを付ける。

level は、確認する順番の目安です。  
範囲が狭く、使っている要素の少ないものほど小さくなります。

```text
循環に含まれない要素:  level = 範囲の基準 + 深さ (999 を超える場合は 999)
循環に含まれる要素:    level = 9000 + 循環に含まれる要素の数

範囲の基準:  ファイル内 0、モジュール内 1000、app 内 2000、公開 3000
```

循環を除くと、同じ範囲の要素では、使用先の level が必ず使用元より小さくなります。

### 影響の数

Table: 影響の数の計算

| 項目 | データの名前 | 計算 |
| --- | --- | --- |
| 使用先 | `dependencyCount` | 直接使っている要素の数 |
| 使用元 | `userCount` | 直接使われている要素の数 |
| 間接使用元 | `transitiveUserCount` | 使用元を順にたどって到達する要素の数。自分自身を除く |
| 影響ファイル | `affectedFileCount` | 間接使用元に含まれる要素のファイルの数 |

ほかの app からの使用は含まれないため、公開の要素では、実際より少ない値になりえます。

### 計算の例

```c
/* include/demo/api.h */
#define DEMO_MAX 10
typedef struct demo_handle demo_handle;
int demo_open(demo_handle **handle);

/* include_internal/demo/internal.h */
struct demo_handle { int values[DEMO_MAX]; };
int demo_internal_reset(demo_handle *handle);

/* libsrc/demo/open.c */
static int clamp(int value) { return (value > DEMO_MAX) ? DEMO_MAX : value; }
int demo_internal_reset(demo_handle *handle) { handle->values[0] = clamp(0); return 0; }
int demo_open(demo_handle **handle) { return demo_internal_reset(*handle); }
```

Table: 例の要素の値

| 要素 | 範囲 | 使用先 | 深さ | level | 使用元 | 間接使用元 | 影響ファイル |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `clamp` | ファイル内 | `DEMO_MAX` | 1 | 1 | 1 | 2 | 1 |
| `demo_internal_reset` | app 内 | `demo_handle`、`clamp` | 2 | 2002 | 1 | 1 | 1 |
| `DEMO_MAX` | 公開 | なし | 0 | 3000 | 2 | 4 | 2 |
| `demo_handle` | 公開 | `DEMO_MAX` | 1 | 3001 | 2 | 2 | 1 |
| `demo_open` | 公開 | `demo_handle`、`demo_internal_reset` | 3 | 3003 | 0 | 0 | 0 |

## 呼び出しの分類

関数には、呼び出し先の場所で決まる分類 (`callClass`) を付けます。  
マクロを隠したときの、関数の間の呼び出しだけから決めます。  
level の計算には使いません。

Table: 呼び出しの分類

| 分類 | 条件 |
| --- | --- |
| `leaf-static` | `static` の関数で、対象範囲の関数を呼び出さない |
| `include-static-leaf` | `include` の `static` の関数で、対象範囲の関数を呼び出さない |
| `include-internal-static-leaf` | `include_internal` の `static` の関数で、対象範囲の関数を呼び出さない |
| `leaf-global` | `static` のない関数で、対象範囲の関数を呼び出さない |
| `file-local` | 同じファイルの関数だけを呼び出す |
| `libsrc-file-caller` | `libsrc` の中で別のファイルの関数を呼び出す、または `src` から `include` か `include_internal` の関数を呼び出す |
| `src-file-caller` | `src` の中で別のファイルの関数を呼び出す |
| `other-to-libsrc-caller` | `libsrc` 以外から `libsrc` の関数を呼び出す |
| `cross-area-caller` | 上のどれにも当たらない、置き場所をまたぐ呼び出し |
| `cycle` | 互いに呼び出し合う関数の組に含まれる |

2 種類以上の呼び出しがある関数には、表で下にあるものを採用します。  
採用した呼び出しの種類は、`callKind` に出力します。  
この判定では、`include` と `include_internal` を `libsrc` と同じ場所とみなします。

置き場所 (`area`) は、パスに含まれる名前で決めます。  
`libsrc`、`src`、`include_internal`、`include` の順に調べ、どれも含まなければ `other` です。

レポートの生成時に、次の 2 つの警告を出力することがあります。

- `Warning: reverse-boundary-caller detected`: `libsrc` から `src` の関数を呼び出している。想定していない向きの呼び出しで、分類は `cross-area-caller` になる。
- `Warning: phantom-shadows-internal`: 本体のない関数と、対象範囲の関数の名前が同じ。不要な `extern` の宣言の誤りなどで、対象範囲の関数が範囲外の関数とみなされている可能性がある。

## 循環依存

互いに使い合っている 2 個以上の要素の組を、循環グループとします。  
すべての種類の要素と、すべての関係を使って調べます。  
自分自身だけを呼び出す関数は、循環としません。

呼び出しの分類の `cycle` は、関数の呼び出しだけの循環を示します。  
関数の表と関数を通る循環では、level が 9000 台でも、分類は `cycle` になりません。

## HTML レポート

`index.html` は、手元でも GitHub Pages でも動作する静的な HTML です。  
外部の CDN には依存しません。

画面の上部には、要素、依存、ファイル、グループ、循環グループの数を表示します。  
要素と依存は「表示中 / 全体」の形です。

### 種類と範囲のボタン

タブの上のボタンで、表示する要素の種類と範囲を選びます。  
選択は、4 つのタブに共通です。

- ボタンを押すたびに、表示と非表示が切り替わる。種類と範囲の両方のボタンが押されている要素を表示する。
- ボタンの数字は、レポート全体の要素の数である。0 個のボタンは押せない。
- 初めて開いたときは、種類は関数だけ、範囲は 4 つすべてを表示する。

### 要素一覧

要素を 1 行に 1 個ずつ表示します。  
列は、level、種類、範囲、名前、ファイル、領域、static、呼び出しの分類、使用先、使用元、間接使用元、影響ファイルです。

- 列見出しを押すと並べ替える。もう一度押すと、昇順と降順が切り替わる。同じ値の行は、level、ファイル、名前の順に並ぶ。
- 検索欄では、名前、別の名前、ファイル名を検索する。
- level、呼び出しの分類、static、領域、ファイルで絞り込める。

選択した要素が表に現れない場合は、表の上に「現在の表示条件では、選択中の行は非表示です。」と表示します。  
横の「クリア」を押すと、絞り込みを解除し、その要素の種類と範囲のボタンを押した状態にします。

### ファイル一覧とグループ一覧

`ファイル一覧` には、表示中の要素があるファイルを表示します。  
`グループ一覧` には、表示中の要素が自分か子孫にあるグループを表示します。  
どちらの数も、表示中の要素だけを数えます。  
グループの要素の数には、子のグループの要素を含みません。

### 全体マップ

全体マップは、要素をファイルかグループの箱に入れて、依存を線で示します。  
箱の間の線は、中の要素の間の依存をまとめたもので、数字は件数です。  
同じ向きの 2 つの箱の間に、呼び出しとそれ以外の依存の両方がある場合は、2 本の線に分け、件数も別々に表示します。  
中継のマクロの使用は、呼び出しの線に含めます。

マップの上の「分け方」で、箱をファイルとグループで切り替えます。  
グループで分けたとき、グループに属さない要素はファイルの箱に入ります。  
グループの親子は、矢印のない太い一点鎖線で示します。

Table: 全体マップの操作

| 操作 | 結果 |
| --- | --- |
| 箱を選択 | 箱の中の表示中の要素を表示する |
| 要素を選択 | その要素、同じ循環の要素、使用元、使用先と、その間の線を表示する |
| 箱の間の線を選択 | 詳細の欄に、関係の種類ごとの件数と、要素の組の一覧を表示する。2 本に分けた線は、どちらを押しても両方を選択する |
| 背景を選択 | 選択を解除する |
| 背景を右クリック | 使用元と使用先を表示する段数 (非表示、1 つ先、すべて)、PNG と SVG の保存、表示範囲、レイアウトのメニューを開く |
| 箱を右クリック | その箱を隠す。右下のボタンで、隠した箱をすべて再表示する |
| 中ボタンのクリック | 表示範囲にフィットする |
| ホイールを回す | カーソルの位置を中心に、拡大、縮小する。ボタンを押している間は動かない |

選択と関係がない箱と線は、薄い色で表示します。  
選択中の要素と箱は、種類や範囲のボタンの条件に合わなくても表示します。  
このとき、マップの上に「選択中の要素は、表示条件に合いません。」と表示します。

種類か範囲のボタンを押すと、いまの位置から配置を計算し直します。  
分け方を切り替えたときと「初期化」では、計算中はマップを隠し、結果を表示します。

表示する要素が 300 個を超える場合は、要素の配置を計算せず、箱ごとに格子状に並べます。  
このとき、表示中の箱も、マップの縦横の比に合わせて、重ならないように並べ直します。  
箱は大きいものから順に、左上から並びます。  
要素を入れた箱の名前は、全体を画面に収めても読み取れるように、大きく表示します。

選択を解除するか、300 個以下の要素を選ぶと、箱は並べ直す前の位置へ戻ります。  
並べ直した状態の動作は次のとおりです。

- 続けて別の要素を選び、表示する要素が再び 300 個を超える場合は、もう一度並べ直す。
- 「レイアウト再実行」と、種類、範囲のボタンでは、表示する要素が 300 個を超えていれば、もう一度並べ直す。300 個以下になれば、元の位置へ戻してから配置を計算する。
- 箱を動かしても、戻る位置は変わらない。
- マップの表示位置と拡大率は変わらない。全体を見るには、「表示範囲にフィット」を押す。

### 全体マップの画像の保存

全体マップの背景を右クリックすると、マップを PNG か SVG で保存できます。  
どちらも画面と同じ見た目になり、選択、薄い表示、隠した箱、テーマの色も画面のとおりです。

Table: 画像の形式の使い分け

| 形式 | 向いている用途 |
| --- | --- |
| PNG | 開く環境によらず、同じ見た目で見せる |
| SVG | 拡大や印刷をする。大きなマップを資料に貼る。画像の中の文字を検索、コピーする |

SVG は、拡大しても線と文字がぼやけません。大きなマップでは、ファイルも PNG より小さくなります。

Table: 保存する範囲

| メニューの項目 | 範囲と倍率 | ファイル名の末尾 |
| --- | --- | --- |
| マップ全体 | 画面の外も含むマップ全体を、倍率 1 で保存する | `-full` |
| 表示範囲 | 画面に見えている範囲を、画面の倍率で保存する | `-viewport` |

ファイル名は `dependency-map-<対象の名前>-full.svg` の形です。  
表示範囲の SVG には、範囲の外にある要素は含まれません。

SVG の文字の形は、開いた環境にあるフォントで決まります。  
保存した環境と違うフォントで開くと、文字の幅と形が変わります。図形と線は変わりません。

### 要素と線の見た目

Table: 種類ごとの形と色

| 種類 | 形 | 色 |
| --- | --- | --- |
| 関数 | 円 | 呼び出しの分類で変わる。緑は関数を呼び出さない、青は同じファイルだけ、黄は別のファイル |
| マクロ | 六角形 | 青緑 |
| 定数 | 四角形 | 灰 |
| 変数 | 角の丸い四角形 | 灰 |
| enum | 八角形 | 桃 |
| 型 | 樽形 | 紫 |
| 型の別名 | 平行四辺形 | 紫 |

循環に含まれる要素は、種類によらず赤系の色です。

Table: 枠線、線、印の見た目

| 対象 | 見た目 |
| --- | --- |
| 範囲 | 要素の枠線の太さ。ファイル内 1 px、モジュール内 2 px、app 内 3 px、公開 5 px |
| 選択中の要素と箱 | 枠の外側の輪郭線 |
| 中継のマクロ | 名前の前に `⇢` を付ける |

依存の線の矢印は、呼び出しでは呼び出し先へ、それ以外では、宣言から使う側へ向きます。

Table: 依存の線の形と矢印の向き

| 線 | 形 | 矢印 |
| --- | --- | --- |
| 呼び出し | 実線 | 呼び出し元から、呼び出し先へ |
| 使用 | 破線 | 使われる側から、使う側へ |
| 中継のマクロの使用 | 破線 | 使う側から、マクロへ |
| 内包 | 実線 | 付けない。使う側にひし形を付ける |
| 定義 | 点線 | 使われる側から、使う側へ |
| 箱の間の、呼び出しと中継のマクロの使用 | 実線と件数 | 使う側の箱から、使われる側の箱へ |
| 箱の間の、そのほかの依存 | 破線と件数 | 使われる側の箱から、使う側の箱へ |

中継のマクロは、中で関数を呼び出すマクロです。  
使う側、マクロ、呼び出し先の順に、呼び出しの流れを矢印に沿ってたどれるように、矢印をマクロの側に付けます。

循環に、種類の違う線が含まれる場合は、矢印をたどっても一周しないことがあります。  
循環に含まれる要素は、赤系の色と、詳細の欄の「循環グループ」で確かめてください。

矢印の向きは、マップの線と、箱の間の線を選択したときの詳細の欄だけに使います。  
「使用元」と「使用先」の一覧は、線の種類によらず、同じ決まりで表示します。CSV と JSON の `from` は使う側、`to` は使われる側です。

マップの上の「凡例」を押すと、見た目の一覧を表示します。  
凡例は、見出しをドラッグして動かし、「折りたたむ」で中身を閉じられます。  
保存する画像には含まれません。

### 詳細の欄

要素を選択すると、種類、範囲と宣言のファイル、level、深さ、影響の数、場所、リンクと、使用先、使用元の一覧を表示します。

- 使用先と使用元は、関係の種類ごとに分け、表示中の要素だけを並べる。隠している要素があれば、「ほかに、非表示の要素が 7 個 (マクロ 5、型 2)」の形で件数を示す。
- enum では、値と式、値ごとの使用元を表示する。
- 中継のマクロでは、このマクロを通って呼び出している関数と、呼び出される関数を表示する。
- 関数では、対象範囲外の呼び出し先の名前も表示する。
- 循環に含まれる要素では、同じ循環の要素を表示する。

箱の間の線を選択すると、要素の組を、マップの矢印と同じ向きで `calc_handler -> calcbase_add` のように表示します。  
内包は、使う側にひし形を付けて `struct の名前 ◆- メンバーの型の名前` のように表示します。

値ごとの使用元、中継、循環グループの一覧は、ボタンの状態によらず、すべて表示します。  
一覧の要素、ファイル、グループを押すと、選択が移ります。

リンクは、Doxygen のページと、ソースのページです。  
ソースのページは Git の blob ページを優先し、URL を決められない場合は Doxygen のソースのページにします。  
blob ページの URL には、ファイルの最終コミットの SHA を使います。  
`.vscode/git_link.yaml` に `gitLinkHostProvider` がある場合は、そのホストの読み替えに従います。  
Doxybook2 から発行したページがある場合は、Page のリンクも表示します。

「コピー」を押すと、詳細の内容を Markdown でコピーし、末尾に同じ表示を開く URL を付けます。

### URL と保存する設定

選択と表示条件は、URL のハッシュに入ります。  
URL を渡すと、同じ表示を共有できます。

```text
#tab=elements&box=file&kinds=function,macro&scopes=public,app&el=abort_8h_1ga...
```

Table: URL のハッシュの項目

| 項目 | 値 |
| --- | --- |
| `tab` | `elements`、`files`、`groups`、`overview` |
| `box` | `file`、`group` |
| `kinds` | 表示する種類のデータの値をカンマで並べたもの |
| `scopes` | 表示する範囲のデータの値をカンマで並べたもの |
| `el`、`file`、`group`、`edge` | 選択中の要素の id、ファイル パス、グループの id、2 つの箱を `~` で並べたもの。どれか 1 つ |

Table: ブラウザーの localStorage に保存する設定

| キー | 内容 |
| --- | --- |
| `doxyfw-dependency-theme` | テーマ |
| `doxyfw-dependency-page-variant` | Page のリンクで開くページの種別 |
| `doxyfw-dependency-kinds` | 表示する種類 |
| `doxyfw-dependency-scopes` | 表示する範囲 |
| `doxyfw-dependency-box` | 分け方 |

保存した設定は、同じサイトのすべての依存関係レポートで共通に使います。  
URL に表示条件があれば、保存した設定より優先します。  
URL の条件は、ボタンを押すまで保存しません。  
検索欄、絞り込み、並べ替え、凡例の位置、使用元と使用先の段数は保存しません。

## CSV の列

CSV は、画面のボタンの状態によらず、すべての要素を出力します。  
真偽の値は `true` と `false`、値がない項目は空です。  
2 個以上の値はセミコロンで区切り、種類ごとなどの数は JSON の文字列で表します。

Table: dependency-elements.csv の列

| 列 | 意味 |
| --- | --- |
| `kind`、`typeKind` | 種類と、型では `struct`、`union`、`class`、`interface` の別 |
| `name`、`qualifiedName`、`otherNames` | 名前、名前空間などを含む名前、まとめた typedef の別の名前 |
| `scope` | 範囲 |
| `level`、`depth` | level と深さ |
| `cycleId`、`cycleSize` | 循環グループの id と、含まれる要素の数 |
| `isStatic`、`isMacroRelay` | `static` が付いているか、中継のマクロか |
| `area`、`file`、`line` | 定義の置き場所、ファイル、行 |
| `declaredIn` | 宣言があるヘッダー |
| `groupId`、`groupTitle` | グループの id と題名 |
| `dependencyCount`、`userCount`、`transitiveUserCount`、`affectedFileCount` | 影響の数 |
| `callClass`、`callKind` | 関数だけ。呼び出しの分類と、採用した呼び出しの種類 |
| `calleeCount`、`callerCount`、`crossFileCalleeCount` | 関数だけ。マクロを通るものと自分自身への呼び出しを含む、呼び出し先と呼び出し元の関数の数、別のファイルの呼び出し先の数 |
| `id` | Doxygen の id |
| `htmlUrl`、`sourceUrl`、`gitUrl` | Doxygen のページ、Doxygen のソースのページ、Git の blob ページ |
| `brief` | 概要の説明 |

Table: dependency-edges.csv の列

| 列 | 意味 |
| --- | --- |
| `fromKind`、`fromName`、`fromFile` | 使う側の種類、名前、ファイル |
| `toKind`、`toName`、`toFile` | 使われる側の種類、名前、ファイル |
| `relation` | 関係の種類 |
| `viaMacro` | マクロを隠したときに補う線だけ。通るマクロの名前 |
| `callKind` | 関数から関数への依存だけ。`same-file`、`libsrc-file-caller` など |
| `fromId`、`toId` | Doxygen の id |

`viaMacro` が空の行は、ソースに書かれた依存です。  
関数の間の呼び出しを、マクロを通るものも含めて集計するときは、`fromKind` と `toKind` が `function` の行をすべて使います。

Table: dependency-groups.csv の列

| 列 | 意味 |
| --- | --- |
| `name`、`title` | `@defgroup` の名前と題名 |
| `parentId`、`parentTitle` | 親のグループの id と題名 |
| `elementCount`、`kinds`、`scopes` | 直接属する要素の数と、種類ごと、範囲ごとの数 |
| `fileCount` | 要素の定義があるファイルの数 |
| `id`、`htmlUrl`、`brief` | Doxygen の id、ページ、概要の説明 |

Table: dependency-files.csv の列

| 列 | 意味 |
| --- | --- |
| `path`、`area` | ファイル パスと置き場所 |
| `elementCount`、`kinds`、`scopes` | 要素の数と、種類ごと、範囲ごとの数 |
| `staticCount` | `static` の要素の数 |
| `dependencyCount` | ファイル内の要素からの依存の数の合計 |
| `levels`、`callClasses` | level ごとの要素の数と、呼び出しの分類ごとの関数の数 |
| `brief`、`htmlUrl`、`sourceUrl`、`gitUrl` | 概要の説明とリンク |

## データ形式

Table: dependency-data.js のルート オブジェクトの項目

| 項目 | 内容 |
| --- | --- |
| `meta` | 生成時刻、対象、入力の XML、出力先と、形式の版 `formatVersion` |
| `summary` | 要素、依存、ファイル、グループ、循環の数と、種類ごと、範囲ごとの要素の数 |
| `elements` | `dependency-elements.csv` の列と同じ項目。enum の `enumValues`、関数の `externalCallees`、メソッドなどの `ownerType`、本体が XML にない型の `bodyMissing` を加える |
| `edges` | ソースに書かれた依存。`from`、`to`、`relation`、`callKind` |
| `macroEdges` | マクロを隠したときに補う線。`edges` の項目と、通るマクロの id の配列 `via` |
| `files` | `dependency-files.csv` の列と同じ項目 |
| `groups` | `dependency-groups.csv` の列と同じ項目と、親の id の配列 `parents` |
| `cycles` | 循環グループ。`id`、`size`、`elements` |
| `pageUrlTemplate`、`pageLanguages` | Page のリンクの URL のひな形と、選択できる言語 |
| `livedocsPageUrlTemplate` | Page のリンクの基底 URL。動的発行の配信時にだけ付く |

`enumValues` の各項目は、`name`、`initializer`、`users` (使用元の要素の id の配列) です。  
箱の間の線は、表示条件で変わるため、データに含めず、画面で集計します。

## 利用手順

通常の Doxygen の生成を実行すると、レポートも同時に生成されます。

```bash
cd framework/doxyfw
CATEGORY=calc SUBCATEGORY=internal make
```

生成した後、次の HTML をブラウザーで開きます。

```text
pages/doxygen/calc_internal/dependency/index.html
```

操作の時間は、`bin_test/report_speed_probe.js` で測れます。

```bash
node framework/doxyfw/bin_test/report_speed_probe.js pages/doxygen/cplat_internal/dependency/index.html
```

## 制限事項

次の依存は、XML に情報がないため表示しません。

Table: 表示しない依存

| 内容 | 影響 |
| --- | --- |
| 関数ポインターを通る呼び出しの相手 | 呼び出し先が分からない。関数の表への登録は「定義」の線で分かる |
| OS 以外の条件で Doxygen が読み飛ばしたソース | `#if defined(COMPILER_GCC)` と `#elif defined(COMPILER_MSVC)` に分かれた箇所では、先に書いた側だけを表示する |
| 同じファイルに 2 つある同じ名前の `static` の関数のうち、後に書いた本体 | 後に書いた本体だけにある依存が表示されない |
| ほかの app や標準ライブラリの要素 | 関数だけ、詳細の欄に「呼び出し先 (外部)」として名前を表示する |
| C# の enum の値ごとの使用元 | enum への依存は分かるが、どの値を使ったかは分からない |
| 関数の中で定義した型と、関数の中の `static` の変数 | 要素にならない |
| 名前のない `struct` の配列など、XML に現れない変数 | 変数が要素にならない |
| 名前が同じで中身の違う `struct` が複数の `.c` にある場合 | Doxygen が 1 個にまとめるため、1 個の型になる |
| 同じ名前で `static` のない関数が、別々のコマンドにある場合 | Doxygen が参照を片方の定義に向けるため、もう片方の使用元が表示されない |

level と影響の数は、確認の順番と範囲を考えるための目安です。  
実際に変更するときは、テストの結果、公開 API かどうか、ほかの app からの使用も確かめてください。
