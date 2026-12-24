# OS の条件で分かれたソースの文書化

## Linux 用と Windows 用の中身を 1 つの文書に出す

doxyfw は、`PLATFORM_LINUX` と `PLATFORM_WINDOWS` の条件で分かれたソースを両方とも Doxygen に読ませ、2 つの OS の内容を 1 つの文書に出します。  
どちらの OS で文書を生成しても、結果は同じです。

次の 2 つを組み合わせて実現します。

- **`INCLUDE_PATH`**: OS のマクロを定義するヘッダーを Doxygen に読ませ、2 つのマクロが両方とも定義された状態にします。設定は app ごとに書きます。
- **入力の変換**: `bin_internal/input-filter.py` が、OS だけを調べる条件の指令を取り除き、2 つの OS の中身を Doxygen に渡します。app での設定は不要です。

片方だけでは、文書に出ない中身が残ります。  
2 つのマクロを定義するだけでは、`#if` と `#elif` に OS を分けた箇所で、先に書いた側だけが読まれます。  
入力の変換だけでは、次のように OS 以外の条件が混ざる組が変換されず、`PLATFORM_LINUX` が定義されていないため、ファイルの中身が出ません。

```c
#if defined(PLATFORM_LINUX)
/* ファイルの全体 */
#elif defined(PLATFORM_WINDOWS) && defined(COMPILER_MSVC)
    #pragma warning(disable : 4206)
#endif
```

この文書では、対応する `#if` から `#endif` までの、`#if`、`#elif`、`#else`、`#endif` の並びを「条件の組」と呼びます。

## INCLUDE_PATH の設定

Doxygen は `app/<name>/prod` で動くため、`INCLUDE_PATH` には `prod` からの相対パスを書きます。  
設定は、app の `Doxyfile.part*` と、OS のマクロを定義する app の設定の断片に分けます。

Table: `INCLUDE_PATH` を書く場所

| 対象 | 書く場所 | 内容 |
| --- | --- | --- |
| 自分の app のヘッダー | `prod/Doxyfile.part.public` | `include` |
| 自分の app のヘッダー | `prod/Doxyfile.part.internal`、または分けない場合の `prod/Doxyfile.part` | `include` と `include_internal` のうち、存在するディレクトリ |
| OS のマクロを定義するヘッダー | 断片。マクロを使う app が `@INCLUDE` で取り込む | `INCLUDE_PATH += <prod からの相対パス>` |

断片は `INCLUDE_PATH` に追加するため、自分の app の `INCLUDE_PATH` の後で取り込みます。

```text
INCLUDE_PATH           = include include_internal
@INCLUDE               = ../../<lib>/prod/Doxyfile.<lib>
```

このワークスペースでは、cplat の `cplat/base/platform.h` が OS のマクロを定義し、断片 `app/cplat/prod/Doxyfile.cplat` を提供します。  
`platform.h` は、共通の `Doxyfile` が定義する `DOXYGEN` マクロを調べ、文書を生成するときだけ 2 つのマクロを両方とも定義します。

存在しないディレクトリは書かないでください。  
Doxygen が `include path '...' does not exist` の警告を出します。  
ヘッダーのディレクトリの構成は app ごとに異なるため、共通の `framework/doxyfw/Doxyfile` には `INCLUDE_PATH` を設定していません。

> [!IMPORTANT]
> `INCLUDE_PATH` で参照するほかの app のヘッダーは、`make doxy` の再生成の判定に含まれません。  
> OS のマクロの定義を変えた場合は、マクロを使う app で `make clean` の後に `make doxy` を実行してください。

## 変換する条件

変換の対象は、拡張子が `.c`、`.h`、`.cc`、`.cpp`、`.cxx`、`.hpp`、`.hh`、`.hxx` のファイルです。

変換するのは、組の `#if` と `#elif` の条件がすべて、OS のマクロだけを調べている組です。  
次の書き方を、OS のマクロだけを調べる条件とします。

- `defined(PLATFORM_LINUX)` と `defined PLATFORM_LINUX` (`PLATFORM_WINDOWS` も同じ)
- `#ifdef`、`#ifndef`、`#elifdef`、`#elifndef` と、OS のマクロ
- 上の条件を、`!`、`&&`、`||`、括弧で組み合わせたもの

ほかの条件が 1 つでも混ざる組は変換せず、Doxygen がマクロの定義に従って分岐を選びます。  
`_WIN32` や `__linux__` のような、コンパイラが定義するマクロを調べる条件も対象に含めません。  
変換しない組の中に入れ子になった組は、それぞれの条件で判定します。

## 文書に出る分岐

文書に出るのは、Linux で選ばれる分岐と、Windows で選ばれる分岐です。  
条件は、C のプリプロセッサと同じく上から順に調べ、最初に当てはまる分岐を選びます。  
否定の条件、`#else`、入れ子の組も、この規則で決まります。

Table: 条件の組と、Doxygen に渡す中身

