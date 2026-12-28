# この makefile のディレクトリ (絶対パス) を取得
# 最初の makefile の単一パスを保持し、配置先の空白を単語区切りから保護する。
# see: https://www.gnu.org/software/make/manual/html_node/File-Name-Functions.html
_doxyfw_empty :=
_doxyfw_space := $(_doxyfw_empty) $(_doxyfw_empty)
_doxyfw_encode = $(subst $(_doxyfw_space),__DOXYFW_SPACE__,$(1))
_doxyfw_decode = $(subst __DOXYFW_SPACE__,$(_doxyfw_space),$(1))
_doxyfw_abspath = $(call _doxyfw_decode,$(abspath $(call _doxyfw_encode,$(1))))
_doxyfw_escape = $(subst $(_doxyfw_space),\$(_doxyfw_space),$(1))
MAKEFILE_DIR := $(call _doxyfw_decode,$(abspath $(dir $(call _doxyfw_encode,$(MAKEFILE_LIST)))))
WORKSPACE_DIR ?= $(call _doxyfw_abspath,$(MAKEFILE_DIR)/../..)

# Python の版の確認。makefw のディレクトリは、MAKEFW_HOME がなければ隣のディレクトリとみなし、見つからない場合は確かめない。
# SHELL の既定値を見るため、SHELL への代入より前に置く。
DOXYFW_MAKEFW_HOME ?= $(if $(strip $(MAKEFW_HOME)),$(subst \,/,$(strip $(MAKEFW_HOME))),$(MAKEFILE_DIR)/../makefw)
-include $(call _doxyfw_escape,$(DOXYFW_MAKEFW_HOME)/makefiles/_python_check.mk)

SHELL := /bin/bash

INPUT_FILTER_ABS := $(MAKEFILE_DIR)/bin_internal/input-filter.py
DOXY_WARNING_COLORIZE := $(MAKEFILE_DIR)/bin_internal/doxygen-warning-colorize-output.sh
EXTRACT_DOXY_WARNINGS := $(MAKEFILE_DIR)/bin_internal/extract_doxy_warnings.sh
DEPENDENCY_REPORT_GENERATOR := $(MAKEFILE_DIR)/templates/generate-dependency-report.py
FUNCTION_REFERENCE_NORMALIZER := $(MAKEFILE_DIR)/templates/normalize-function-references.py
GROUP_MEMBER_MATERIALIZER := $(MAKEFILE_DIR)/templates/materialize-group-members.py
RUN_DOXYFW_SCRIPT := $(MAKEFILE_DIR)/bin_internal/run_doxyfw_make.sh
MARKDOWN_MAKE_CMD := $(MAKE)

# ドキュメント大分類オプション (既定値は空)
CATEGORY ?=
# ドキュメント小分類オプション (既定値は空)
SUBCATEGORY ?=

# CATEGORY、SUBCATEGORY を環境変数としてエクスポート (postprocess.sh で使用)
export CATEGORY
export SUBCATEGORY
export WORKSPACE_DIR

# ガード ファイル用の変数 (PID を含む一意なファイル名)
SKIP_MARKER_PID := $(shell echo $$$$)
SKIP_MARKER := /tmp/.skip_markdown_generation.$(SKIP_MARKER_PID)
export SKIP_MARKER

