#!/bin/bash

set -u

# GNU Make と同じ foreground process group で直接処理すると、Ctrl-C 時に
# make と本スクリプトが同時に終了し、EXIT trap の完了を待てない場合がある。
# Linux では実処理を独立セッションで起動し、外側のプロセスがシグナルを
# プロセス グループ全体へ転送して cleanup の完了まで待つ。
if [ "${DOXYFW_PROCESS_GROUP:-0}" != "1" ]; then
    case "$(uname -s 2>/dev/null)" in
        MINGW* | MSYS* | CYGWIN*) ;;
        *)
            if ! command -v setsid >/dev/null 2>&1; then
                echo "ERROR: setsid is required to manage the Doxygen process group on Linux." >&2
                exit 2
            fi

            doxyfw_group_pid=""
            forward_group_signal() {
                local sig="$1"
                local exit_code="$2"

                trap - INT TERM HUP
                if [ -n "$doxyfw_group_pid" ]; then
                    kill "-$sig" -- "-$doxyfw_group_pid" 2>/dev/null || true
                    wait "$doxyfw_group_pid" 2>/dev/null || true
                fi
                exit "$exit_code"
            }

            trap 'forward_group_signal TERM 130' INT
            trap 'forward_group_signal TERM 143' TERM
            trap 'forward_group_signal HUP 129' HUP
            DOXYFW_PROCESS_GROUP=1 setsid --wait "${BASH:-/bin/bash}" "$0" "$@" &
            doxyfw_group_pid="$!"
            if wait "$doxyfw_group_pid"; then
                doxyfw_group_exit=0
            else
                doxyfw_group_exit=$?
            fi
            trap - INT TERM HUP
            exit "$doxyfw_group_exit"
            ;;
    esac
fi

case "$(uname -s 2>/dev/null)" in
    MINGW* | MSYS* | CYGWIN*) doxyfw_is_windows=1 ;;
    *) doxyfw_is_windows=0 ;;
esac

run_tmp_root=""
lock_dir=""
cleanup_done=0
temp_doxyfile=""
warn_logfile=""
normalize_warn_log=""
normalize_warn_extract=""
dependency_warn_log=""
dependency_warn_extract=""
backslash_warn_log=""
undoc_doxyfile=""
undoc_warn_log=""
undoc_warn_extract=""
managed_child_pid=""

# Windows では bash がフォアグラウンドの子プロセスの終了までトラップの実行を
# 保留するため、doxygen などの長時間処理をフォアグラウンドで実行すると
# シグナルを受けても後処理を開始できない。バックグラウンドで起動して wait で
# 待つことで、シグナル受信時に即座にトラップを実行できるようにする。
# see: https://www.gnu.org/software/bash/manual/html_node/Signals.html
# Linux では setsid によるプロセス グループ配送が機能するため従来どおり
# フォアグラウンドで実行する。
run_interruptible() {
    local rc=0

    if [ "$doxyfw_is_windows" -eq 1 ]; then
        "$@" &
        managed_child_pid=$!
        wait "$managed_child_pid"
        rc=$?
        managed_child_pid=""
    else
        "$@"
        rc=$?
    fi
    return "$rc"
}