| 条件の組 | Linux で選ばれる分岐 | Windows で選ばれる分岐 | 渡す中身 |
| --- | --- | --- | --- |
| `#if defined(PLATFORM_LINUX)` / `#elif defined(PLATFORM_WINDOWS)` | 1 番目 | 2 番目 | 両方 |
| `#if defined(PLATFORM_WINDOWS)` / `#else` | 2 番目 | 1 番目 | 両方 |
| `#if !defined(PLATFORM_WINDOWS)` / `#else` | 1 番目 | 2 番目 | 両方 |
| `#ifdef PLATFORM_WINDOWS` | なし | 1 番目 | 1 番目 |
| `#if defined(PLATFORM_LINUX)` / `#elif defined(PLATFORM_WINDOWS)` / `#else` | 1 番目 | 2 番目 | 1 番目と 2 番目。`#else` の中身は渡さない |
| `#if defined(PLATFORM_LINUX) \|\| defined(PLATFORM_WINDOWS)` / `#else` | 1 番目 | 1 番目 | 1 番目。`#else` の中身は渡さない |
| `#if defined(PLATFORM_LINUX)` の中の `#if defined(PLATFORM_WINDOWS)` / `#else` | 2 番目 | (外側で選ばれない) | 2 番目 |
| `#if defined(PLATFORM_LINUX)` / `#elif defined(PLATFORM_WINDOWS) && defined(COMPILER_MSVC)` | - | - | 変えない |
| `#ifdef DOXYGEN` / `#elif defined(PLATFORM_LINUX)` / `#elif defined(PLATFORM_WINDOWS)` | - | - | 変えない |

両方の OS を調べた後の `#else` には、`return EXAMPLE_ERR_UNSUPPORTED;` のような、対応していない OS 向けの処理を書きます。  
どちらの OS の中身でもないため、文書に出しません。

## 行番号を保つ変換

指令の行と、渡さない分岐の中身の行は、行を消さずに空行へ置き換えます。  
Doxygen が記録する行番号と元のソースの行番号が一致し、文書からソースへのリンクがずれません。

```text
元のソース                                 Doxygen に渡す内容
10  #if defined(PLATFORM_LINUX)            10
11  static int open_stream(void);          11  static int open_stream(void);
12  #elif defined(PLATFORM_WINDOWS)        12
13  static int open_handle(void);          13  static int open_handle(void);
14  #else                                  14
15  #error "unsupported"                   15
16  #endif /* PLATFORM_ */                 16
```

指令の書き方は、次のように扱います。

- 行末の `\` で続く指令は、続きの行もすべて空行にします。
- 指令の行のコメントは、条件の判定で無視し、指令と一緒に空行にします。
- ブロック コメントの中と、複数行の文字列の中にある `#if` の行は、指令とみなしません。Doxygen コメントの `@code` に書いた例は、そのまま文書に出ます。

次の場合は、内容を誤って変えないように、変換しません。

- 指令の行に、前の行から続くコメントか、次の行へ続くコメントがある組。
- 波括弧か丸括弧の対応が取れていない分岐を、2 つ続けて渡すことになる組。例えば、両方の分岐に `if (...) {` があり、閉じる括弧が `#endif` の後に 1 つだけある場合です。変換すると、Doxygen がファイルの残りを読み誤ります。
- `#if` と `#endif` の対応が取れないファイル。ファイル全体を変えません。

## 関数や型の途中に分岐がある場合

関数の本体の中の分岐は、2 つの OS の処理が続けて書かれた形で Doxygen に渡ります。

Table: 本体の途中の分岐が文書と依存関係レポートに与える影響

| 対象 | 影響 |
| --- | --- |
| 呼び出し先、使用先 | 2 つの OS の処理が使う関数、マクロ、型がすべて出る。Linux だけで使うものと Windows だけで使うものは区別されない |
| ローカル変数 | Doxygen は関数の中の変数を出力しないため、文書は変わらない |
| ソースの表示 | 変換する前の元のソースを表示するため、`#if` の行も表示される |
| 呼び出しの図 | 2 つの OS の呼び出し先が 1 枚に入る |
| 行番号、本体の範囲 | 元のソースと同じになる |

型のメンバーを OS で分けている場合は、Linux 用と Windows 用の両方のメンバーが型のページに並びます。

## 同じ名前の宣言が 2 つの分岐にある場合

同じ関数を 2 つの分岐でそれぞれ宣言すると、Doxygen には同じ宣言が 2 回渡り、先に書いた側の説明だけが文書に出ます。  
宣言と Doxygen コメントは条件の外の 1 か所に書き、定義だけを OS ごとに分けてください。

```c
/**
 *  @brief          ストリームを開きます。
 *  @return         成功時は 0、失敗時は -1 を返します。
 */
static int open_stream(void);

#if defined(PLATFORM_LINUX)
static int open_stream(void)
{
    /* Linux の処理 */
}
#elif defined(PLATFORM_WINDOWS)
static int open_stream(void)
{
    /* Windows の処理 */
}
#endif
```

## 関連ドキュメント

- [makefile の利用方法](makefile-usage.md)
- [ドキュメントの性質に応じた出し分け](document-separation.md)
- [define 値の展開について](defines.md)
