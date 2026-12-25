# コマンド (タグ) の解説 日本語版

[Doxygen - Special Commands](https://www.doxygen.nl/manual/commands.html) より、主に C 言語による開発で利用するコマンド (タグ) の説明を示します。

## @brief { brief description }

簡単な説明を表します。ファイルの場合、簡単な説明はページの先頭で使用されます。ファイル・メンバーの場合、簡単な説明はメンバーの宣言に配置され、詳細な説明の先頭に追加されます。

本リポジトリでは Doxybook2 が `@brief` を Markdown の YAML front matter にある `summary` としても出力します。  
そのため、`Linux: fd` のように半角コロンの直後へ空白を続ける表現を `@brief` に含めると、生成後の YAML で別のマッピングとして解釈され、Pandoc の変換時に警告が出る場合があります。

```c
/**
 *  @brief  ファイル ハンドルの抽象化構造体 (Linux の fd、Windows の HANDLE を保持)。
 */
```

`@brief` では YAML の構文と衝突しにくい文にし、補足説明が必要な場合は空行を 1 行あけてタグなし本文へ分けてください。  
タグなし本文は Doxygen により details として扱われます。  
`@details` は、`@par` など別タグの本文に続けて details を再開したい場合のように、明示しないと所属が曖昧になる箇所で使います。

## @param[<dir>] <parameter-name> { parameter description }

名前が `<parameter-name>` の関数パラメーターの説明を表します。

パラメーターの存在がチェックされ、このパラメーター (またはその他のパラメーター) のドキュメンテーションが欠落しているか、関数の宣言または定義に存在しない場合は警告が表示されます。

このコマンドには、パラメーターの方向を指定するオプションの属性 `<dir>` があります。可能な値は `in`、`out`、および `in,out` です。`in,out` の場合、方向 `in` と `out` は任意の順序で指定でき、まとめて記述することも、コンマ (,) またはスペースで区切ることもできます。つまり、たとえば、値 `outin` や `in out` も有効です。

コンマ区切りリストを使用して、複数のパラメーターの説明を表すこともできます。以下に例を示します。

```c
/**
 *  @brief          Sets the position.
 *  @param[in]      x,y,z Coordinates of the position in 3D space.
 */
void setPosition(double x, double y, double z);
```

## @return { description of the return value }

関数の戻り値の説明を表します。

## @exception <exception-object> { exception description }

**C++のみ**

名前が `<exception-object>` の例外オブジェクトの例外の説明を表します。

例外オブジェクトの存在はチェックされません。

## @tparam <template-parameter-name> { description }

**C++のみ**

名前が `<template-parameter-name>` の関数テンプレート パラメーターの説明を表します。

## @deprecated { description }

非推奨であることを示す説明を表します。代替案、廃止予定などを説明するために使用します。

## @see { references }

クラス、関数、メソッド、変数、ファイル、または URL への 1 つ以上の相互参照を表します。

**C++のみ**

いくつかのオーバーロードされたメソッドまたはコンストラクターの 1 つは、メソッド名の後に引数の型の括弧で囲まれたリストを含めることによって指定します。

## @author { list of authors }

作成者を表します。

以下に 2 人の作成者を指定する例を示します。

```c
/**
 *  @brief          Pretty nice method.
 *
 *  This method is used to demonstrate a number of section commands.
 *
 *  @author         John Doe
 *  @author         Jan Doe
 *  @version        4.1a
 *  @date           1990-2011
 *  @pre            First initialize the system.
 *  @bug            Not all memory is freed when deleting an object of this method.
 *  @warning        Improper use can crash your application.
 *  @copyright      GNU Public License.
 */
void SomeNiceMethod ();
```

Doxygen によって生成された対応する HTML ドキュメントについては、[こちら](https://www.doxygen.nl/manual/examples/author/html/class_some_nice_class.html) を参照してください。

## @version { version number }

バージョンを表します。

## @since { text }

いつのバージョン、あるいは、いつの時間から利用可能になる / なったかを表します。

## @date { date description }

日付を表します。作成日、最終更新日、開発期間などの日付情報を記録するために使用されます。どのような意味を持たせるかは、一般的プロジェクトごとに規定されます。

### @date の実際の使用例

- プロジェクトの開発期間: `\date 2020-2023`
- 特定機能の実装日: `\date 2024-01-15`
- ライブラリのリリース時期: `\date March 2024`
- API 変更の日付: `\date Modified: 2024-03-10`
- 文書の最終更新日: `\date Last updated: 2024-12-25`

## @bug { bug description }

バグまたはバグの可能性を表します。

## @test { paragraph describing a test case }

**テスト コード内で使用**

テスト・ケースの説明を表します。以下に利用例を示します。

```c
/**
 *  @defgroup       MenuTests "Menu Testing Procedures"
 *  @brief          Manual testing procedures for menu functionality.
 */

/**
 *  @test           Menu item selection test.
 *                  1. Open the application menu.
 *                  2. Click on "File" menu item.
 *                  3. Verify submenu appears.
 *                  4. Select "New Document" option.
 *                  5. Confirm new document is created.
 */
void testMenuSelection();
```

## @todo { paragraph describing what is to be done }

Todo 項目を表します。

```c
/**
 *  @todo           Todo リストを記載します。この行はリスト名となります (省略可能)。
 *                  - 子リスト 1
 *                  - 子リスト 2
 *                  - 子リスト 3
 */
```

## @pre { description of the precondition }

前提条件 (関数が正しく動作するために満たすべき条件) を表します。

```c
/**
 *  @brief          Some description.
 *  @param[in]      grid1 First grid.
 *  @param[in]      grid2 Second grid.
 *  @pre            @p grid1 and @p grid2 must be of the same dimensions.
 */
```

```c
/**
 *  @brief          Trim leading and trailing whitespace from a string.
 *  @param[in,out]  str string to prune.
 *  @pre            @p str is non-empty.
 */
inline void trim(char *str) {
    // If the string is empty, do nothing
    // ...
}
```

## @post { description of the postcondition }

事後条件 (関数の実行完了後に満たされるべき条件や結果の状態) を表します。

```c
/**
 *  @brief          配列をソートします。
 * 
 *  @param[in,out]  arr ソート対象の配列を表します。
 *  @param[in]      size 配列のサイズを表します。
 * 
 *  @post           @p arr contains the same elements as before, but in sorted order.
 *  @post           arr[i] <= arr[i+1] for all valid i (0 <= i < size-1).
 *  @post           The original elements are preserved (no elements added or removed).
 */
void sortArray(int *arr, size_t size);
```

## @invariant { description of invariant }

不変条件を表します。不変条件とは、関数の実行前後で常に成り立つべき条件のことです。

## @note { text }

技術的な背景や実装の注釈を表します。

## @remark { remark text }

使用上のヒントや最適化のアドバイスなどの補足情報を表します。

## @remarks { remark text }

`@remark` と同等の別名です。本リポジトリでは `@remark` に統一し、`@remarks` は非推奨とします。

## @important { important text }

見落とすと誤用や重大な判断ミスにつながる重要情報を表します。

## @warning { warning message }

重大なエラーや危険の回避のための警告を表します。

## @attention { attention text }

必須の制約条件・使用条件などの注意を表します。

## @par [(paragraph title)] { paragraph }

ユーザー定義の見出しを使った説明を表します。Doxygen で用意されていない見出しを利用するために用います。見出しにどのような意味を持たせるかは、一般的にプロジェクトごとに規定されます。

`History` というユーザー定義の見出しを使った例を以下に示します。

```c
/**
 *  @par            History
 *                  - yyyy/mm/dd [修正ID](https://example.com/id/1234) 修正の概要を記載します。
 *                      - 子リスト 1
 *                      - 子リスト 2
 *                  - yyyy/mm/dd [修正ID](https://example.com/id/5678) 修正の概要を記載します。
 *                      - 子リスト 1
 *                        子リスト 1 の続き
 */
```

Doxygen にスレッド セーフを表す専用コマンドはないため、`@par スレッド セーフ` でユーザー定義の見出しとして代替します。`@par スレッド セーフ` は `@warning` の直前に配置する慣例です。

スレッド セーフな関数の例を以下に示します。真のスレッド セーフ関数では補足文を添えずに断言します。

```c
/**
 *  @par            スレッド セーフ
 *  本関数はスレッド セーフです。
 *
 *  @warning        引数が NULL の場合は失敗を返します。
 */
```

条件付きスレッド セーフな関数の例を以下に示します。異なる対象であれば並行実行でき、同一対象では排他・同期が必要な場合に記載します。

```c
/**
 *  @par            スレッド セーフ
 *  本関数は条件付きスレッド セーフです。\n
 *  異なる @p handle に対する呼び出しは、同時に実行できます。\n
 *  同一 @p handle に対する操作は、呼び出し側で直列化してください。
 *
 *  @warning        @p handle が NULL の場合は失敗を返します。
 */
```

スレッド セーフではない関数の例を以下に示します。プロセス共通の静的変数などを操作し、どのような引数を与えるかにかかわらず同時に複数スレッドから呼び出してはならない関数で記載します。

```c
/**
 *  @par            スレッド セーフ
 *  本関数はスレッド セーフではありません。\n
 *  プロセス全体で本関数の呼び出しを直列化してください。
 */
```

## @parblock ~ @endparblock

`@par` の本文へ、空行で区切った複数の段落を入れるときに使います。  
`@par` の次の行で `@parblock` を始め、その見出しの本文の末尾で `@endparblock` します。  
表と `Table:` の間の空行を見出しに残すときも、この範囲に入れます。  
箇条書きと組み合わせた雛形は [チート シート](cheatsheet.md) の「表」にあります。

```c
/**
 *  @par            段落の中の表
 *  @parblock
 *  導入の文です。
 *
 *  Table: 段落の中の表題
 *
 *  | 項目 | 値 |
 *  | ------ | ---- |
 *  | A | 1 |
 *
 *  表の後の文も同じ見出しの中です。
 *  @endparblock
 */
```

## @section <section-name> (section title)

ファイル ドキュメント内にセクション見出しを作成します。主にヘッダー ファイルの `@file` コメント内で、関連するマクロや定義をグループ化して説明するために使用します。

`<section-name>` はセクションの内部識別子 (英数字とアンダースコア)、`(section title)` は表示されるセクション タイトルです。

以下に例を示します。

```c
/**
 *******************************************************************************
 *  @file           compiler.h
 *  @brief          コンパイラ検出マクロのヘッダー ファイル。
 *
 *  @section        compiler_detection コンパイラ検出マクロ
 *
 *  検出されたコンパイラに応じて、以下のマクロを定義します。
 *
 *  | コンパイラ | 識別マクロ    | COMPILER_NAME |
 *  | ---------- | ------------- | ------------- |
 *  | MSVC       | COMPILER_MSVC | "MSVC"        |
 *  | GCC        | COMPILER_GCC  | "GCC"         |
 *  | Clang      | COMPILER_CLANG| "Clang"       |
 *
 *  @section        inline_control インライン制御マクロ
 *
 *  コンパイラ固有のインライン属性を抽象化します。
 *
 *  使用例:
 *
    @code{.c}
    FORCE_INLINE int fast_add(int a, int b) { return a + b; }
    @endcode
 *
 *******************************************************************************
 */
```

### @par との使い分け

Table: `@section` と `@par` の使い分けと見出しレベル

| コマンド | 用途 | 見出しレベル |
| --- | --- | --- |
| `@section` | ファイル全体の構造化、複数のマクロや定義のグループ化 | 独立したセクション見出し |
| `@par` | 関数やメンバーの補足情報、履歴などの追加項目 | 段落見出し |

`@section` は主にファイル レベルのドキュメントで使用し、`@par` は関数やメンバーのドキュメントで使用します。

### @subsection <subsection-name> (subsection title)

`@section` の下位レベルのセクションを作成します。

```c
/**
 *  @section        platform プラットフォーム検出
 *
 *  @subsection     platform_os OS 検出マクロ
 *
 *  OS を検出して識別マクロを定義します。
 *
 *  @subsection     platform_arch アーキテクチャー検出マクロ
 *
 *  CPU アーキテクチャーを検出して識別マクロを定義します。
 */
```

## @details { detailed description }

詳細な説明を表します。

`@brief` には概要のみを記載し、通常の詳細説明は `@brief` の後に空行を 1 行あけてタグなし本文として記載します。  
タグなし本文は details として扱われるため、`@details` は省略できます。

`@details` を明示するのは、`@par` など別タグの本文に続けて details を再開したい場合のように、タグなし本文では所属が曖昧になる箇所です。

### 宣言 (ヘッダー) と定義 (ソース) に説明を分けて記述する

外部利用者向けの説明はヘッダーの宣言に、実装上の補足はソースの定義に分けて記述できます。  
ヘッダーの宣言には `@brief` と外部利用者向けの詳細を書き、ソースの定義には `@details` で実装上の補足のみを書きます。  
ソースの定義側で `@brief` を繰り返す必要はありません。

ソースの定義側コメントでは、先頭に `@details` を明示します。  
ソースの定義側の本文は実装メモなど詳細説明に相当しますが、タグなし本文のままだと宣言側の説明との連結位置が曖昧になるため、`@details` で詳細説明であることを明示します。

ソースを入力に含むビルド (internal) では、Doxygen が宣言側と定義側のコメントを宣言側の memberdef へ統合します。  
このため、ヘッダーの Files ページには宣言側と定義側の両方の説明が出力されます。  
一方、ソースの Files ページ (`Files/src/*.c`) は定義側 memberdef から描画され、Doxygen は宣言側の説明を定義側へ伝播しないため、そのままでは宣言側の説明が欠落します。  
doxyfw は Doxybook2 変換前に `templates/merge-member-docs.py` を実行し、統合済みの宣言側 memberdef の説明を定義側 memberdef へ同期します。  
これにより、ヘッダーとソースの両 Files ページへ宣言側と定義側の説明がそろって出力されます。

グループへ移動したメンバーは、`templates/materialize-group-members.py` が group XML の memberdef を定義元のソース ファイル XML へ複製します。  
対象は関数に限定せず、定数、マクロ、変数、列挙型、型定義などの memberdef 全般です。  
複製後のメンバーは、ソースの Files ページにある通常の種類別セクションへ出力されます。

ヘッダーのみを入力とするビルド (public) では、ソースを処理しないため、ヘッダーの Files ページには宣言側の説明だけが出力されます。  
公開 API と内部仕様の出し分けや、同期処理の詳細は [ドキュメントの性質に応じた出し分け](document-separation.md) を参照してください。

## @copyright { copyright description }

著作権の説明を表します。以下に例を示します。

```c
/**
 *  @copyright Copyright (C) CompanyName, Ltd. 2025. All rights reserved.
 */
```

```c
/**
 *  @copyright Copyright (C) CompanyName, Ltd. 2023-2025. All rights reserved.
 */
```

## @mermaid "<caption>" ~ @endmermaid

Mermaid 形式の図を表します。標準の図コマンドです。Doxygen 1.17.0 以上が必要です。

キャプションは `@mermaid` の直後にダブル クォートで囲んで指定します。`@mermaid{caption="..."}` の形式は、波括弧を含む全体がキャプション文字列になるため使用しません。

行頭の `*` を記載しない場合は、次の字下げを守ってください。

- `@mermaid` の開始行と `@endmermaid` の終了行は、コメント本文と同じ桁に置きます。コメント本文の桁は、`*` を持つ行で `*` と後続の空白の次に来る文字の位置です。
- 図の本文は、開始行より浅い位置に置きません。

開始行がコメント本文より浅いと、Doxygen は警告を出さずに前後の `@par` の節を字下げコード ブロックとして出力します。開始行がコメント本文より深いと、図ブロック自体がコード ブロックになります。  
この違反は `check-doxygen-indent.py` で検出できます。

以下に例を示します。

```c
/**
 *  @brief          2 つの整数を除算します。
 *  @param[in]      a 被除数。
 *  @param[in]      b 除数。
 *  @return         除算結果。
 *
 *  Mermaid の図を挿入することができます。
 *
    @mermaid "除算の流れ"
        flowchart LR
            a[被除数] --> divide["a/b"]
            b[除数] --> divide
            divide --> result[除算結果]
    @endmermaid
 *  @warning        @p b が 0 の場合、結果は未定義です。
 */
double divide(int a, int b);
```

## @startuml ~ @enduml

PlantUML 形式の図を表します。互換の記法です。新規の図には `@mermaid` を使用してください。

行頭の `*` を記載しない場合は、`@startuml` の開始行と `@enduml` の終了行をコメント本文と同じ桁に置き、図の本文を開始行より浅い位置に置かないでください。コメント本文の桁と違反時の出力は `@mermaid` の節と同じです。

以下のように記載すると、[PlantUML プラグイン](https://marketplace.visualstudio.com/items?itemName=jebbs.plantuml) のプレビュー機能も活用できます。

> [!NOTE]
> Markdown で PlantUML を記載する際には `@startuml` に続けて図のキャプション名を宣言しますが、Doxygen の場合は二重にキャプションが表示されてしまうため、宣言を省略してください。

```c
/**
 *  @brief          2 つの整数を除算します。
 *  @param[in]      a 被除数。
 *  @param[in]      b 除数。
 *  @return         除算結果。
 *
 *  PlantUML の図を挿入することができます。
 *
    @startuml
        caption 図のテスト
        circle a
        circle b
        rectangle "a/b" as devide
        circle return
        a -> devide : 被除数
        b -> devide : 除数
        devide -> return
    @enduml
 *  @warning        @p b が 0 の場合、結果は未定義です。
 */
double divide(int a, int b);
```

## @image[{<sizeindication>}] <format> <file> ["<caption>"]

ドキュメントに画像を挿入します。

`<format>` には出力形式を指定します。指定できる形式は `html`、`latex`、`docbook`、`rtf` などです。  
`<file>` には画像ファイル名を指定します。画像ファイルは Doxygen の `IMAGE_PATH` 設定で指定したパスに配置する必要があります。画像のファイル名部分のみ記載します。配置する画像ファイル名称は、`IMAGE_PATH` の範囲内で一意である必要があります。  
`<caption>` はオプションで、画像のキャプションをダブル クォートで囲んで指定します。

注: `@image` コマンドを使った画像ベースのドキュメンテーションは、修正や grep チェック、構成管理が困難なため、可能な限り避けてください。

以下に例を示します。

```c
/**
 *  @brief          プログラムのエントリ ポイント。
 *  @param[in]      argc コマンド ライン引数の数。
 *  @param[in]      argv コマンド ライン引数の配列。
 *  @return         成功時は 0、失敗時は 0 以外の値を返します。
 *
 *  以下に、calc コマンドの処理フローを示します。
 *
 *  @image          html calc-flow.png "calc コマンドの処理フロー"
 *
 *  @attention      引数は正確に 3 つ必要です。
 */
int main(int argc, char *argv[]);
```

## @code[{<language>}] ~ @endcode

コード ブロックを表します。言語を指定することで、適切なシンタックス ハイライトが適用されます。

オプションの `{<language>}` パラメーターには、言語名 (c, cpp, python, java など) を指定できます。省略した場合は、コンテキストから言語が推測されます。  
プレーン テキストを記載する場合は、`@code{.unparsed}` を使用します。  
`.unparsed` は構文ハイライトせず、Doxygen コマンドを解釈させずに内容をそのまま見せたい場合に適しています。

`@code` と `@endcode` の行は、コード本体の各行と同様に、行頭の `*` を付けません。  
`@code`、コード本体、`@endcode` は同じ 4 の倍数カラムから開始します。

以下に例を示します。

```c
/**
 *  @brief          文字列を反転します。
 *  @param[in,out]  str 反転する文字列。
 *
 *  以下は使用例です。
    @code{.c}
    char text[] = "Hello";
    reverseString(text);
    printf("%s\n", text);  // 出力: olleH
    @endcode
 */
void reverseString(char *str);
```

```c
/**
 *  @brief          配列の最大値を取得します。
 *  @param[in]      arr 配列。
 *  @param[in]      size 配列のサイズ。
 *  @return         最大値。
 *
 *  この関数は配列内の最大値を線形探索で見つけます。
 *
    @code
    int numbers[] = {3, 7, 2, 9, 1};
    int max = findMax(numbers, 5);
    printf("最大値: %d\n", max);  // 出力: 最大値: 9
    @endcode
 */
int findMax(const int *arr, size_t size);
```

## @verbatim ~ @endverbatim

テキストをそのままの形式で表示します。Doxygen による解釈や整形を行わず、記述したとおりに出力されます。

`@code` と異なり、シンタックス ハイライトは適用されません。また、Doxygen のコマンド (タグ) や特殊文字もそのまま表示されます。

以下に例を示します。

```c
/**
 *  @brief          環境変数の設定例を表示します。
 *
 *  以下の形式で環境変数を設定してください。
    @verbatim
    export PATH=/usr/local/bin:$PATH
    export CC=gcc
    export CFLAGS="-Wall -O2"
    @endverbatim
 */
void showEnvironmentSetup();
```

```c
/**
 *  @brief          ビルド手順を表示します。
 *
 *  以下のコマンドを順に実行してください。
 *
    @verbatim
    $ cd project_directory
    $ mkdir build
    $ cd build
    $ cmake ..
    $ make
    $ make install
    @endverbatim
 */
void showBuildInstructions();
```

## プレーン テキスト

プレーン テキストには、`@code{.unparsed}` が利用できますが、Doxygen では、ログ・設定・コマンド出力・ASCII 図のような純粋な逐語表示には `@verbatim ~ @endverbatim` が推奨されているため、`@verbatim ~ @endverbatim` を優先選択してください。

```c
/**
 *  @brief          プレーン テキストのサンプルを示します。
 *
    @code{.unparsed}
    plain text
        indentation is preserved
    @param is not treated as a command here
    @endcode
 */
void plain_text(void);
```

## Markdown 形式のコード ブロック

Doxygen は Markdown 形式の fenced code block もサポートしています。  
Doxygen コメント内で Markdown 形式の fenced code block を使う場合は、バッククォート 3 つではなく `~~~` を使用します。  
[Doxygen の Markdown マニュアル](https://www.doxygen.nl/manual/markdown.html#md_fenced) では `~~~` の形式が fenced code block の基本例として示されており、言語指定付きの C コードは `~~~{.c}` と記載できます。  
バッククォート 3 つの形式も Doxygen で解釈できますが、本リポジトリの Doxygen コメントでは推奨しません。  
プレーン テキストを記載する場合は、Markdown 形式ではなく `@code{.unparsed}` を使用します。

> [!NOTE]
> このリポジトリの推奨は、`@code` によるコード ブロック記法のため、Doxygen コメント内での Markdown 形式での記述は非推奨です。

```c
/**
 *  @brief          エラー コードを返します。
 *  @return         エラー コード。
 *
 *  以下のようにエラー コードを処理します:
 *
 *  ~~~{.c}
    int result = getErrorCode();
    if (result != 0) {
        fprintf(stderr, "Error: %d\n", result);
        return EXIT_FAILURE;
    }
 *  ~~~
 */
int getErrorCode();
```

## コード ブロックの使い分けガイド

Table: Doxygen コード ブロック コマンドの比較と使い分け

| コマンド | シンタックス ハイライト | Doxygen コマンド解釈 | 主な用途 |
| --- | --- | --- | --- |
| `@code ~ @endcode` | ✅ あり | ❌ なし | プログラミング コードの例示 |
| `@verbatim ~ @endverbatim` | ❌ なし | ❌ なし | シェル コマンド、設定ファイルの内容 |
| `@code{.unparsed} ~ @endcode` | ❌ なし | ❌ なし | プレーン テキスト |
| Markdown 形式 | ✅ あり | ❌ なし | 非推奨 |

### 選択基準

- **Doxygen コマンドとして書く C コード例**: `@code{.c}` を使用
- **字下げや Doxygen コマンド名を含むプレーン テキスト**: `@code{.unparsed}` を使用
- **シェル コマンドや実行例**: `@verbatim` を使用
- **設定ファイルの内容**: `@verbatim` を使用
- **Doxygen コマンド自体を表示**: `@verbatim` を使用

## @f[ ~ @f], @f$ ~ @f$

Latex の式を表します。複数行形式と行内形式の 2 つの書式があります。

参考: [数式エディター Mathcha.io](https://www.mathcha.io/)

```c
/**
 *  式のサンプル 1
    @f[
        (1 + 2 + 3) +
        (4 + 5 + 6) +
        (7 + 8 + 9) +
    @f]
 */
```

```c
/**
 *  式のサンプル 2
    @f$ \sum_{k=1}^n a_k @f$
 */
```

```c
/**
 *  式のサンプル 3 は @f$ \sum_{k=1}^n a_k @f$ です。
 */
```

```c
#define THUMB_RGB565_SIZE  28800   /**< RGB565 タイプのサムネイル サイズ @f$ (160 * 90 * 2) @f$。 */
```

## @defgroup <name> (group title)

モジュールや機能のグループを定義します。

`@defgroup` を用いることで、一連の関数やクラス、変数などを一つのグループとしてまとめることができます。これにより、ドキュメントが読みやすくなり、大規模なコードベースでの情報管理に役立ちます。API ドキュメントなど、カテゴリ別の公開情報をまとめる場合に使用します。

以下に例を示します。

```c
/**
 *  @defgroup       MathFunctions "Mathematical Functions"
 *  @brief          Provides common mathematical functions.
 */

/**
 *  @brief          Calculates the factorial of a number.
 *  @param[in]      n An integer number.
 *  @return         The factorial of @p n.
 */
int factorial(int n);
```

## @ingroup (<groupname> [<groupname>]*)

既存のグループに機能を追加します。

`@ingroup` コマンドを用いることで、複数のファイルや異なる箇所に置かれた関連機能を一つのグループとしてドキュメント化できます。

`@ingroup` を使用すると、Doxygen はファイル コンパウンドの完全な memberdef をグループ コンパウンドへ移し、ファイル側に参照だけを残す場合があります。  
ソース ファイル側の参照は `materialize-group-members.py` が完全な memberdef に変換し、ヘッダーなどの宣言ファイル側は `inject-groups.py` がグループ セクションとして補完します。  
このため、異なるファイル間でグループの親子関係 (ネスト) を定義するときは `@defgroup {子グループ}` + `@ingroup {親グループ}` の組み合わせを推奨します。`@addtogroup` は不要です。

```c
/**
 *  @ingroup        MathFunctions
 *  @brief          Calculates the greatest common divisor of two numbers.
 *  @param[in]      a First integer.
 *  @param[in]      b Second integer.
 *  @return         The greatest common divisor of @p a and @p b.
 */
int gcd(int a, int b);
```

## 対象の指定

### @fn, @class, @var, @def, @enum, @struct, @typedef

これらのコマンドは特定の関数、クラス、変数、定義、列挙、構造体、型定義に対するドキュメンテーションを行うために使用されます。  
ただし、それらの対象の直前に Doxygen コメントが記載されている場合、これらのコマンドを省略することができます。

以下に例を示します。

```c
/**
 *  @brief          演算を行う関数。
 *  @param[in]      a 演算の入力 1。
 *  @param[in]      b 演算の入力 2。
 *  @return         演算結果。
 */
int computeOperation(int a, int b);  // @fn を省略
```

```cpp
/**
 *  @brief          トークンを表すクラス。
 */
class Token {};  // @class を省略
```

## 注釈コマンド (タグ) 使い分けガイド

`\note`、`\remark`、`\important`、`\warning`、`\attention`、`\deprecated` の 6 つの注釈コマンド (タグ) を適切に使い分けるためのガイドラインを示します。

### Markdown admonition との対応

本リポジトリでは、Markdown 文書の admonition を `NOTE`、`TIP`、`IMPORTANT`、`WARNING`、`CAUTION`、`DEPRECATED` の 6 種として扱います。Doxygen では次のコマンド (タグ) を使用してください。

Table: Markdown admonition と Doxygen コマンドの対応

| Markdown admonition | Doxygen コマンド | 備考 |
|---|---|---|
| `NOTE` | `@note` | 技術的な背景や実装の注釈 |
| `TIP` | `@remark` | 使用上のヒントや補足情報 |
| `IMPORTANT` | `@important` | 見落とすと誤用や重大な判断ミスにつながる重要情報 |
| `WARNING` | `@warning` | 重大なエラーや危険の回避 |
| `CAUTION` | `@attention` | 必須の制約条件・使用条件 |
| `DEPRECATED` | `@deprecated` | 非推奨 API、代替案、廃止予定 |

`@remarks` は `@remark` と同等の別名ですが、本リポジトリでは非推奨です。新規作成・既存更新では `@remark` に統一してください。

適切なコマンド (タグ) の使い分けにより、開発者にとって実用的で理解しやすいドキュメントを作成できます。各コマンド (タグ) の特徴を理解し、情報の重要度と緊急度に応じて適切に選択することで、コードの品質と保守性の向上につながります。

### 各タグの特徴と使い分け

#### 優先度・重要度マトリックス

Table: Doxygen 注釈タグの優先度・重要度マトリックス

| タグ | 重要度 | 緊急度 | 主な用途 |
|---|---|---|---|
| `\warning` | 🔴 高 | 🔴 高 | 重大なエラーや危険の回避 |
| `\attention` | 🔴 高 | 🟡 中 | 必須の制約条件・使用条件 |
| `\important` | 🔴 高 | 🟢 低 | 重要情報の強調 |
| `\note` | 🟡 中 | 🟡 中 | 技術的詳細・実装仕様 |
| `\remark` | 🟢 低～中 | 🟢 低 | 補足情報・推奨事項 |

### @warning - 危険回避のための警告

**使用場面**: 不適切な使用により重大な問題が発生する可能性がある場合

#### 適用例

```c
/**
 *  @brief          生のメモリ ポインターを操作します。
 *  @param[in,out]  ptr メモリ ポインター。
 *  @param[in]      size 操作するサイズ。
 *  @warning        この関数を呼ぶ前に必ず ptr != nullptr を確認してください。
 *  @warning        @p size は実際のメモリ サイズを超えてはいけません。
 */
void manipulateRawMemory(void* ptr, size_t size);

/**
 *  @brief          暗号化キーを生成します。
 *  @return         生成されたキー。
 *  @warning        生成されたキーは必ず安全な場所に保存してください。
 *  @warning        デバッグ時でもキーをログに出力しないでください。
 */
char* generateEncryptionKey();
```

#### 使用指針

- セキュリティ リスクがある場合
- メモリ リークやクラッシュの可能性がある場合
- データ破損の危険がある場合

### @attention - 必須の制約条件

**使用場面**: 正しい動作のために必ず守る必要がある条件や手順がある場合

#### 適用例

```c
/**
 *  @brief          データベース接続を初期化します。
 *  @param[in]      config 設定情報。
 *  @attention      この関数は main() 関数内で 1 回だけ呼び出してください。
 *  @attention      cleanup() を呼ぶ前に必ず disconnect() を実行してください。
 */
void initializeDatabase(const Config *config);

/**
 *  @brief          スレッド プールを作成します。
 *  @param[in]      threadCount スレッド数。
 *  @attention      @p threadCount は CPU コア数以下に設定してください。
 *  @attention      他のスレッド プールが動作中の場合は先に停止してください。
 */
void createThreadPool(int threadCount);
```

#### 使用指針

- 呼び出し順序が重要な場合
- 初期化・終了処理の制約がある場合
- リソースの排他制御が必要な場合

### @note - 技術的詳細・実装仕様

**使用場面**: 技術的な背景や実装の詳細を説明する場合

#### 適用例

```c
/**
 *  @brief          高速ソート アルゴリズムを提供します。
 *  @param[in,out]  data ソートするデータ。
 *  @note           このアルゴリズムはクイック ソートを基に最適化されています。
 *  @note           平均時間計算量は O(n log n)、最悪時間計算量は O(n²) です。
 *  @note           安定ソートではありません。
 */
void fastSort(Data *data);

/**
 *  @brief          HTTP リクエストを送信します。
 *  @param[in]      url リクエスト URL。
 *  @return         レスポンス内容。
 *  @note           内部で libcurl ライブラリを使用しています。
 *  @note           タイムアウト値は 30 秒に設定されています。
 *  @note           SSL 証明書の検証を有効にしています。
 */
char *sendHttpRequest(const char *url);
```

#### 使用指針

- アルゴリズムの説明
- 使用しているライブラリの情報
- 性能特性の説明
- 実装の技術的な詳細

### @remark - 補足情報・推奨事項

**使用場面**: 使用上のヒントや最適化のアドバイスを提供する場合

#### 適用例

```c
/**
 *  @brief          大量のデータを処理します。
 *  @param[in]      dataset 処理するデータ セット。
 *  @remark         10 万件以上のデータの場合は並列処理版の使用を推奨します。
 *  @remark         メモリ使用量はデータ サイズの約 1.5 倍になります。
 *  @remark         処理中にプログレスバーを表示することを推奨します。
 */
void processLargeDataset(const Dataset *dataset);

/**
 *  @brief          設定ファイルを読み込みます。
 *  @param[in]      filePath ファイル パス。
 *  @return         設定内容。
 *  @remark         起動時のパフォーマンスを向上させるため、設定をキャッシュすることを推奨します。
 */
Config *loadConfiguration(const char *filePath);
```

#### 使用指針

- パフォーマンス最適化のヒント
- 代替手段の提案
- 使用経験に基づくアドバイス
- 設計上の考慮事項

### @important - 重要情報

**使用場面**: 危険ではないものの、見落とすと誤用や重大な判断ミスにつながる重要情報を強調する場合

#### 適用例

```c
/**
 *  @brief          設定を読み込みます。
 *  @param[in]      path 設定ファイルのパス。
 *  @return         読み込んだ設定。
 *  @important      この関数は既存の設定値を上書きします。
 *  @important      空の設定ファイルを指定した場合は既定値が使用されます。
 */
Config *loadSettings(const char *path);
```

#### 使用指針

- API の意味や結果を理解するうえで重要な情報
- 利用者の判断に強く影響する仕様
- 危険回避ではないが、見落とすべきではない制約

### 実践的な使い分け例

#### 複数タグを組み合わせた例

```c
/**
 *  @brief          金融取引を実行します。
 *  @param[in]      transaction 取引情報。
 *  @param[in]      account 口座情報。
 *  @return         取引結果。
 *
 *  @attention      取引実行前に必ず口座残高を確認してください。
 *  @important      この関数は監査ログの出力対象です。
 *  @warning        取引が失敗した場合でも重複実行は禁止です。
 *  @note           取引履歴は自動的にデータベースに保存されます。
 *  @remark         高頻度取引の場合はバッチ処理の使用を検討してください。
 */
TransactionResult *executeTransaction(const Transaction *transaction, 
                                      const Account *account);
```

### 判断フローチャート

```mermaid
flowchart TD
    START([開始]) --> A["ドキュメントに追加したい情報を特定"]
    A --> B["情報の性質を分析"]
    B --> C{"重大な危険やリスクがある?<br>例: メモリリーク、セキュリティ脆弱性<br>データ破損の可能性"}
    C -- Yes --> D["#92;warning を使用"] --> STOP1([終了])
    C -- No --> E{"必須の制約条件がある?<br>例: 呼び出し順序、初期化要件<br>リソースの排他制御"}
    E -- Yes --> F["#92;attention を使用"] --> STOP2([終了])
    E -- No --> G{"重要情報として強調すべき?<br>例: 仕様理解に必須<br>判断ミスにつながる情報"}
    G -- Yes --> H["#92;important を使用"] --> STOP3([終了])
    G -- No --> I{"技術的な詳細や実装仕様?<br>例: アルゴリズムの説明<br>使用ライブラリ、性能特性"}
    I -- Yes --> J["#92;note を使用"] --> STOP4([終了])
    I -- No --> K{"補足情報や推奨事項?<br>例: 最適化のヒント<br>代替手段の提案"}
    K -- Yes --> L["#92;remark を使用"] --> STOP5([終了])
    K -- No --> M["通常の #92;brief、#92;param、タグなし本文を使用"] --> STOP6([終了])
```

Figure: 判断フローチャート

## その他

### コマンド (タグ) の接頭子

Doxygen では、コマンドの先頭に `@` もしくは `\` のどちらを使用しても機能しますが、一般的なスタイルとして多くのプロジェクトやガイドラインでは `@` が推奨されている場合が多いです。

以下に例を示します。

```c
/**
 *  @brief          This function does something important.
 *
 *  @param[in]      param1 Description of param1.
 *  @return         Description of return value.
 */
int exampleFunction(int param1) {
    // Function implementation
    return 0;
}
```

または (非推奨)

```c
/**
 *  \brief          This function does something important.
 *
 *  \param[in]      param1 Description of param1.
 *  \return         Description of return value.
 */
int exampleFunction(int param1) {
    // Function implementation
    return 0;
}
```

### コード スパンの末尾文字に関する注意

Doxygen 1.12.0 以降では、インライン コード スパンの末尾が奇数個のバックスラッシュ (例: `` `\\?\` ``) だと、Doxygen が直後へ挿入する内部コマンド `\endiskip` と結合し、出力に `endiskip` が残ります。  
`` `\\?\C:\...` `` のように後ろへ文字を続けて、奇数個のバックスラッシュで終わらない例を記載してください。

### 既存の検査コマンド一覧

Table: Doxygen コメントの検査コマンド一覧

| コマンド | 検査内容 | 詳細 |
| --- | --- | --- |
| `check-doxygen-indent.py` | コメント ブロックと図ブロックの字下げ統一 | [check-doxygen-indent.md](check-doxygen-indent.md) |
| `check-doxygen-separators.py` | `@file` 以外のセパレータ行検出 | - |
| `check-doxygen-code-span-backslash.py` | バックスラッシュのために表示が崩れるコード スパン検出 | [check-doxygen-code-span-backslash.md](check-doxygen-code-span-backslash.md) |