# CATEGORY、SUBCATEGORY に応じたパスの設定
ifneq ($(strip $(CATEGORY)),)
    DOXYGEN_WORKDIR := $(WORKSPACE_DIR)/app/$(CATEGORY)
    DOXYGEN_RUNDIR  := $(DOXYGEN_WORKDIR)/prod
    DOCS_DOXYBOOK2_BASE_DIR := $(DOXYGEN_WORKDIR)/docs
    APP_DOCS_DIR := $(DOXYGEN_WORKDIR)/docs
    ifneq ($(strip $(SUBCATEGORY)),)
        ifneq ($(words $(SUBCATEGORY)),1)
            $(error SUBCATEGORY must be a single value without whitespace: $(SUBCATEGORY))
        endif
        ifneq ($(filter . ..,$(SUBCATEGORY)),)
            $(error SUBCATEGORY must not be "." or "..": $(SUBCATEGORY))
        endif
        ifneq ($(findstring /,$(SUBCATEGORY)),)
            $(error SUBCATEGORY must not contain "/": $(SUBCATEGORY))
        endif
        ifneq ($(findstring \,$(SUBCATEGORY)),)
            $(error SUBCATEGORY must not contain "\\" : $(SUBCATEGORY))
        endif
        CATEGORY_ID     := $(CATEGORY)_$(SUBCATEGORY)
        CATEGORY_SUFFIX := /$(CATEGORY_ID)
        DOXYFILE_PART   := $(DOXYGEN_RUNDIR)/Doxyfile.part.$(SUBCATEGORY)
        DOXYBOOK2_OUTPUT_DIR_DEFAULT := doxybook2_$(SUBCATEGORY)
        DOXY_WARN_BASENAME := doxy_$(SUBCATEGORY).warn
    else
        CATEGORY_ID     := $(CATEGORY)
        CATEGORY_SUFFIX := /$(CATEGORY)
        DOXYFILE_PART   := $(DOXYGEN_RUNDIR)/Doxyfile.part
        DOXYBOOK2_OUTPUT_DIR_DEFAULT := doxybook2
        DOXY_WARN_BASENAME := doxy.warn
    endif
else
    ifneq ($(strip $(SUBCATEGORY)),)
        $(error SUBCATEGORY requires CATEGORY to be set)
    endif
    CATEGORY_ID     :=
    CATEGORY_SUFFIX :=
    DOXYGEN_WORKDIR := $(WORKSPACE_DIR)/prod
    DOXYGEN_RUNDIR  := $(DOXYGEN_WORKDIR)
    DOXYFILE_PART   := $(WORKSPACE_DIR)/Doxyfile.part
    DOCS_DOXYBOOK2_BASE_DIR := $(WORKSPACE_DIR)/docs
    APP_DOCS_DIR :=
    DOXYBOOK2_OUTPUT_DIR_DEFAULT := doxybook2
    DOXY_WARN_BASENAME := doxy.warn
endif
export DOXYGEN_WORKDIR
export DOXYGEN_RUNDIR
export CATEGORY_ID

ifneq ($(wildcard $(call _doxyfw_escape,$(DOXYFILE_PART))),)
    DOXYFILE_PART_PATH := $(DOXYFILE_PART)
else
    DOXYFILE_PART_PATH :=
endif
export DOXYFILE_PART_PATH

DOXYBOOK2_OUTPUT_DIR_DIRECTIVE := DOXYFW_DOXYBOOK2_OUTPUT_DIR_NAME

ifneq ($(strip $(CATEGORY)),)
ifneq ($(DOXYFILE_PART_PATH),)
    DOXYBOOK2_OUTPUT_DIR_DIRECTIVE_COUNT := $(shell awk -v directive='$(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE)' 'BEGIN { pattern = "^[[:space:]]*" sprintf("%c", 35) "[[:space:]]*" directive "[[:space:]]*=" } $$0 ~ pattern { value = $$0; sub(pattern "[[:space:]]*", "", value); sub(/[[:space:]]*$$/, "", value); if (value != "") count++ } END { print count + 0 }' "$(DOXYFILE_PART_PATH)")
    DOXYBOOK2_OUTPUT_DIR_DIRECTIVE_VALUE := $(shell awk -v directive='$(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE)' 'BEGIN { pattern = "^[[:space:]]*" sprintf("%c", 35) "[[:space:]]*" directive "[[:space:]]*=" } $$0 ~ pattern { value = $$0; sub(pattern "[[:space:]]*", "", value); sub(/[[:space:]]*$$/, "", value); if (value != "") { print value; exit } }' "$(DOXYFILE_PART_PATH)")
else
    DOXYBOOK2_OUTPUT_DIR_DIRECTIVE_COUNT := 0
    DOXYBOOK2_OUTPUT_DIR_DIRECTIVE_VALUE :=
endif
else
    DOXYBOOK2_OUTPUT_DIR_DIRECTIVE_COUNT := 0
    DOXYBOOK2_OUTPUT_DIR_DIRECTIVE_VALUE :=
endif

