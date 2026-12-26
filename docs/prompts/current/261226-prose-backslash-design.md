<!--
生成元: agree-before-implement スキル
文書種別: 最終仕様 (design)
最終更新日時: 2026-12-26 18:38:51 JST
最終更新エージェント: claude code / セッション ID: session_01KJc53UCcynRuFpvpHwADCx
稼働 OS: Linux (WSL)
上流文書: `261226-prose-backslash-overview.md`、`261226-prose-backslash-discussion.md`、`261226-prose-backslash-lightadr.md` (削除あり)
再開手順: 作業前に agree-before-implement スキル (`SKILL.md`) を読み込んでください (正規のスキル配置先に見つからない場合は、ワークスペースや環境内のパスから探索してください)。上流の `overview.md` がある場合はそこから進行位置を確認し、なければ単体の最終仕様として扱います。
-->

# 261226 Doxygen 本文の検査 最終仕様

## 目的

Doxygen のコメントに `\"` (バックスラッシュの直後の引用符) を書くと、後ろにある記法が働かず、表示が崩れることがあります。  
`make doxy` の中でコメントを検査し、書いた人が文書を発行する前に気付けるようにします。

> [!NOTE]
> Doxygen は、`"` から次の `"` までを 1 つの文字列として読みます。直前がバックスラッシュの `"` は、文字列の途中と見なされることがあります。  
> そのため、後ろの `"` までの間にあるコード スパン、`@param`、箇条書きなどが、文字のまま表示されます。

## 検査の規則

コメントの中に `\"` があれば、すべて指摘します。後ろに別の `"` があるかどうかは調べません。

Table: 検査の対象と結果

| 書いた場所 | 例 | 結果 |
| --- | --- | --- |
| 本文 | `区切り文字は "\\" です。` | 指摘する |
| コード スパン | `` 区切り文字は `"\\"` です。 `` | 指摘する |
| 表のセル、`@param` などの説明、要約 | `@param[in] c 区切り文字。"\\" か "/"。` | 指摘する |
| `'` を使った書き方 | `` 区切り文字は `'\\'` です。 `` | 指摘しない |
| コード、図、数式、出力形式ごとの記述のブロック | `@code` から `@endcode` まで | 指摘しない |
| Doxygen のコメントではないコメント、文字列 | `/* "\\" */` | 指摘しない |

- 1 行に複数の `\"` があっても、指摘は 1 件にします。
- バックスラッシュの個数は問いません。`"` の直前がバックスラッシュであれば指摘します。
- 末尾が奇数個のバックスラッシュで終わるコード スパンの検査は、変えません。

### 検査しないブロック

いまの検査は、`@code`、`@verbatim`、`@mermaid`、`@startuml`、`~~~`、```` ``` ```` の中を対象外にしています。  
次のブロックも、中の `\"` で表示が崩れないため、対象外に加えます。図のラベルや LaTeX では、`\"` が正しい書き方です。

- 図: `@dot`、`@msc`
- 数式: `@f[`、`@f{`、`@f$`、`@f(`
- 出力形式ごとの記述: `@htmlonly`、`@latexonly`、`@xmlonly`、`@docbookonly`、`@manonly`、`@rtfonly`

> [!NOTE]
> `@dot`、`@msc`、`@htmlonly`、`@startuml`、`@f[`、`@f$` は、Doxygen 1.17.0 で表示が崩れないことを確かめました。残りは、実装のときに同じ方法で確かめ、崩れるものは対象に残します。

字下げだけで書いたコードは、これまでどおり本文として検査します。`\"` を書く場合は `@code` を使います。

## make doxy での動作

```mermaid
flowchart TD
    A["入力ファイル名の検査"] --> B["Doxygen の実行"]
    B --> C["Doxygen の警告を画面と .warn に出す"]
    C --> D["バックスラッシュの検査"]
    D --> E["指摘を画面と .warn に出す"]
    E --> F["説明の欠落の検査、XML の処理、Markdown の生成"]
```

Figure: 検査を実行する位置

- **対象のファイル**: 生成単位の Doxyfile の `INPUT`、`FILE_PATTERNS`、`EXCLUDE` などから、Doxygen が読むファイルを求め、そのうち C/C++ のファイル (`.c`、`.cc`、`.cpp`、`.cxx`、`.h`、`.hh`、`.hpp`) を検査します。
- **指摘の形**: Doxygen の警告と同じく、絶対パス、行番号、`warning:` の順に書きます。
- **指摘の出力先**: 画面と、その生成単位の警告ファイル (`doxy.warn`、`doxy_public.warn`、`doxy_internal.warn`) です。
- **指摘があるとき**: 文書の生成を続け、`make doxy` は成功します。CI では、いまの警告と同じ場所に表示されます。
- **検査そのものが失敗したとき**: `make doxy` を失敗にします。検査していない状態を、指摘がない状態と区別するためです。
- **入力が前回と同じとき**: 文書の生成と一緒に、検査も省きます。
- **Doxygen がない環境**: 文書の生成と同じく、検査も行いません。

指摘の例を示します。

```text
/work/app/cplat/prod/include/cplat/sample.h:14: warning: コメントの \" は後ろの記法の表示を崩します。' を使うか、引用符を外してください: 区切り文字は "\\" です。
/work/app/cplat/prod/include/cplat/sample.h:20: warning: コード スパンの末尾のバックスラッシュが奇数個です: `\\?\`
```