cleanup() {
    if [ "$cleanup_done" -eq 1 ]; then
        return 0
    fi
    cleanup_done=1

    # 管理下の子プロセスが実行中なら先に終了する。子プロセスが run_tmp_root
    # 配下のファイルを開いたままだと Windows では rm -rf が失敗するため、
    # 一時領域の削除より前に行う必要がある。
    if [ -n "$managed_child_pid" ] && kill -0 "$managed_child_pid" 2>/dev/null; then
        if [ "$doxyfw_is_windows" -eq 1 ] && command -v taskkill.exe >/dev/null 2>&1; then
            managed_child_winpid="$managed_child_pid"
            # MSYS の pid は Windows の pid と一致しない場合があるため変換する。
            # see: https://cygwin.com/cygwin-ug-net/proc.html
            if [ -r "/proc/$managed_child_pid/winpid" ]; then
                managed_child_winpid=$(cat "/proc/$managed_child_pid/winpid" 2>/dev/null || printf '%s' "$managed_child_pid")
            fi
            MSYS2_ARG_CONV_EXCL='*' taskkill.exe /PID "$managed_child_winpid" /T /F >/dev/null 2>&1 || true
        else
            kill -KILL "$managed_child_pid" 2>/dev/null || true
        fi
        wait "$managed_child_pid" 2>/dev/null || true
        managed_child_pid=""
    fi

    rm -f "$temp_doxyfile" "$warn_logfile" \
        "$normalize_warn_log" "$normalize_warn_extract" \
        "$dependency_warn_log" "$dependency_warn_extract" \
        "$backslash_warn_log" \
        "$undoc_doxyfile" "$undoc_warn_log" "$undoc_warn_extract"
    if [ -n "${SKIP_MARKER:-}" ]; then
        rm -f "$SKIP_MARKER"
    fi
    # 削除するのは本実行が作成したロックと一時領域だけとする。共有の親
    # ディレクトリ (DOXYFW_LOCK_ROOT、DOXYFW_TMP_ROOT/<key>、DOXYFW_TMP_ROOT) は
    # 空でも残す。並列実行中の別の実行が mkdir -p で親を作成してから配下を
    # 作成するまでの間に親を削除すると、ロック取得が永久に待機し、一時領域の
    # 作成が失敗するため。
    if [ -n "$lock_dir" ] && [ -d "$lock_dir" ]; then
        rmdir "$lock_dir" 2>/dev/null || true
    fi
    if [ -n "$run_tmp_root" ] && [ -d "$run_tmp_root" ]; then
        rm -rf "$run_tmp_root"
    fi
}

on_signal() {
    local signal_exit="$1"
    trap - INT TERM HUP
    exit "$signal_exit"
}

acquire_lock() {
    lock_path="$DOXYFW_LOCK_ROOT/$DOXYFW_RUNTIME_KEY.lock"
    mkdir -p "$DOXYFW_LOCK_ROOT"
    while ! mkdir "$lock_path" 2>/dev/null; do
        # 親ディレクトリが外部 (/tmp の定期清掃など) で削除された場合に
        # 無言で待ち続けないよう作り直す
        [ -d "$DOXYFW_LOCK_ROOT" ] || mkdir -p "$DOXYFW_LOCK_ROOT"
        sleep 0.05
    done
    lock_dir="$lock_path"
}

to_doxygen_path() {
    path_value="$1"

    if command -v cygpath >/dev/null 2>&1; then
        cygpath -m "$path_value"
    else
        printf '%s\n' "$path_value"
    fi
}

replace_dir() {
    stage_dir="$1"
    final_dir="$2"
    parent_dir=$(dirname "$final_dir")
    backup_dir="$final_dir.doxyfw-old.$PPID.$RANDOM"

    if [ ! -d "$stage_dir" ]; then
        echo "ERROR: Staged Doxygen output does not exist: $stage_dir" >&2
        return 1
    fi

    mkdir -p "$parent_dir"
    rm -rf "$backup_dir"
    if [ -d "$final_dir" ]; then
        mv "$final_dir" "$backup_dir"
    fi
    if [ -d "$stage_dir" ]; then
        mv "$stage_dir" "$final_dir"
    fi
    rm -rf "$backup_dir"
}