ifneq ($(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE_COUNT),0)
    DOXYBOOK2_OUTPUT_DIR_NAME := $(strip $(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE_VALUE))
    ifneq ($(words $(DOXYBOOK2_OUTPUT_DIR_NAME)),1)
        $(error $(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE) must be a single directory name in $(DOXYFILE_PART_PATH): $(DOXYBOOK2_OUTPUT_DIR_NAME))
    endif
    ifneq ($(filter /%,$(DOXYBOOK2_OUTPUT_DIR_NAME)),)
        $(error $(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE) must not be an absolute path in $(DOXYFILE_PART_PATH): $(DOXYBOOK2_OUTPUT_DIR_NAME))
    endif
    ifneq ($(filter . ..,$(DOXYBOOK2_OUTPUT_DIR_NAME)),)
        $(error $(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE) must not be "." or ".." in $(DOXYFILE_PART_PATH))
    endif
    ifneq ($(findstring /,$(DOXYBOOK2_OUTPUT_DIR_NAME)),)
        $(error $(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE) must not contain "/" in $(DOXYFILE_PART_PATH): $(DOXYBOOK2_OUTPUT_DIR_NAME))
    endif
    ifneq ($(findstring \,$(DOXYBOOK2_OUTPUT_DIR_NAME)),)
        $(error $(DOXYBOOK2_OUTPUT_DIR_DIRECTIVE) must not contain "\\" in $(DOXYFILE_PART_PATH): $(DOXYBOOK2_OUTPUT_DIR_NAME))
    endif
else
    DOXYBOOK2_OUTPUT_DIR_NAME := $(DOXYBOOK2_OUTPUT_DIR_DEFAULT)
endif

DOCS_DOXYBOOK2_DIR := $(DOCS_DOXYBOOK2_BASE_DIR)/$(DOXYBOOK2_OUTPUT_DIR_NAME)
DOCS_DOXYGEN_DIR := $(WORKSPACE_DIR)/pages/doxygen$(CATEGORY_SUFFIX)

# 依存関係レポートの page リンク (make docs 発行のシングルページ md HTML) 用の
# URL テンプレート。{variant} は ja / ja-details 等のページ種別でレポート側が置換する。
# 依存レポート (pages/doxygen/<category>/dependency/) からの相対パス。
# alias (mergeSubfolderDocs) = CATEGORY はこのワークスペースの規約であり、
# 異なる構成では DEPENDENCY_PAGE_TEMPLATE を上書きして対応する。
# CATEGORY なし (root 実行) では空となり、page リンク機能は無効になる。
ifneq ($(strip $(CATEGORY)),)
    DEPENDENCY_PAGE_TEMPLATE ?= ../../../{variant}/html/$(CATEGORY)/$(DOXYBOOK2_OUTPUT_DIR_NAME)
else
    DEPENDENCY_PAGE_TEMPLATE ?=
endif
# make docs が発行する言語のリスト (空白区切り)。設定メニューの選択肢になる。
DEPENDENCY_PAGE_LANGS ?= ja en
DOXY_WARN_OUTPUT := $(DOXYGEN_WORKDIR)/$(DOXY_WARN_BASENAME)
# 一時領域とロックの親ディレクトリは並列実行との競合を避けるため終了後も残す。
# Linux の /tmp は全ユーザーで共有され、別ユーザー (sudo 実行や root の
# コンテナなど) が作成した親ディレクトリには書き込めないため、ユーザー ID で分ける。
DOXYFW_UID := $(shell id -u 2>/dev/null)
DOXYFW_TMP_ROOT ?= /tmp/doxyfw-tmp$(if $(DOXYFW_UID),-$(DOXYFW_UID))
DOXYFW_LOCK_ROOT ?= /tmp/doxyfw-locks$(if $(DOXYFW_UID),-$(DOXYFW_UID))
DOXYFW_RUNTIME_KEY := $(if $(CATEGORY_ID),$(CATEGORY_ID),root)

.DEFAULT_GOAL := default