公開用と内部用の両方に含まれるファイルの指摘は、両方の警告ファイルに出ます。Doxygen の警告と同じ扱いです。

## 検査コマンド

検査の対象がコード スパンだけではなくなるため、名前を変えます。

Table: ファイル名の変更

| いまの名前 | 新しい名前 |
| --- | --- |
| `bin/check-doxygen-code-span-backslash.py` | `bin/check-doxygen-backslash.py` |
| `bin_test/test_check_doxygen_code_span_backslash.py` | `bin_test/test_check_doxygen_backslash.py` |
| `docs/check-doxygen-code-span-backslash.md` | `docs/check-doxygen-backslash.md` |

古い名前は残しません。参照しているのは doxyfw の中の文書とテストだけです。`docs/prompts/` の過去の記録は書き換えません。

手動でも、これまでと同じ方法で実行できます。

```bash
python3 framework/doxyfw/bin/check-doxygen-backslash.py app/cplat/prod
```

Table: 実行方法による違い

| 項目 | 手動 (ファイルかディレクトリを指定) | `make doxy` (Doxyfile を指定) |
| --- | --- | --- |
| 引数 | `<パス>...` | `--doxyfile <Doxyfile> --run-dir <基準のディレクトリ>` |
| 対象のファイル | 指定した場所の C/C++ のファイル | Doxygen が読む C/C++ のファイル |
| 出力 | これまでの形式と、最後の件数 | Doxygen の警告と同じ形式だけ |
| 指摘があるときの終了コード | 1 | 0 |
| 検査の失敗 | 1 | 0 以外 |

効果のない `--check` オプションは削除します。

## 実装の変更点

### framework/doxyfw

- `bin/check-doxygen-backslash.py`: `\"` の検査を、行ごとの単純な検査に置き換えます。要約の範囲と、後ろの引用符を探す処理は削除します。
- `bin_internal/doxygen_input_files.py` (新規): Doxyfile から入力ファイルを求める処理を、`bin_internal/check-input-filenames.py` から移します。2 つのコマンドが同じ処理を使います。
- `bin_internal/run_doxyfw_make.sh`: Doxygen の警告を取り込んだ後に、検査を実行します。指摘は、説明の欠落の検査と同じ関数で警告ファイルへ追記します。
- `bin_internal/list_signature_inputs.sh`: `bin/` を対象に加えます。検査コマンドを変えたときに、`make doxy` が処理を省かないようにするためです。

### app/cplat

`prod/libsrc/cplat/runtime/process.c` のコメントを書き直します。リポジトリで `\"` を書いているのは、この 1 か所です。

```diff
- 二重引用符の直前の n 個のバックスラッシュは 2n 個にして `\"` を続け、引数の末尾の
- n 個のバックスラッシュは閉じる二重引用符の前で 2n 個にする。
+ 二重引用符の直前の n 個のバックスラッシュは 2n + 1 個にし、引数の末尾の
+ n 個のバックスラッシュは閉じる二重引用符の前で 2n 個にする。
```

## 文書への反映

Table: 反映する文書

| 文書 | 反映する内容 |
| --- | --- |
| `docs/check-doxygen-backslash.md` | 検査の規則、対象外のブロック、`make doxy` での動作、書き直し方。後ろの引用符を探す範囲の説明は削除する |
| `docs/cheatsheet.md` | コメントで `\"` を書かないことと、`'` を使う書き方。本文とコード スパンで同じ規則であること |
| `docs/makefile-usage.md` | 検査を実行する順番、警告の出力先、処理を省く判定に含めるファイル |
| `docs/commands.md`、`docs/maintenance-verification.md` | コマンドの新しい名前と説明 |

## テスト

テストの中で確かめる表示の例は、Doxygen で実際に崩れることを確かめたものを使います。

- **検査の規則**: 「検査の規則」の表の各行、対象外の各ブロック、1 行に複数ある場合、行番号
- **Doxyfile からの実行**: `EXCLUDE` と `FILE_PATTERNS` が効くこと、出力の形、指摘があっても終了コードが 0 であること
- **`make doxy`**: 指摘が警告ファイルに出て、文書も生成されること。指摘がなければ警告ファイルを作らないこと。検査が失敗すると `make doxy` が失敗すること
- **処理を省く判定**: `bin/` のファイルが含まれること

## 受入条件

1. 本文とコード スパンのどちらの `\"` も、後ろの `"` の有無によらず指摘される。
2. 対象外のブロックの中の `\"` は指摘されない。
3. `make doxy` で、指摘が画面と警告ファイルに Doxygen の警告と同じ形で出て、文書の生成は成功する。
4. 指摘がなければ、検査による警告ファイルは作られない。
5. 検査コマンドを変えると、入力のソースが同じでも `make doxy` が処理を省かない。
6. doxyfw の `bin_test` がすべて合格する。
7. `process.c` を書き直した後、cplat の `make doxy` に、この検査の指摘がない。リポジトリで管理しているほかの C/C++ のファイルにも、手動の検査で指摘がない。
8. Linux と Windows の両方で動作する。Windows では CI で確かめる。
