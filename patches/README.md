# 同梱した JavaScript への変更の記録

`templates/` に同梱した JavaScript のうち、上流の配布物から変えたものの差分を置きます。  
差分は変更済みのファイルと一緒に管理し、生成のときには適用しません。

## cytoscape-cola-2.5.1.patch

上流は、npm の [cytoscape-cola 2.5.1](https://www.npmjs.com/package/cytoscape-cola/v/2.5.1) の `cytoscape-cola.js` です。  
変更後のファイルは `templates/cytoscape-cola.js` です。

次の 2 つの設定を加えています。既定値はどちらも `false` で、指定しなければ上流と同じ動作です。

Table: 加えた設定

| 設定 | 目的 |
| --- | --- |
| `ignoreCompoundDrags` | 親の箱のドラッグを、配置の計算に伝えない。伝えると、箱を押さえただけで中の要素がすべて固定され、配置が途中で終わる。ドラッグ中の箱の子にも、計算した位置を書き込む |
| `deferPositions` | 計算はフレームごとに進め、要素の位置は計算が終わってからまとめて反映する |

このほか、ファイルの末尾に改行を加えています。

## 変更または更新するとき

1. `templates/cytoscape-cola.js` を変えます。版を上げるときは、新しい版のファイルに上の設定を加えます。
2. 差分を作り直します。`upstream` は、上流のファイルだけを置いたディレクトリです。

    ```bash
    git diff --no-index --no-color upstream/cytoscape-cola.js framework/doxyfw/templates/cytoscape-cola.js
    ```

    差分のファイル名の行は、`--- a/cytoscape-cola.js` と `+++ b/cytoscape-cola.js` に揃えます。
3. 版を上げたときは、差分のファイル名と、`bin_test/test_cytoscape_cola_patch.py` の上流の SHA-256 も変えます。

`bin_test/test_cytoscape_cola_patch.py` は、差分を取り消すと上流のファイルに戻ることを確かめます。