# CATEGORY 指定時に対応する Doxyfile.part が見つからない場合の中止処理。
# ベースの Doxyfile は INPUT を "./README.md ./src ./include" としているため、
# Doxyfile.part を伴わずに実行すると libsrc を含まない不完全な入力で生成が成功して
# しまい、libsrc を指す \ref の解決失敗や、include の関数定義を src の呼び出し行と
# 誤認する依存関係レポートの警告として現れる。誤りに気付けるよう明示的に中止する。
# clean では中止しないよう、parse 時ではなく default のレシピ内で判定する。
define DOXYFILE_PART_GUARD
	if [ -n "$(strip $(CATEGORY))" ] && [ -z "$(DOXYFILE_PART_PATH)" ]; then \
		subs=""; \
		for p in "$(DOXYGEN_RUNDIR)"/Doxyfile.part.*; do \
			[ -f "$$p" ] || continue; \
			subs="$$subs $${p##*/Doxyfile.part.}"; \
		done; \
		if [ -n "$$subs" ]; then \
			printf 'ERROR: %s not found.\n' "$(DOXYFILE_PART)" >&2; \
			printf 'CATEGORY=%s is configured per subcategory. Specify one of:%s\n' "$(CATEGORY)" "$$subs" >&2; \
			for s in $$subs; do \
				printf '  make -C "%s" CATEGORY=%s SUBCATEGORY=%s\n' "$(MAKEFILE_DIR)" "$(CATEGORY)" "$$s" >&2; \
			done; \
			printf 'To run every subcategory at once, use: make -C "%s/app/%s" doxy\n' "$(WORKSPACE_DIR)" "$(CATEGORY)" >&2; \
		else \
			printf 'ERROR: %s not found.\n' "$(DOXYFILE_PART)" >&2; \
			printf 'Doxygen is not configured for CATEGORY=%s.\n' "$(CATEGORY)" >&2; \
		fi; \
		exit 2; \
	fi
endef

.PHONY: default
default:
	@$(DOXYFILE_PART_GUARD)
	@MAKEFILE_DIR="$(MAKEFILE_DIR)" \
	WORKSPACE_DIR="$(WORKSPACE_DIR)" \
	INPUT_FILTER_ABS="$(INPUT_FILTER_ABS)" \
	DOXY_WARNING_COLORIZE="$(DOXY_WARNING_COLORIZE)" \
	EXTRACT_DOXY_WARNINGS="$(EXTRACT_DOXY_WARNINGS)" \
	DEPENDENCY_REPORT_GENERATOR="$(DEPENDENCY_REPORT_GENERATOR)" \
	FUNCTION_REFERENCE_NORMALIZER="$(FUNCTION_REFERENCE_NORMALIZER)" \
	GROUP_MEMBER_MATERIALIZER="$(GROUP_MEMBER_MATERIALIZER)" \
	DEPENDENCY_PAGE_TEMPLATE="$(DEPENDENCY_PAGE_TEMPLATE)" \
	DEPENDENCY_PAGE_LANGS="$(DEPENDENCY_PAGE_LANGS)" \
	DOXYGEN_RUNDIR="$(DOXYGEN_RUNDIR)" \
	DOXYFILE_PART="$(DOXYFILE_PART)" \
	CATEGORY="$(CATEGORY)" \
	CATEGORY_ID="$(CATEGORY_ID)" \
	DOCS_DOXYGEN_DIR="$(DOCS_DOXYGEN_DIR)" \
	DOCS_DOXYBOOK2_DIR="$(DOCS_DOXYBOOK2_DIR)" \
	DOXY_WARN_OUTPUT="$(DOXY_WARN_OUTPUT)" \
	APP_DOCS_DIR="$(APP_DOCS_DIR)" \
	DOXY_WARN_BASENAME="$(DOXY_WARN_BASENAME)" \
	DOXYFW_TMP_ROOT="$(DOXYFW_TMP_ROOT)" \
	DOXYFW_LOCK_ROOT="$(DOXYFW_LOCK_ROOT)" \
	DOXYFW_RUNTIME_KEY="$(DOXYFW_RUNTIME_KEY)" \
	SKIP_MARKER="$(SKIP_MARKER)" \
	MARKDOWN_MAKE="$(MARKDOWN_MAKE_CMD)" \
	"$(SHELL)" "$(RUN_DOXYFW_SCRIPT)"

.PHONY: markdown-generation
DOXYFW_XML_WORK_DIR ?=