capture_doxygen_warn_log() {
    local mode="$1"
    local src_log="$2"
    local dst_warn="$3"

    # Doxygen 専用の WARN_LOGFILE は、キーワード抽出ではなく CR と ANSI
    # エスケープ シーケンスだけを除去して全行を取り込む。
    # 欠落検出の追記時は、字下げのない先頭行と続く字下げ行を 1 レコードとして、
    # 通常の生成に全体が一致するレコードだけを除外する。
    python3 - "$mode" "$src_log" "$dst_warn" <<'PY'
from pathlib import Path
import re
import sys

mode, src_arg, dst_arg = sys.argv[1:]
src_path = Path(src_arg)
dst_path = Path(dst_arg)

ansi_re = re.compile(r"\x1b\[[0-9;]*[mK]")


def clean_text(raw: str) -> str:
    return ansi_re.sub("", raw.replace("\r", ""))


def split_records(text: str) -> list[str]:
    records: list[list[str]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        if line[0].isspace():
            if records:
                records[-1].append(line)
            else:
                records.append([line])
        else:
            records.append([line])
    return ["\n".join(rec) for rec in records]


def read_raw_text(path: Path) -> str:
    # Windows の既定の universal newlines では \r\r\n が \n\n に化けるため、
    # 改行を変換せずに読んでから CR を除去する。
    # Path.read_text の newline 引数は Python 3.13 以降のため open を使う。
    if not path.is_file():
        return ""
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


raw_src = read_raw_text(src_path)
cleaned = clean_text(raw_src)

if mode == "capture":
    if cleaned.strip():
        if not cleaned.endswith("\n"):
            cleaned += "\n"
        with open(dst_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(cleaned)
    elif dst_path.exists():
        dst_path.unlink()
elif mode == "append":
    undoc_records = split_records(cleaned)
    if not undoc_records:
        sys.exit(0)
    existing_text = clean_text(read_raw_text(dst_path))
    existing_records = set(split_records(existing_text))
    to_add = [rec for rec in undoc_records if rec not in existing_records]
    if not to_add:
        sys.exit(0)
    prefix = ""
    if existing_text and not existing_text.endswith("\n"):
        prefix = "\n"
    with open(dst_path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(prefix + "\n".join(to_add) + "\n")
else:
    print(f"ERROR: unknown warn capture mode: {mode}", file=sys.stderr)
    sys.exit(1)
PY
}

replace_warn_file() {
    stage_file="$1"
    final_file="$2"

    if [ -s "$stage_file" ]; then
        mv "$stage_file" "$final_file"
    else
        rm -f "$final_file"
        rm -f "$stage_file"
    fi
}

parse_yaml_config_value() {
    config_file="$1"
    key="$2"

    if [ ! -f "$config_file" ]; then
        return
    fi

    awk -v k="$key" 'BEGIN { FS=":" } $1 == k { sub(/[ \t]*#.*$/, "", $2); sub(/^[ \t]+/, "", $2); print $2; exit }' "$config_file"
}

remove_obsolete_outputs() {
    rm -rf "$DOCS_DOXYGEN_DIR" "$DOCS_DOXYBOOK2_DIR"
    rm -f "$DOXY_WARN_OUTPUT"
    if [ -n "$APP_DOCS_DIR" ]; then
        rmdir "$APP_DOCS_DIR" 2>/dev/null || true
    fi
    rmdir "$WORKSPACE_DIR/pages/doxygen" 2>/dev/null || true
    rmdir "$WORKSPACE_DIR/docs/doxybook2" 2>/dev/null || true
}

prepare_doxyfile() {
    local input_doxyfile="$1"
    local output_file="$2"
    local warn_logfile_doxy="$3"
    local xml_work_dir_doxy="$4"
    local docs_doxygen_stage_dir_doxy="$5"
    local workspace_caller="" workspace_long=""

    # MSYS の bash から起動した Doxygen は、8.3 形式の短い名前 (RUNNER~1 など) の
    # ディレクトリへ cd しても、長い形式のカレント ディレクトリで実行される。
    # 短い名前のまま指定した INPUT は、既定の STRIP_FROM_PATH (カレント ディレクトリ) や
    # USE_MDFILE_AS_MAINPAGE の相対パスと一致しないため、ワークスペースの表記を長い形式へ揃える。
    # see: https://www.doxygen.nl/manual/config.html#cfg_strip_from_path
    if command -v cygpath >/dev/null 2>&1; then
        workspace_caller=$(cygpath -m "$WORKSPACE_DIR")
        workspace_long=$(cygpath -l -m "$WORKSPACE_DIR")
        if [ "$workspace_caller" = "$workspace_long" ]; then
            workspace_caller=""
            workspace_long=""
        fi
    fi

    # Doxygen の値とフィルター コマンドの引数をそれぞれ引用する。
    # 置換するパスに & があっても sed の置換構文として解釈されないようにする。
    python3 - "$input_doxyfile" "$output_file" "$warn_logfile_doxy" \
        "$xml_work_dir_doxy" "$docs_doxygen_stage_dir_doxy" "$INPUT_FILTER_ABS" \
        "$workspace_caller" "$workspace_long" <<'PY'
from pathlib import Path
import re
import sys

input_file, output_file, warn, xml, stage, input_filter, workspace_caller, workspace_long = sys.argv[1:]

def quote(value):
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'

values = {
    "OUTPUT_DIRECTORY": stage + "/",
    "XML_OUTPUT": xml,
    "GENERATE_TAGFILE": xml + "/doxyfw.tag",
    "INPUT_FILTER": 'python3 "' + input_filter + '"',
    "WARN_LOGFILE": warn,
}
text = Path(input_file).read_text(encoding="utf-8")
if workspace_caller:
    # 区切りの後に続く場合だけ置き換え、別のディレクトリ名の一部には一致させない。
    text = re.sub(re.escape(workspace_caller) + r"(?=[/\"\s]|$)", lambda match: workspace_long, text)
for key, value in values.items():
    text = re.sub(r"(?m)^(" + key + r"\s*=).*$", lambda match: match[1] + " " + quote(value), text)
# Path.write_text の newline 引数は Python 3.10 以降のため、open で書き出す。
with open(output_file, "w", encoding="utf-8", newline="\n") as handle:
    handle.write(text)
PY
}

trap cleanup EXIT
trap 'on_signal 130' INT
trap 'on_signal 143' TERM
trap 'on_signal 129' HUP

tmp_base_dir="$DOXYFW_TMP_ROOT/$DOXYFW_RUNTIME_KEY"
mkdir -p "$tmp_base_dir"
run_tmp_root=$(mktemp -d "$tmp_base_dir/run.XXXXXX") || exit 1

xml_work_dir="$run_tmp_root/xml"
docs_doxygen_stage_dir="$run_tmp_root/doxygen"
docs_doxybook2_stage_dir="$run_tmp_root/doxybook2"
doxy_warn_stage="$run_tmp_root/$DOXY_WARN_BASENAME"

mkdir -p "$xml_work_dir" "$docs_doxygen_stage_dir"
rm -f "$doxy_warn_stage"

xml_work_dir_doxy=$(to_doxygen_path "$xml_work_dir")
docs_doxygen_stage_dir_doxy=$(to_doxygen_path "$docs_doxygen_stage_dir")

if ! command -v doxygen >/dev/null 2>&1; then
    echo "Warning: doxygen command not found. Skipping documentation generation."
    acquire_lock
    remove_obsolete_outputs
    exit 0
fi

if [ -f "$DOXYFILE_PART" ]; then
    echo "Merging $DOXYFILE_PART..."
    temp_doxyfile=$(mktemp)
    warn_logfile=$(mktemp)
    cat "$MAKEFILE_DIR/Doxyfile" "$DOXYFILE_PART" > "$temp_doxyfile" || exit 1
    temp_doxyfile_modified=$(mktemp)
    : > "$warn_logfile"
    warn_logfile_doxy=$(to_doxygen_path "$warn_logfile")
    prepare_doxyfile "$temp_doxyfile" "$temp_doxyfile_modified" "$warn_logfile_doxy" "$xml_work_dir_doxy" "$docs_doxygen_stage_dir_doxy" || exit 1
    rm -f "$temp_doxyfile"
    temp_doxyfile="$temp_doxyfile_modified"
else
    temp_doxyfile=$(mktemp)
    warn_logfile=$(mktemp)
    : > "$warn_logfile"
    warn_logfile_doxy=$(to_doxygen_path "$warn_logfile")
    prepare_doxyfile "$MAKEFILE_DIR/Doxyfile" "$temp_doxyfile" "$warn_logfile_doxy" "$xml_work_dir_doxy" "$docs_doxygen_stage_dir_doxy" || exit 1
fi

# Doxygen の制約により、入力ファイルのパスは ASCII だけに限る。
# Windows の Doxygen は INPUT_FILTER の起動時に UTF-8 のパスを ANSI 版の _popen へ渡すため、
# 非 ASCII のパスでは Doxygen が強制終了するか、ファイルの内容が警告なしに欠落する。
# 詳細と根拠は check-input-filenames.py の冒頭を参照。
python3 "$MAKEFILE_DIR/bin_internal/check-input-filenames.py" "$temp_doxyfile" "$DOXYGEN_RUNDIR" || exit $?

# Doxygen が読む C/C++ のコメントから、バックスラッシュのために表示が崩れる記載を検出する。
# 指摘があっても生成は続ける。検査が失敗した場合は、指摘がない状態と区別するために 0 以外を返す。
run_backslash_check() {
    backslash_warn_log=$(mktemp)
    python3 "$MAKEFILE_DIR/bin/check-doxygen-backslash.py" \
        --doxyfile "$temp_doxyfile" --run-dir "$DOXYGEN_RUNDIR" > "$backslash_warn_log" || return $?
    "$DOXY_WARNING_COLORIZE" < "$backslash_warn_log" || true
    capture_doxygen_warn_log append "$backslash_warn_log" "$doxy_warn_stage" || return $?
    rm -f "$backslash_warn_log"
    return 0
}

# 公開ヘッダーの説明の欠落を検出する Doxygen 実行の対象かどうかを返す。
# 公開用の生成単位 (Doxyfile.part.public、または分割しない Doxyfile.part) だけを対象とし、
# 内部用 (Doxyfile.part.internal) とワークスペース直下の実行は対象外とする。
undoc_check_enabled() {
    [ -n "$CATEGORY" ] || return 1
    case "$(basename "$DOXYFILE_PART")" in
        Doxyfile.part | Doxyfile.part.public) ;;
        *) return 1 ;;
    esac
    [ -f "$DOXYFILE_PART" ] || return 1
    [ -d "$DOXYGEN_RUNDIR/include" ] || return 1
    # 公開ヘッダーが 1 件もない場合は実行しない。
    [ -n "$(find "$DOXYGEN_RUNDIR/include" \( -name '*.h' -o -name '*.hpp' \) -print -quit 2>/dev/null)" ] || return 1
    return 0
}

# 公開ヘッダー (prod/include) だけを入力にして、説明の欠落の警告だけを集める。
# 既存の生成物 (HTML、XML、タグ ファイル) は生成せず、警告を doxy_warn_stage へ追記する。
# 設定はベースの Doxyfile と対象の Doxyfile.part に、検出用の上書きを重ねて作る。
# 上書きは prepare_doxyfile の後に追記するため、出力先の置換の影響を受けない。
run_undoc_check() {
    local undoc_out_dir="$run_tmp_root/undoc-check"
    local undoc_out_dir_doxy undoc_warn_log_doxy

    undoc_check_enabled || return 0

    mkdir -p "$undoc_out_dir"
    undoc_out_dir_doxy=$(to_doxygen_path "$undoc_out_dir")
    undoc_doxyfile=$(mktemp)
    undoc_warn_log=$(mktemp)
    undoc_warn_extract=$(mktemp)
    : > "$undoc_warn_log"
    undoc_warn_log_doxy=$(to_doxygen_path "$undoc_warn_log")

    local undoc_merged
    undoc_merged=$(mktemp)
    cat "$MAKEFILE_DIR/Doxyfile" "$DOXYFILE_PART" > "$undoc_merged" || return 1
    prepare_doxyfile "$undoc_merged" "$undoc_doxyfile" "$undoc_warn_log_doxy" "$undoc_out_dir_doxy" "$undoc_out_dir_doxy" || { rm -f "$undoc_merged"; return 1; }
    rm -f "$undoc_merged"

    # MACRO_EXPANSION などで、ヘッダー自身が定義する修飾マクロ (CPLAT_EXPORT、CPLAT_API、
    # CJSON_PUBLIC(type) など) を展開する。展開しないと、マクロ修飾の void 関数を
    # 「戻り値の説明がない」と誤検出し、CJSON_PUBLIC(type) の関数名を読み違える。
    # ヘッダーは DOXYGEN 定義時の分岐で空に展開する定義を持つため、app 固有の指定は不要となる。
    # INPUT は DOXYGEN_RUNDIR (prod) からの相対パスで指定し、空白を含む配置先でも安全にする。
    cat >> "$undoc_doxyfile" <<'EOT'

# ---- 公開ヘッダーの説明の欠落の検出用の上書き (run_doxyfw_make.sh) ----
INPUT                  = include
FILE_PATTERNS          = *.h *.hpp
RECURSIVE              = YES
USE_MDFILE_AS_MAINPAGE =
IMAGE_PATH             =
EXTRACT_ALL            = NO
WARNINGS               = YES
WARN_IF_UNDOCUMENTED   = YES
WARN_NO_PARAMDOC       = YES
WARN_IF_UNDOC_ENUM_VAL = YES
WARN_AS_ERROR          = NO
MACRO_EXPANSION        = YES
EXPAND_ONLY_PREDEF     = NO
SEARCH_INCLUDES        = YES
INCLUDE_PATH           = include
GENERATE_HTML          = NO
GENERATE_XML           = NO
GENERATE_LATEX         = NO
GENERATE_TAGFILE       =
HAVE_DOT               = NO
QUIET                  = YES
EOT

    python3 "$MAKEFILE_DIR/bin_internal/check-input-filenames.py" "$undoc_doxyfile" "$DOXYGEN_RUNDIR" || return $?

    run_undoc_pass() {
        (
            cd "$DOXYGEN_RUNDIR" &&
            doxygen "$undoc_doxyfile" > /dev/null 2> "$undoc_stderr"
        )
    }
    # 出力形式を生成しない設定のため、Doxygen は「No output formats selected」を標準エラーへ出す。
    # 検出が目的の設定なので、この通知だけを除いて残りを表示する。
    local undoc_stderr="$undoc_out_dir/stderr.txt"
    run_interruptible run_undoc_pass
    local undoc_exit=$?
    if [ -s "$undoc_stderr" ]; then
        grep -v 'No output formats selected' "$undoc_stderr" >&2 || true
    fi
    if [ $undoc_exit -ne 0 ]; then
        return $undoc_exit
    fi

    "$DOXY_WARNING_COLORIZE" < "$undoc_warn_log" || true
    capture_doxygen_warn_log append "$undoc_warn_log" "$doxy_warn_stage" || return $?
    rm -f "$undoc_doxyfile" "$undoc_warn_log" "$undoc_warn_extract"
    return 0
}

run_doxygen_pass() {
    (
        cd "$DOXYGEN_RUNDIR" &&
        doxygen "$temp_doxyfile" > >("$MAKEFILE_DIR/bin_internal/doxygen-colorize-output.sh")
    )
}

run_interruptible run_doxygen_pass
doxygen_exit=$?
"$DOXY_WARNING_COLORIZE" < "$warn_logfile" || true
capture_doxygen_warn_log capture "$warn_logfile" "$doxy_warn_stage" || exit $?
fatal_warning=0
if [ -s "$doxy_warn_stage" ] && grep -Fq "is ambiguous" "$doxy_warn_stage"; then
    fatal_warning=1
fi
rm -f "$warn_logfile"
if [ $doxygen_exit -ne 0 ]; then
    exit $doxygen_exit
fi
if [ $fatal_warning -ne 0 ]; then
    exit $fatal_warning
fi

run_backslash_check
backslash_check_exit=$?
if [ $backslash_check_exit -ne 0 ]; then
    echo "ERROR: check-doxygen-backslash.py failed (exit code $backslash_check_exit)." >&2
    exit $backslash_check_exit
fi
rm -f "$temp_doxyfile"

run_undoc_check
undoc_check_exit=$?
if [ $undoc_check_exit -ne 0 ]; then
    exit $undoc_check_exit
fi

if [ -f "$xml_work_dir/index.xml" ] && grep -q '<compound ' "$xml_work_dir/index.xml"; then
    normalize_warn_log=$(mktemp)
    normalize_warn_extract=$(mktemp)
    python3 "$FUNCTION_REFERENCE_NORMALIZER" "$xml_work_dir" 2> "$normalize_warn_log"
    normalize_exit=$?
    if [ -s "$normalize_warn_log" ]; then
        "$DOXY_WARNING_COLORIZE" < "$normalize_warn_log" || true
    fi
    if [ -x "$EXTRACT_DOXY_WARNINGS" ]; then
        "$EXTRACT_DOXY_WARNINGS" "$normalize_warn_log" "$normalize_warn_extract"
        if [ -s "$normalize_warn_extract" ]; then
            cat "$normalize_warn_extract" >> "$doxy_warn_stage"
        fi
    fi
    rm -f "$normalize_warn_log" "$normalize_warn_extract"
    if [ $normalize_exit -ne 0 ]; then
        exit $normalize_exit
    fi

    dependency_warn_log=$(mktemp)
    dependency_warn_extract=$(mktemp)
    # 対象 Doxyfile.part の所在ディレクトリを渡し、その所属 Git のブランチ名と
    # コミット ハッシュを対象欄へ付加する (Git 管理下でない場合は非表示)。
    dependency_source_dir=""
    if [ -f "$DOXYFILE_PART" ]; then
        dependency_source_dir=$(dirname "$DOXYFILE_PART")
    fi
    dependency_git_link_host_provider=$(parse_yaml_config_value "$WORKSPACE_DIR/.vscode/git_link.yaml" "gitLinkHostProvider")
    export GIT_LINK_HOST_PROVIDER="$dependency_git_link_host_provider"
    python3 "$DEPENDENCY_REPORT_GENERATOR" "$xml_work_dir" "$docs_doxygen_stage_dir/dependency" "$CATEGORY_ID" "$dependency_source_dir" "$DEPENDENCY_PAGE_TEMPLATE" "$DEPENDENCY_PAGE_LANGS" 2> "$dependency_warn_log"
    dependency_report_exit=$?
    if [ -s "$dependency_warn_log" ]; then
        "$DOXY_WARNING_COLORIZE" < "$dependency_warn_log" || true
    fi
    if [ -x "$EXTRACT_DOXY_WARNINGS" ]; then
        "$EXTRACT_DOXY_WARNINGS" "$dependency_warn_log" "$dependency_warn_extract"
        if [ -s "$dependency_warn_extract" ]; then
            cat "$dependency_warn_extract" >> "$doxy_warn_stage"
        fi
    fi
    rm -f "$dependency_warn_log" "$dependency_warn_extract"
    if [ $dependency_report_exit -ne 0 ]; then
        exit $dependency_report_exit
    fi
fi

rm -f "$SKIP_MARKER"
if ! command -v doxybook2 >/dev/null 2>&1; then
    echo "Warning: doxybook2 command not found. Skipping Markdown generation."
    touch "$SKIP_MARKER"
elif [ ! -f "$xml_work_dir/index.xml" ] || ! grep -q '<compound ' "$xml_work_dir/index.xml"; then
    echo "Info: No compound elements found in $xml_work_dir/index.xml. Skipping Markdown generation."
    touch "$SKIP_MARKER"
fi

run_markdown_make() {
    "$MARKDOWN_MAKE" -C "$MAKEFILE_DIR" markdown-generation \
        DOXYFW_XML_WORK_DIR="$xml_work_dir" \
        DOCS_DOXYBOOK2_DIR="$docs_doxybook2_stage_dir" \
        DOXY_WARN_OUTPUT="$doxy_warn_stage"
}

if [ ! -f "$SKIP_MARKER" ]; then
    run_interruptible run_markdown_make
    markdown_exit=$?
    if [ $markdown_exit -ne 0 ]; then
        exit $markdown_exit
    fi
else
    rm -rf "$docs_doxybook2_stage_dir"
    rm -rf "$xml_work_dir"
fi
rm -f "$SKIP_MARKER"

# 公開置換の途中でシグナルの trap が実行されると、退避の mv と差し替えの
# mv の間で中断した場合に、公開済み出力が退避ディレクトリに残ったまま
# 公開先から消失する。置換の区間ではシグナルを記録するだけにとどめ、
# 置換の完了後に改めて処理する。区間の内容は mv と rm だけであり、
# 短時間で完了するため中断の応答性への影響は小さい。
publish_pending_signal=""
trap 'publish_pending_signal=130' INT
trap 'publish_pending_signal=143' TERM
trap 'publish_pending_signal=129' HUP
acquire_lock
replace_dir "$docs_doxygen_stage_dir" "$DOCS_DOXYGEN_DIR" || exit $?
if [ -d "$docs_doxybook2_stage_dir" ]; then
    replace_dir "$docs_doxybook2_stage_dir" "$DOCS_DOXYBOOK2_DIR" || exit $?
else
    rm -rf "$DOCS_DOXYBOOK2_DIR"
fi
replace_warn_file "$doxy_warn_stage" "$DOXY_WARN_OUTPUT"
if [ -n "$APP_DOCS_DIR" ]; then
    rmdir "$APP_DOCS_DIR" 2>/dev/null || true
fi
trap 'on_signal 130' INT
trap 'on_signal 143' TERM
trap 'on_signal 129' HUP
if [ -n "$publish_pending_signal" ]; then
    on_signal "$publish_pending_signal"
fi