markdown-generation:
	@if [ -z "$(DOXYFW_XML_WORK_DIR)" ]; then \
		echo "ERROR: DOXYFW_XML_WORK_DIR is required for markdown-generation." >&2; \
		exit 2; \
	fi
	mkdir -p "$(DOCS_DOXYBOOK2_DIR)"
    # 宣言側 (統合済み) memberdef の説明をソース定義側 memberdef へ同期 (非グループ関数)
	python3 templates/merge-member-docs.py "$(DOXYFW_XML_WORK_DIR)" || exit 1
    # グラフ抽出 (XML のグラフ情報から Mermaid を生成し XML に挿入)
	python3 templates/extract-graphs.py "$(DOXYFW_XML_WORK_DIR)" || exit 1
    # グループへ移動したメンバーを定義元のソース ファイル XML へ具象化
	python3 "$(GROUP_MEMBER_MATERIALIZER)" "$(DOXYFW_XML_WORK_DIR)" || exit 1
    # プリプロセッシング
	templates/preprocess.sh "$(DOXYFW_XML_WORK_DIR)" || exit 1
    # xml -> md 変換
	@DOXYBOOK2_LOG=$$(mktemp); \
	doxybook2 \
		-i "$(DOXYFW_XML_WORK_DIR)" \
		-o "$(DOCS_DOXYBOOK2_DIR)" \
		--config doxybook2-config.json \
		--templates templates 2>&1 | tee "$$DOXYBOOK2_LOG" | "$(MAKEFILE_DIR)/bin_internal/doxybook2-decolorize-output.sh"; \
	DOXYBOOK2_EXIT=$${PIPESTATUS[0]}; \
	if [ -x "$(EXTRACT_DOXY_WARNINGS)" ]; then \
		TEMP_WARN=$$(mktemp); \
		"$(EXTRACT_DOXY_WARNINGS)" "$$DOXYBOOK2_LOG" "$$TEMP_WARN"; \
		if [ -s "$$TEMP_WARN" ]; then \
			cat "$$TEMP_WARN" >> "$(DOXY_WARN_OUTPUT)"; \
		fi; \
		rm -f "$$TEMP_WARN"; \
	fi; \
	rm -f "$$DOXYBOOK2_LOG"; \
	if [ $$DOXYBOOK2_EXIT -ne 0 ]; then exit $$DOXYBOOK2_EXIT; fi
    # Doxybook2 が Windows で非 ASCII ファイル名の画像コピーに失敗する場合があるため補完
	python3 templates/copy-doxygen-images.py "$(DOXYFW_XML_WORK_DIR)" "$(DOCS_DOXYBOOK2_DIR)" || exit 1
    # C# enum を Files ドキュメントに挿入
	python3 templates/inject-cs-enums.py "$(DOXYFW_XML_WORK_DIR)" "$(DOCS_DOXYBOOK2_DIR)" || exit 1
    # グループ (@defgroup) を Files ドキュメントに挿入
	python3 templates/inject-groups.py "$(DOXYFW_XML_WORK_DIR)" "$(DOCS_DOXYBOOK2_DIR)" || exit 1
    # ポスト プロセッシング
	DOXYFW_TAGFILE="$(DOXYFW_XML_WORK_DIR)/doxyfw.tag" templates/postprocess.sh "$(DOCS_DOXYBOOK2_DIR)" || exit 1
    # 正常に変換できたら xml は不要なため削除
	rm -rf "$(DOXYFW_XML_WORK_DIR)"

.PHONY: clean
clean:
	-rm -rf "$(DOCS_DOXYGEN_DIR)" "$(DOCS_DOXYBOOK2_DIR)"
    # 警告ファイルも生成物と同時に削除する。残しておくと、設定変更で発生しなくなった
    # 警告が次回以降も検出済みとして扱われ続ける
	-rm -f "$(DOXY_WARN_OUTPUT)"
    # 実行中プロセスの一時ディレクトリは削除しない。
    # rmdir コマンドは空のディレクトリのみを削除する
	@if [ -n "$(APP_DOCS_DIR)" ]; then rmdir "$(APP_DOCS_DIR)" 2>/dev/null || true; fi
	@rmdir "$(WORKSPACE_DIR)/pages/doxygen" 2>/dev/null || true
	@rmdir "$(WORKSPACE_DIR)/docs/doxybook2" 2>/dev/null || true
