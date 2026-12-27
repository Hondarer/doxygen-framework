#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
generate-dependency-report.py - Doxygen XML から依存関係レポートを生成する

使用方法:
    python3 generate-dependency-report.py <xml_directory> <output_directory> [category_id]
"""

from __future__ import annotations

import csv
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Set, Tuple, Union

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")


SCRIPT_DIR = Path(__file__).resolve().parent
GRAPH_ASSETS = (
    "cytoscape.min.js",
    "cytoscape.LICENSE.txt",
    "webcola.min.js",
    "webcola.LICENSE.txt",
    "cytoscape-cola.js",
    "cytoscape-cola.LICENSE.txt",
)


@dataclass(frozen=True)
class DefinitionLocation:
    file: str
    line: int


def normalize_path(path_text: str) -> str:
    return path_text.replace("\\", "/")


def parse_int(value: Optional[str]) -> Optional[int]:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return None


def xml_files(xml_dir: Path) -> Iterable[Path]:
    for path in sorted(xml_dir.glob("*.xml")):
        # 目次の 2 つだけを除く。index.c のようなソースの XML も、index で始まる名前になる。
        if path.name in ("index.xml", "indexpage.xml"):
            continue
        yield path


def find_text(element: ET.Element, name: str) -> str:
    child = element.find(name)
    if child is None or child.text is None:
        return ""
    return child.text.strip()


def xml_inner_text(element: Optional[ET.Element]) -> str:
    if element is None:
        return ""
    return "".join(element.itertext()).strip()


def build_html_url(compound_id: str, func_id: str) -> str:
    if compound_id == "" or func_id == "":
        return ""
    prefix = compound_id + "_1"
    if func_id.startswith(prefix):
        anchor = func_id[len(prefix):]
    else:
        anchor = func_id
    return f"../{compound_id}.html#{anchor}"


def build_source_url(compound_id: str, line: Optional[int]) -> str:
    if compound_id == "" or line is None:
        return ""
    return f"../{compound_id}_source.html#l{line:05d}"


def build_file_html_url(compound_id: str) -> str:
    if compound_id == "":
        return ""
    return f"../{compound_id}.html"


def build_file_source_url(compound_id: str) -> str:
    if compound_id == "":
        return ""
    return f"../{compound_id}_source.html"


class GitUrlResolver:
    def __init__(self, source_dir: Optional[Path]):
        self.source_dir = source_dir
        self.repo = self._run_git("rev-parse", "--show-toplevel") if source_dir is not None else ""
        self.remote_url = self._run_git("config", "--get", "remote.origin.url") if self.repo else ""
        self.base_url = ""
        self.provider = ""
        self.file_cache: Dict[str, str] = {}
        if self.remote_url:
            self.base_url, self.provider = self._build_remote_base(self.remote_url)

    def _run_git(self, *args: str) -> str:
        if self.source_dir is None:
            return ""
        try:
            result = subprocess.run(
                ["git", "-C", str(self.source_dir), *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except OSError:
            return ""
        if result.returncode != 0:
            return ""
        return result.stdout.strip()

    def _run_repo_git(self, *args: str) -> str:
        if not self.repo:
            return ""
        try:
            result = subprocess.run(
                ["git", "-C", self.repo, *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except OSError:
            return ""
        if result.returncode != 0:
            return ""
        return result.stdout.strip()

    @staticmethod
    def _detect_provider(host: str) -> Tuple[str, str]:
        for entry in os.environ.get("GIT_LINK_HOST_PROVIDER", "").split():
            entry_host, sep, entry_value = entry.partition("=")
            if sep != "=" or entry_host != host:
                continue
            provider, at, webhost = entry_value.partition("@")
            if at == "@":
                return provider, webhost
            return entry_value, ""
        if host == "github.com":
            return "github", ""
        if host == "gitlab.com" or "gitlab" in host:
            return "gitlab", ""
        if "gitbucket" in host:
            return "gitbucket", ""
        return "git", ""

    @classmethod
    def _build_remote_base(cls, remote_url: str) -> Tuple[str, str]:
        url = remote_url.rstrip("/")
        if url.endswith(".git"):
            url = url[:-4]

        base = ""
        host = ""
        if re.match(r"^https?://", url):
            base = url
            rest = re.sub(r"^https?://", "", url)
            host = rest.split("/", 1)[0]
        elif url.startswith("ssh://"):
            rest = url[len("ssh://"):]
            rest = rest.split("@", 1)[-1]
            host_part, _, path_part = rest.partition("/")
            host = host_part.split(":", 1)[0]
            if path_part:
                base = f"https://{host}/{path_part}"
        elif re.match(r"^[^/]+@[^/]+:", url):
            rest = url.split("@", 1)[1]
            host, _, path_part = rest.partition(":")
            if path_part:
                base = f"https://{host}/{path_part}"
        if not base or not host:
            return "", ""

        provider, webhost = cls._detect_provider(host)
        if webhost:
            base = base.replace(host, webhost, 1)
        return base, provider

    def url_for(self, file_path: str, line: Optional[int] = None) -> str:
        if not self.repo or not self.base_url or self.source_dir is None:
            return ""
        if not file_path:
            return ""
        cached = self.file_cache.get(file_path)
        if cached is None:
            cached = self._file_url(file_path)
            self.file_cache[file_path] = cached
        if not cached or line is None:
            return cached
        return f"{cached}#L{line}"

    def _file_url(self, file_path: str) -> str:
        candidate = self.source_dir / file_path
        try:
            rel = candidate.resolve().relative_to(Path(self.repo).resolve()).as_posix()
        except ValueError:
            rel = self._run_git("ls-files", "--full-name", "--", str(candidate)).splitlines()[0:1]
            if not rel:
                return ""
            rel = rel[0]
        if not rel:
            return ""
        if not self._is_tracked(rel):
            return ""
        if self._is_ignored(rel):
            return ""
        ref = self._run_repo_git("log", "-1", "--format=%H", "--", rel)
        if not ref:
            return ""
        encoded_rel = urllib.parse.quote(rel, safe="/")
        if self.provider == "gitlab":
            return f"{self.base_url}/-/blob/{ref}/{encoded_rel}"
        return f"{self.base_url}/blob/{ref}/{encoded_rel}"

    def _is_tracked(self, rel: str) -> bool:
        if self.source_dir is None:
            return False
        try:
            result = subprocess.run(
                ["git", "-C", self.repo, "ls-files", "--error-unmatch", "--", rel],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except OSError:
            return False
        return result.returncode == 0

    def _is_ignored(self, rel: str) -> bool:
        if self.source_dir is None:
            return False
        try:
            result = subprocess.run(
                ["git", "-C", self.repo, "check-ignore", "-q", "--", rel],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except OSError:
            return False
        return result.returncode == 0


HEADER_EXTENSIONS = (".h", ".hpp", ".hxx", ".hh")
SOURCE_EXTENSIONS = (".c", ".cpp", ".cxx", ".cc", ".cs")
PLATFORM_NAMES = ("linux", "windows")


def is_header_path(path: str) -> bool:
    return path.lower().endswith(HEADER_EXTENSIONS)


def is_source_path(path: str) -> bool:
    return path.lower().endswith(SOURCE_EXTENSIONS)


def source_definition_area_rank(path: str) -> int:
    area = path_area(path)
    if area == "libsrc":
        return 0
    if area == "include_internal":
        return 1
    if area == "src":
        return 2
    return 3


def file_platform(path: str) -> str:
    """ファイル名が示す OS の名前を返す。OS を示さない場合は空文字列を返す。"""
    name = Path(path).name.lower()
    for platform in PLATFORM_NAMES:
        if "_{}.".format(platform) in name:
            return platform
    return ""


def source_definition_platform_rank(path: str) -> int:
    platform = file_platform(path)
    return PLATFORM_NAMES.index(platform) if platform else len(PLATFORM_NAMES)


def source_definition_sort_key(location: DefinitionLocation) -> Tuple[int, int, str, int]:
    return (
        source_definition_area_rank(location.file),
        source_definition_platform_rank(location.file),
        location.file,
        location.line,
    )


# 関数定義行で関数名の前に置けるのは、型名と修飾子 (識別子) の並びと、任意のポインター
# 記号だけである。C++ の修飾名を許容するため "::" も認める。
# 呼び出し行の前置き (キャスト "(void)"、メンバー アクセス "cfg."、間接参照 "p->"、
# 代入 "rc ="、引数の区切り "foo(a," など) はいずれもこの形にならないため、これを
# 満たすことを要求すると、定義行と呼び出し行を区別できる。
_DEFINITION_PREFIX_RE = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*(?:(?:::|[\s*&]+)[A-Za-z_][A-Za-z0-9_]*)*[\s*&]*(?:::)?$"
)

# 前置きが識別子の並びに見えても、文の開始キーワードであれば定義ではない。
_STATEMENT_KEYWORDS: frozenset = frozenset({
    "if", "else", "for", "while", "do", "switch", "case", "default",
    "return", "goto", "break", "continue", "sizeof", "typeof",
})

_DEFINITION_PREFIX_SPLIT_RE = re.compile(r"[\s*&]+|::")


def is_definition_reference_line(line_text: str, function_name: str) -> bool:
    """programlisting の 1 行が、関数定義の開始行かどうかを判定する。

    Doxygen の programlisting には定義行と呼び出し行の区別がないため、行の字面から
    判定する。複数行にまたがる呼び出しの継続行は行内に ";" を持たず、定義行と同じく
    「関数名 + (」の形になるため、前置きの形で区別する。
    """
    text = " ".join(line_text.strip().split())
    if text == "" or function_name == "" or ";" in text:
        return False

    # 前置きに直前の区切り文字を含めるため、関数名そのものの開始位置を取る。
    # 区切り文字を落とすと "cfg.xLog(" の前置きが "cfg" となり、識別子の並びと
    # 区別できなくなる。
    match = re.search(
        r"(?:^|(?<=[^A-Za-z0-9_]))" + re.escape(function_name) + r"\s*\(", text
    )
    if match is None:
        return False

    prefix = text[: match.start()].strip()
    if prefix == "":
        return False
    if _DEFINITION_PREFIX_RE.match(prefix) is None:
        return False
    if any(
        token in _STATEMENT_KEYWORDS
        for token in _DEFINITION_PREFIX_SPLIT_RE.split(prefix)
        if token
    ):
        return False
    return True


def choose_definition_location(candidates: List[DefinitionLocation]) -> Optional[DefinitionLocation]:
    if not candidates:
        return None
    return min(candidates, key=source_definition_sort_key)


# ---------------------------------------------------------------------------
# XML の読み込み
#
# XML は 1 回だけ読み、要素と依存を作るのに必要な情報を取り出した後に破棄する。
# ---------------------------------------------------------------------------

TYPE_COMPOUND_KINDS = ("struct", "union", "class", "interface")


@dataclass(frozen=True)
class SourceRef:
    """ソースの 1 行に付いた参照。start は、行の文字列での参照の開始位置。"""

    refid: str
    text: str
    start: int


@dataclass
class SourceLine:
    number: Optional[int]
    text: str
    refs: List[SourceRef]


@dataclass
class XmlEnumValue:
    key: str
    name: str
    initializer: str


@dataclass
class XmlMember:
    """memberdef の 1 個。同じ id が複数のページに出る場合は 1 個にまとめる。"""

    id: str
    kind: str
    name: str
    qualified_name: str
    compound_id: str
    compound_kind: str
    prot: str
    is_static: bool
    is_extern: bool
    is_constexpr: bool
    args: str
    type_text: str
    type_refs: List[str]
    param_refs: List[str]
    initializer_refs: List[str]
    enum_values: List[XmlEnumValue]
    references: List[Tuple[str, str]]
    file: str
    line: Optional[int]
    decl_file: str
    decl_line: Optional[int]
    body_file: str
    body_start: Optional[int]
    body_end: Optional[int]
    brief: str
    group_ids: Set[str] = field(default_factory=set)


@dataclass
class XmlCompound:
    """型 (struct、union、class、interface) の compounddef。"""

    id: str
    kind: str
    name: str
    prot: str
    file: str
    line: Optional[int]
    body_file: str
    body_start: Optional[int]
    body_end: Optional[int]
    brief: str
    base_refs: List[str]
    group_ids: Set[str] = field(default_factory=set)
    members: List[XmlMember] = field(default_factory=list)


@dataclass
class XmlFile:
    path: str
    compound_id: str
    brief: str
    include_ids: List[str]
    lines: List[SourceLine]


@dataclass
class XmlGroup:
    id: str
    name: str
    title: str
    brief: str
    child_ids: List[str]


@dataclass
class XmlModel:
    members: Dict[str, XmlMember] = field(default_factory=dict)
    compounds: Dict[str, XmlCompound] = field(default_factory=dict)
    files: Dict[str, XmlFile] = field(default_factory=dict)
    file_ids: Dict[str, str] = field(default_factory=dict)
    file_briefs: Dict[str, str] = field(default_factory=dict)
    file_paths: Dict[str, str] = field(default_factory=dict)
    groups: Dict[str, XmlGroup] = field(default_factory=dict)


def ref_ids(elements: Iterable[ET.Element]) -> List[str]:
    ids: List[str] = []
    for element in elements:
        for ref in element.iter("ref"):
            refid = ref.get("refid", "")
            if refid:
                ids.append(refid)
    return ids


def read_source_line(element: ET.Element) -> SourceLine:
    """programlisting の codeline から、行の文字列と、参照の位置を取り出す。"""
    parts: List[str] = []
    refs: List[SourceRef] = []
    length = 0

    def append(text: Optional[str]) -> None:
        nonlocal length
        if text:
            parts.append(text)
            length += len(text)

    def walk(node: ET.Element) -> None:
        append(node.text)
        for child in node:
            if child.tag == "sp":
                append(" ")
            elif child.tag == "ref":
                start = length
                walk(child)
                refid = child.get("refid", "")
                if refid:
                    refs.append(SourceRef(refid, "".join(child.itertext()), start))
            else:
                walk(child)
            append(child.tail)

    walk(element)
    return SourceLine(parse_int(element.get("lineno")), "".join(parts), refs)


# enum の値の id は "<ページ>_1gg<enum のハッシュ><値のハッシュ>" の形をしている。グループに属する
# enum では、参照に書かれる id と定義の id とで、"_1" より前のページ名と "g" の数が異なる。
# ハッシュの部分はどちらも同じなので、この部分だけで対応させる。
_ENUM_VALUE_ID_RE = re.compile(r"_1g*(a[0-9a-f]{32}a[0-9a-f]{32})$")


def enum_value_key(value_id: str) -> str:
    match = _ENUM_VALUE_ID_RE.search(value_id)
    return match.group(1) if match is not None else value_id


def read_member(element: ET.Element, compound_id: str, compound_kind: str) -> XmlMember:
    location = element.find("location")
    attributes = location.attrib if location is not None else {}
    initializer = element.find("initializer")
    return XmlMember(
        id=element.get("id", ""),
        kind=element.get("kind", ""),
        name=find_text(element, "name"),
        qualified_name=find_text(element, "qualifiedname"),
        compound_id=compound_id,
        compound_kind=compound_kind,
        prot=element.get("prot", ""),
        is_static=element.get("static") == "yes",
        is_extern=element.get("extern") == "yes",
        is_constexpr=element.get("constexpr") == "yes",
        args="".join((element.findtext("argsstring") or "").split()),
        type_text=" ".join(xml_inner_text(element.find("type")).split()),
        type_refs=ref_ids(element.findall("type")),
        param_refs=ref_ids(element.findall("param")),
        initializer_refs=ref_ids([initializer] if initializer is not None else []),
        enum_values=[
            XmlEnumValue(
                key=enum_value_key(value.get("id", "")),
                name=find_text(value, "name"),
                initializer=xml_inner_text(value.find("initializer")).lstrip("=").strip(),
            )
            for value in element.findall("enumvalue")
        ],
        references=[
            (ref.get("refid", ""), xml_inner_text(ref))
            for ref in element.findall("references")
            if ref.get("refid", "")
        ],
        file=normalize_path(attributes.get("file", "")),
        line=parse_int(attributes.get("line")),
        decl_file=normalize_path(attributes.get("declfile", "")),
        decl_line=parse_int(attributes.get("declline")),
        body_file=normalize_path(attributes.get("bodyfile", "")),
        body_start=parse_int(attributes.get("bodystart")),
        body_end=parse_int(attributes.get("bodyend")),
        brief=xml_inner_text(element.find("briefdescription")),
    )


def score_member(member: XmlMember) -> Tuple[int, int, int]:
    body_score = 1 if member.body_file else 0
    file_score = 1 if member.body_file or member.file else 0
    line_score = 1 if member.line is not None or member.body_start is not None else 0
    return body_score, file_score, line_score


def add_member(model: XmlModel, member: XmlMember) -> XmlMember:
    """同じ id の memberdef を 1 個にまとめて登録する。場所の情報が多いほうを残す。"""
    current = model.members.get(member.id)
    if current is None:
        model.members[member.id] = member
        return member
    kept, merged = (member, current) if score_member(member) > score_member(current) else (current, member)
    known = set(kept.references)
    kept.references.extend(ref for ref in merged.references if ref not in known)
    kept.group_ids.update(merged.group_ids)
    model.members[member.id] = kept
    return kept


def read_file_compound(model: XmlModel, compound: ET.Element, compound_id: str) -> None:
    location = compound.find("location")
    path = normalize_path(location.get("file", "")) if location is not None else ""
    compound_name = normalize_path(find_text(compound, "compoundname"))
    brief = xml_inner_text(compound.find("briefdescription"))
    for name in (compound_name, path):
        if name and compound_id:
            model.file_ids[name] = compound_id
        if name and brief:
            model.file_briefs.setdefault(name, brief)
    if compound_id and path:
        model.file_paths[compound_id] = path

    programlisting = compound.find("programlisting")
    lines: List[SourceLine] = []
    if path and programlisting is not None and (is_header_path(path) or is_source_path(path)):
        lines = [read_source_line(codeline) for codeline in programlisting.findall("codeline")]
    if path:
        model.files[path] = XmlFile(
            path=path,
            compound_id=compound_id,
            brief=brief,
            include_ids=[inc.get("refid", "") for inc in compound.findall("includes") if inc.get("refid", "")],
            lines=lines,
        )


def load_xml_model(xml_dir: Path) -> XmlModel:
    model = XmlModel()
    group_types: List[Tuple[str, str]] = []

    for path in xml_files(xml_dir):
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as exc:
            print(f"Warning: failed to parse XML: {path}: {exc}", file=sys.stderr)
            continue

        compound = root.find("compounddef")
        if compound is None:
            continue
        compound_id = compound.get("id", "")
        compound_kind = compound.get("kind", "")

        members: List[XmlMember] = []
        for element in compound.iter("memberdef"):
            if element.get("id", "") == "":
                continue
            member = add_member(model, read_member(element, compound_id, compound_kind))
            if compound_kind == "group":
                member.group_ids.add(compound_id)
            members.append(member)

        if compound_kind == "file":
            read_file_compound(model, compound, compound_id)
        elif compound_kind == "group":
            model.groups[compound_id] = XmlGroup(
                id=compound_id,
                name=find_text(compound, "compoundname"),
                title=xml_inner_text(compound.find("title")) or find_text(compound, "compoundname"),
                brief=xml_inner_text(compound.find("briefdescription")),
                child_ids=[child.get("refid", "") for child in compound.findall("innergroup")],
            )
            group_types.extend((compound_id, child.get("refid", "")) for child in compound.findall("innerclass"))
        elif compound_kind in TYPE_COMPOUND_KINDS:
            location = compound.find("location")
            attributes = location.attrib if location is not None else {}
            model.compounds[compound_id] = XmlCompound(
                id=compound_id,
                kind=compound_kind,
                name=find_text(compound, "compoundname"),
                prot=compound.get("prot", ""),
                file=normalize_path(attributes.get("file", "")),
                line=parse_int(attributes.get("line")),
                body_file=normalize_path(attributes.get("bodyfile", "")),
                body_start=parse_int(attributes.get("bodystart")),
                body_end=parse_int(attributes.get("bodyend")),
                brief=xml_inner_text(compound.find("briefdescription")),
                base_refs=[
                    base.get("refid", "")
                    for base in compound.findall("basecompoundref")
                    if base.get("refid", "")
                ],
                members=members,
            )

    for group_id, type_id in group_types:
        if type_id in model.compounds:
            model.compounds[type_id].group_ids.add(group_id)
    return model


# ---------------------------------------------------------------------------
# 要素
# ---------------------------------------------------------------------------

KIND_FUNCTION = "function"
KIND_MACRO = "macro"
KIND_CONSTANT = "constant"
KIND_VARIABLE = "variable"
KIND_ENUM = "enum"
KIND_TYPE = "type"
KIND_ALIAS = "alias"
KINDS = (KIND_FUNCTION, KIND_MACRO, KIND_CONSTANT, KIND_VARIABLE, KIND_ENUM, KIND_TYPE, KIND_ALIAS)

# 影響しうる範囲。狭い順に並べる。
SCOPE_FILE = "file"
SCOPE_MODULE = "module"
SCOPE_APP = "app"
SCOPE_PUBLIC = "public"
SCOPES = (SCOPE_FILE, SCOPE_MODULE, SCOPE_APP, SCOPE_PUBLIC)
SCOPE_LEVEL_BASES = {SCOPE_FILE: 0, SCOPE_MODULE: 1000, SCOPE_APP: 2000, SCOPE_PUBLIC: 3000}

CYCLE_LEVEL_BASE = 9000
MAX_LEVEL_DEPTH = 999


@dataclass(frozen=True)
class SourcePlace:
    """宣言か定義の場所。本体のない宣言では first_line と last_line が同じになる。"""

    file: str
    first_line: Optional[int]
    last_line: Optional[int]
    is_body: bool


@dataclass
class Element:
    id: str
    kind: str
    name: str
    qualified_name: str
    compound_id: str
    file: str
    line: Optional[int]
    is_static: bool
    type_kind: str = ""
    body_missing: bool = False
    owner_type_id: str = ""
    brief: str = ""
    other_names: List[str] = field(default_factory=list)
    members: List[XmlMember] = field(default_factory=list)
    # 定義が 2 つ以上のファイルに分かれた宣言のうち、XML ではほかの定義に結び付いているもの。
    shared_declarations: List[XmlMember] = field(default_factory=list)
    compound: Optional[XmlCompound] = None
    group_ids: Set[str] = field(default_factory=set)
    headers: Set[str] = field(default_factory=set)
    files: Set[str] = field(default_factory=set)
    external_callees: Set[str] = field(default_factory=set)
    scope: str = SCOPE_FILE
    depth: int = 0
    level: int = 0
    cycle_id: str = ""
    cycle_size: int = 0

    def places(self) -> List[SourcePlace]:
        result: List[SourcePlace] = []
        sources: List[Union[XmlMember, XmlCompound]] = list(self.members)
        if self.compound is not None:
            sources.append(self.compound)
        for source in sources:
            if source.file:
                result.append(SourcePlace(source.file, source.line, source.line, False))
            decl_file = getattr(source, "decl_file", "")
            if decl_file:
                decl_line = getattr(source, "decl_line", None)
                result.append(SourcePlace(decl_file, decl_line, decl_line, False))
            if source.body_file and source.body_start is not None:
                last = source.body_end
                if last is None or last < source.body_start:
                    last = source.body_start
                result.append(SourcePlace(source.body_file, source.body_start, last, True))
        return result


@dataclass
class ElementSet:
    """要素と、XML の id から要素を引く表。"""

    elements: Dict[str, Element] = field(default_factory=dict)
    # memberdef と compounddef の id から要素の id を引く表。型の中のメンバーは型の要素を指す。
    owners: Dict[str, str] = field(default_factory=dict)
    # 型の中の、要素にしないメンバー (変数、プロパティなど) の id。
    type_member_ids: Set[str] = field(default_factory=set)
    # enum の値のハッシュから、enum の要素の id と値の名前を引く表。
    enum_values: Dict[str, Tuple[str, str]] = field(default_factory=dict)
    # 本体が見つからない関数 (対象範囲外の関数)。memberdef の id から引く。
    external_functions: Dict[str, "FunctionDefinition"] = field(default_factory=dict)

    def resolve(self, refid: str) -> Optional[str]:
        """参照の id が指す要素の id を返す。要素にならないものは None を返す。"""
        owner = self.owners.get(refid)
        if owner is not None:
            return owner
        value = self.enum_values.get(enum_value_key(refid))
        return value[0] if value is not None else None


def is_csharp_path(path: str) -> bool:
    return path.lower().endswith(".cs")


def is_c_language_path(path: str) -> bool:
    return path.lower().endswith((".c", ".h"))


def is_cplusplus_source_path(path: str) -> bool:
    return is_source_path(path) and not is_c_language_path(path) and not is_csharp_path(path)


def is_constant_variable(member: XmlMember) -> bool:
    """変数自身が const かどうかを、型の文字列から判定する。

    "const char *" は指す先だけが const で、変数自身は変更できる。ポインターを含む型では、
    最後の "*" より後ろの const だけが変数自身に付く。
    """
    if member.is_constexpr:
        return True
    type_text = re.sub(r"<.*>", "", member.type_text)
    if "*" in type_text:
        type_text = type_text.rsplit("*", 1)[1]
    return re.search(r"\bconst\b", type_text) is not None


def last_name(qualified_name: str) -> str:
    return re.split(r"::|\.", qualified_name)[-1]


def without_anonymous_scopes(qualified_name: str) -> str:
    """名前のない名前空間などに Doxygen が付ける "@番号" の部分を除く。"""
    return "::".join(part for part in qualified_name.split("::") if not part.startswith("@"))


def owner_type_id(member: XmlMember, types_by_name: Dict[str, str]) -> str:
    """メソッドや static のメンバー変数が所属する型の id を返す。

    グループに属する C# のメソッドは group のページに出力されるため、所属する型はページからは
    分からず、qualifiedname から求める。
    """
    if member.compound_kind in TYPE_COMPOUND_KINDS:
        return member.compound_id
    parts = re.split(r"::|\.", member.qualified_name)
    if len(parts) < 2:
        return ""
    return types_by_name.get("::".join(parts[:-1]), "")


# ---------------------------------------------------------------------------
# 関数の定義の場所
# ---------------------------------------------------------------------------


@dataclass
class FunctionDefinition:
    """宣言と定義の memberdef を 1 個にまとめた関数。"""

    member: XmlMember
    members: List[XmlMember]
    file: str
    line: Optional[int]
    has_body: bool


def function_place(member: XmlMember) -> Tuple[str, Optional[int]]:
    file_path = member.body_file or member.file
    line = member.body_start if member.body_start is not None else member.line
    return file_path, line


def canonical_priority(member: XmlMember) -> Tuple[int, int, int, str]:
    group_penalty = 0 if not member.compound_id.startswith("group__") else -1
    body_score = 1 if member.body_file else 0
    line_score = 1 if function_place(member)[1] is not None else 0
    return group_penalty, body_score, line_score, member.id


def merge_function_members(model: XmlModel) -> List[FunctionDefinition]:
    grouped: Dict[Tuple[str, ...], List[XmlMember]] = defaultdict(list)
    for member in model.members.values():
        if member.kind != "function":
            continue
        file_path, line = function_place(member)
        if member.name and file_path and line is not None:
            grouped[(member.name, file_path, str(line))].append(member)
        else:
            grouped[(member.id,)].append(member)

    functions: List[FunctionDefinition] = []
    for members in grouped.values():
        canonical = max(members, key=canonical_priority)
        file_path, line = function_place(canonical)
        functions.append(
            FunctionDefinition(
                member=canonical,
                members=[canonical] + [member for member in members if member is not canonical],
                file=file_path,
                line=line,
                has_body=canonical.body_file != "",
            )
        )
    return functions


def find_definition_locations(
    model: XmlModel,
    needed: Dict[str, FunctionDefinition],
) -> Dict[str, DefinitionLocation]:
    """ヘッダーの宣言だけが見つかった関数の定義を、ソースの行から探す。"""
    candidates: Dict[str, List[DefinitionLocation]] = defaultdict(list)
    if not needed:
        return {}
    for path in sorted(model.files):
        if not is_source_path(path):
            continue
        for line in model.files[path].lines:
            if line.number is None or ";" in line.text:
                continue
            for ref in line.refs:
                if ref.refid in needed and is_definition_reference_line(line.text, ref.text.strip()):
                    candidates[ref.refid].append(DefinitionLocation(path, line.number))
    results: Dict[str, DefinitionLocation] = {}
    for target, target_candidates in candidates.items():
        location = choose_definition_location(target_candidates)
        if location is not None:
            results[target] = location
    return results


def warn_include_definition_src_fallback(function: FunctionDefinition, location: DefinitionLocation) -> None:
    if path_area(location.file) != "src":
        return
    if path_area(function.file) not in {"include", "include_internal"}:
        return
    print(
        "Warning: include function definition fallback to src: {} ({}:{})".format(
            function.member.name,
            location.file,
            location.line,
        ),
        file=sys.stderr,
    )


def apply_definition_locations(model: XmlModel, functions: List[FunctionDefinition]) -> None:
    needed = {function.member.id: function for function in functions if is_header_path(function.file)}
    for function_id, location in find_definition_locations(model, needed).items():
        function = needed[function_id]
        warn_include_definition_src_fallback(function, location)
        function.file = location.file
        function.line = location.line
        function.has_body = True


# Doxygen が制御構文を phantom memberdef として生成するとき、name に C キーワードが設定される。
# bodyfile はソース ファイルを指すため、本体の有無だけでは除外できない。
_C_KEYWORDS: frozenset = frozenset({
    "if", "else", "for", "while", "do", "switch", "case", "default",
    "break", "continue", "return", "goto",
    "sizeof", "typeof", "_Alignof",
    "typedef", "struct", "union", "enum",
    "extern", "static", "inline", "register", "auto", "volatile",
    "const", "restrict", "_Atomic",
    "void", "int", "char", "short", "long", "float", "double",
    "unsigned", "signed", "_Bool", "_Complex", "_Imaginary",
})


def is_external_function(function: FunctionDefinition) -> bool:
    """自ライブラリに含まれない外部関数かどうかを判定する。

    Doxygen は次の 2 種類の phantom memberdef を生成することがある。いずれも依存関係レポートの
    対象外とする。

    1. 標準ライブラリなどプロジェクト外の関数:
       呼び出し箇所を location とした phantom エントリが生成される。本体の場所を持たない。

    2. C キーワード (if, for, while など):
       EXTRACT_ALL=YES のとき Doxygen が制御構文を「関数」として memberdef に出力することがある。
       この場合 bodyfile がソースファイルを指すため、本体の有無では除外できない。
       name が C キーワードかどうかで識別する。
    """
    if function.member.name in _C_KEYWORDS:
        return True
    return not function.has_body


# ---------------------------------------------------------------------------
# 要素の収集
# ---------------------------------------------------------------------------

_TYPEDEF_OF_TAG_RE = re.compile(r"(struct|union|enum|class) ([A-Za-z_][\w:]*)$")


class ElementCollector:
    """XmlModel から要素を作る。"""

    def __init__(self, model: XmlModel) -> None:
        self.model = model
        self.result = ElementSet()
        self.types_by_name: Dict[str, str] = {}
        for compound in model.compounds.values():
            self.types_by_name.setdefault(compound.name, compound.id)

    def collect(self) -> ElementSet:
        self._add_types()
        self._add_functions()
        self._add_members()
        self._add_typedefs()
        self._merge_same_file_definitions()
        self._link_type_members()
        self._finish()
        return self.result

    def _add(self, element: Element) -> None:
        self.result.elements[element.id] = element
        self.result.owners[element.id] = element.id

    def _new_member_element(self, kind: str, member: XmlMember, name: str) -> Element:
        file_path, line = function_place(member)
        return Element(
            id=member.id,
            kind=kind,
            name=name,
            qualified_name=member.qualified_name or name,
            compound_id=member.compound_id,
            file=file_path or self.model.file_paths.get(member.compound_id, ""),
            line=line,
            is_static=member.is_static,
            owner_type_id=owner_type_id(member, self.types_by_name),
            members=[member],
        )

    def _add_types(self) -> None:
        for compound in self.model.compounds.values():
            self._add(
                Element(
                    id=compound.id,
                    kind=KIND_TYPE,
                    name=last_name(compound.name),
                    qualified_name=compound.name,
                    compound_id=compound.id,
                    file=compound.body_file or compound.file,
                    line=compound.body_start if compound.body_start is not None else compound.line,
                    is_static=False,
                    type_kind=compound.kind,
                    owner_type_id=self.types_by_name.get(compound.name.rpartition("::")[0], ""),
                    compound=compound,
                )
            )

    def _add_functions(self) -> None:
        functions = merge_function_members(self.model)
        apply_definition_locations(self.model, functions)
        for function in functions:
            if is_external_function(function):
                for member in function.members:
                    self.result.external_functions[member.id] = function
                continue
            element = self._new_member_element(KIND_FUNCTION, function.member, function.member.name or function.member.id)
            element.file = function.file
            element.line = function.line
            element.members = function.members
            element.is_static = any(member.is_static for member in function.members)
            self._add(element)
            for member in function.members:
                self.result.owners[member.id] = element.id

    def _add_members(self) -> None:
        variables: Dict[Tuple[str, str, Optional[int]], str] = {}
        for member in self.model.members.values():
            if member.kind == "define":
                self._add(self._new_member_element(KIND_MACRO, member, member.name or member.id))
            elif member.kind == "enum":
                self._add_enum(member)
            elif member.kind == "variable":
                if member.compound_kind in TYPE_COMPOUND_KINDS and not member.is_static:
                    continue
                # extern の宣言だけがあり、定義の場所が分からない変数は、対象範囲外の変数とみなす。
                if member.is_extern and not member.body_file:
                    continue
                file_path, line = function_place(member)
                key = (member.name, file_path, line)
                if key in variables:
                    element = self.result.elements[variables[key]]
                    element.members.append(member)
                    self.result.owners[member.id] = element.id
                    continue
                variables[key] = member.id
                kind = KIND_CONSTANT if is_constant_variable(member) else KIND_VARIABLE
                self._add(self._new_member_element(kind, member, member.name or member.id))

    def _add_enum(self, member: XmlMember) -> None:
        name = member.name
        if name == "" or name.startswith("@"):
            first_value = member.enum_values[0].name if member.enum_values else ""
            name = "(名前なし: {} …)".format(first_value)
        element = self._new_member_element(KIND_ENUM, member, name)
        if member.name == "" or member.name.startswith("@"):
            element.qualified_name = name
        self._add(element)
        for value in member.enum_values:
            self.result.enum_values[value.key] = (member.id, value.name)

    def _tag_target(self, member: XmlMember, keyword: str, tag: str) -> str:
        """typedef が名前を付けている本体の要素の id を返す。本体がない場合は空文字列を返す。"""
        for refid in member.type_refs:
            element = self.result.elements.get(refid)
            if element is not None and element.kind in (KIND_TYPE, KIND_ENUM):
                return element.id
        if keyword != "enum":
            return self.types_by_name.get(tag, "")
        candidates = [
            element
            for element in self.result.elements.values()
            if element.kind == KIND_ENUM and tag in (element.name, element.qualified_name)
        ]
        same_file = [element for element in candidates if element.file == member.file]
        if same_file:
            return same_file[0].id
        return candidates[0].id if len(candidates) == 1 else ""

    def _add_typedefs(self) -> None:
        for member in list(self.model.members.values()):
            if member.kind != "typedef":
                continue
            match = _TYPEDEF_OF_TAG_RE.match(member.type_text) if member.args == "" else None
            if match is None:
                self._add(self._new_member_element(KIND_ALIAS, member, member.name or member.id))
                continue
            keyword, tag = match.groups()
            target = self._tag_target(member, keyword, tag)
            if target:
                element = self.result.elements[target]
                element.members.append(member)
                self.result.owners[member.id] = element.id
                if member.name and member.name != element.name and member.name not in element.other_names:
                    element.other_names.append(member.name)
            elif member.name == tag:
                element = self._new_member_element(KIND_ENUM if keyword == "enum" else KIND_TYPE, member, member.name)
                element.type_kind = "" if keyword == "enum" else keyword
                element.body_missing = True
                self._add(element)
            else:
                self._add(self._new_member_element(KIND_ALIAS, member, member.name or member.id))

    def _merge_same_file_definitions(self) -> None:
        """C の同じファイルにある、種類と名前が同じ定義を 1 個にまとめる。

        OS などの条件で分かれた、同じ役割の別の書き方が、別々の memberdef として出力されるためである。
        """
        grouped: Dict[Tuple[str, str, str], List[Element]] = defaultdict(list)
        for element in self.result.elements.values():
            if element.kind == KIND_TYPE or element.owner_type_id or not is_c_language_path(element.file):
                continue
            grouped[(element.kind, element.name, element.file)].append(element)
        merged_ids: Dict[str, str] = {}
        for elements in grouped.values():
            if len(elements) < 2:
                continue
            elements.sort(key=lambda element: (element.line if element.line is not None else 0, element.id))
            kept = elements[0]
            for element in elements[1:]:
                kept.members.extend(element.members)
                kept.is_static = kept.is_static or element.is_static
                merged_ids[element.id] = kept.id
                del self.result.elements[element.id]
        if not merged_ids:
            return
        for member_id, owner in self.result.owners.items():
            self.result.owners[member_id] = merged_ids.get(owner, owner)
        for key, (enum_id, value_name) in self.result.enum_values.items():
            self.result.enum_values[key] = (merged_ids.get(enum_id, enum_id), value_name)

    def _link_type_members(self) -> None:
        for compound in self.model.compounds.values():
            for member in compound.members:
                if member.kind == "function" or member.id in self.result.owners:
                    continue
                self.result.owners[member.id] = compound.id
                self.result.type_member_ids.add(member.id)

    def _finish(self) -> None:
        for element in self.result.elements.values():
            element.brief = next((member.brief for member in element.members if member.brief), "")
            if element.compound is not None and element.compound.brief:
                element.brief = element.compound.brief
            for member in element.members:
                element.group_ids.update(member.group_ids)
            if element.compound is not None:
                element.group_ids.update(element.compound.group_ids)
            element.files = {place.file for place in element.places()}
            if element.file:
                element.files.add(element.file)


# ---------------------------------------------------------------------------
# 影響しうる範囲
# ---------------------------------------------------------------------------

_TAG_KEYWORD_RE = re.compile(r"\b(?:struct|union|enum)\s+$")

HEADER_AREA_SCOPES = {
    "include": SCOPE_PUBLIC,
    "include_internal": SCOPE_APP,
    "libsrc": SCOPE_MODULE,
    "src": SCOPE_MODULE,
    "other": SCOPE_APP,
}

CSHARP_PROT_SCOPES = {
    "public": SCOPE_PUBLIC,
    "protected": SCOPE_PUBLIC,
    "protected-package": SCOPE_PUBLIC,
    "package": SCOPE_APP,
    "private": SCOPE_FILE,
}


def collect_tag_uses(model: XmlModel, element_set: ElementSet) -> Dict[str, Set[str]]:
    """型と enum について、"struct 名前" の形で書かれているファイルを集める。"""
    uses: Dict[str, Set[str]] = defaultdict(set)
    for source in model.files.values():
        for line in source.lines:
            for ref in line.refs:
                owner = element_set.owners.get(ref.refid)
                if owner is None or ref.refid in element_set.type_member_ids:
                    continue
                if element_set.elements[owner].kind not in (KIND_TYPE, KIND_ENUM):
                    continue
                if _TAG_KEYWORD_RE.search(line.text[: ref.start]):
                    uses[owner].add(source.path)
    return uses


def collect_declaring_headers(model: XmlModel) -> Dict[str, Set[str]]:
    """static のない関数と変数について、名前から、宣言のあるヘッダーを引く表を作る。"""
    headers: Dict[str, Set[str]] = defaultdict(set)
    for member in model.members.values():
        if member.kind not in ("function", "variable") or member.is_static:
            continue
        if member.compound_kind in TYPE_COMPOUND_KINDS:
            continue
        for path in (member.file, member.decl_file, member.body_file):
            if path and is_header_path(path):
                headers[member.name].add(path)
    return headers


def widest_scope(scopes: Iterable[str]) -> str:
    return max(scopes, key=SCOPES.index)


def narrowest_scope(scopes: Iterable[str]) -> str:
    return min(scopes, key=SCOPES.index)


def has_external_linkage(element: Element) -> bool:
    return (
        element.kind in (KIND_FUNCTION, KIND_CONSTANT, KIND_VARIABLE)
        and not element.is_static
        and element.owner_type_id == ""
    )


def csharp_scope(element: Element, elements: Dict[str, Element]) -> str:
    """アクセス修飾子から範囲を決める。型の中の要素は、外側の型と比べて狭いほうにする。"""
    prots = [element.compound.prot if element.compound is not None else element.members[0].prot]
    owner_id = element.owner_type_id
    seen = {element.id}
    while owner_id and owner_id in elements and owner_id not in seen:
        seen.add(owner_id)
        owner = elements[owner_id]
        if owner.compound is not None:
            prots.append(owner.compound.prot)
        owner_id = owner.owner_type_id
    scope = narrowest_scope(CSHARP_PROT_SCOPES.get(prot, SCOPE_APP) for prot in prots)
    if scope == SCOPE_PUBLIC and path_area(element.file) == "src":
        return SCOPE_APP
    return scope


def assign_scopes(model: XmlModel, element_set: ElementSet, tag_uses: Dict[str, Set[str]]) -> None:
    declaring_headers = collect_declaring_headers(model)
    for element in element_set.elements.values():
        element.headers = {path for path in element.files if is_header_path(path)}
        if is_csharp_path(element.file):
            element.scope = csharp_scope(element, element_set.elements)
            continue
        if has_external_linkage(element):
            element.headers |= declaring_headers.get(element.name, set())
        if element.kind in (KIND_TYPE, KIND_ENUM):
            element.headers |= {path for path in tag_uses.get(element.id, set()) if is_header_path(path)}
        if element.headers:
            element.scope = widest_scope(HEADER_AREA_SCOPES[path_area(path)] for path in element.headers)
        elif has_external_linkage(element) and not is_in_anonymous_namespace(element):
            element.scope = SCOPE_APP
        else:
            element.scope = SCOPE_FILE


def is_in_anonymous_namespace(element: Element) -> bool:
    return any(part.startswith("@") for part in re.split(r"::", element.qualified_name)[:-1])


# ---------------------------------------------------------------------------
# 依存
# ---------------------------------------------------------------------------

RELATION_CALL = "call"
RELATION_USE = "use"
RELATION_CONTAIN = "contain"
RELATION_DEFINE = "define"
RELATIONS = (RELATION_CALL, RELATION_USE, RELATION_CONTAIN, RELATION_DEFINE)

_TYPE_LIKE_KINDS = (KIND_ENUM, KIND_TYPE, KIND_ALIAS)


def relation_kind(source_kind: str, target_kind: str) -> str:
    """使う側と使われる側の種類の組から、関係の種類を決める。"""
    if target_kind == KIND_FUNCTION:
        return RELATION_CALL if source_kind in (KIND_FUNCTION, KIND_MACRO) else RELATION_DEFINE
    if source_kind == KIND_FUNCTION:
        return RELATION_USE
    if target_kind in _TYPE_LIKE_KINDS:
        if source_kind in (KIND_CONSTANT, KIND_VARIABLE):
            return RELATION_USE
        if source_kind == KIND_TYPE:
            return RELATION_CONTAIN
    return RELATION_DEFINE


def collect_definition_groups(element_set: ElementSet) -> Dict[str, List[str]]:
    """1 つの宣言に、違うファイルの定義が 2 つ以上ある関数と変数の組を集める。"""
    by_declaration: Dict[Tuple[str, str, str], List[Element]] = defaultdict(list)
    for element in element_set.elements.values():
        if not has_external_linkage(element) or is_csharp_path(element.file):
            continue
        # C++ のオーバーロードは同じ名前でも別の関数なので、引数の並びも比べる。
        args = element.members[0].args if is_cplusplus_source_path(element.file) else ""
        for header in element.headers:
            by_declaration[(element.name, header, args)].append(element)
    groups: Dict[str, Set[str]] = defaultdict(set)
    for elements in by_declaration.values():
        if len({element.file for element in elements}) < 2:
            continue
        ids = {element.id for element in elements}
        for element in elements:
            groups[element.id] |= ids
    return {element_id: sorted(ids) for element_id, ids in groups.items()}


class DependencyCollector:
    """要素の間の依存を、XML の参照の情報と、ソースの行の参照から集める。"""

    def __init__(self, model: XmlModel, element_set: ElementSet, tag_uses: Dict[str, Set[str]]) -> None:
        self.model = model
        self.element_set = element_set
        self.elements = element_set.elements
        self.tag_uses = tag_uses
        self.definition_groups = collect_definition_groups(element_set)
        self.edges: Dict[str, Set[str]] = {element_id: set() for element_id in self.elements}
        self.self_calls: Set[str] = set()
        self.self_macros: Set[str] = set()
        self.enum_value_users: Dict[str, Dict[str, Set[str]]] = defaultdict(lambda: defaultdict(set))
        self.corrections: Dict[Tuple[str, str], int] = defaultdict(int)
        self._included: Dict[str, Set[str]] = {}
        self._same_name: Dict[Tuple[str, str, str], List[str]] = defaultdict(list)
        for element in self.elements.values():
            self._same_name[(element.kind, element.name, element.file)].append(element.id)
        self._line_owners: Dict[str, Dict[int, str]] = {}
        self._body_names: Dict[str, Set[str]] = {}

    def collect(self) -> None:
        self._share_declarations()
        self._assign_lines()
        for element in self.elements.values():
            self._collect_member_references(element)
        for source in self.model.files.values():
            self._collect_line_references(source)

    def _share_declarations(self) -> None:
        """定義が 2 つ以上ある宣言の、グループ、宣言に付いたマクロ、引数と戻り値の型を、すべての定義に付ける。

        Doxygen は、ヘッダーの宣言を 1 つの定義だけに結び付けて出力する。
        """
        for element_id, group in self.definition_groups.items():
            element = self.elements[element_id]
            for other_id in group:
                if other_id == element_id:
                    continue
                for member in self.elements[other_id].members:
                    if is_header_path(member.decl_file or member.file):
                        element.shared_declarations.append(member)
                        element.group_ids.update(member.group_ids)

    # --- 行の持ち主 ---

    def _definition_end(self, element: Element, place: SourcePlace) -> Optional[int]:
        """終わりの行が XML にない定数、変数、型の別名では、最初の ";" がある行までを定義とする。"""
        if not place.is_body or place.first_line is None or place.last_line != place.first_line:
            return place.last_line
        if element.kind not in (KIND_CONSTANT, KIND_VARIABLE, KIND_ALIAS):
            return place.last_line
        source = self.model.files.get(place.file)
        if source is None:
            return place.last_line
        for line in source.lines:
            if line.number is None or line.number < place.first_line:
                continue
            if ";" in line.text:
                return line.number
        return place.last_line

    def _assign_lines(self) -> None:
        sizes: Dict[str, Dict[int, int]] = defaultdict(dict)
        owners: Dict[str, Dict[int, str]] = defaultdict(dict)
        for element in self.elements.values():
            places = element.places()
            if element.kind == KIND_FUNCTION and element.line is not None and not any(p.is_body for p in places):
                places.append(SourcePlace(element.file, element.line, element.line, True))
            for place in places:
                last = self._definition_end(element, place)
                if place.first_line is None or last is None:
                    continue
                size = last - place.first_line
                for number in range(place.first_line, last + 1):
                    current = sizes[place.file].get(number)
                    if current is None or size < current:
                        sizes[place.file][number] = size
                        owners[place.file][number] = element.id
        self._line_owners = owners

    def _own_body_names(self, element: Element) -> Set[str]:
        """関数の本体の行にある参照の名前を集める。"""
        names = self._body_names.get(element.id)
        if names is None:
            names = set()
            ranges = [
                (place.first_line, place.last_line)
                for place in element.places()
                if place.is_body and place.file == element.file
            ]
            source = self.model.files.get(element.file)
            for line in source.lines if source is not None else []:
                if line.number is not None and any(first <= line.number <= last for first, last in ranges):
                    names.update(ref.text for ref in line.refs)
            self._body_names[element.id] = names
        return names

    # --- 参照の収集 ---

    def _collect_member_references(self, element: Element) -> None:
        for member in element.members:
            declared_file = member.file or element.file
            defined_file = member.body_file or element.file or declared_file
            for refid, text in member.references:
                if refid in self.element_set.type_member_ids:
                    # 型のメンバーへの参照は、行の字面で確かめてから採用する。
                    continue
                if element.id in self.definition_groups and not self._is_own_reference(element, refid, text):
                    continue
                if refid in self.element_set.external_functions:
                    element.external_callees.add(refid)
                    continue
                self._link(element, refid, defined_file)
            for refid in member.type_refs + member.param_refs:
                self._link(element, refid, declared_file, from_signature=True)
            for refid in member.initializer_refs:
                if element.kind == KIND_MACRO and refid in self.element_set.external_functions:
                    element.external_callees.add(refid)
                    continue
                self._link(element, refid, declared_file)
        for member in element.shared_declarations:
            for refid in member.type_refs + member.param_refs:
                self._link(element, refid, member.file or element.file, from_signature=True)
        if element.compound is not None:
            for refid in element.compound.base_refs:
                self._link(element, refid, element.file, from_signature=True)
            for member in element.compound.members:
                if member.id not in self.element_set.type_member_ids:
                    continue
                for refid in member.type_refs:
                    self._link(element, refid, member.file or element.file, from_signature=True)
                for refid in member.initializer_refs:
                    self._link(element, refid, member.file or element.file)

    def _is_own_reference(self, element: Element, refid: str, text: str) -> bool:
        """1 つの宣言に 2 つ以上の定義がある関数で、自分の本体の参照かどうかを判定する。

        Doxygen は、このような関数の references に、ほかの定義の本体にある参照も混ぜて出力する。
        """
        names = self._own_body_names(element)
        if not names:
            return True
        member = self.model.members.get(refid)
        return text in names or (member is not None and member.name in names)

    def _collect_line_references(self, source: XmlFile) -> None:
        owners = self._line_owners.get(source.path, {})
        members_need_operator = is_c_language_path(source.path)
        for line in source.lines:
            owner_id = owners.get(line.number) if line.number is not None else None
            if owner_id is None:
                continue
            element = self.elements[owner_id]
            for ref in line.refs:
                is_type_member = ref.refid in self.element_set.type_member_ids
                if element.kind == KIND_FUNCTION:
                    if is_type_member:
                        # Doxygen は、引数やローカル変数も、同じ名前のメンバーへの参照として出力する。
                        # C では、直前に "." か "->" があるものだけをメンバーの参照とみなす。
                        before = line.text[: ref.start].rstrip()
                        if members_need_operator and not before.endswith((".", "->")):
                            continue
                    else:
                        target_id = self.element_set.resolve(ref.refid)
                        if target_id is None or self.elements[target_id].kind not in _TYPE_LIKE_KINDS:
                            continue
                elif is_type_member and self.element_set.owners[ref.refid] == element.id:
                    continue
                self._link(element, ref.refid, source.path)

    # --- 依存の登録 ---

    def _includes(self, path: str, target: str) -> bool:
        """path のファイルが、#include で (間接を含めて) target を取り込んでいるかを判定する。"""
        included = self._included.get(path)
        if included is None:
            included = set()
            pending = [path]
            while pending:
                source = self.model.files.get(pending.pop())
                for include_id in source.include_ids if source is not None else []:
                    include_path = self.model.file_paths.get(include_id, "")
                    if include_path and include_path not in included:
                        included.add(include_path)
                        pending.append(include_path)
            self._included[path] = included
        return target in included

    def _is_misdirected(self, target: Element, path: str, from_signature: bool) -> bool:
        """.c の中だけで定義された要素を、別のファイルから参照しているかを判定する。"""
        if target.headers or target.file == "" or path == "" or path in target.files:
            return False
        if is_csharp_path(path) or is_csharp_path(target.file):
            return False
        if has_external_linkage(target):
            return False
        if target.kind in (KIND_TYPE, KIND_ENUM):
            # "struct 名前" の形の参照は、前方宣言か、OS ごとのファイルに同じ名前の本体がある場合のもので、
            # どちらも正しい。メンバーや引数の型にある参照も、Doxygen が型として解決したものである。
            if from_signature or path in self.tag_uses.get(target.id, set()):
                return False
        return not self._includes(path, target.file)

    def _link(self, source: Element, refid: str, path: str, from_signature: bool = False) -> None:
        target_id = self.element_set.resolve(refid)
        if target_id is None:
            return
        target = self.elements[target_id]
        if target.id != source.id and self._is_misdirected(target, path, from_signature):
            # Doxygen は、同じ名前の要素が複数の .c にあると、参照を 1 つのファイルの要素に向ける。
            # 参照元のファイルに同じ種類、同じ名前の要素があれば付け替え、なければ除く。
            candidates = self._same_name.get((target.kind, target.name, path), [])
            if len(candidates) != 1:
                self.corrections[("removed", target.id)] += 1
                return
            if candidates[0] != source.id:
                self.corrections[("remapped", target.id)] += 1
            target = self.elements[candidates[0]]

        if target.id == source.id:
            if source.kind == KIND_FUNCTION and refid not in self.element_set.type_member_ids:
                self.self_calls.add(source.id)
            elif source.kind == KIND_MACRO:
                self.self_macros.add(source.id)
            return
        if source.kind == KIND_TYPE and target.kind == KIND_FUNCTION and target.owner_type_id == source.id:
            return

        for definition in self._definitions(source, target):
            if definition.id == source.id:
                self.self_calls.add(source.id)
                continue
            self.edges[source.id].add(definition.id)
            value = self.element_set.enum_values.get(enum_value_key(refid))
            if value is not None:
                self.enum_value_users[definition.id][value[1]].add(source.id)

    def _definitions(self, source: Element, target: Element) -> List[Element]:
        """参照された要素の宣言に定義が 2 つ以上ある場合に、使用先とする定義を選ぶ。"""
        group = [self.elements[element_id] for element_id in self.definition_groups.get(target.id, [])]
        if not group:
            return [target]
        same_file = [element for element in group if element.file == source.file]
        if same_file:
            return same_file
        platform = file_platform(source.file)
        if platform:
            same_platform = [element for element in group if file_platform(element.file) == platform]
            if same_platform:
                return same_platform
        return group

    def report_corrections(self) -> None:
        for (action, target_id), count in sorted(
            self.corrections.items(),
            key=lambda item: (item[0][0], self.elements[item[0][1]].file, self.elements[item[0][1]].name),
        ):
            target = self.elements[target_id]
            print(
                "Info: cross-file-reference {}: {} {} ({}:{}), {} references".format(
                    action,
                    target.kind,
                    target.name,
                    target.file,
                    target.line if target.line is not None else "",
                    count,
                ),
                file=sys.stderr,
            )


# ---------------------------------------------------------------------------
# マクロを隠したときに補う線
# ---------------------------------------------------------------------------


def warn_macro_reference_cycle(names: List[str]) -> None:
    print(
        "Warning: macro-reference-cycle detected: {}".format(" -> ".join(names)),
        file=sys.stderr,
    )


def report_macro_reference_cycles(
    elements: Dict[str, Element],
    edges: Dict[str, Set[str]],
    self_macros: Set[str],
) -> None:
    macros = sorted(element.id for element in elements.values() if element.kind == KIND_MACRO)
    macro_ids = set(macros)
    macro_edges = {macro_id: edges[macro_id] & macro_ids for macro_id in macros}
    for macro_id in sorted(self_macros):
        warn_macro_reference_cycle([elements[macro_id].name] * 2)
    components = [component for component in tarjan_scc(macros, macro_edges) if len(component) > 1]
    for component in sorted(components, key=min):
        # 循環の組の中を、名前の順で最初のマクロから 1 周する経路を示す。
        members = set(component)
        start = min(component, key=lambda macro_id: (elements[macro_id].name, macro_id))
        path = [start]
        while True:
            targets = sorted(macro_edges[path[-1]] & members, key=lambda macro_id: (elements[macro_id].name, macro_id))
            following = next((macro_id for macro_id in targets if macro_id not in path), None)
            if following is None:
                path.append(start if start in targets else targets[0])
                break
            path.append(following)
        warn_macro_reference_cycle([elements[macro_id].name for macro_id in path])


@dataclass
class MacroRelays:
    """マクロを通る経路。"""

    # (始点の要素, 終点の要素) から、経路に含まれるマクロを引く表。どちらの端もマクロではない。
    paths: Dict[Tuple[str, str], Set[str]] = field(default_factory=dict)
    # 要素が、直接、またはほかのマクロを通って使っているマクロ。
    reachable_macros: Dict[str, Set[str]] = field(default_factory=dict)


def collect_macro_relays(elements: Dict[str, Element], edges: Dict[str, Set[str]]) -> MacroRelays:
    macro_ids = {element.id for element in elements.values() if element.kind == KIND_MACRO}

    def reach(start: Iterable[str]) -> Set[str]:
        found: Set[str] = set()
        pending = [element_id for element_id in start if element_id in macro_ids]
        while pending:
            macro_id = pending.pop()
            if macro_id in found:
                continue
            found.add(macro_id)
            pending.extend(target for target in edges[macro_id] if target in macro_ids)
        return found

    macro_targets: Dict[str, Set[str]] = {}
    for macro_id in macro_ids:
        targets: Set[str] = set()
        for reached in reach([macro_id]):
            targets |= edges[reached] - macro_ids
        macro_targets[macro_id] = targets

    relays = MacroRelays()
    for element in elements.values():
        if element.kind == KIND_MACRO:
            continue
        reached_macros = reach(edges[element.id])
        if not reached_macros:
            continue
        relays.reachable_macros[element.id] = reached_macros
        for macro_id in reached_macros:
            for target_id in macro_targets[macro_id]:
                relays.paths.setdefault((element.id, target_id), set()).add(macro_id)
    return relays


# ---------------------------------------------------------------------------
# 深さ、level、影響の数
# ---------------------------------------------------------------------------


def tarjan_scc(nodes: Iterable[str], edges: Dict[str, Set[str]]) -> List[List[str]]:
    """強連結成分を、使用先の成分が先になる順で返す。"""
    index = 0
    stack: List[str] = []
    on_stack: Set[str] = set()
    indices: Dict[str, int] = {}
    lowlinks: Dict[str, int] = {}
    result: List[List[str]] = []

    for root in nodes:
        if root in indices:
            continue
        # 依存の深さは入力で決まるため、再帰を使わず、自前のスタックでたどる。
        work: List[Tuple[str, Iterator[str]]] = []
        indices[root] = lowlinks[root] = index
        index += 1
        stack.append(root)
        on_stack.add(root)
        work.append((root, iter(edges.get(root, set()))))
        while work:
            node, targets = work[-1]
            advanced = False
            for target in targets:
                if target not in indices:
                    indices[target] = lowlinks[target] = index
                    index += 1
                    stack.append(target)
                    on_stack.add(target)
                    work.append((target, iter(edges.get(target, set()))))
                    advanced = True
                    break
                if target in on_stack:
                    lowlinks[node] = min(lowlinks[node], indices[target])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                lowlinks[parent] = min(lowlinks[parent], lowlinks[node])
            if lowlinks[node] == indices[node]:
                component: List[str] = []
                while True:
                    popped = stack.pop()
                    on_stack.remove(popped)
                    component.append(popped)
                    if popped == node:
                        break
                result.append(component)
    return result


def element_sort_key(element: Element) -> Tuple[str, str, str]:
    return element.file, element.name, element.id


def assign_levels(elements: Dict[str, Element], edges: Dict[str, Set[str]]) -> List[Dict[str, object]]:
    """依存の深さ、循環、level を求める。循環の組は 1 個の要素とみなして深さを計算する。"""
    components = tarjan_scc(sorted(elements), edges)
    component_of: Dict[str, int] = {}
    for position, component in enumerate(components):
        for element_id in component:
            component_of[element_id] = position

    depths: List[int] = []
    for position, component in enumerate(components):
        depth = 0
        for element_id in component:
            for target_id in edges[element_id]:
                if component_of[target_id] != position:
                    depth = max(depth, depths[component_of[target_id]] + 1)
        depths.append(depth)
        for element_id in component:
            elements[element_id].depth = depth

    groups = [sorted((elements[element_id] for element_id in component), key=element_sort_key)
              for component in components if len(component) > 1]
    groups.sort(key=lambda group: element_sort_key(group[0]))
    cycles: List[Dict[str, object]] = []
    for number, group in enumerate(groups, 1):
        cycle_id = "cycle-{}".format(number)
        for element in group:
            element.cycle_id = cycle_id
            element.cycle_size = len(group)
        cycles.append({"id": cycle_id, "size": len(group), "elements": [element.id for element in group]})

    for element in elements.values():
        if element.cycle_size:
            element.level = CYCLE_LEVEL_BASE + element.cycle_size
        else:
            element.level = SCOPE_LEVEL_BASES[element.scope] + min(element.depth, MAX_LEVEL_DEPTH)
    return cycles


def reverse_edges(edges: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    users: Dict[str, Set[str]] = {element_id: set() for element_id in edges}
    for source_id, targets in edges.items():
        for target_id in targets:
            users[target_id].add(source_id)
    return users


def collect_transitive_users(users: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    """使用元を順にたどって到達する要素を、要素ごとに求める。自分自身は含めない。"""
    result: Dict[str, Set[str]] = {}
    for component in tarjan_scc(sorted(users), users):
        members = set(component)
        reached: Set[str] = set()
        for element_id in component:
            for user_id in users[element_id]:
                if user_id not in members:
                    reached.add(user_id)
                    reached |= result[user_id]
        for element_id in component:
            result[element_id] = (reached | members) - {element_id}
    return result


# ---------------------------------------------------------------------------
# 呼び出しの分類
# ---------------------------------------------------------------------------

CALL_KIND_RANKS = {
    "same-file": 1,
    "libsrc-file-caller": 3,
    "src-file-caller": 4,
    "other-to-libsrc-caller": 5,
    "cross-area-caller": 6,
}


def path_area(file_path: str) -> str:
    parts = [part for part in normalize_path(file_path).split("/") if part]
    if "libsrc" in parts:
        return "libsrc"
    if "src" in parts:
        return "src"
    if "include_internal" in parts:
        return "include_internal"
    if "include" in parts:
        return "include"
    return "other"


def call_area(file_path: str) -> str:
    area = path_area(file_path)
    if area in {"include", "include_internal"}:
        return "libsrc"
    return area


def classify_call_kind(caller: Element, callee: Element) -> str:
    if caller.file == callee.file:
        return "same-file"

    caller_source_area = path_area(caller.file)
    callee_source_area = path_area(callee.file)

    if callee_source_area in {"include", "include_internal"}:
        if caller_source_area in {"include", "include_internal", "libsrc", "src"}:
            return "libsrc-file-caller"

    caller_area = call_area(caller.file)
    callee_area = call_area(callee.file)

    if caller_area == "libsrc" and callee_area == "libsrc":
        return "libsrc-file-caller"
    if caller_area == "src" and callee_area == "src":
        return "src-file-caller"
    if caller_area != "libsrc" and callee_area == "libsrc":
        return "other-to-libsrc-caller"
    return "cross-area-caller"


def warn_reverse_boundary_call(caller: Element, callee: Element) -> None:
    if path_area(caller.file) != "libsrc" or path_area(callee.file) != "src":
        return
    print(
        "Warning: reverse-boundary-caller detected: {} ({}:{}) -> {} ({}:{})".format(
            caller.name,
            caller.file,
            caller.line if caller.line is not None else "",
            callee.name,
            callee.file,
            callee.line if callee.line is not None else "",
        ),
        file=sys.stderr,
    )


def warn_phantom_shadows_internal(caller: Element, phantom: FunctionDefinition, internal: Element) -> None:
    """phantom な外部関数が同名の内部関数と名前が一致する場合に Warning を出力する。

    シグネチャ不一致の冗長な extern 宣言などにより Doxygen が別 ID の phantom を生成し、
    内部関数が外部扱いになる状況を検出する。
    """
    print(
        "Warning: phantom-shadows-internal: '{}' ({}:{}) is classified as external"
        " but an internal definition exists ({}:{}). Called from '{}' ({}:{})."
        " This may be caused by a redundant extern declaration with a mismatched signature.".format(
            phantom.member.name,
            phantom.file,
            phantom.line if phantom.line is not None else "",
            internal.file,
            internal.line if internal.line is not None else "",
            caller.name,
            caller.file,
            caller.line if caller.line is not None else "",
        ),
        file=sys.stderr,
    )


def call_cycle_members(calls: Dict[str, Set[str]]) -> Set[str]:
    """関数の呼び出しだけで循環している関数を集める。"""
    return {
        function_id
        for component in tarjan_scc(sorted(calls), calls)
        if len(component) > 1
        for function_id in component
    }


def classify_function(element: Element, callees: List[Element], in_cycle: bool) -> Tuple[str, str]:
    """呼び出しの分類と、分類に採用した呼び出し種別を返す。"""
    call_kind = "none"
    if callees:
        call_kind = max(
            (classify_call_kind(element, callee) for callee in callees),
            key=lambda kind: CALL_KIND_RANKS[kind],
        )
    if in_cycle:
        return "cycle", call_kind
    if not callees:
        if element.is_static:
            area = path_area(element.file)
            if area == "include":
                return "include-static-leaf", call_kind
            if area == "include_internal":
                return "include-internal-static-leaf", call_kind
            return "leaf-static", call_kind
        return "leaf-global", call_kind
    return ("file-local" if call_kind == "same-file" else call_kind), call_kind


# ---------------------------------------------------------------------------
# レポートのデータ
# ---------------------------------------------------------------------------

DATA_FORMAT_VERSION = 2


class ReportBuilder:
    def __init__(self, model: XmlModel, source_dir: Optional[Path]) -> None:
        self.model = model
        self.git_urls = GitUrlResolver(source_dir)
        self.element_set = ElementCollector(model).collect()
        self.elements = self.element_set.elements
        tag_uses = collect_tag_uses(model, self.element_set)
        assign_scopes(model, self.element_set, tag_uses)
        self.dependencies = DependencyCollector(model, self.element_set, tag_uses)
        self.dependencies.collect()
        self.dependencies.report_corrections()
        self.edges = self.dependencies.edges
        report_macro_reference_cycles(self.elements, self.edges, self.dependencies.self_macros)
        self.relays = collect_macro_relays(self.elements, self.edges)
        self.cycles = assign_levels(self.elements, self.edges)
        self.users = reverse_edges(self.edges)
        self.transitive_users = collect_transitive_users(self.users)
        self.group_of = self._assign_groups()
        self.calls = self._collect_calls()
        self.functions_by_name = {
            element.name: element for element in self.elements.values() if element.kind == KIND_FUNCTION
        }

    def _assign_groups(self) -> Dict[str, str]:
        group_of: Dict[str, str] = {}
        for element in self.elements.values():
            group_ids = sorted(group_id for group_id in element.group_ids if group_id in self.model.groups)
            if not group_ids:
                continue
            group_of[element.id] = group_ids[0]
            if len(group_ids) > 1:
                print(
                    "Warning: element-in-multiple-groups: {} {} ({}:{}) belongs to {}. Using {}.".format(
                        element.kind,
                        element.name,
                        element.file,
                        element.line if element.line is not None else "",
                        ", ".join(self.model.groups[group_id].name for group_id in group_ids),
                        self.model.groups[group_ids[0]].name,
                    ),
                    file=sys.stderr,
                )
        return group_of

    def _is_function(self, element_id: str) -> bool:
        return self.elements[element_id].kind == KIND_FUNCTION

    def _collect_calls(self) -> Dict[str, Set[str]]:
        """マクロを隠したときの、関数の間の呼び出しを集める。自分自身への呼び出しを含む。"""
        calls: Dict[str, Set[str]] = {
            element.id: {target_id for target_id in self.edges[element.id] if self._is_function(target_id)}
            for element in self.elements.values()
            if element.kind == KIND_FUNCTION
        }
        for source_id, target_id in self.relays.paths:
            if self._is_function(source_id) and self._is_function(target_id):
                calls[source_id].add(target_id)
        for function_id in self.dependencies.self_calls:
            if function_id in calls:
                calls[function_id].add(function_id)
        return calls

    def _external_callees(self, element: Element) -> List[str]:
        """対象範囲外の呼び出し先の名前を、マクロを通るものを含めて返す。"""
        ids = set(element.external_callees)
        for macro_id in self.relays.reachable_macros.get(element.id, set()):
            ids |= self.elements[macro_id].external_callees
        phantoms = {
            self.element_set.external_functions[member_id].member.id: self.element_set.external_functions[member_id]
            for member_id in ids
        }
        names: Set[str] = set()
        for _, phantom in sorted(phantoms.items()):
            name = phantom.member.name or phantom.member.id
            names.add(name)
            internal = self.functions_by_name.get(name)
            if internal is not None:
                warn_phantom_shadows_internal(element, phantom, internal)
        return sorted(names)

    # --- 行の作成 ---

    def _html_url(self, element: Element) -> str:
        if element.compound is not None:
            return build_file_html_url(element.compound_id)
        return build_html_url(element.compound_id, element.id)

    def element_rows(self) -> List[Dict[str, object]]:
        callers = reverse_edges(self.calls)
        cycle_functions = call_cycle_members(self.calls)
        relay_macros = {
            macro_id
            for (source_id, target_id), macro_ids in self.relays.paths.items()
            if self._is_function(source_id) and self._is_function(target_id)
            for macro_id in macro_ids
        }
        rows: List[Dict[str, object]] = []
        for element in sorted(
            self.elements.values(),
            key=lambda element: (element.level, element.file, element.name, element.line or 0, element.id),
        ):
            group = self.model.groups.get(self.group_of.get(element.id, ""))
            transitive_users = self.transitive_users[element.id]
            row: Dict[str, object] = {
                "kind": element.kind,
                "typeKind": element.type_kind,
                "name": element.name,
                "qualifiedName": without_anonymous_scopes(element.qualified_name) or element.name,
                "otherNames": element.other_names,
                "scope": element.scope,
                "level": element.level,
                "depth": element.depth,
                "cycleId": element.cycle_id or None,
                "cycleSize": element.cycle_size or None,
                "isStatic": element.is_static,
                "isMacroRelay": element.id in relay_macros,
                "area": path_area(element.file),
                "file": element.file,
                "line": element.line,
                "declaredIn": sorted(element.headers),
                "groupId": group.id if group is not None else "",
                "groupTitle": group.title if group is not None else "",
                "dependencyCount": len(self.edges[element.id]),
                "userCount": len(self.users[element.id]),
                "transitiveUserCount": len(transitive_users),
                "affectedFileCount": len({self.elements[user_id].file for user_id in transitive_users}),
                "callClass": "",
                "callKind": "",
                "calleeCount": None,
                "callerCount": None,
                "crossFileCalleeCount": None,
                "id": element.id,
                "htmlUrl": self._html_url(element),
                "sourceUrl": build_source_url(self.model.file_ids.get(element.file, ""), element.line),
                "gitUrl": self.git_urls.url_for(element.file, element.line),
                "brief": element.brief,
            }
            if element.kind == KIND_FUNCTION:
                callees = [self.elements[callee_id] for callee_id in sorted(self.calls[element.id])]
                call_class, call_kind = classify_function(element, callees, element.id in cycle_functions)
                row["callClass"] = call_class
                row["callKind"] = call_kind
                row["calleeCount"] = len(callees)
                row["callerCount"] = len(callers[element.id])
                row["crossFileCalleeCount"] = sum(1 for callee in callees if callee.file != element.file)
                row["externalCallees"] = [{"name": name} for name in self._external_callees(element)]
                for callee in callees:
                    warn_reverse_boundary_call(element, callee)
            if element.kind == KIND_ENUM:
                users = self.dependencies.enum_value_users.get(element.id, {})
                row["enumValues"] = [
                    {
                        "name": value.name,
                        "initializer": value.initializer,
                        "users": sorted(users.get(value.name, set())),
                    }
                    for value in next((member.enum_values for member in element.members if member.enum_values), [])
                ]
            if element.owner_type_id:
                row["ownerType"] = element.owner_type_id
            if element.body_missing:
                row["bodyMissing"] = True
            rows.append(row)
        return rows

    def _edge_row(self, source_id: str, target_id: str) -> Dict[str, object]:
        source = self.elements[source_id]
        target = self.elements[target_id]
        is_call = source.kind == KIND_FUNCTION and target.kind == KIND_FUNCTION
        return {
            "from": source_id,
            "to": target_id,
            "relation": relation_kind(source.kind, target.kind),
            "callKind": classify_call_kind(source, target) if is_call else "",
        }

    def _edge_sort_key(self, row: Dict[str, object]) -> Tuple[str, str, str]:
        return self.elements[str(row["from"])].file, str(row["from"]), str(row["to"])

    def edge_rows(self) -> List[Dict[str, object]]:
        rows = [
            self._edge_row(source_id, target_id)
            for source_id, targets in self.edges.items()
            for target_id in targets
        ]
        return sorted(rows, key=self._edge_sort_key)

    def macro_edge_rows(self) -> List[Dict[str, object]]:
        rows: List[Dict[str, object]] = []
        for (source_id, target_id), macro_ids in self.relays.paths.items():
            if source_id == target_id or target_id in self.edges[source_id]:
                continue
            row = self._edge_row(source_id, target_id)
            row["via"] = sorted(macro_ids, key=lambda macro_id: (self.elements[macro_id].name, macro_id))
            rows.append(row)
        return sorted(rows, key=self._edge_sort_key)

    def file_rows(self, elements: List[Dict[str, object]]) -> List[Dict[str, object]]:
        by_file: Dict[str, List[Dict[str, object]]] = defaultdict(list)
        for row in elements:
            by_file[str(row["file"])].append(row)
        rows: List[Dict[str, object]] = []
        for path, file_elements in sorted(by_file.items()):
            compound_id = self.model.file_ids.get(path, "")
            rows.append(
                {
                    "path": path,
                    "area": path_area(path),
                    "elementCount": len(file_elements),
                    "kinds": count_values(file_elements, "kind"),
                    "scopes": count_values(file_elements, "scope"),
                    "staticCount": sum(1 for row in file_elements if row["isStatic"]),
                    "dependencyCount": sum(int(row["dependencyCount"]) for row in file_elements),
                    "levels": count_values(file_elements, "level"),
                    "callClasses": count_values(file_elements, "callClass"),
                    "brief": self.model.file_briefs.get(path, ""),
                    "htmlUrl": build_file_html_url(compound_id),
                    "sourceUrl": build_file_source_url(compound_id),
                    "gitUrl": self.git_urls.url_for(path),
                }
            )
        return rows

    def group_rows(self, elements: List[Dict[str, object]]) -> List[Dict[str, object]]:
        by_group: Dict[str, List[Dict[str, object]]] = defaultdict(list)
        for row in elements:
            if row["groupId"]:
                by_group[str(row["groupId"])].append(row)
        parents: Dict[str, List[str]] = defaultdict(list)
        for group in self.model.groups.values():
            for child_id in group.child_ids:
                if child_id in self.model.groups:
                    parents[child_id].append(group.id)
        rows: List[Dict[str, object]] = []
        for group in sorted(self.model.groups.values(), key=lambda group: (group.title, group.id)):
            group_elements = by_group.get(group.id, [])
            parent_ids = sorted(parents.get(group.id, []))
            rows.append(
                {
                    "name": group.name,
                    "title": group.title,
                    "parents": parent_ids,
                    "elementCount": len(group_elements),
                    "kinds": count_values(group_elements, "kind"),
                    "scopes": count_values(group_elements, "scope"),
                    "fileCount": len({row["file"] for row in group_elements}),
                    "id": group.id,
                    "htmlUrl": build_file_html_url(group.id),
                    "brief": group.brief,
                }
            )
        return rows


def count_values(rows: Iterable[Dict[str, object]], key: str) -> Dict[str, int]:
    counts: Dict[str, int] = defaultdict(int)
    for row in rows:
        value = row[key]
        if value != "":
            counts[str(value)] += 1
    return dict(sorted(counts.items()))


def build_report_data(
    xml_dir: Path,
    output_dir: Path,
    category_id: str,
    source_dir: Optional[Path] = None,
) -> Dict[str, object]:
    builder = ReportBuilder(load_xml_model(xml_dir), source_dir)
    elements = builder.element_rows()
    edges = builder.edge_rows()
    files = builder.file_rows(elements)
    groups = builder.group_rows(elements)
    return {
        "meta": {
            "formatVersion": DATA_FORMAT_VERSION,
            "categoryId": category_id,
            "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "xmlDir": normalize_path(str(xml_dir)),
            "outputDir": normalize_path(str(output_dir)),
            "source": "doxygen-xml",
        },
        "summary": {
            "elementCount": len(elements),
            "edgeCount": len(edges),
            "fileCount": len(files),
            "groupCount": len(groups),
            "cycleCount": len(builder.cycles),
            "kinds": count_values(elements, "kind"),
            "scopes": count_values(elements, "scope"),
        },
        "elements": elements,
        "edges": edges,
        "macroEdges": builder.macro_edge_rows(),
        "files": files,
        "groups": groups,
        "cycles": builder.cycles,
    }


def write_data_js(output_dir: Path, data: Dict[str, object]) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2)
    (output_dir / "dependency-data.js").write_text(
        "window.DoxyfwDependencyData = " + text + ";\n",
        encoding="utf-8",
    )


def write_data_json(output_dir: Path, data: Dict[str, object]) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2)
    (output_dir / "dependency-data.json").write_text(text + "\n", encoding="utf-8")


ELEMENT_CSV_FIELDS = [
    "kind",
    "typeKind",
    "name",
    "qualifiedName",
    "otherNames",
    "scope",
    "level",
    "depth",
    "cycleId",
    "cycleSize",
    "isStatic",
    "isMacroRelay",
    "area",
    "file",
    "line",
    "declaredIn",
    "groupId",
    "groupTitle",
    "dependencyCount",
    "userCount",
    "transitiveUserCount",
    "affectedFileCount",
    "callClass",
    "callKind",
    "calleeCount",
    "callerCount",
    "crossFileCalleeCount",
    "id",
    "htmlUrl",
    "sourceUrl",
    "gitUrl",
    "brief",
]

EDGE_CSV_FIELDS = [
    "fromKind",
    "fromName",
    "fromFile",
    "toKind",
    "toName",
    "toFile",
    "relation",
    "viaMacro",
    "callKind",
    "fromId",
    "toId",
]

GROUP_CSV_FIELDS = [
    "name",
    "title",
    "parentId",
    "parentTitle",
    "elementCount",
    "kinds",
    "scopes",
    "fileCount",
    "id",
    "htmlUrl",
    "brief",
]

FILE_CSV_FIELDS = [
    "path",
    "area",
    "elementCount",
    "kinds",
    "scopes",
    "staticCount",
    "dependencyCount",
    "levels",
    "callClasses",
    "brief",
    "htmlUrl",
    "sourceUrl",
    "gitUrl",
]

# 要素の一覧に置き換えた、以前の関数の一覧。同じ出力先に残っている場合は削除する。
OBSOLETE_FILES = ("dependency-functions.csv", "dependency-functions-utf8-bom.csv")


def csv_value(value: object) -> object:
    """CSV に書く値にする。画面から保存する CSV (JavaScript の csvValue) と同じ規則とする。"""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ";".join(str(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return value


def edge_csv_rows(data: Dict[str, object]) -> List[Dict[str, object]]:
    elements = {str(row["id"]): row for row in data["elements"]}
    rows: List[Dict[str, object]] = []
    for edge in [*data["edges"], *data["macroEdges"]]:
        source = elements[edge["from"]]
        target = elements[edge["to"]]
        rows.append(
            {
                "fromKind": source["kind"],
                "fromName": source["name"],
                "fromFile": source["file"],
                "toKind": target["kind"],
                "toName": target["name"],
                "toFile": target["file"],
                "relation": edge["relation"],
                "viaMacro": [elements[macro_id]["name"] for macro_id in edge.get("via", [])],
                "callKind": edge["callKind"],
                "fromId": edge["from"],
                "toId": edge["to"],
            }
        )
    rows.sort(key=lambda row: (row["fromFile"], row["fromId"], row["toId"]))
    return rows


def group_csv_rows(data: Dict[str, object]) -> List[Dict[str, object]]:
    titles = {row["id"]: row["title"] for row in data["groups"]}
    return [
        {
            **row,
            "parentId": row["parents"],
            "parentTitle": [titles[parent_id] for parent_id in row["parents"]],
        }
        for row in data["groups"]
    ]


def write_csv(output_dir: Path, data: Dict[str, object]) -> None:
    tables = (
        ("dependency-elements", ELEMENT_CSV_FIELDS, data["elements"]),
        ("dependency-edges", EDGE_CSV_FIELDS, edge_csv_rows(data)),
        ("dependency-groups", GROUP_CSV_FIELDS, group_csv_rows(data)),
        ("dependency-files", FILE_CSV_FIELDS, data["files"]),
    )
    for base_name, fieldnames, rows in tables:
        for suffix, encoding in (("", "utf-8"), ("-utf8-bom", "utf-8-sig")):
            with (output_dir / (base_name + suffix + ".csv")).open("w", encoding=encoding, newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for row in rows:
                    writer.writerow({name: csv_value(row.get(name)) for name in fieldnames})
    for name in OBSOLETE_FILES:
        obsolete = output_dir / name
        if obsolete.is_file():
            obsolete.unlink()


def collect_git_info(source_dir: Optional[Path]) -> str:
    """対象 (Doxyfile.part の所在ディレクトリ) が所属する Git のブランチ名と短縮ハッシュを返す。

    形式は "main(48c6d43)"。未コミットの追加・変更・削除がある場合は "main(48c6d43*)"。
    Git 管理下でない場合や情報を取得できない場合は空文字列 (対象欄には付加しない)。
    """
    if source_dir is None:
        return ""

    def run_git(*args: str) -> Optional[str]:
        try:
            result = subprocess.run(
                ["git", "-C", str(source_dir), *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except OSError:
            return None
        if result.returncode != 0:
            return None
        return result.stdout.strip()

    if run_git("rev-parse", "--is-inside-work-tree") != "true":
        return ""
    branch = run_git("rev-parse", "--abbrev-ref", "HEAD")
    short_hash = run_git("rev-parse", "--short=7", "HEAD")
    if not branch or not short_hash:
        return ""
    status = run_git("status", "--porcelain")
    dirty = "*" if status else ""
    return f"{branch} ({short_hash}{dirty})"


def write_html(output_dir: Path, category_id: str, git_info: str = "") -> None:
    title = "依存関係レポート"
    escaped_category = html.escape(category_id or "doxygen")
    if git_info:
        escaped_category += " " + html.escape(git_info)
    js_category = json.dumps(category_id or "doxygen", ensure_ascii=False)
    html_text = f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <link rel="stylesheet" href="../doxygen.css">
  <script src="dependency-data.js"></script>
  <script src="cytoscape.min.js"></script>
  <script src="webcola.min.js"></script>
  <script src="cytoscape-cola.js"></script>
  <script>
    (function () {{
      "use strict";
      const key = "doxyfw-dependency-theme";
      let theme = "";
      try {{
        theme = window.localStorage ? window.localStorage.getItem(key) || "" : "";
      }} catch (err) {{
        theme = "";
      }}
      if (theme !== "light" && theme !== "dark") {{
        theme = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      }}
      document.documentElement.setAttribute("data-theme", theme);
    }}());
  </script>
  <style>
    :root {{
      color-scheme: light;
      --dep-page-bg: #ffffff;
      --dep-text: #111827;
      --dep-muted: #596579;
      --dep-border: #d8dee8;
      --dep-bg: #f7f9fc;
      --dep-accent: #0e639c;
      --dep-warning: #a16207;
      --dep-danger: #b91c1c;
      --dep-input-bg: #ffffff;
      --dep-input-text: #1f2937;
      --dep-input-border: #b8c2d1;
      --dep-input-focus: #0e639c;
      --dep-table-scrollbar-thumb: #888888;
      --dep-table-scrollbar-thumb-hover: #757575;
      --dep-filter-warning-bg: #fef3c7;
      --dep-filter-warning-text: #713f12;
      --dep-badge-text: #111827;
      --dep-badge-leaf-bg: #dcfce7;
      --dep-badge-leaf-border: #16a34a;
      --dep-badge-local-bg: #e0f2fe;
      --dep-badge-local-border: #0284c7;
      --dep-badge-cycle-bg: #fee2e2;
      --dep-badge-cycle-border: #dc2626;
      --dep-badge-caller-bg: #fef3c7;
      --dep-badge-caller-border: #d97706;
      --dep-badge-library-bg: #eef2ff;
      --dep-badge-library-border: #4f46e5;
      --dep-badge-source-bg: #f3e8ff;
      --dep-badge-source-border: #9333ea;
      --dep-graph-bg: #ffffff;
      --dep-graph-label-bg: #ffffff;
      --dep-graph-text: #111827;
      --dep-graph-parent-text: #1f2937;
      --dep-graph-node-bg: #dbeafe;
      --dep-graph-node-border: #2563eb;
      --dep-graph-file-bg: #f8fafc;
      --dep-graph-file-border: #64748b;
      --dep-graph-muted-file-bg: #f8fafc;
      --dep-graph-muted-file-border: #dbe4f0;
      --dep-graph-muted-file-text: #a8b4c3;
      --dep-graph-parent-bg: #f1f5f9;
      --dep-graph-edge: #64748b;
      --dep-graph-muted-edge: #e2e8f0;
      --dep-graph-active-edge: #334155;
      --dep-graph-emphasis-edge: #111827;
      --dep-graph-leaf-bg: #dcfce7;
      --dep-graph-leaf-border: #16a34a;
      --dep-graph-local-bg: #e0f2fe;
      --dep-graph-local-border: #0284c7;
      --dep-graph-caller-bg: #fef3c7;
      --dep-graph-caller-border: #d97706;
      --dep-graph-danger-bg: #fee2e2;
      --dep-graph-danger-border: #dc2626;
      --dep-graph-library-bg: #eef2ff;
      --dep-graph-library-border: #4f46e5;
      --dep-graph-muted-library-bg: #f7f9ff;
      --dep-graph-muted-library-border: #d5ddff;
      --dep-graph-source-bg: #f3e8ff;
      --dep-graph-source-border: #9333ea;
      --dep-graph-muted-source-bg: #fbf5ff;
      --dep-graph-muted-source-border: #eadcff;
      --dep-graph-group-bg: #fef9c3;
      --dep-graph-group-border: #a16207;
      --dep-graph-muted-group-bg: #fffce1;
      --dep-graph-muted-group-border: #e8d8c1;
      --dep-graph-macro-bg: #ccfbf1;
      --dep-graph-macro-border: #0f766e;
      --dep-graph-value-bg: #e2e8f0;
      --dep-graph-value-border: #475569;
      --dep-graph-enum-bg: #fce7f3;
      --dep-graph-enum-border: #be185d;
      --dep-graph-type-bg: #ede9fe;
      --dep-graph-type-border: #6d28d9;
    }}
    :root[data-theme="dark"] {{
      color-scheme: dark;
      --dep-page-bg: #1e1e1e;
      --dep-text: #d4d4d4;
      --dep-muted: #9b9b9b;
      --dep-border: #3c3c3c;
      --dep-bg: #252526;
      --dep-accent: #3794d8;
      --dep-warning: #cca700;
      --dep-danger: #f48771;
      --dep-input-bg: #1e1e1e;
      --dep-input-text: #d4d4d4;
      --dep-input-border: #3c3c3c;
      --dep-input-focus: #3794d8;
      --dep-table-scrollbar-thumb: #676767;
      --dep-table-scrollbar-thumb-hover: #787878;
      --dep-filter-warning-bg: #3a3314;
      --dep-filter-warning-text: #d7ba7d;
      --dep-badge-text: #d4d4d4;
      --dep-badge-leaf-bg: #163b2b;
      --dep-badge-leaf-border: #4ec9b0;
      --dep-badge-local-bg: #17364a;
      --dep-badge-local-border: #4fc1ff;
      --dep-badge-cycle-bg: #4b2525;
      --dep-badge-cycle-border: #f48771;
      --dep-badge-caller-bg: #3f321b;
      --dep-badge-caller-border: #d7ba7d;
      --dep-badge-library-bg: #2d2a4a;
      --dep-badge-library-border: #9cdcfe;
      --dep-badge-source-bg: #3b2a4a;
      --dep-badge-source-border: #c586c0;
      --dep-graph-bg: #1e1e1e;
      --dep-graph-label-bg: #252526;
      --dep-graph-text: #d4d4d4;
      --dep-graph-parent-text: #d4d4d4;
      --dep-graph-node-bg: #264f78;
      --dep-graph-node-border: #3794ff;
      --dep-graph-file-bg: #252526;
      --dep-graph-file-border: #858585;
      --dep-graph-muted-file-bg: #171717;
      --dep-graph-muted-file-border: #242424;
      --dep-graph-muted-file-text: #505050;
      --dep-graph-parent-bg: #2d2d30;
      --dep-graph-edge: #858585;
      --dep-graph-muted-edge: #2d2d2d;
      --dep-graph-active-edge: #c5c5c5;
      --dep-graph-emphasis-edge: #f3f4f6;
      --dep-graph-leaf-bg: #163b2b;
      --dep-graph-leaf-border: #4ec9b0;
      --dep-graph-local-bg: #17364a;
      --dep-graph-local-border: #4fc1ff;
      --dep-graph-caller-bg: #3f321b;
      --dep-graph-caller-border: #d7ba7d;
      --dep-graph-danger-bg: #4b2525;
      --dep-graph-danger-border: #f48771;
      --dep-graph-library-bg: #2d2a4a;
      --dep-graph-library-border: #9cdcfe;
      --dep-graph-muted-library-bg: #1f1f22;
      --dep-graph-muted-library-border: #2a3134;
      --dep-graph-source-bg: #3b2a4a;
      --dep-graph-source-border: #c586c0;
      --dep-graph-muted-source-bg: #211f22;
      --dep-graph-muted-source-border: #2e282e;
      --dep-graph-group-bg: #422006;
      --dep-graph-group-border: #eab308;
      --dep-graph-muted-group-bg: #221e1c;
      --dep-graph-muted-group-border: #322d1c;
      --dep-graph-macro-bg: #134e4a;
      --dep-graph-macro-border: #5eead4;
      --dep-graph-value-bg: #334155;
      --dep-graph-value-border: #94a3b8;
      --dep-graph-enum-bg: #500724;
      --dep-graph-enum-border: #f9a8d4;
      --dep-graph-type-bg: #2e1065;
      --dep-graph-type-border: #c4b5fd;
    }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--dep-page-bg);
      color: var(--dep-text);
      scrollbar-color: color-mix(in srgb, var(--dep-accent) 55%, var(--dep-input-border)) var(--dep-input-bg);
      scrollbar-width: auto;
    }}
    body::-webkit-scrollbar,
    .dep-table-wrap::-webkit-scrollbar,
    .dep-detail::-webkit-scrollbar {{
      width: 14px;
      height: 14px;
    }}
    body::-webkit-scrollbar-track,
    .dep-table-wrap::-webkit-scrollbar-track,
    .dep-detail::-webkit-scrollbar-track {{
      background: var(--dep-input-bg);
    }}
    body::-webkit-scrollbar-thumb,
    .dep-table-wrap::-webkit-scrollbar-thumb,
    .dep-detail::-webkit-scrollbar-thumb {{
      border: 2px solid var(--dep-input-bg);
      border-radius: 999px;
      background: color-mix(in srgb, var(--dep-accent) 55%, var(--dep-input-border));
    }}
    body::-webkit-scrollbar-thumb:hover,
    .dep-table-wrap::-webkit-scrollbar-thumb:hover,
    .dep-detail::-webkit-scrollbar-thumb:hover {{
      background: color-mix(in srgb, var(--dep-accent) 75%, var(--dep-input-border));
    }}
    .dep-table-wrap::-webkit-scrollbar-thumb,
    .dep-detail::-webkit-scrollbar-thumb {{
      background: var(--dep-table-scrollbar-thumb);
    }}
    .dep-table-wrap::-webkit-scrollbar-thumb:hover,
    .dep-detail::-webkit-scrollbar-thumb:hover {{
      background: var(--dep-table-scrollbar-thumb-hover);
    }}
    main {{
      max-width: min(2000px, 96vw);
      margin: 0 auto;
      padding: 20px;
    }}
    h1 {{
      font-size: 1.6rem;
      margin: 0;
    }}
    .dep-title-row {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      margin: 0 0 12px;
    }}
    .dep-meta {{
      color: var(--dep-muted);
      display: inline;
      font-size: 1rem;
      font-weight: 400;
      margin-left: 10px;
    }}
    .dep-summary {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 8px;
      margin-bottom: 18px;
    }}
    .dep-metric {{
      display: flex;
      align-items: baseline;
      gap: 8px;
      border: 1px solid var(--dep-border);
      border-radius: 6px;
      padding: 10px;
      background: var(--dep-bg);
    }}
    .dep-metric strong {{
      font-size: 1.35rem;
    }}
    .dep-view-filters {{
      display: grid;
      gap: 6px;
      margin-bottom: 12px;
    }}
    .dep-toggle-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
    }}
    .dep-toggle-label {{
      color: var(--dep-muted);
      font-size: 0.9rem;
    }}
    .dep-toggle {{
      min-height: 30px;
      border: 1px solid var(--dep-input-border);
      border-radius: 4px;
      padding: 3px 10px;
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      cursor: pointer;
      font: inherit;
      font-size: 0.9rem;
    }}
    .dep-toggle-count {{
      margin-left: 4px;
      font-variant-numeric: tabular-nums;
    }}
    .dep-toggle:hover:not(:disabled) {{
      border-color: var(--dep-input-focus);
      color: var(--dep-input-focus);
    }}
    .dep-toggle[aria-pressed="true"],
    .dep-graph-toolbar button.dep-toggle[aria-pressed="true"] {{
      border-color: var(--dep-accent);
      background: color-mix(in srgb, var(--dep-accent) 18%, var(--dep-input-bg));
      box-shadow: inset 0 -2px 0 var(--dep-accent);
      font-weight: 600;
    }}
    .dep-toggle:disabled,
    .dep-graph-toolbar button.dep-toggle:disabled {{
      cursor: default;
      opacity: 0.5;
    }}
    .dep-controls {{
      display: grid;
      grid-template-columns: minmax(220px, 1fr) repeat(5, minmax(110px, 190px)) auto;
      gap: 8px;
      margin-bottom: 12px;
    }}
    .dep-file-controls {{
      grid-template-columns: minmax(220px, 1fr) repeat(4, minmax(110px, 190px)) auto;
    }}
    .dep-group-controls {{
      grid-template-columns: minmax(220px, 1fr) auto;
    }}
    .dep-downloads {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}
    .dep-title-actions {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}
    .dep-download-menu {{
      position: relative;
    }}
    .dep-download-menu.open > .dep-download-menu-button {{
      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-bg));
      border-color: var(--dep-accent);
      color: var(--dep-accent);
    }}
    .dep-download-menu-items {{
      position: absolute;
      right: 0;
      top: calc(100% + 4px);
      z-index: 20;
      min-width: 160px;
      display: grid;
      gap: 4px;
      padding: 6px;
      border: 1px solid var(--dep-border);
      border-radius: 4px;
      background: var(--dep-bg);
      box-shadow: 0 6px 18px rgba(0, 0, 0, 0.18);
    }}
    .dep-download-menu-items[hidden] {{
      display: none;
    }}
    .dep-download-menu-items .dep-download {{
      border-color: transparent;
      background: transparent;
      justify-content: flex-start;
    }}
    .dep-download,
    .dep-download-menu-button,
    .dep-theme-toggle {{
      display: inline-flex;
      align-items: center;
      padding: 4px 10px;
      border: 1px solid var(--dep-border);
      border-radius: 4px;
      background: var(--dep-bg);
      color: var(--dep-input-text);
      text-decoration: none;
      font: inherit;
      font-size: 0.9rem;
      cursor: pointer;
    }}
    .dep-download:hover,
    .dep-download-menu-button:hover,
    .dep-theme-toggle:hover {{
      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-bg));
      border-color: var(--dep-accent);
      color: var(--dep-accent);
    }}
    .dep-download-menu-items .dep-download:hover {{
      border-color: transparent;
    }}
    .dep-settings-items {{
      min-width: 140px;
    }}
    .dep-settings-label {{
      padding: 4px 8px 2px;
      font-size: 11px;
      color: var(--dep-muted);
    }}
    .dep-settings-items button.dep-menu-option {{
      display: block;
      width: 100%;
      border: 0;
      border-radius: 4px;
      padding: 4px 8px 4px 24px;
      background: transparent;
      color: var(--dep-input-text);
      cursor: pointer;
      font: inherit;
      font-size: 0.9rem;
      text-align: left;
      position: relative;
    }}
    .dep-settings-items button.dep-menu-option:hover {{
      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-input-bg));
      color: var(--dep-accent);
    }}
    .dep-settings-items button.dep-menu-option.checked::before {{
      content: "\\2713";
      position: absolute;
      left: 8px;
    }}
    input, select {{
      width: 100%;
      box-sizing: border-box;
      min-height: 34px;
      border: 1px solid var(--dep-input-border);
      border-radius: 4px;
      padding: 6px 8px;
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      color-scheme: inherit;
    }}
    select {{
      padding-right: 32px;
    }}
    input:focus, select:focus {{
      border-color: var(--dep-input-focus);
      box-shadow: 0 0 0 2px color-mix(in srgb, var(--dep-input-focus) 18%, transparent);
      outline: none;
    }}
    select option {{
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      padding-right: 24px;
    }}
    .dep-layout {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 340px;
      gap: 14px;
      align-items: start;
    }}
    .dep-table-panel {{
      min-width: 0;
    }}
    .dep-filter-notice {{
      display: none;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 8px;
      border: 1px solid color-mix(in srgb, var(--dep-warning) 45%, var(--dep-border));
      border-radius: 6px;
      padding: 8px 10px;
      background: var(--dep-filter-warning-bg);
      color: var(--dep-filter-warning-text);
    }}
    .dep-filter-notice.visible {{
      display: flex;
    }}
    .dep-neighbor-button,
    .dep-filter-clear {{
      border: 1px solid var(--dep-input-border);
      border-radius: 4px;
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      cursor: pointer;
      font: inherit;
    }}
    .dep-filter-clear {{
      flex: 0 0 auto;
      min-height: 34px;
      padding: 6px 12px;
      white-space: nowrap;
    }}
    .dep-filter-clear:hover {{
      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-bg));
      border-color: var(--dep-input-focus);
      color: var(--dep-input-focus);
    }}
    .dep-table-wrap {{
      overflow: auto;
      border: 1px solid var(--dep-border);
      border-radius: 6px;
      max-height: calc(100vh - 310px);
      scrollbar-color: var(--dep-table-scrollbar-thumb) var(--dep-input-bg);
      scrollbar-width: auto;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.9rem;
    }}
    th, td {{
      padding: 5px 7px;
      border-bottom: 1px solid var(--dep-border);
      vertical-align: top;
      white-space: nowrap;
    }}
    th {{
      position: sticky;
      top: 0;
      background: var(--dep-bg);
      text-align: left;
      z-index: 1;
    }}
    .dep-sort-button {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      border: 0;
      padding: 0;
      background: transparent;
      color: inherit;
      cursor: pointer;
      font: inherit;
      font-weight: 600;
      text-align: inherit;
    }}
    .dep-sort-button:hover {{
      color: var(--dep-accent);
    }}
    .dep-sort-mark {{
      display: inline-block;
      min-width: 1em;
      color: var(--dep-accent);
      font-size: 0.78rem;
      line-height: 1;
    }}
    .dep-num {{
      font-variant-numeric: tabular-nums;
      text-align: right;
    }}
    tr {{
      cursor: pointer;
    }}
    tr:hover {{
      background: color-mix(in srgb, var(--dep-border) 30%, transparent);
    }}
    tr.selected, tr.selected:hover {{
      background: color-mix(in srgb, var(--dep-accent) 18%, transparent);
    }}
    .dep-file {{
      max-width: 420px;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .badge {{
      display: inline-block;
      border-radius: 999px;
      padding: 2px 6px;
      border: 1px solid var(--dep-border);
      background: var(--dep-bg);
      color: var(--dep-badge-text);
      font-size: 0.74rem;
      line-height: 1.2;
    }}
    /* 数千行の表では、行の中の inline-block が配置の時間の 3 分の 1 を占めるため、inline にする。 */
    td .badge {{
      display: inline;
    }}
    .badge.leaf-static,
    .badge.include-static-leaf,
    .badge.include-internal-static-leaf,
    .badge.leaf-global {{
      background: var(--dep-badge-leaf-bg);
      border-color: var(--dep-badge-leaf-border);
    }}
    .badge.file-local {{
      background: var(--dep-badge-local-bg);
      border-color: var(--dep-badge-local-border);
    }}
    .badge.cycle {{
      background: var(--dep-badge-cycle-bg);
      border-color: var(--dep-badge-cycle-border);
    }}
    .badge.libsrc-file-caller,
    .badge.src-file-caller,
    .badge.other-to-libsrc-caller,
    .badge.cross-area-caller {{
      background: var(--dep-badge-caller-bg);
      border-color: var(--dep-badge-caller-border);
    }}
    .badge.area-library {{
      background: var(--dep-badge-library-bg);
      border-color: var(--dep-badge-library-border);
    }}
    .badge.area-source {{
      background: var(--dep-badge-source-bg);
      border-color: var(--dep-badge-source-border);
    }}
    .dep-detail {{
      border: 1px solid var(--dep-border);
      border-radius: 6px;
      padding: 12px;
      min-height: 240px;
      background: var(--dep-bg);
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
    }}
    .dep-detail-body {{
      flex: 1 1 auto;
      min-height: 0;
    }}
    .dep-detail-footer {{
      flex: 0 0 auto;
      text-align: right;
      padding-top: 8px;
    }}
    .dep-detail-copy {{
      border: 1px solid var(--dep-border);
      border-radius: 4px;
      padding: 4px 12px;
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      font: inherit;
      font-size: 0.85rem;
      cursor: pointer;
    }}
    .dep-detail-copy:hover:not(:disabled) {{
      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-bg));
      border-color: var(--dep-input-focus);
      color: var(--dep-input-focus);
    }}
    .dep-detail-copy:disabled {{
      cursor: default;
      color: var(--dep-muted);
    }}
    .dep-detail h2 {{
      margin: 0 0 8px;
      font-size: 1.05rem;
      overflow-wrap: anywhere;
    }}
    .dep-detail .dep-brief {{
      margin: 0 0 12px;
      color: var(--dep-text);
      font-size: 0.95rem;
      line-height: 1.5;
      white-space: pre-wrap;
    }}
    .dep-detail dl {{
      display: grid;
      grid-template-columns: 120px minmax(0, 1fr);
      gap: 6px 10px;
      margin: 0 0 12px;
    }}
    .dep-detail dt {{
      color: var(--dep-muted);
    }}
    .dep-detail dd {{
      margin: 0;
      overflow-wrap: anywhere;
    }}
    .dep-detail a {{
      color: var(--dep-accent);
      overflow-wrap: anywhere;
    }}
    .dep-detail a:hover {{
      color: var(--dep-accent);
      text-decoration-thickness: 2px;
    }}
    .dep-neighbors {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 10px;
    }}
    .dep-neighbors ul {{
      margin: 4px 0 0;
      padding-left: 18px;
    }}
    .dep-neighbor-button {{
      max-width: 100%;
      padding: 0;
      border-color: transparent;
      background: transparent;
      color: var(--dep-accent);
      text-align: left;
      text-decoration: none;
      white-space: normal;
      overflow-wrap: anywhere;
    }}
    .dep-neighbor-button:hover {{
      border-color: transparent;
      color: var(--dep-accent);
      text-decoration: none;
    }}
    .dep-neighbors small {{
      overflow-wrap: anywhere;
    }}
    .dep-external-callee {{
      color: var(--dep-muted);
      overflow-wrap: anywhere;
    }}
    .dep-hidden-count {{
      margin: 6px 0 0;
      color: var(--dep-muted);
      font-size: 0.9rem;
    }}
    .dep-empty {{
      color: var(--dep-muted);
    }}
    .dep-table-empty td {{
      padding: 14px;
      cursor: default;
      color: var(--dep-muted);
    }}
    .dep-tabs {{
      display: flex;
      gap: 6px;
      margin: 0 0 12px;
      border-bottom: 1px solid var(--dep-border);
    }}
    .dep-tab {{
      min-height: 34px;
      border: 1px solid transparent;
      border-bottom: 0;
      border-radius: 6px 6px 0 0;
      padding: 6px 12px;
      background: transparent;
      color: var(--dep-input-text);
      cursor: pointer;
      font: inherit;
    }}
    .dep-tab.active {{
      border-color: var(--dep-border);
      background: var(--dep-bg);
      color: var(--dep-accent);
      font-weight: 600;
    }}
    .dep-panel {{
      display: none;
    }}
    .dep-panel.active {{
      display: block;
    }}
    .dep-graph-layout {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 340px;
      gap: 14px;
      align-items: start;
    }}
    .dep-graph-shell {{
      position: relative;
      min-width: 0;
    }}
    /* ボタンの列と案内を左上に重ねる。ボタンの列の外側では、クリックをマップへ通す。 */
    .dep-graph-overlay {{
      position: absolute;
      top: 10px;
      left: 10px;
      z-index: 40;
      display: grid;
      gap: 8px;
      justify-items: start;
      pointer-events: none;
    }}
    .dep-graph-toolbar {{
      pointer-events: auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }}
    /* inert 時はツールバー コンテナを hit-test 可能なまま残し、ボタンだけ無効化する。
       コンテナへ pointer-events:none を付けるとクリックが背後のグラフへ貫通し、レイアウト
       中の物理クリックが背景タップ (選択解除) を発火させてしまうため、ボタンで吸収する。 */
    .dep-graph-shell.controls-inert .dep-graph-toolbar button {{
      pointer-events: none;
      cursor: default;
      opacity: 0.55;
    }}
    .dep-graph-toolbar button {{
      min-height: 30px;
      border: 1px solid var(--dep-input-border);
      border-radius: 4px;
      padding: 4px 8px;
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      cursor: pointer;
      font: inherit;
    }}
    .dep-graph-toolbar button:hover {{
      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-bg));
      border-color: var(--dep-input-focus);
      color: var(--dep-input-focus);
    }}
    .dep-box-mode {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      border: 1px solid var(--dep-input-border);
      border-radius: 4px;
      padding: 0 0 0 8px;
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      font-size: 0.9rem;
    }}
    .dep-graph-toolbar .dep-box-mode button {{
      border-width: 0 0 0 1px;
      border-radius: 0;
    }}
    .dep-graph-notices {{
      display: grid;
      gap: 6px;
      justify-items: start;
    }}
    .dep-graph-notices p {{
      margin: 0;
      border: 1px solid color-mix(in srgb, var(--dep-warning) 45%, var(--dep-border));
      border-radius: 4px;
      padding: 4px 10px;
      background: var(--dep-filter-warning-bg);
      color: var(--dep-filter-warning-text);
      font-size: 0.85rem;
    }}
    .dep-graph-notices p[hidden] {{
      display: none;
    }}
    .dep-legend {{
      position: fixed;
      z-index: 900;
      width: 330px;
      max-width: calc(100vw - 16px);
      max-height: min(640px, calc(100vh - 16px));
      display: flex;
      flex-direction: column;
      box-sizing: border-box;
      border: 1px solid var(--dep-border);
      border-radius: 6px;
      background: var(--dep-graph-bg);
      color: var(--dep-text);
      box-shadow: 0 10px 24px rgba(15, 23, 42, 0.24);
      font-size: 0.85rem;
    }}
    .dep-legend[hidden] {{
      display: none;
    }}
    .dep-legend-header {{
      flex: 0 0 auto;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 6px 8px 6px 12px;
      border-bottom: 1px solid var(--dep-border);
      background: var(--dep-bg);
      border-radius: 6px 6px 0 0;
      cursor: move;
      touch-action: none;
      user-select: none;
      font-weight: 600;
    }}
    .dep-legend.collapsed .dep-legend-header {{
      border-bottom: 0;
      border-radius: 6px;
    }}
    .dep-legend-header button {{
      border: 1px solid var(--dep-input-border);
      border-radius: 4px;
      padding: 2px 8px;
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      cursor: pointer;
      font: inherit;
      font-size: 0.8rem;
      font-weight: 400;
    }}
    .dep-legend-body {{
      flex: 1 1 auto;
      min-height: 0;
      overflow: auto;
      padding: 4px 12px 12px;
      scrollbar-color: var(--dep-table-scrollbar-thumb) var(--dep-input-bg);
    }}
    .dep-legend.collapsed .dep-legend-body {{
      display: none;
    }}
    .dep-legend-body h3 {{
      margin: 10px 0 4px;
      color: var(--dep-muted);
      font-size: 0.8rem;
      font-weight: 600;
    }}
    .dep-legend-body ul {{
      margin: 0;
      padding: 0;
      list-style: none;
    }}
    .dep-legend-body li {{
      display: grid;
      grid-template-columns: 64px minmax(0, 1fr);
      align-items: center;
      gap: 8px;
      min-height: 28px;
    }}
    .dep-legend-body svg {{
      display: block;
    }}
    .dep-graph {{
      position: relative;
      width: 100%;
      height: calc(100vh - 260px);
      min-height: 520px;
      border: 1px solid var(--dep-border);
      border-radius: 6px;
      background: var(--dep-graph-bg);
    }}
    .dep-graph-hidden-notice {{
      position: absolute;
      right: 10px;
      bottom: 10px;
      z-index: 30;
      display: none;
      padding: 4px 10px;
      border: 1px solid var(--dep-border);
      border-radius: 4px;
      background: var(--dep-input-bg);
      color: var(--dep-input-text);
      font: inherit;
      font-size: 0.78rem;
      cursor: pointer;
    }}
    .dep-graph-hidden-notice.visible {{
      display: block;
    }}
    .dep-graph-hidden-notice:hover {{
      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-input-bg));
      color: var(--dep-accent);
      border-color: var(--dep-accent);
    }}
    .dep-graph.layout-initializing::after,
    .dep-graph.layout-relayouting::after {{
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      color: var(--dep-muted);
      font-size: 0.95rem;
      padding: 8px 12px;
      border: 1px solid var(--dep-border);
      border-radius: 6px;
      background: color-mix(in srgb, var(--dep-bg) 82%, transparent);
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
      pointer-events: none;
      z-index: 20;
    }}
    .dep-graph.layout-initializing::after {{
      content: "初期化しています...";
    }}
    .dep-graph.layout-relayouting::after {{
      content: "レイアウトしています...";
    }}
    .dep-graph.layout-initializing::after,
    .dep-graph.layout-relayouting::after {{
      inset: 0;
      transform: none;
      border: 0;
      border-radius: 0;
      background: var(--dep-graph-bg);
      box-shadow: none;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .dep-graph.layout-initializing canvas,
    .dep-graph.layout-relayouting canvas {{
      opacity: 0;
    }}
    .dep-graph-note {{
      color: var(--dep-muted);
      margin: 0 0 8px;
    }}
    .dep-detail ul {{
      margin: 6px 0 0;
      padding-left: 18px;
    }}
    .dep-detail li {{
      margin: 2px 0;
      overflow-wrap: anywhere;
    }}
    .dep-graph-context-menu {{
      position: fixed;
      z-index: 1000;
      display: none;
      min-width: 180px;
      border: 1px solid var(--dep-border);
      border-radius: 6px;
      padding: 4px;
      background: var(--dep-input-bg);
      box-shadow: 0 10px 24px rgba(15, 23, 42, 0.18);
    }}
    .dep-graph-context-menu.visible {{
      display: block;
    }}
    .dep-graph-context-menu button {{
      display: block;
      width: 100%;
      min-height: 30px;
      border: 0;
      border-radius: 4px;
      padding: 6px 8px;
      background: transparent;
      color: var(--dep-input-text);
      cursor: pointer;
      font: inherit;
      text-align: left;
    }}
    .dep-graph-context-menu button:hover {{
      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-input-bg));
      color: var(--dep-accent);
    }}
    .dep-graph-context-menu-separator {{
      height: 0;
      margin: 4px 4px;
      border-top: 1px solid var(--dep-border);
    }}
    .dep-graph-context-menu-label {{
      padding: 6px 8px 2px;
      font-size: 11px;
      color: var(--dep-muted);
    }}
    .dep-graph-context-menu button.dep-menu-option {{
      padding-left: 24px;
      position: relative;
    }}
    .dep-graph-context-menu button.dep-menu-option.checked::before {{
      content: "\\2713";
      position: absolute;
      left: 8px;
    }}
    @media (min-width: 981px) {{
      html, body {{
        height: 100%;
        overflow: hidden;
      }}
      main {{
        box-sizing: border-box;
        height: 100vh;
        display: flex;
        flex-direction: column;
        overflow: hidden;
      }}
      .dep-summary {{
        flex: 0 0 auto;
      }}
      .dep-view-filters {{
        flex: 0 0 auto;
      }}
      .dep-tabs {{
        flex: 0 0 auto;
      }}
      .dep-panel.active {{
        flex: 1 1 auto;
        min-height: 0;
        display: flex;
        flex-direction: column;
      }}
      .dep-controls {{
        flex: 0 0 auto;
      }}
      .dep-layout,
      .dep-graph-layout {{
        flex: 1 1 auto;
        min-height: 0;
        align-items: stretch;
      }}
      .dep-table-panel {{
        display: flex;
        flex-direction: column;
        min-height: 0;
      }}
      .dep-graph-shell {{
        min-height: 0;
      }}
      .dep-filter-notice {{
        flex: 0 0 auto;
      }}
      .dep-table-wrap {{
        max-height: 100%;
        overflow: auto;
        scrollbar-width: auto;
      }}
      /* スクロールは本文 (dep-detail-body) 側で行い、コピー ボタン (footer) は
         ペイン右下に固定表示する。 */
      .dep-detail {{
        max-height: 100%;
        overflow: hidden;
      }}
      .dep-detail-body {{
        overflow: auto;
        scrollbar-width: auto;
        scrollbar-color: var(--dep-table-scrollbar-thumb) var(--dep-input-bg);
      }}
      .dep-table-wrap {{
        scrollbar-color: var(--dep-table-scrollbar-thumb) var(--dep-input-bg);
      }}
      .dep-table-wrap {{
        flex: 1 1 auto;
        min-height: 0;
      }}
      .dep-graph {{
        height: 100%;
        min-height: 0;
      }}
    }}
    @media (max-width: 980px) {{
      main {{
        padding: 12px;
      }}
      .dep-title-row {{
        flex-direction: column;
        align-items: stretch;
      }}
      .dep-downloads {{
        justify-content: flex-start;
      }}
      .dep-download-menu-items {{
        left: 0;
        right: auto;
      }}
      .dep-title-actions {{
        justify-content: flex-start;
      }}
      .dep-controls, .dep-layout, .dep-graph-layout {{
        grid-template-columns: 1fr;
      }}
      .dep-table-wrap {{
        max-height: none;
      }}
      .dep-graph {{
        height: 70vh;
        min-height: 420px;
      }}
      .dep-metric {{
        display: block;
      }}
    }}
  </style>
</head>
<body>
<main>
  <div class="dep-title-row">
    <h1>{title}<span class="dep-meta">対象: {escaped_category}</span></h1>
    <div class="dep-title-actions">
      <section class="dep-downloads" role="group" aria-label="ダウンロード">
        <a class="dep-download" href="dependency-data.json" download data-download-name="dependency-data.json" data-download-kind="json" title="JSON 形式の全データをダウンロード">JSON</a>
        <div class="dep-download-menu">
          <button type="button" class="dep-download-menu-button" aria-expanded="false" title="要素の一覧の CSV をダウンロード">要素 CSV</button>
          <div class="dep-download-menu-items" hidden>
            <a class="dep-download" href="dependency-elements-utf8-bom.csv" download data-download-name="dependency-elements-utf8-bom.csv" data-download-kind="elements-csv" data-download-bom="true" title="要素の一覧の CSV を UTF-8 BOM ありでダウンロード">BOMあり UTF-8</a>
            <a class="dep-download" href="dependency-elements.csv" download data-download-name="dependency-elements.csv" data-download-kind="elements-csv" title="要素の一覧の CSV を UTF-8 BOM なしでダウンロード">BOMなし UTF-8</a>
          </div>
        </div>
        <div class="dep-download-menu">
          <button type="button" class="dep-download-menu-button" aria-expanded="false" title="依存の一覧の CSV をダウンロード">依存 CSV</button>
          <div class="dep-download-menu-items" hidden>
            <a class="dep-download" href="dependency-edges-utf8-bom.csv" download data-download-name="dependency-edges-utf8-bom.csv" data-download-kind="edges-csv" data-download-bom="true" title="依存の一覧の CSV を UTF-8 BOM ありでダウンロード">BOMあり UTF-8</a>
            <a class="dep-download" href="dependency-edges.csv" download data-download-name="dependency-edges.csv" data-download-kind="edges-csv" title="依存の一覧の CSV を UTF-8 BOM なしでダウンロード">BOMなし UTF-8</a>
          </div>
        </div>
        <div class="dep-download-menu">
          <button type="button" class="dep-download-menu-button" aria-expanded="false" title="グループの一覧の CSV をダウンロード">グループ CSV</button>
          <div class="dep-download-menu-items" hidden>
            <a class="dep-download" href="dependency-groups-utf8-bom.csv" download data-download-name="dependency-groups-utf8-bom.csv" data-download-kind="groups-csv" data-download-bom="true" title="グループの一覧の CSV を UTF-8 BOM ありでダウンロード">BOMあり UTF-8</a>
            <a class="dep-download" href="dependency-groups.csv" download data-download-name="dependency-groups.csv" data-download-kind="groups-csv" title="グループの一覧の CSV を UTF-8 BOM なしでダウンロード">BOMなし UTF-8</a>
          </div>
        </div>
        <div class="dep-download-menu">
          <button type="button" class="dep-download-menu-button" aria-expanded="false" title="ファイルの一覧の CSV をダウンロード">ファイル CSV</button>
          <div class="dep-download-menu-items" hidden>
            <a class="dep-download" href="dependency-files-utf8-bom.csv" download data-download-name="dependency-files-utf8-bom.csv" data-download-kind="files-csv" data-download-bom="true" title="ファイルの一覧の CSV を UTF-8 BOM ありでダウンロード">BOMあり UTF-8</a>
            <a class="dep-download" href="dependency-files.csv" download data-download-name="dependency-files.csv" data-download-kind="files-csv" title="ファイルの一覧の CSV を UTF-8 BOM なしでダウンロード">BOMなし UTF-8</a>
          </div>
        </div>
        <div class="dep-download-menu" id="pageSettingsMenu">
          <button type="button" class="dep-download-menu-button" aria-expanded="false" title="表示設定">設定</button>
          <div class="dep-download-menu-items dep-settings-items" hidden>
            <div class="dep-settings-label">テーマ</div>
            <div id="themeOptions">
              <button type="button" class="dep-menu-option" data-theme-choice="system">システムの設定</button>
              <button type="button" class="dep-menu-option" data-theme-choice="dark">ダーク</button>
              <button type="button" class="dep-menu-option" data-theme-choice="light">ライト</button>
            </div>
            <div id="pageVariantSection" hidden>
              <div class="dep-settings-label">ページ種別</div>
              <div id="pageVariantOptions"></div>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
  <section class="dep-summary" id="summary"></section>
  <section class="dep-view-filters" aria-label="表示する要素">
    <div class="dep-toggle-row" id="kindButtons" role="group" aria-label="種類"><span class="dep-toggle-label">種類:</span></div>
    <div class="dep-toggle-row" id="scopeButtons" role="group" aria-label="範囲"><span class="dep-toggle-label">範囲:</span></div>
  </section>
  <nav class="dep-tabs" aria-label="表示切り替え">
    <button type="button" class="dep-tab active" data-tab-target="elementListPanel">要素一覧</button>
    <button type="button" class="dep-tab" data-tab-target="fileListPanel">ファイル一覧</button>
    <button type="button" class="dep-tab" data-tab-target="groupListPanel">グループ一覧</button>
    <button type="button" class="dep-tab" data-tab-target="overviewPanel">全体マップ</button>
  </nav>
  <section class="dep-panel active" id="elementListPanel">
    <section class="dep-controls" aria-label="フィルター">
      <input id="search" type="search" placeholder="名前またはファイル名で検索">
      <select id="levelFilter"><option value="">level すべて</option></select>
      <select id="classFilter"><option value="">呼び出しの分類すべて</option></select>
      <select id="staticFilter"><option value="">static すべて</option><option value="yes">static yes</option><option value="no">static no</option></select>
      <select id="areaFilter"><option value="">領域すべて</option></select>
      <select id="fileFilter"><option value="">ファイルすべて</option></select>
      <button type="button" id="clearFilters" class="dep-filter-clear">クリア</button>
    </section>
    <div class="dep-layout">
    <div class="dep-table-panel">
      <div class="dep-filter-notice" id="filterNotice">
        <span>現在の表示条件では、選択中の行は非表示です。</span>
        <button type="button" id="clearHiddenElementFilters" class="dep-filter-clear">クリア</button>
      </div>
      <div class="dep-table-wrap">
        <table>
          <thead>
            <tr>
              <th class="dep-num" title="確認する順番の目安。範囲が狭く、使っている要素の少ないものほど小さくなります。"><button type="button" class="dep-sort-button" data-sort-key="level">level <span class="dep-sort-mark"></span></button></th>
              <th><button type="button" class="dep-sort-button" data-sort-key="kind">種類 <span class="dep-sort-mark"></span></button></th>
              <th title="要素を変えたときに影響しうる範囲"><button type="button" class="dep-sort-button" data-sort-key="scope">範囲 <span class="dep-sort-mark"></span></button></th>
              <th><button type="button" class="dep-sort-button" data-sort-key="name">名前 <span class="dep-sort-mark"></span></button></th>
              <th><button type="button" class="dep-sort-button" data-sort-key="file">ファイル <span class="dep-sort-mark"></span></button></th>
              <th title="定義のファイルの置き場所"><button type="button" class="dep-sort-button" data-sort-key="area">領域 <span class="dep-sort-mark"></span></button></th>
              <th><button type="button" class="dep-sort-button" data-sort-key="static">static <span class="dep-sort-mark"></span></button></th>
              <th title="関数だけに表示します。"><button type="button" class="dep-sort-button" data-sort-key="class">呼び出しの分類 <span class="dep-sort-mark"></span></button></th>
              <th class="dep-num" title="直接使っている要素の数"><button type="button" class="dep-sort-button" data-sort-key="dependencyCount">使用先 <span class="dep-sort-mark"></span></button></th>
              <th class="dep-num" title="直接使われている要素の数。ほかの app からの使用は含みません。"><button type="button" class="dep-sort-button" data-sort-key="userCount">使用元 <span class="dep-sort-mark"></span></button></th>
              <th class="dep-num" title="間接を含む使用元の数。ほかの app からの使用は含みません。"><button type="button" class="dep-sort-button" data-sort-key="transitiveUserCount">間接使用元 <span class="dep-sort-mark"></span></button></th>
              <th class="dep-num" title="間接を含む使用元があるファイルの数。ほかの app からの使用は含みません。"><button type="button" class="dep-sort-button" data-sort-key="affectedFileCount">影響ファイル <span class="dep-sort-mark"></span></button></th>
            </tr>
          </thead>
          <tbody id="elementRows"></tbody>
        </table>
      </div>
    </div>
    <aside class="dep-detail">
      <div class="dep-detail-body" id="detail">
        <p class="dep-empty">要素を選択してください。</p>
      </div>
      <div class="dep-detail-footer">
        <button type="button" class="dep-detail-copy" data-copy-source="detail" disabled>コピー</button>
      </div>
    </aside>
  </div>
  </section>
  <section class="dep-panel" id="fileListPanel">
    <section class="dep-controls dep-file-controls" aria-label="ファイル フィルター">
      <input id="fileSearch" type="search" placeholder="ファイル名または分類で検索">
      <select id="fileLevelFilter"><option value="">level すべて</option></select>
      <select id="fileClassFilter"><option value="">呼び出しの分類すべて</option></select>
      <select id="fileStaticFilter"><option value="">static すべて</option><option value="yes">static yes</option><option value="no">static no</option></select>
      <select id="fileAreaFilter"><option value="">領域すべて</option></select>
      <button type="button" id="clearFileFilters" class="dep-filter-clear">クリア</button>
    </section>
    <div class="dep-layout">
    <div class="dep-table-panel">
      <div class="dep-filter-notice" id="fileFilterNotice">
        <span>現在の表示条件では、選択中の行は非表示です。</span>
        <button type="button" id="clearHiddenFileFilters" class="dep-filter-clear">クリア</button>
      </div>
      <div class="dep-table-wrap">
        <table>
          <thead>
            <tr>
              <th title="ファイルの置き場所"><button type="button" class="dep-sort-button" data-file-sort-key="area">領域 <span class="dep-sort-mark"></span></button></th>
              <th><button type="button" class="dep-sort-button" data-file-sort-key="path">ファイル <span class="dep-sort-mark"></span></button></th>
              <th title="表示中の要素の数"><button type="button" class="dep-sort-button" data-file-sort-key="elementCount">要素 <span class="dep-sort-mark"></span></button></th>
              <th class="dep-num" title="公開の要素の数"><button type="button" class="dep-sort-button" data-file-sort-key="publicCount">公開 <span class="dep-sort-mark"></span></button></th>
              <th class="dep-num"><button type="button" class="dep-sort-button" data-file-sort-key="staticCount">static <span class="dep-sort-mark"></span></button></th>
              <th class="dep-num" title="ファイル内の要素からの依存の数の合計"><button type="button" class="dep-sort-button" data-file-sort-key="dependencyCount">使用先 <span class="dep-sort-mark"></span></button></th>
              <th title="要素の level の最小と最大"><button type="button" class="dep-sort-button" data-file-sort-key="level">level <span class="dep-sort-mark"></span></button></th>
              <th><button type="button" class="dep-sort-button" data-file-sort-key="class">呼び出しの分類 <span class="dep-sort-mark"></span></button></th>
            </tr>
          </thead>
          <tbody id="fileRows"></tbody>
        </table>
      </div>
    </div>
    <aside class="dep-detail">
      <div class="dep-detail-body" id="fileDetail">
        <p class="dep-empty">ファイルを選択してください。</p>
      </div>
      <div class="dep-detail-footer">
        <button type="button" class="dep-detail-copy" data-copy-source="fileDetail" disabled>コピー</button>
      </div>
    </aside>
  </div>
  </section>
  <section class="dep-panel" id="groupListPanel">
    <section class="dep-controls dep-group-controls" aria-label="グループ フィルター">
      <input id="groupSearch" type="search" placeholder="題名またはグループ名で検索">
      <button type="button" id="clearGroupFilters" class="dep-filter-clear">クリア</button>
    </section>
    <div class="dep-layout">
    <div class="dep-table-panel">
      <div class="dep-filter-notice" id="groupFilterNotice">
        <span>現在の表示条件では、選択中の行は非表示です。</span>
        <button type="button" id="clearHiddenGroupFilters" class="dep-filter-clear">クリア</button>
      </div>
      <div class="dep-table-wrap">
        <table>
          <thead>
            <tr>
              <th><button type="button" class="dep-sort-button" data-group-sort-key="title">グループ <span class="dep-sort-mark"></span></button></th>
              <th><button type="button" class="dep-sort-button" data-group-sort-key="parent">親のグループ <span class="dep-sort-mark"></span></button></th>
              <th title="表示中の要素の数。子のグループの要素は含みません。"><button type="button" class="dep-sort-button" data-group-sort-key="elementCount">要素 <span class="dep-sort-mark"></span></button></th>
              <th class="dep-num" title="表示中の要素の定義があるファイルの数"><button type="button" class="dep-sort-button" data-group-sort-key="fileCount">ファイル <span class="dep-sort-mark"></span></button></th>
              <th title="範囲ごとの要素の数"><button type="button" class="dep-sort-button" data-group-sort-key="scopes">範囲 <span class="dep-sort-mark"></span></button></th>
            </tr>
          </thead>
          <tbody id="groupRows"></tbody>
        </table>
      </div>
    </div>
    <aside class="dep-detail">
      <div class="dep-detail-body" id="groupDetail">
        <p class="dep-empty">グループを選択してください。</p>
      </div>
      <div class="dep-detail-footer">
        <button type="button" class="dep-detail-copy" data-copy-source="groupDetail" disabled>コピー</button>
      </div>
    </aside>
  </div>
  </section>
  <section class="dep-panel" id="overviewPanel">
    <div class="dep-graph-layout">
      <div class="dep-graph-shell">
        <div class="dep-graph-overlay">
          <div class="dep-graph-toolbar">
            <button type="button" id="overviewFit">表示範囲にフィット</button>
            <button type="button" id="overviewRelayout">レイアウト再実行</button>
            <button type="button" id="overviewReset">初期化</button>
            <span class="dep-box-mode" role="group" aria-label="分け方">分け方:
              <button type="button" class="dep-toggle" data-box-mode="file" aria-pressed="true">ファイル</button>
              <button type="button" class="dep-toggle" data-box-mode="group" aria-pressed="false">グループ</button>
            </span>
            <button type="button" id="overviewLegendToggle" class="dep-toggle" aria-pressed="false" aria-controls="overviewLegend">凡例</button>
          </div>
          <div class="dep-graph-notices" role="status">
            <p id="overviewSelectionNotice" hidden>選択中の要素は、表示条件に合いません。</p>
            <p id="overviewEmptyNotice" hidden>表示する要素がありません。種類と範囲のボタンを確認してください。</p>
          </div>
        </div>
        <div id="overviewGraph" class="dep-graph">
          <button type="button" id="overviewHiddenNotice" class="dep-graph-hidden-notice">非表示の箱の再表示</button>
        </div>
        <div id="overviewGraphMenu" class="dep-graph-context-menu" role="menu" aria-label="マップ操作">
          <button type="button" role="menuitem" data-action="hide-box" data-menu-scope="node" id="overviewHideBox">このファイルを非表示</button>
          <div class="dep-graph-context-menu-label" data-menu-scope="background">使用元</div>
          <button type="button" role="menuitemradio" class="dep-menu-option" data-menu-scope="background" data-user-depth="0">非表示</button>
          <button type="button" role="menuitemradio" class="dep-menu-option" data-menu-scope="background" data-user-depth="1">1 つ先</button>
          <button type="button" role="menuitemradio" class="dep-menu-option" data-menu-scope="background" data-user-depth="all">すべて</button>
          <div class="dep-graph-context-menu-label" data-menu-scope="background">使用先</div>
          <button type="button" role="menuitemradio" class="dep-menu-option" data-menu-scope="background" data-dependency-depth="0">非表示</button>
          <button type="button" role="menuitemradio" class="dep-menu-option" data-menu-scope="background" data-dependency-depth="1">1 つ先</button>
          <button type="button" role="menuitemradio" class="dep-menu-option" data-menu-scope="background" data-dependency-depth="all">すべて</button>
          <div class="dep-graph-context-menu-separator" role="separator" aria-hidden="true" data-menu-scope="background"></div>
          <button type="button" role="menuitem" data-menu-scope="background" data-png-scope="full">マップ全体を PNG で保存</button>
          <button type="button" role="menuitem" data-menu-scope="background" data-png-scope="viewport">表示範囲を PNG で保存</button>
          <button type="button" role="menuitem" data-menu-scope="background" data-svg-scope="full">マップ全体を SVG で保存</button>
          <button type="button" role="menuitem" data-menu-scope="background" data-svg-scope="viewport">表示範囲を SVG で保存</button>
          <div class="dep-graph-context-menu-separator" role="separator" aria-hidden="true" data-menu-scope="background"></div>
          <button type="button" role="menuitem" data-menu-scope="background" data-action="fit">表示範囲にフィット</button>
          <button type="button" role="menuitem" data-menu-scope="background" data-action="relayout">レイアウト再実行</button>
          <button type="button" role="menuitem" data-menu-scope="background" data-action="reset">初期化</button>
        </div>
      </div>
      <aside class="dep-detail dep-graph-detail">
        <div class="dep-detail-body" id="overviewDetail">
          <p class="dep-empty">箱、要素、線のどれかを選択してください。</p>
        </div>
        <div class="dep-detail-footer">
          <button type="button" class="dep-detail-copy" data-copy-source="overviewDetail" disabled>コピー</button>
        </div>
      </aside>
    </div>
    <div id="overviewLegend" class="dep-legend" role="dialog" aria-label="凡例" hidden>
      <div class="dep-legend-header" id="overviewLegendHeader">
        <span>凡例</span>
        <button type="button" id="overviewLegendCollapse" aria-expanded="true" aria-controls="overviewLegendBody">折りたたむ</button>
      </div>
      <div class="dep-legend-body" id="overviewLegendBody"></div>
    </div>
  </section>
</main>
<script>
(function () {{
  "use strict";
  // 表示はページ読み込み時の dependency-data.js を断面として固定する。
  const data = window.DoxyfwDependencyData || {{ summary: {{}}, elements: [], edges: [] }};
  const reportElements = data.elements || [];
  const edges = data.edges || [];
  const macroEdges = data.macroEdges || [];
  const files = data.files || [];
  const groups = data.groups || [];
  const cycles = data.cycles || [];
  // make docs 発行のシングルページ md HTML への URL テンプレート ({{variant}} を置換して使う)。
  // 空のときは page リンク機能と設定メニューを無効にする。
  const pageUrlTemplate = data.pageUrlTemplate || "";
  // mkdocs による動的発行は dependency-data.js の HTTP 応答へこの値を追加する。
  // 指定時は use_directory_urls に合わせた URL を使い、ページ種別を選択させない。
  const livedocsPageUrlTemplate = data.livedocsPageUrlTemplate || "";
  const pageLanguages = (data.pageLanguages && data.pageLanguages.length > 0) ? data.pageLanguages : ["ja", "en"];

  // 画面の名前と、ボタンや一覧に並べる順。
  const ELEMENT_KINDS = [
    {{ value: "function", label: "関数" }},
    {{ value: "macro", label: "マクロ" }},
    {{ value: "constant", label: "定数" }},
    {{ value: "variable", label: "変数" }},
    {{ value: "enum", label: "enum" }},
    {{ value: "type", label: "型", buttonLabel: "型 (struct など)" }},
    {{ value: "alias", label: "型の別名" }}
  ];
  const ELEMENT_SCOPES = [
    {{ value: "public", label: "公開" }},
    {{ value: "app", label: "app 内" }},
    {{ value: "module", label: "モジュール内" }},
    {{ value: "file", label: "ファイル内" }}
  ];
  // arrow は、マップの線の矢印を付ける側である。"used" は使われる側、"user" は使う側に付け、
  // 空文字列では付けない。呼び出しは呼び出し先へ、それ以外は宣言から使う側へ向ける。
  // 内包は、使う側のひし形だけで向きを示す。
  const EDGE_RELATIONS = [
    {{ value: "call", label: "呼び出し", arrow: "used", note: "矢印は呼び出し先" }},
    {{ value: "use", label: "使用", arrow: "user", note: "矢印は使う側" }},
    {{ value: "contain", label: "内包", arrow: "", note: "ひし形は使う側" }},
    {{ value: "define", label: "定義", arrow: "user", note: "矢印は使う側" }}
  ];
  // 中継のマクロ (中身から関数を呼び出すマクロ) への線の矢印。関係の種類によらず、マクロに付ける。
  // 使う側、マクロ、呼び出し先の順に、呼び出しの流れを矢印に沿ってたどれる。
  const RELAY_MACRO_EDGE = {{ arrow: "used", note: "矢印はマクロ" }};
  // 2 つの箱の間の線を、関係の種類で分ける。組ごとに 1 本の線になる。
  // 中継のマクロへの線は、箱を開く前と後で向きが変わらないように、矢印の向きが同じ組に入れる。
  const BOX_EDGE_GROUPS = [
    {{ value: "call", relations: ["call"], arrow: "used", isDashed: false, label: "呼び出し (中継のマクロの使用を含む)" }},
    {{ value: "use", relations: ["use", "contain", "define"], arrow: "user", isDashed: true, label: "呼び出し以外 (矢印は使う側)" }}
  ];
  const labelsOf = (items) => new Map(items.map((item) => [item.value, item.label]));
  const orderOf = (items) => new Map(items.map((item, index) => [item.value, index]));
  const kindLabels = labelsOf(ELEMENT_KINDS);
  const scopeLabels = labelsOf(ELEMENT_SCOPES);
  const relationArrows = new Map(EDGE_RELATIONS.map((relation) => [relation.value, relation.arrow]));
  const kindOrder = orderOf(ELEMENT_KINDS);
  const scopeOrder = orderOf(ELEMENT_SCOPES);

  const byId = new Map(reportElements.map((element) => [element.id, element]));
  const baseOrder = new Map(reportElements.map((element, index) => [element.id, index]));
  const cycleById = new Map(cycles.map((cycle) => [cycle.id, cycle]));
  const fileByPath = new Map(files.map((file) => [file.path, file]));
  const groupById = new Map(groups.map((group) => [group.id, group]));
  const childGroupIds = new Map();
  for (const group of groups) {{
    for (const parentId of group.parents) pushTo(childGroupIds, parentId, group.id);
  }}
  // 要素の id から、使用先への線 (outgoing) と使用元からの線 (incoming) を引く表。
  // 補う線 (マクロを隠したときだけ引く線) は別の表にする。
  const outgoingEdges = new Map();
  const incomingEdges = new Map();
  const outgoingMacroEdges = new Map();
  const incomingMacroEdges = new Map();
  for (const edge of edges) {{
    pushTo(outgoingEdges, edge.from, edge);
    pushTo(incomingEdges, edge.to, edge);
  }}
  for (const edge of macroEdges) {{
    pushTo(outgoingMacroEdges, edge.from, edge);
    pushTo(incomingMacroEdges, edge.to, edge);
  }}
  const OVERVIEW_SYNC_CHUNK_SIZE = 100;
  // processOverviewChunks の 1 フレームあたりの処理時間予算 (ms)。
  const OVERVIEW_CHUNK_FRAME_BUDGET_MS = 8;
  // 位置アニメーションの時間。
  const OVERVIEW_ANIMATION_MS = 430;
  // 状態クラス (ミュート等) のフェードの時間。
  const OVERVIEW_FADE_MS = 215;
  // 全体マップに表示する要素がこの数を超えると、要素どうしの配置を計算せず、箱ごとに格子状に並べ、
  // 箱も重ならないように並べ直す。
  // 配置の計算の時間は要素の数とともに増え、1,000 個前後では計算しても線と名前が重なって読み取れないためである。
  const OVERVIEW_GRID_ELEMENT_COUNT = 300;

  const summary = document.getElementById("summary");
  const rows = document.getElementById("elementRows");
  const fileRows = document.getElementById("fileRows");
  const groupRows = document.getElementById("groupRows");
  const detail = document.getElementById("detail");
  const fileDetail = document.getElementById("fileDetail");
  const groupDetail = document.getElementById("groupDetail");
  const kindButtons = document.getElementById("kindButtons");
  const scopeButtons = document.getElementById("scopeButtons");
  const search = document.getElementById("search");
  const levelFilter = document.getElementById("levelFilter");
  const classFilter = document.getElementById("classFilter");
  const staticFilter = document.getElementById("staticFilter");
  const areaFilter = document.getElementById("areaFilter");
  const fileFilter = document.getElementById("fileFilter");
  const filterNotice = document.getElementById("filterNotice");
  const clearFilters = document.getElementById("clearFilters");
  const clearHiddenElementFilters = document.getElementById("clearHiddenElementFilters");
  const fileSearch = document.getElementById("fileSearch");
  const fileLevelFilter = document.getElementById("fileLevelFilter");
  const fileClassFilter = document.getElementById("fileClassFilter");
  const fileStaticFilter = document.getElementById("fileStaticFilter");
  const fileAreaFilter = document.getElementById("fileAreaFilter");
  const fileFilterNotice = document.getElementById("fileFilterNotice");
  const clearFileFilters = document.getElementById("clearFileFilters");
  const clearHiddenFileFilters = document.getElementById("clearHiddenFileFilters");
  const groupSearch = document.getElementById("groupSearch");
  const groupFilterNotice = document.getElementById("groupFilterNotice");
  const clearGroupFilters = document.getElementById("clearGroupFilters");
  const clearHiddenGroupFilters = document.getElementById("clearHiddenGroupFilters");
  const sortButtons = Array.from(document.querySelectorAll("[data-sort-key]"));
  const fileSortButtons = Array.from(document.querySelectorAll("[data-file-sort-key]"));
  const groupSortButtons = Array.from(document.querySelectorAll("[data-group-sort-key]"));
  const tabButtons = Array.from(document.querySelectorAll("[data-tab-target]"));
  const tabPanels = Array.from(document.querySelectorAll(".dep-panel"));
  const overviewGraph = document.getElementById("overviewGraph");
  const overviewGraphShell = overviewGraph ? overviewGraph.closest(".dep-graph-shell") : null;
  const overviewDetail = document.getElementById("overviewDetail");
  const overviewFit = document.getElementById("overviewFit");
  const overviewRelayout = document.getElementById("overviewRelayout");
  const overviewReset = document.getElementById("overviewReset");
  const overviewGraphMenu = document.getElementById("overviewGraphMenu");
  const overviewHiddenNotice = document.getElementById("overviewHiddenNotice");
  const overviewHideBoxItem = document.getElementById("overviewHideBox");
  const overviewSelectionNotice = document.getElementById("overviewSelectionNotice");
  const overviewEmptyNotice = document.getElementById("overviewEmptyNotice");
  const boxModeButtons = Array.from(document.querySelectorAll("[data-box-mode]"));
  const reportCategory = {js_category};
  const themeStorageKey = "doxyfw-dependency-theme";
  // 選択中の要素、ファイル、グループ、箱の間の線。要素を選択したときは、要素のファイルとグループも
  // 選択中とし、ファイル一覧とグループ一覧の行と詳細の欄に反映する。
  let selectedId = "";
  let selectedFilePath = "";
  let selectedGroupId = "";
  let selectedEdgeKey = "";
  let sortState = {{ key: "level", direction: "asc" }};
  let fileSortState = {{ key: "path", direction: "asc" }};
  let groupSortState = {{ key: "title", direction: "asc" }};
  let activeTab = "elementListPanel";
  let currentTheme = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  let overviewCy = null;
  let overviewLayoutInitialized = false;
  let overviewPositionAnimation = null;
  let overviewActiveLayout = null;
  let overviewLayoutRunning = false;
  let overviewLayoutToken = 0;
  let overviewSyncToken = 0;
  // cola (Phase B) の実起動回数。テスト専用フックが Phase B のスキップを確定的に
  // 検証するために参照する (通常描画では未使用)。
  let overviewLayoutRunCount = 0;
  // 直近レイアウトが cola へ投入したノード数と、その純計算時間 (ms)。テスト専用フックが
  // 部分コレクション化の効果 (投入ノード数の削減・時間短縮) を測るために参照する。
  let overviewLastLayoutNodeCount = 0;
  let overviewLastLayoutDurationMs = 0;
  let overviewRelayoutRevealToken = 0;
  let overviewRenderedSelectionSignature = null;
  let overviewPendingSelectionSignature = null;
  // 画面に「状態クラス (強調・ミュート) が適用済み」の選択署名。rendered は Phase B/C の
  // 完了まで更新されず、pending は適用前から目標を指すため、状態クラスの遷移判定
  // (deferStateClassChanges / clearingSelection) の「直前状態」にはどちらも使えない。
  // Phase A (非遅延時) と Phase C (遅延クラス適用後) で更新する。
  let overviewVisualStateSignature = null;
  // 最後に全体の配置を計算したときの表示条件と、マップにある箱の分け方。表示条件が変わっていれば、
  // 次の反映で全体の配置を計算し直す。分け方が変わっていれば、マップを作り直す。
  let overviewLaidOutViewSignature = null;
  let overviewRenderedBoxMode = "";
  // 要素の数が OVERVIEW_GRID_ELEMENT_COUNT を超えて箱を並べ直したときに覚える、並べ直す前の箱の
  // 位置 (箱の id から引く)。並べ直していないときは null。元の位置へ戻し終わるまで残し、並べ直した
  // 位置や、動いている途中の位置で上書きしない。
  let overviewBoxHomePositions = null;
  // 箱を並べ直し終わっているかどうか。途中で割り込まれた場合は、次の sync で並べ直す。
  let overviewBoxesPacked = false;
  // 並べ直した箱の名前の文字の大きさ [px]。通常の見た目のときは 0。
  let overviewPackedLabelSize = 0;
  // 全体マップの背景右クリックメニューで切り替える、使用元と使用先の表示深さ。
  // 0 = 非表示、1 = 1 つ先 (既定)、Infinity = すべて。URL・永続化は行わないページ内一時設定。
  let overviewUserDepth = 1;
  let overviewDependencyDepth = 1;
  // 全体マップで「非表示」にした箱。UI 用語は非表示だが実体はノード・エッジを
  // 削除し描画を軽くする。値は非表示時の箱のノード位置 (復活時の元位置復元用)。
  let hiddenOverviewBoxes = new Map();
  // 復活させる箱へ、次の sync で与える元位置を一時的に保持する。
  let overviewRestorePositions = new Map();
  // 操作割り込みで中止されたレイアウトの移動対象 (seed のままになった要素のノード id) を一時的に
  // 保持する。中止 (stopOverviewActiveLayout) 時に記録し、次の sync で movingNodeIds へ再投入して
  // Phase B をやり直す。自然完了したレイアウトは記録しないため、grab によるアニメーション中断など
  // 中止を伴わないケースには影響しない。再投入した sync で消費・クリアする。
  let overviewPendingRelayoutNodeIds = new Set();
  // 右クリック対象の箱のノード (メニューの「このファイルを非表示」などで使う)。
  let overviewMenuTargetBox = "";
  let overviewLayoutWatchdog = null;
  let overviewInteractionStateBeforeLayout = null;
  let overviewDraggingNodeIds = new Set();
  let overviewUserMovedNodePositions = new Map();
  let overviewElementGrabInterruptedLayout = false;
  // 要素を押したために止めた動き。押しただけで動かさずに放したら、続きを行う。
  let overviewInterruptedPositionAnimation = null;
  let overviewDeferredPositionAnimation = null;
  let overviewDragRevision = 0;
  let overviewSyncAfterDrag = false;
  let overviewLastClassUpdatePlan = null;
  let overviewSuppressBackgroundTapUntil = 0;
  let previousSelectedRowVisible = false;
  let previousSelectedFileRowVisible = false;
  let pendingElementListScroll = false;
  let pendingFileListScroll = false;
  let previousSelectedGroupRowVisible = false;
  let pendingGroupListScroll = false;

  function pushTo(map, key, value) {{
    const list = map.get(key);
    if (list) {{
      list.push(value);
    }} else {{
      map.set(key, [value]);
    }}
  }}

  // --- 表示条件 (種類、範囲、分け方) ---
  // すべての依存関係レポートで共通に使うため、キーにレポートの名前を含めない。
  const VIEW_STORAGE_KEYS = {{
    kinds: "doxyfw-dependency-kinds",
    scopes: "doxyfw-dependency-scopes",
    box: "doxyfw-dependency-box"
  }};
  const DEFAULT_KINDS = ["function"];
  const DEFAULT_SCOPES = ELEMENT_SCOPES.map((scope) => scope.value);

  function storedText(key) {{
    try {{
      return window.localStorage ? window.localStorage.getItem(key) || "" : "";
    }} catch (err) {{
      return "";
    }}
  }}

  function storeText(key, value) {{
    try {{
      if (window.localStorage) window.localStorage.setItem(key, value);
    }} catch (err) {{
      // 保存できない環境では、このページの中だけの設定として扱う。
    }}
  }}

  // カンマで並べた値のうち、知っているものだけを使う。1 つも残らない場合は既定値にする。
  function parseViewValues(textValue, items, defaults) {{
    const names = new Set(text(textValue).split(","));
    const known = items.map((item) => item.value).filter((value) => names.has(value));
    return new Set(known.length > 0 ? known : defaults);
  }}

  function parseBoxMode(value) {{
    return value === "group" ? "group" : "file";
  }}

  let shownKinds = parseViewValues(storedText(VIEW_STORAGE_KEYS.kinds), ELEMENT_KINDS, DEFAULT_KINDS);
  let shownScopes = parseViewValues(storedText(VIEW_STORAGE_KEYS.scopes), ELEMENT_SCOPES, DEFAULT_SCOPES);
  let boxModeSetting = parseBoxMode(storedText(VIEW_STORAGE_KEYS.box));
  // 表示中の要素、線、ファイルごとの数、グループごとの数。
  let view = null;
  // 表示中の要素を入れる箱と、箱の間の線。必要になったときに作る。
  let overviewBoxModelCache = null;

  function orderedValues(items, selected) {{
    return items.map((item) => item.value).filter((value) => selected.has(value)).join(",");
  }}

  function boxMode() {{
    return groups.length > 0 ? boxModeSetting : "file";
  }}

  function viewSignature() {{
    return [boxMode(), orderedValues(ELEMENT_KINDS, shownKinds), orderedValues(ELEMENT_SCOPES, shownScopes)].join("|");
  }}

  function newElementStats() {{
    return {{
      elements: [],
      kinds: {{}},
      scopes: {{}},
      callClasses: {{}},
      files: new Set(),
      staticCount: 0,
      dependencyCount: 0,
      minLevel: Number.POSITIVE_INFINITY,
      maxLevel: Number.NEGATIVE_INFINITY
    }};
  }}

  const EMPTY_STATS = newElementStats();

  function addElementStats(statsById, id, element) {{
    let stats = statsById.get(id);
    if (!stats) {{
      stats = newElementStats();
      statsById.set(id, stats);
    }}
    stats.elements.push(element);
    stats.kinds[element.kind] = (stats.kinds[element.kind] || 0) + 1;
    stats.scopes[element.scope] = (stats.scopes[element.scope] || 0) + 1;
    if (element.callClass) stats.callClasses[element.callClass] = (stats.callClasses[element.callClass] || 0) + 1;
    stats.files.add(element.file);
    if (element.isStatic) stats.staticCount += 1;
    stats.minLevel = Math.min(stats.minLevel, element.level);
    stats.maxLevel = Math.max(stats.maxLevel, element.level);
  }}

  // 補う線は、種類のボタンでマクロを隠した場合だけ引く。範囲のボタンで一部のマクロだけが
  // 隠れた場合に引くと、表示しているマクロを通る線と重なるためである。
  function computeView() {{
    const elements = reportElements.filter((element) => shownKinds.has(element.kind) && shownScopes.has(element.scope));
    const ids = new Set(elements.map((element) => element.id));
    const macrosHidden = !shownKinds.has("macro");
    const isShownEdge = (edge) => ids.has(edge.from) && ids.has(edge.to);
    const shownEdges = edges.filter(isShownEdge);
    if (macrosHidden) {{
      for (const edge of macroEdges) {{
        if (isShownEdge(edge)) shownEdges.push(edge);
      }}
    }}
    const fileStats = new Map();
    const groupStats = new Map();
    for (const element of elements) {{
      addElementStats(fileStats, element.file, element);
      if (element.groupId) addElementStats(groupStats, element.groupId, element);
    }}
    for (const edge of shownEdges) {{
      const source = byId.get(edge.from);
      fileStats.get(source.file).dependencyCount += 1;
      if (source.groupId) groupStats.get(source.groupId).dependencyCount += 1;
    }}
    return {{
      elements,
      ids,
      edges: shownEdges,
      macrosHidden,
      fileStats,
      groupStats,
      // 表示中の要素が、自分か子孫のグループにあるグループ。
      groupIds: groupsWithAncestors(groupStats.keys())
    }};
  }}

  function groupsWithAncestors(groupIds) {{
    const result = new Set();
    const pending = Array.from(groupIds);
    while (pending.length > 0) {{
      const id = pending.pop();
      if (result.has(id) || !groupById.has(id)) continue;
      result.add(id);
      pending.push(...groupById.get(id).parents);
    }}
    return result;
  }}

  // 表示中の要素への線を返す。direction は "dependency" (使用先) か "user" (使用元)。
  // anchorId の要素は、表示条件に合わなくても相手として扱う (全体マップの選択中の要素)。
  function shownEdgesOf(id, direction, anchorId) {{
    const isUser = direction === "user";
    const isShown = (edge) => {{
      const other = isUser ? edge.from : edge.to;
      return view.ids.has(other) || other === anchorId;
    }};
    const result = ((isUser ? incomingEdges : outgoingEdges).get(id) || []).filter(isShown);
    if (!view.macrosHidden) return result;
    return result.concat(((isUser ? incomingMacroEdges : outgoingMacroEdges).get(id) || []).filter(isShown));
  }}

  function boxIdOf(element) {{
    return boxMode() === "group" && element.groupId ? element.groupId : element.file;
  }}

  function isGroupBox(boxId) {{
    return groupById.has(boxId);
  }}

  // 表示条件によらず、いまの分け方でマップに現れうる箱かどうか。
  function isBoxInMode(boxId) {{
    if (boxMode() === "file") return fileByPath.has(boxId);
    return isGroupBox(boxId) || reportElements.some((element) => element.file === boxId && !element.groupId);
  }}

  function overviewEdgeKey(fromBox, toBox) {{
    return text(fromBox) + "\\n" + text(toBox);
  }}

  // 表示条件によらず、いまの分け方で 2 つの箱の間に線がありうるかどうか。
  function isBoxEdgeInMode(edgeKey) {{
    const connects = (edge) => {{
      const from = boxIdOf(byId.get(edge.from));
      const to = boxIdOf(byId.get(edge.to));
      return from !== to && overviewEdgeKey(from, to) === edgeKey;
    }};
    return edges.some(connects) || macroEdges.some(connects);
  }}

  // 使う側と使われる側の箱が同じ依存を、BOX_EDGE_GROUPS の組ごとの線にする。
  // 線のデータは表示条件が同じ間は変わらないため、マップの更新のたびには作らない。
  function boxEdgeLines(pair) {{
    const lines = [];
    const groups = pair.edges.map(boxEdgeGroupOf);
    for (const group of BOX_EDGE_GROUPS) {{
      const count = groups.filter((item) => item === group).length;
      if (count === 0) continue;
      const id = group === BOX_EDGE_GROUPS[0] ? pair.key : pair.key + "\\n" + group.value;
      lines.push({{
        id,
        key: pair.key,
        from: pair.from,
        to: pair.to,
        classes: edgeArrowClass(group.arrow) + (group.isDashed ? " dep-box-edge-dashed" : ""),
        data: {{
          id,
          source: pair.from,
          target: pair.to,
          kind: "box-edge",
          boxEdgeKey: pair.key,
          label: String(count),
          weight: count,
          // 配置は、線を分ける前と同じく、2 つの箱の間のすべての件数を持つ 1 本の線として計算する。
          layoutWeight: pair.edges.length,
          isExtra: lines.length > 0
        }}
      }});
    }}
    return lines;
  }}

  function boxEdgeGroupOf(edge) {{
    if (isRelayMacroEdge(edge)) {{
      return BOX_EDGE_GROUPS.find((group) => group.arrow === RELAY_MACRO_EDGE.arrow) || BOX_EDGE_GROUPS[0];
    }}
    return BOX_EDGE_GROUPS.find((group) => group.relations.includes(edge.relation));
  }}

  function isRelayMacroEdge(edge) {{
    return byId.get(edge.to).isMacroRelay;
  }}

  // 要素の間の線の矢印を付ける側。
  function edgeArrowOf(edge) {{
    return isRelayMacroEdge(edge) ? RELAY_MACRO_EDGE.arrow : relationArrows.get(edge.relation);
  }}

  function edgeArrowClass(arrow) {{
    if (arrow === "used") return "dep-arrow-used";
    return arrow === "user" ? "dep-arrow-user" : "dep-arrow-none";
  }}

  function overviewBoxModel() {{
    if (overviewBoxModelCache) return overviewBoxModelCache;
    const members = new Map();
    for (const element of view.elements) pushTo(members, boxIdOf(element), element);
    const boxIds = files.map((file) => file.path).filter((path) => members.has(path));
    const parentEdges = [];
    if (boxMode() === "group") {{
      for (const group of groups) {{
        if (!view.groupIds.has(group.id)) continue;
        boxIds.push(group.id);
        for (const parentId of group.parents) {{
          parentEdges.push({{ id: "parent\\n" + parentId + "\\n" + group.id, from: parentId, to: group.id }});
        }}
      }}
    }}
    const edgeByKey = new Map();
    for (const edge of view.edges) {{
      const from = boxIdOf(byId.get(edge.from));
      const to = boxIdOf(byId.get(edge.to));
      if (from === to) continue;
      const key = overviewEdgeKey(from, to);
      const current = edgeByKey.get(key);
      if (current) {{
        current.edges.push(edge);
      }} else {{
        edgeByKey.set(key, {{ key, from, to, edges: [edge] }});
      }}
    }}
    const boxEdges = Array.from(edgeByKey.values()).sort((a, b) => (a.key < b.key ? -1 : 1)).flatMap(boxEdgeLines);
    overviewBoxModelCache = {{ boxIds, boxIdSet: new Set(boxIds), members, edges: boxEdges, edgeByKey, parentEdges }};
    return overviewBoxModelCache;
  }}

  function renderViewButtons() {{
    for (const button of kindButtons.querySelectorAll("[data-kind]")) {{
      button.setAttribute("aria-pressed", shownKinds.has(button.getAttribute("data-kind")) ? "true" : "false");
    }}
    for (const button of scopeButtons.querySelectorAll("[data-scope]")) {{
      button.setAttribute("aria-pressed", shownScopes.has(button.getAttribute("data-scope")) ? "true" : "false");
    }}
    for (const button of boxModeButtons) {{
      button.setAttribute("aria-pressed", button.getAttribute("data-box-mode") === boxMode() ? "true" : "false");
      if (button.getAttribute("data-box-mode") === "group") button.disabled = groups.length === 0;
    }}
  }}

  function addViewButtons(container, items, attribute, counts, onToggle) {{
    for (const item of items) {{
      const count = Number((counts || {{}})[item.value] || 0);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "dep-toggle";
      button.setAttribute(attribute, item.value);
      button.disabled = count === 0;
      button.innerHTML = escapeHtml(item.buttonLabel || item.label) + "<span class=\\"dep-toggle-count\\">" + formatCount(count) + "</span>";
      button.addEventListener("click", () => onToggle(item.value));
      container.appendChild(button);
    }}
  }}

  function toggledSet(current, value) {{
    const next = new Set(current);
    if (!next.delete(value)) next.add(value);
    return next;
  }}

  function saveShownKinds() {{
    storeText(VIEW_STORAGE_KEYS.kinds, orderedValues(ELEMENT_KINDS, shownKinds));
  }}

  function saveShownScopes() {{
    storeText(VIEW_STORAGE_KEYS.scopes, orderedValues(ELEMENT_SCOPES, shownScopes));
  }}

  // 種類と範囲を変え、一覧、詳細の欄、全体マップに反映する。選択は変えない。
  function setShownFilters(kinds, scopes) {{
    shownKinds = kinds;
    shownScopes = scopes;
    view = computeView();
    overviewBoxModelCache = null;
    renderViewButtons();
    renderSummary();
    renderLists();
    refreshDetailPanes();
    updateOverviewSelectionNotice();
    if (activeTab === "overviewPanel") renderOverviewGraph();
    updateUrlHashFromState();
  }}

  // 分け方を変える。箱と線の選択は、新しい分け方にも同じ箱や線があるときだけ残す。
  function setBoxMode(mode) {{
    if (mode === boxMode() || (mode === "group" && groups.length === 0)) return;
    boxModeSetting = mode;
    overviewBoxModelCache = null;
    renderViewButtons();
    const keepsSelection = selectedEdgeKey ? isBoxEdgeInMode(selectedEdgeKey) : (!selectedBoxId() || isBoxInMode(selectedBoxId()));
    if (!keepsSelection) {{
      clearOverviewSelection();
    }} else {{
      refreshDetailPanes();
      updateOverviewSelectionNotice();
      updateUrlHashFromState();
    }}
    if (activeTab === "overviewPanel") renderOverviewGraph();
  }}

  function text(value) {{
    return value === null || value === undefined ? "" : String(value);
  }}

  function formatCount(value) {{
    return Number(value || 0).toLocaleString("en-US");
  }}

  function escapeHtml(value) {{
    return text(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function escapeXml(value) {{
    return text(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&apos;");
  }}

  function safeFileNamePart(value) {{
    const normalized = text(value).trim().replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^-+|-+$/g, "");
    return normalized || "doxygen";
  }}

  function cssVar(name) {{
    return window.getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }}

  // #rgb / #rrggbb の前景色を背景色と alpha で混色し、不透明な #rrggbb を返す。
  // エッジを opacity 1 で描いても、アルファ 0.7 で重ねたのと同じ見た目にするために使う。
  // Cytoscape は opacity<1 の矢印を destination-out で切り抜くため、塊が不透明に浮く。
  // see: https://github.com/cytoscape/cytoscape.js/blob/master/src/extensions/renderer/canvas/drawing-edges.js
  function blendColor(fg, bg, alpha) {{
    const toRgb = (value) => {{
      if (typeof value !== "string") return null;
      let hex = value.trim().replace(/^#/, "");
      if (/^[0-9a-fA-F]{{3}}$/.test(hex)) hex = hex.replace(/(.)/g, "$1$1");
      if (!/^[0-9a-fA-F]{{6}}$/.test(hex)) return null;
      return [parseInt(hex.slice(0, 2), 16), parseInt(hex.slice(2, 4), 16), parseInt(hex.slice(4, 6), 16)];
    }};
    const f = toRgb(fg);
    const b = toRgb(bg);
    if (!f || !b) return fg;
    const mix = f.map((c, i) => Math.max(0, Math.min(255, Math.round(alpha * c + (1 - alpha) * b[i]))));
    return "#" + mix.map((c) => c.toString(16).padStart(2, "0")).join("");
  }}

  function saveTheme(theme) {{
    try {{
      if (window.localStorage) window.localStorage.setItem(themeStorageKey, theme);
    }} catch (err) {{
      // 保存できない環境では、このページ内の切り替えだけ反映する。
    }}
  }}

  function clearSavedTheme() {{
    try {{
      if (window.localStorage) window.localStorage.removeItem(themeStorageKey);
    }} catch (err) {{
      // 保存できない環境では何もしない。
    }}
  }}

  function applyTheme(theme, persist) {{
    currentTheme = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", currentTheme);
    if (persist) saveTheme(currentTheme);
    updateThemeMenuChecks();
    refreshOverviewGraphStyle();
    renderLegend();
  }}

  // テーマ設定は「システムの設定 (保存なし、prefers-color-scheme に追従)」「ダーク」「ライト」
  // の 3 択。localStorage に保存があれば明示指定、なければシステムの設定とみなす。
  function currentThemeChoice() {{
    let stored = "";
    try {{
      stored = window.localStorage ? window.localStorage.getItem(themeStorageKey) || "" : "";
    }} catch (err) {{
      stored = "";
    }}
    if (stored === "dark" || stored === "light") return stored;
    return "system";
  }}

  function systemPreferredTheme() {{
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }}

  function setThemeChoice(choice) {{
    if (choice === "system") {{
      clearSavedTheme();
      applyTheme(systemPreferredTheme(), false);
      return;
    }}
    applyTheme(choice, true);
  }}

  function updateThemeMenuChecks() {{
    const options = document.getElementById("themeOptions");
    if (!options) return;
    const choice = currentThemeChoice();
    for (const button of options.querySelectorAll("[data-theme-choice]")) {{
      button.classList.toggle("checked", button.getAttribute("data-theme-choice") === choice);
    }}
  }}

  function graphColors() {{
    // エッジは opacity 1 で描くため、アルファ 0.7 で重ねた見た目を背景との混色で再現する。
    const graphBackground = cssVar("--dep-graph-bg") || "#ffffff";
    const flatEdge = (name, fallback) => blendColor(cssVar(name) || fallback, graphBackground, 0.7);
    return {{
      background: graphBackground,
      labelBackground: cssVar("--dep-graph-label-bg") || "#ffffff",
      text: cssVar("--dep-graph-text") || "#111827",
      parentText: cssVar("--dep-graph-parent-text") || "#1f2937",
      nodeBackground: cssVar("--dep-graph-node-bg") || "#dbeafe",
      nodeBorder: cssVar("--dep-graph-node-border") || "#2563eb",
      fileBackground: cssVar("--dep-graph-file-bg") || "#f8fafc",
      fileBorder: cssVar("--dep-graph-file-border") || "#64748b",
      mutedFileBackground: cssVar("--dep-graph-muted-file-bg") || "#f8fafc",
      mutedFileBorder: cssVar("--dep-graph-muted-file-border") || "#dbe4f0",
      mutedFileText: cssVar("--dep-graph-muted-file-text") || "#a8b4c3",
      parentBackground: cssVar("--dep-graph-parent-bg") || "#f1f5f9",
      edge: flatEdge("--dep-graph-edge", "#64748b"),
      mutedEdge: flatEdge("--dep-graph-muted-edge", "#e2e8f0"),
      activeEdge: flatEdge("--dep-graph-active-edge", "#334155"),
      emphasisEdge: flatEdge("--dep-graph-emphasis-edge", "#111827"),
      leafBackground: cssVar("--dep-graph-leaf-bg") || "#dcfce7",
      leafBorder: cssVar("--dep-graph-leaf-border") || "#16a34a",
      localBackground: cssVar("--dep-graph-local-bg") || "#e0f2fe",
      localBorder: cssVar("--dep-graph-local-border") || "#0284c7",
      callerBackground: cssVar("--dep-graph-caller-bg") || "#fef3c7",
      callerBorder: cssVar("--dep-graph-caller-border") || "#d97706",
      dangerBackground: cssVar("--dep-graph-danger-bg") || "#fee2e2",
      dangerBorder: cssVar("--dep-graph-danger-border") || "#dc2626",
      libraryBackground: cssVar("--dep-graph-library-bg") || "#eef2ff",
      libraryBorder: cssVar("--dep-graph-library-border") || "#4f46e5",
      mutedLibraryBackground: cssVar("--dep-graph-muted-library-bg") || "#f7f9ff",
      mutedLibraryBorder: cssVar("--dep-graph-muted-library-border") || "#d5ddff",
      sourceBackground: cssVar("--dep-graph-source-bg") || "#f3e8ff",
      sourceBorder: cssVar("--dep-graph-source-border") || "#9333ea",
      mutedSourceBackground: cssVar("--dep-graph-muted-source-bg") || "#fbf5ff",
      mutedSourceBorder: cssVar("--dep-graph-muted-source-border") || "#eadcff",
      groupBackground: cssVar("--dep-graph-group-bg") || "#fef9c3",
      groupBorder: cssVar("--dep-graph-group-border") || "#a16207",
      groupEdge: flatEdge("--dep-graph-group-border", "#a16207"),
      mutedGroupBackground: cssVar("--dep-graph-muted-group-bg") || "#fffce1",
      mutedGroupBorder: cssVar("--dep-graph-muted-group-border") || "#e8d8c1",
      macroBackground: cssVar("--dep-graph-macro-bg") || "#ccfbf1",
      macroBorder: cssVar("--dep-graph-macro-border") || "#0f766e",
      valueBackground: cssVar("--dep-graph-value-bg") || "#e2e8f0",
      valueBorder: cssVar("--dep-graph-value-border") || "#475569",
      enumBackground: cssVar("--dep-graph-enum-bg") || "#fce7f3",
      enumBorder: cssVar("--dep-graph-enum-border") || "#be185d",
      typeBackground: cssVar("--dep-graph-type-bg") || "#ede9fe",
      typeBorder: cssVar("--dep-graph-type-border") || "#6d28d9"
    }};
  }}

  function mapKeys(value) {{
    if (!value || typeof value !== "object") return [];
    return Object.keys(value).sort((a, b) => compareText(a, b));
  }}

  function countMapText(value) {{
    return mapKeys(value).map((key) => key + ": " + value[key]).join(", ");
  }}

  // 種類か範囲ごとの数を、ボタンと同じ順に並べる。
  function labeledCounts(counts, items) {{
    return items
      .filter((item) => Number(counts[item.value] || 0) > 0)
      .map((item) => item.label + " " + formatCount(counts[item.value]))
      .join("、");
  }}

  function levelRangeText(stats) {{
    if (stats.elements.length === 0) return "";
    return stats.minLevel === stats.maxLevel ? String(stats.minLevel) : stats.minLevel + "〜" + stats.maxLevel;
  }}

  function kindLabel(element) {{
    if (element.isMacroRelay) return "マクロ (中継)";
    return kindLabels.get(element.kind) || element.kind;
  }}

  function dominantCallClass(stats) {{
    const keys = mapKeys(stats.callClasses);
    if (keys.length === 0) return "";
    return keys.sort((a, b) => stats.callClasses[b] - stats.callClasses[a] || compareText(a, b))[0];
  }}

  function statsOfFile(path) {{
    return view.fileStats.get(path) || EMPTY_STATS;
  }}

  function statsOfGroup(id) {{
    return view.groupStats.get(id) || EMPTY_STATS;
  }}

  function parentTitles(group) {{
    return group.parents.map((id) => (groupById.has(id) ? groupById.get(id).title : id)).join("、");
  }}

  const textCollator = new Intl.Collator("ja");

  function compareText(a, b) {{
    return textCollator.compare(text(a), text(b));
  }}

  function compareNumbers(a, b) {{
    return Number(a || 0) - Number(b || 0);
  }}

  function compareByKey(a, b, key) {{
    if (key === "level") return compareNumbers(a.level, b.level);
    if (key === "kind") {{
      return compareNumbers(kindOrder.get(a.kind), kindOrder.get(b.kind)) || Number(a.isMacroRelay) - Number(b.isMacroRelay);
    }}
    if (key === "scope") return compareNumbers(scopeOrder.get(a.scope), scopeOrder.get(b.scope));
    if (key === "name") return compareText(a.name, b.name);
    if (key === "file") return compareText(a.file, b.file);
    if (key === "area") return compareText(a.area, b.area);
    if (key === "static") return Number(a.isStatic) - Number(b.isStatic);
    if (key === "class") return compareText(a.callClass, b.callClass);
    return compareNumbers(a[key], b[key]);
  }}

  function compareFileByKey(a, b, key) {{
    const statsA = statsOfFile(a.path);
    const statsB = statsOfFile(b.path);
    if (key === "area") return compareText(a.area, b.area);
    if (key === "path") return compareText(a.path, b.path);
    if (key === "elementCount") return statsA.elements.length - statsB.elements.length;
    if (key === "publicCount") return compareNumbers(statsA.scopes.public, statsB.scopes.public);
    if (key === "level") return statsA.minLevel - statsB.minLevel || statsA.maxLevel - statsB.maxLevel;
    if (key === "class") return compareText(dominantCallClass(statsA), dominantCallClass(statsB));
    return compareNumbers(statsA[key], statsB[key]);
  }}

  function compareGroupByKey(a, b, key) {{
    const statsA = statsOfGroup(a.id);
    const statsB = statsOfGroup(b.id);
    if (key === "title") return compareText(a.title, b.title);
    if (key === "parent") return compareText(parentTitles(a), parentTitles(b));
    if (key === "elementCount") return statsA.elements.length - statsB.elements.length;
    if (key === "fileCount") return statsA.files.size - statsB.files.size;
    if (key === "scopes") {{
      return ELEMENT_SCOPES.reduce((result, scope) => (
        result || compareNumbers(statsA.scopes[scope.value], statsB.scopes[scope.value])
      ), 0);
    }}
    return 0;
  }}

  function compareBaseOrder(a, b) {{
    return (baseOrder.get(a.id) || 0) - (baseOrder.get(b.id) || 0);
  }}

  function sortedElements(items) {{
    return items.slice().sort((a, b) => {{
      let result = compareByKey(a, b, sortState.key);
      if (sortState.direction === "desc") result = -result;
      if (result !== 0) return result;
      return compareBaseOrder(a, b);
    }});
  }}

  function sortedFiles(items) {{
    return items.slice().sort((a, b) => {{
      let result = compareFileByKey(a, b, fileSortState.key);
      if (fileSortState.direction === "desc") result = -result;
      if (result !== 0) return result;
      return compareText(a.path, b.path);
    }});
  }}

  function sortedGroups(items) {{
    return items.slice().sort((a, b) => {{
      let result = compareGroupByKey(a, b, groupSortState.key);
      if (groupSortState.direction === "desc") result = -result;
      if (result !== 0) return result;
      return compareText(a.id, b.id);
    }});
  }}

  function renderSortMarks(buttons, attribute, state) {{
    for (const button of buttons) {{
      const mark = button.querySelector(".dep-sort-mark");
      if (!mark) continue;
      if (button.getAttribute(attribute) === state.key) {{
        mark.textContent = state.direction === "asc" ? "▲" : "▼";
      }} else {{
        mark.textContent = "";
      }}
    }}
  }}

  function activateTab(tabId) {{
    const previousTab = activeTab;
    const immediateOverviewUpdate = tabId === "overviewPanel" && activeTab !== "overviewPanel";
    activeTab = tabId;
    for (const item of tabButtons) {{
      item.classList.toggle("active", item.getAttribute("data-tab-target") === activeTab);
    }}
    for (const panel of tabPanels) {{
      panel.classList.toggle("active", panel.id === activeTab);
    }}
    renderStaleList();
    if (activeTab === "overviewPanel") matchBoxModeToSelection(previousTab);
    abortOverviewInitializationOnTabLeave(previousTab, activeTab);
    refreshActiveGraph({{ immediate: immediateOverviewUpdate }});
    if (activeTab === "elementListPanel" && pendingElementListScroll) {{
      syncSelectedRowScroll(true);
    }}
    if (activeTab === "fileListPanel" && pendingFileListScroll) {{
      syncSelectedFileRowScroll(true);
    }}
    if (activeTab === "groupListPanel" && pendingGroupListScroll) {{
      syncSelectedGroupRowScroll(true);
    }}
    updateUrlHashFromState();
    updateDocumentTitle();
  }}

  // 一覧で選択したファイルやグループの箱がマップに出るように、分け方を切り替える。
  // 利用者がボタンで選んだ分け方ではないため、保存しない。
  function matchBoxModeToSelection(previousTab) {{
    const boxId = selectedBoxId();
    if (!boxId) return;
    const boxKind = isGroupBox(boxId) ? "group" : "file";
    const fromList = previousTab === (boxKind === "group" ? "groupListPanel" : "fileListPanel");
    if (!fromList && isBoxInMode(boxId)) return;
    setBoxMode(boxKind);
  }}

  // 選択中の箱の id。要素か線を選択しているときは空文字列。
  function selectedBoxId() {{
    if (selectedId || selectedEdgeKey) return "";
    return selectedGroupId || selectedFilePath;
  }}

  function selectedElementTitleText(element) {{
    if (!element) return "";
    return text(element.file) + "@" + text(element.name || element.id);
  }}

  function boxTitleText(boxId) {{
    return isGroupBox(boxId) ? groupById.get(boxId).title : boxId;
  }}

  function selectedEdgeTitleText(edgeKey) {{
    const parts = text(edgeKey).split("\\n");
    if (!parts[0] || !parts[1]) return "";
    return boxTitleText(parts[0]) + " ~ " + boxTitleText(parts[1]);
  }}

  function updateDocumentTitle() {{
    const tabTitleNames = {{
      elementListPanel: "要素一覧",
      fileListPanel: "ファイル一覧",
      groupListPanel: "グループ一覧",
      overviewPanel: "全体マップ"
    }};
    const parts = ["依存関係レポート", tabTitleNames[activeTab] || "要素一覧"];
    let selectionText = "";
    if (selectedEdgeKey) {{
      selectionText = selectedEdgeTitleText(selectedEdgeKey);
    }} else if (selectedId) {{
      selectionText = selectedElementTitleText(byId.get(selectedId));
    }} else if (selectedBoxId()) {{
      selectionText = boxTitleText(selectedBoxId());
    }}
    if (selectionText) parts.push(selectionText);
    document.title = parts.join(" - ");
  }}

  // タブ、表示条件、選択状態を URL ハッシュ (#tab=...&box=...&kinds=...&scopes=...&el=...) で共有できるようにする。
  // file:// の固定 URL でも機能するよう、クエリ文字列でなくハッシュ フラグメントを使う。
  const urlHashTabNames = {{
    elementListPanel: "elements",
    fileListPanel: "files",
    groupListPanel: "groups",
    overviewPanel: "overview"
  }};
  const urlHashPanelIds = {{
    elements: "elementListPanel",
    files: "fileListPanel",
    groups: "groupListPanel",
    overview: "overviewPanel"
  }};
  let applyingUrlHash = false;

  function encodeEdgeHashPart(value) {{
    return encodeURIComponent(value).replace(/~/g, "%7E");
  }}

  function edgeHashValue(edgeKey) {{
    const parts = text(edgeKey).split("\\n");
    if (parts.length < 2 || !parts[0] || !parts[1]) return "";
    return encodeEdgeHashPart(parts[0]) + "~" + encodeEdgeHashPart(parts[1]);
  }}

  function currentUrlHashString() {{
    const params = [
      "tab=" + (urlHashTabNames[activeTab] || "elements"),
      "box=" + boxMode(),
      "kinds=" + orderedValues(ELEMENT_KINDS, shownKinds),
      "scopes=" + orderedValues(ELEMENT_SCOPES, shownScopes)
    ];
    const edgeValue = selectedEdgeKey ? edgeHashValue(selectedEdgeKey) : "";
    if (edgeValue) {{
      params.push("edge=" + edgeValue);
    }} else if (selectedId) {{
      params.push("el=" + encodeURIComponent(selectedId));
    }} else if (selectedGroupId) {{
      params.push("group=" + encodeURIComponent(selectedGroupId));
    }} else if (selectedFilePath) {{
      params.push("file=" + encodeURIComponent(selectedFilePath));
    }}
    return "#" + params.join("&");
  }}

  function updateUrlHashFromState() {{
    if (applyingUrlHash) return;
    const next = currentUrlHashString();
    if (window.location.hash === next) return;
    try {{
      // replaceState なら再読み込みも履歴の増加も起きない (file:// でも動作する)。
      window.history.replaceState(null, "", next);
    }} catch (err) {{
      window.location.hash = next.slice(1);
    }}
  }}

  function rawHashParam(rawHash, key) {{
    const prefix = key + "=";
    for (const part of rawHash.split("&")) {{
      if (part.startsWith(prefix)) return part.slice(prefix.length);
    }}
    return "";
  }}

  function edgeKeyFromHash(rawHash) {{
    const rawEdge = rawHashParam(rawHash, "edge");
    if (!rawEdge) return "";
    const separator = rawEdge.indexOf("~");
    if (separator <= 0 || separator === rawEdge.length - 1) return "";
    try {{
      const fromBox = decodeURIComponent(rawEdge.slice(0, separator));
      const toBox = decodeURIComponent(rawEdge.slice(separator + 1));
      const edgeKey = overviewEdgeKey(fromBox, toBox);
      return isBoxEdgeInMode(edgeKey) ? edgeKey : "";
    }} catch (err) {{
      return "";
    }}
  }}

  // URL の表示条件を反映する。URL の条件は、利用者がボタンを押すまで保存しない。
  function applyViewFromUrlHash(params) {{
    if (params.has("box")) setBoxMode(parseBoxMode(params.get("box")));
    const kinds = params.has("kinds") ? parseViewValues(params.get("kinds"), ELEMENT_KINDS, DEFAULT_KINDS) : shownKinds;
    const scopes = params.has("scopes") ? parseViewValues(params.get("scopes"), ELEMENT_SCOPES, DEFAULT_SCOPES) : shownScopes;
    if (orderedValues(ELEMENT_KINDS, kinds) === orderedValues(ELEMENT_KINDS, shownKinds) &&
        orderedValues(ELEMENT_SCOPES, scopes) === orderedValues(ELEMENT_SCOPES, shownScopes)) return;
    setShownFilters(kinds, scopes);
  }}

  function applyStateFromUrlHash() {{
    const rawHash = window.location.hash.replace(/^#/, "");
    if (!rawHash) {{
      updateDocumentTitle();
      return;
    }}
    let params = null;
    try {{
      params = new URLSearchParams(rawHash);
    }} catch (err) {{
      return;
    }}
    applyingUrlHash = true;
    try {{
      applyViewFromUrlHash(params);
      const edgeKey = edgeKeyFromHash(rawHash);
      const elementId = params.get("el") || "";
      const groupId = params.get("group") || "";
      const filePath = params.get("file") || "";
      if (edgeKey) {{
        selectOverviewEdge(edgeKey);
      }} else if (elementId && byId.has(elementId)) {{
        selectElement(elementId);
      }} else if (groupId && groupById.has(groupId)) {{
        selectGroup(groupId);
      }} else if (filePath && fileByPath.has(filePath)) {{
        selectFile(filePath);
      }}
      const panelId = urlHashPanelIds[params.get("tab") || ""] || "";
      if (panelId && panelId !== activeTab) activateTab(panelId);
    }} finally {{
      applyingUrlHash = false;
    }}
    // 不正値を取り除いた正規形へ書き戻す。
    updateUrlHashFromState();
    updateDocumentTitle();
  }}

  function addMetric(label, value) {{
    const item = document.createElement("div");
    item.className = "dep-metric";
    item.innerHTML = "<strong>" + escapeHtml(value) + "</strong><span>" + escapeHtml(label) + "</span>";
    summary.appendChild(item);
  }}

  function renderSummary() {{
    const totals = data.summary || {{}};
    summary.replaceChildren();
    addMetric("要素", formatCount(view.elements.length) + " / " + formatCount(totals.elementCount));
    addMetric("依存", formatCount(view.edges.length) + " / " + formatCount(totals.edgeCount));
    addMetric("ファイル", formatCount(totals.fileCount));
    addMetric("グループ", formatCount(totals.groupCount));
    addMetric("循環グループ", formatCount(totals.cycleCount));
  }}

  function shortPath(path) {{
    const parts = text(path).split("/");
    return parts[parts.length - 1] || text(path);
  }}

  // 要素の色を決めるクラス。関数は呼び出しの分類、そのほかは種類で決める。
  // 循環に含まれる要素は、種類によらず同じ赤系の色にする。
  function graphColorClassFor(element) {{
    if (element.cycleId) return "dep-danger-node";
    if (element.kind !== "function") return "dep-kind-node";
    if (
      element.callClass === "leaf-static" ||
      element.callClass === "include-static-leaf" ||
      element.callClass === "include-internal-static-leaf" ||
      element.callClass === "leaf-global"
    ) return "dep-leaf-node";
    if (element.callClass === "file-local") return "dep-local-node";
    return "dep-caller-node";
  }}

  function graphBoxClassFor(boxId) {{
    if (isGroupBox(boxId)) return "dep-group-node";
    const area = fileByPath.get(boxId).area;
    if (area === "include" || area === "include_internal" || area === "libsrc") return "dep-file-library-node";
    if (area === "src") return "dep-file-source-node";
    return "";
  }}

  function areaBadgeClass(area) {{
    if (area === "include" || area === "include_internal" || area === "libsrc") return "area-library";
    if (area === "src") return "area-source";
    return "";
  }}

  function areaBadge(area) {{
    const classes = ["badge"];
    const areaClass = areaBadgeClass(area);
    if (areaClass) classes.push(areaClass);
    return "<span class=\\"" + classes.map(escapeHtml).join(" ") + "\\">" + escapeHtml(area) + "</span>";
  }}

  function callClassBadge(callClass) {{
    if (!callClass) return "";
    return "<span class=\\"badge " + escapeHtml(callClass) + "\\">" + escapeHtml(callClass) + "</span>";
  }}

  function fileSelectionLink(filePath, label) {{
    return "<a href=\\"#\\" data-file-path=\\"" + escapeHtml(filePath) + "\\">" + escapeHtml(label || filePath) + "</a>";
  }}

  function groupSelectionLink(groupId) {{
    const group = groupById.get(groupId);
    return "<a href=\\"#\\" data-group-id=\\"" + escapeHtml(groupId) + "\\">" + escapeHtml(group ? group.title : groupId) + "</a>";
  }}

  function boxSelectionLink(boxId) {{
    return isGroupBox(boxId) ? groupSelectionLink(boxId) : fileSelectionLink(boxId, boxId);
  }}

  function elementButton(element) {{
    return "<button type=\\"button\\" class=\\"dep-neighbor-button\\" data-element-id=\\"" + escapeHtml(element.id) + "\\">" + escapeHtml(element.name) + "</button>";
  }}

  // 関数の大きさは、呼び出しの分類で変える。そのほかの種類は同じ大きさにする。
  const CALL_CLASS_WEIGHTS = new Map([
    ["leaf-static", 2],
    ["include-static-leaf", 2],
    ["include-internal-static-leaf", 2],
    ["leaf-global", 2],
    ["file-local", 3],
    ["libsrc-file-caller", 4],
    ["src-file-caller", 5],
    ["other-to-libsrc-caller", 6],
    ["cross-area-caller", 7],
    ["cycle", 10]
  ]);

  function graphElementWeight(element) {{
    return CALL_CLASS_WEIGHTS.get(element.callClass) || 3;
  }}

  // 要素の枠線の太さ [px]。範囲 (影響しうる範囲) が広いほど太くする。
  const SCOPE_BORDER_WIDTHS = {{ file: 1, module: 2, app: 3, public: 5 }};
  // グループの親子の線の太さ [px] と、一点鎖線の並び (線、空き、点、空き)。
  const GROUP_PARENT_EDGE_WIDTH = 4;
  const GROUP_PARENT_DASH_PATTERN = [14, 5, 3, 5];

  function graphStyle(opts) {{
    const colors = graphColors();
    // トランジションは「クラス変更後の計算済みスタイル」に定義がある場合のみ補間される。
    //   - ミュート クラスに定義 -> ミュート化 (非強調側) はフェード、ミュート解除
    //     (関連する要素・親の箱の強調復帰) は即時反映。
    //   - dep-overview-fade は選択解除 (選択中 -> 無選択) の Phase C でのみ一時付与され、
    //     ミュート解除を通常表示へフェードで戻す (フェード完了後にクラスを除去する)。
    //     スタイルシート差し替え (fromJson) はトランジションを伴わず適用されるため、
    //     ベース側への一時的な定義追加では補間が発火しない。クラス付与で行うこと。
    //   - fadeMode: "none" は duration 0 で完全即時。タブ切替 (suppressFade) やテーマ切替で
    //     色を即時確定するために使う。
    const fadeMode = (opts && opts.fadeMode) || "muted";
    const transitionMs = fadeMode === "none" ? "0ms" : OVERVIEW_FADE_MS + "ms";
    // 件数の文字は線の色にせず、読み取れる濃さの通常の文字の色にする。薄くした線だけは、文字も薄くする。
    const edgeColor = (color) => ({{
      "line-color": color,
      "target-arrow-color": color,
      "source-arrow-color": color,
      "color": colors.text
    }});
    const nodeColor = (background, border) => ({{ "background-color": background, "border-color": border }});
    // 選択は枠の外側の輪郭線で示す。枠線の太さは範囲 (影響しうる範囲) を示すために使う。
    const selectionStyle = {{
      "outline-width": 3,
      "outline-offset": 3,
      "outline-color": colors.emphasisEdge,
      "outline-opacity": 1
    }};
    const baseNodeStyle = {{
      "label": "data(label)",
      "font-size": 11,
      "text-wrap": "wrap",
      "text-max-width": 120,
      "text-valign": "center",
      "text-halign": "center",
      "background-color": colors.nodeBackground,
      "border-color": colors.nodeBorder,
      "border-width": 1,
      "color": colors.text,
      "width": "mapData(weight, 1, 12, 42, 86)",
      "height": "mapData(weight, 1, 12, 42, 86)",
      "z-index": 1,
      "z-index-compare": "manual",
      "z-compound-depth": "bottom"
    }};
    const baseEdgeStyle = {{
      "curve-style": "bezier",
      "target-arrow-shape": "triangle",
      "target-arrow-color": colors.edge,
      "source-arrow-color": colors.edge,
      "line-color": colors.edge,
      "opacity": 1,
      "width": 1,
      "font-size": 10,
      "color": colors.text,
      "text-background-color": colors.labelBackground,
      "text-background-opacity": 0.85,
      "text-background-padding": 2,
      "z-compound-depth": "bottom",
      "z-index-compare": "manual",
      "z-index": 0
    }};
    return [
      {{
        selector: "node",
        style: baseNodeStyle
      }},
      {{
        selector: "edge",
        style: baseEdgeStyle
      }},
      {{
        // 件数と太さは、箱の間の線だけが持つ。
        selector: "edge[label]",
        style: {{
          "label": "data(label)",
          "width": "mapData(weight, 1, 8, 1, 5)"
        }}
      }},
      {{
        selector: "node.dep-overview-fade",
        style: {{
          "transition-property": "background-color, border-color, color",
          "transition-duration": transitionMs
        }}
      }},
      {{
        selector: "edge.dep-overview-fade",
        style: {{
          "transition-property": "line-color, target-arrow-color, source-arrow-color, color",
          "transition-duration": transitionMs
        }}
      }},
      {{
        selector: ".dep-element-node",
        style: {{
          "z-index": 5,
          "z-compound-depth": "top"
        }}
      }},
      {{ selector: ".dep-kind-macro", style: Object.assign({{ "shape": "hexagon" }}, nodeColor(colors.macroBackground, colors.macroBorder)) }},
      {{ selector: ".dep-kind-constant", style: Object.assign({{ "shape": "rectangle" }}, nodeColor(colors.valueBackground, colors.valueBorder)) }},
      {{ selector: ".dep-kind-variable", style: Object.assign({{ "shape": "round-rectangle" }}, nodeColor(colors.valueBackground, colors.valueBorder)) }},
      {{ selector: ".dep-kind-enum", style: Object.assign({{ "shape": "octagon" }}, nodeColor(colors.enumBackground, colors.enumBorder)) }},
      {{ selector: ".dep-kind-type", style: Object.assign({{ "shape": "barrel" }}, nodeColor(colors.typeBackground, colors.typeBorder)) }},
      {{ selector: ".dep-kind-alias", style: Object.assign({{ "shape": "rhomboid" }}, nodeColor(colors.typeBackground, colors.typeBorder)) }},
      {{ selector: ".dep-leaf-node", style: nodeColor(colors.leafBackground, colors.leafBorder) }},
      {{ selector: ".dep-local-node", style: nodeColor(colors.localBackground, colors.localBorder) }},
      {{ selector: ".dep-caller-node", style: nodeColor(colors.callerBackground, colors.callerBorder) }},
      {{ selector: ".dep-danger-node", style: nodeColor(colors.dangerBackground, colors.dangerBorder) }},
      {{ selector: ".dep-scope-file", style: {{ "border-width": SCOPE_BORDER_WIDTHS.file }} }},
      {{ selector: ".dep-scope-module", style: {{ "border-width": SCOPE_BORDER_WIDTHS.module }} }},
      {{ selector: ".dep-scope-app", style: {{ "border-width": SCOPE_BORDER_WIDTHS.app }} }},
      {{ selector: ".dep-scope-public", style: {{ "border-width": SCOPE_BORDER_WIDTHS.public }} }},
      {{ selector: ".dep-box-node", style: {{ "background-color": colors.fileBackground, "border-color": colors.fileBorder, "z-index": 1 }} }},
      {{ selector: ".dep-group-node", style: {{ "shape": "round-rectangle" }} }},
      {{
        selector: "$node > node",
        style: {{
          "shape": "round-rectangle",
          "background-color": colors.parentBackground,
          "background-opacity": 0.5,
          "border-color": colors.fileBorder,
          "border-width": 1,
          "label": "data(label)",
          "text-valign": "top",
          "text-halign": "center",
          "text-margin-y": -2,
          "font-size": 12,
          "padding": 16,
          "color": colors.parentText,
          "z-index": 2,
          "z-compound-depth": "bottom"
        }}
      }},
      {{ selector: ".dep-file-library-node", style: {{ "background-color": colors.libraryBackground, "border-color": colors.libraryBorder }} }},
      {{ selector: ".dep-file-source-node", style: {{ "background-color": colors.sourceBackground, "border-color": colors.sourceBorder }} }},
      {{ selector: ".dep-group-node", style: {{ "background-color": colors.groupBackground, "border-color": colors.groupBorder }} }},
      {{
        selector: ".dep-box-node-muted",
        style: {{
          "background-color": colors.mutedFileBackground,
          "border-color": colors.mutedFileBorder,
          "color": colors.mutedFileText,
          "transition-property": "background-color, border-color, color",
          "transition-duration": transitionMs,
          "z-index": -1
        }}
      }},
      {{
        selector: ".dep-box-node-muted.dep-file-library-node",
        style: {{
          "background-color": colors.mutedLibraryBackground,
          "border-color": colors.mutedLibraryBorder
        }}
      }},
      {{
        selector: ".dep-box-node-muted.dep-file-source-node",
        style: {{
          "background-color": colors.mutedSourceBackground,
          "border-color": colors.mutedSourceBorder
        }}
      }},
      {{
        selector: ".dep-box-node-muted.dep-group-node",
        style: {{
          "background-color": colors.mutedGroupBackground,
          "border-color": colors.mutedGroupBorder
        }}
      }},
      // 線の始点は使う側、終点は使われる側である。矢印を付ける側だけを変える。
      {{ selector: ".dep-arrow-user", style: {{ "source-arrow-shape": "triangle", "target-arrow-shape": "none" }} }},
      {{ selector: ".dep-arrow-none", style: {{ "target-arrow-shape": "none" }} }},
      {{ selector: ".dep-box-edge-dashed", style: {{ "line-style": "dashed" }} }},
      {{ selector: ".dep-relation-use", style: {{ "line-style": "dashed" }} }},
      {{ selector: ".dep-relation-contain", style: {{ "source-arrow-shape": "diamond" }} }},
      {{ selector: ".dep-relation-define", style: {{ "line-style": "dotted" }} }},
      {{
        // 太い一点鎖線。依存の線ではないため、矢印を付けず、操作の対象にもしない。
        selector: ".dep-group-parent-edge",
        style: Object.assign(edgeColor(colors.groupEdge), {{
          "width": GROUP_PARENT_EDGE_WIDTH,
          "line-style": "dashed",
          "line-dash-pattern": GROUP_PARENT_DASH_PATTERN,
          "target-arrow-shape": "none",
          "events": "no",
          "z-index": -1
        }})
      }},
      {{
        selector: ".dep-base-edge-muted",
        style: {{
          "line-color": colors.mutedEdge,
          "target-arrow-color": colors.mutedEdge,
          "source-arrow-color": colors.mutedEdge,
          "color": colors.mutedEdge,
          "transition-property": "line-color, target-arrow-color, source-arrow-color, color",
          "transition-duration": transitionMs,
          "z-index": -2
        }}
      }},
      {{
        selector: ".dep-emphasis-edge, .dep-selected-edge",
        style: Object.assign(edgeColor(colors.emphasisEdge), {{ "z-index": 2 }})
      }},
      {{
        selector: ".dep-route-edge",
        style: Object.assign(edgeColor(colors.emphasisEdge), {{
          "z-compound-depth": "top",
          "z-index": 3
        }})
      }},
      {{
        selector: ".dep-pull-edge",
        style: {{
          "opacity": 0,
          "events": "no",
          "width": 1,
          "target-arrow-shape": "none",
          "curve-style": "straight"
        }}
      }},
      {{ selector: ".dep-selected-element, .dep-selected-box", style: selectionStyle }}
    ];
  }}

  function graphUnavailable(container, detailElement) {{
    container.innerHTML = "<p class=\\"dep-empty\\">Cytoscape.js を読み込めませんでした。</p>";
    detailElement.innerHTML = "<p class=\\"dep-empty\\">グラフ ライブラリを確認してください。</p>";
  }}

  function refreshOverviewGraphStyle() {{
    if (!overviewCy) return;
    // テーマ切替は全色の差し替えであり、トランジションが効くと全要素が OVERVIEW_FADE_MS
    // フェードしてしまう。duration 0 のスタイルで色を即時確定してから、既定のスタイル
    // (fadeMode: "muted") を再適用する。2 回目の適用では色が変化しないため補間は走らない。
    applyOverviewFadeMode("none");
    applyOverviewFadeMode("muted");
    // 並べ直した箱の名前の地の色は、箱ごとに指定しているため、ここで付け直す。
    if (overviewPackedLabelSize > 0) setOverviewPackedLabelStyle(overviewPackedLabelSize);
  }}

  // 現在のスタイルシートを指定の fadeMode で適用し直す。色は変えないため、モード切替
  // 自体で補間は走らない (トランジション定義の有無だけが変わる)。
  function applyOverviewFadeMode(mode) {{
    if (!overviewCy) return;
    const styleJson = graphStyle({{ fadeMode: mode }});
    const style = overviewCy.style();
    if (style && typeof style.fromJson === "function") {{
      style.fromJson(styleJson).update();
      return;
    }}
    if (typeof overviewCy.style === "function") {{
      overviewCy.style(styleJson);
    }}
  }}

  // 選択解除時に付与した dep-overview-fade をフェード完了後に除去するタイマー (常に 1 本のみ)。
  // クラスは transition 定義のみで色を持たないため、除去しても見た目は変わらない。
  let overviewFadeClassCleanupTimer = null;

  function scheduleOverviewFadeClassCleanup() {{
    if (overviewFadeClassCleanupTimer !== null) window.clearTimeout(overviewFadeClassCleanupTimer);
    overviewFadeClassCleanupTimer = window.setTimeout(() => {{
      overviewFadeClassCleanupTimer = null;
      if (!overviewCy) return;
      overviewCy.elements(".dep-overview-fade").removeClass("dep-overview-fade");
    }}, OVERVIEW_FADE_MS + 60);
  }}

  function hideOverviewGraphMenu() {{
    if (!overviewGraphMenu) return;
    overviewGraphMenu.classList.remove("visible");
  }}

  function overviewDepthAttrValue(depth) {{
    if (depth === Infinity) return "all";
    return String(depth);
  }}

  function updateOverviewDepthMenuChecks() {{
    if (!overviewGraphMenu) return;
    const userValue = overviewDepthAttrValue(overviewUserDepth);
    const dependencyValue = overviewDepthAttrValue(overviewDependencyDepth);
    for (const item of overviewGraphMenu.querySelectorAll("[data-user-depth]")) {{
      item.classList.toggle("checked", item.getAttribute("data-user-depth") === userValue);
    }}
    for (const item of overviewGraphMenu.querySelectorAll("[data-dependency-depth]")) {{
      item.classList.toggle("checked", item.getAttribute("data-dependency-depth") === dependencyValue);
    }}
  }}

  function applyOverviewGraphMenuScope(scope) {{
    if (!overviewGraphMenu) return;
    // 各項目は data-menu-scope を持つ。背景の右クリックでは background、箱のノードの
    // 右クリックでは node の項目だけ表示する。未指定の項目は常に表示する。
    for (const item of overviewGraphMenu.querySelectorAll("[data-menu-scope]")) {{
      const itemScope = item.getAttribute("data-menu-scope");
      item.style.display = !itemScope || itemScope === scope ? "" : "none";
    }}
    updateOverviewDepthMenuChecks();
  }}

  function showOverviewGraphMenu(clientX, clientY, scope) {{
    if (!overviewGraphMenu) return;
    applyOverviewGraphMenuScope(scope || "background");
    const margin = 8;
    overviewGraphMenu.classList.add("visible");
    overviewGraphMenu.style.left = "0px";
    overviewGraphMenu.style.top = "0px";
    const rect = overviewGraphMenu.getBoundingClientRect();
    const left = Math.min(Math.max(margin, clientX), Math.max(margin, window.innerWidth - rect.width - margin));
    const top = Math.min(Math.max(margin, clientY), Math.max(margin, window.innerHeight - rect.height - margin));
    overviewGraphMenu.style.left = left + "px";
    overviewGraphMenu.style.top = top + "px";
  }}

  function updateOverviewHiddenNotice() {{
    if (!overviewHiddenNotice) return;
    overviewHiddenNotice.classList.toggle("visible", hiddenOverviewBoxes.size > 0);
  }}

  // 選択中の要素、箱、線が表示条件に合わないときと、表示する要素がないときの案内を更新する。
  function updateOverviewSelectionNotice() {{
    let matches = true;
    if (selectedId) {{
      matches = view.ids.has(selectedId);
    }} else if (selectedEdgeKey) {{
      matches = overviewBoxModel().edgeByKey.has(selectedEdgeKey);
    }} else if (selectedBoxId()) {{
      matches = overviewBoxModel().boxIdSet.has(selectedBoxId());
    }}
    overviewSelectionNotice.hidden = matches;
    overviewEmptyNotice.hidden = view.elements.length > 0;
  }}

  function hideOverviewBox(boxId) {{
    if (!boxId || hiddenOverviewBoxes.has(boxId)) return;
    // レイアウト計算中 (seed の窓内) の非表示は、実行中レイアウトを中止して操作を反映した上で、
    // seed の位置に取り残された要素を再レイアウトする。定常状態の通常非表示では再 sync せず、不要な
    // 再レイアウトとちらつきを避ける。
    const resyncForInterrupt = Boolean(overviewActiveLayout ||
      (overviewPositionAnimation && overviewPositionAnimation.active));
    let savedPosition = null;
    if (overviewCy) {{
      const node = overviewCy.getElementById(boxId);
      if (node && node.length) {{
        // 箱を並べ直している間は、並べ直す前の位置を覚える。
        const home = overviewBoxHomePositions ? overviewBoxHomePositions.get(boxId) : null;
        const position = home || node.position();
        savedPosition = {{ x: position.x, y: position.y }};
        // UI 用語は「非表示」だが、描画を軽くするため実体を削除する。compound 子の
        // 要素のノードと接続エッジは Cytoscape が連動して削除する。割り込み時はここで削除せず、
        // 再 sync の stale 削除に委ねる (layoutNeeded が立ち、中止された要素が Phase B へ再投入される)。
        if (!resyncForInterrupt) {{
          overviewCy.batch(() => {{
            node.remove();
          }});
        }}
      }}
    }}
    hiddenOverviewBoxes.set(boxId, savedPosition);
    updateOverviewHiddenNotice();
    if (resyncForInterrupt) forceRenderOverviewGraph();
  }}

  // 非表示の箱をすべて元の位置に再表示する。選択状態や詳細ペインは変えない。
  function revealAllOverviewBoxes() {{
    if (hiddenOverviewBoxes.size === 0) return;
    for (const [boxId, position] of hiddenOverviewBoxes) {{
      if (position) overviewRestorePositions.set(boxId, position);
    }}
    hiddenOverviewBoxes.clear();
    updateOverviewHiddenNotice();
    forceRenderOverviewGraph();
  }}

  function suppressOverviewBackgroundTap() {{
    const now = window.performance && typeof window.performance.now === "function" ? window.performance.now() : Date.now();
    overviewSuppressBackgroundTapUntil = now + 500;
  }}

  function isOverviewBackgroundTapSuppressed() {{
    const now = window.performance && typeof window.performance.now === "function" ? window.performance.now() : Date.now();
    return now <= overviewSuppressBackgroundTapUntil;
  }}

  function overviewFitElements() {{
    if (!overviewCy) return undefined;
    return overviewCy.elements(":visible").not(".dep-pull-edge");
  }}

  function fitOverviewGraph() {{
    if (overviewCy) overviewCy.fit(overviewFitElements(), 30);
  }}

  function overviewViewport() {{
    if (!overviewCy) return null;
    const pan = overviewCy.pan();
    return {{
      zoom: overviewCy.zoom(),
      pan: {{ x: pan.x, y: pan.y }}
    }};
  }}

  function restoreOverviewViewport(viewport) {{
    if (!overviewCy || !viewport) return;
    overviewCy.zoom(viewport.zoom);
    overviewCy.pan(viewport.pan);
  }}

  function requestOverviewFrame(callback) {{
    const requestFrame = window.requestAnimationFrame || window.webkitRequestAnimationFrame || ((fn) => window.setTimeout(() => fn(Date.now()), 16));
    requestFrame(callback);
  }}

  function scheduleOverviewRelayoutReveal(opts) {{
    const viewport = opts && opts.viewport ? opts.viewport : null;
    const revealToken = ++overviewRelayoutRevealToken;
    const waitUntilReady = () => {{
      if (revealToken !== overviewRelayoutRevealToken) return;
      if (activeTab === "overviewPanel" && !isOverviewRenderedSelectionCurrent()) {{
        requestOverviewFrame(waitUntilReady);
        return;
      }}
      restoreOverviewViewport(viewport);
      requestOverviewFrame(() => {{
        requestOverviewFrame(() => {{
          if (revealToken !== overviewRelayoutRevealToken) return;
          if (activeTab === "overviewPanel" && !isOverviewRenderedSelectionCurrent()) {{
            waitUntilReady();
            return;
          }}
          if (overviewGraph) overviewGraph.classList.remove("layout-relayouting");
          setOverviewControlsInert(false);
        }});
      }});
    }};
    waitUntilReady();
  }}

  function setOverviewControlsInert(inert) {{
    if (overviewGraphShell) overviewGraphShell.classList.toggle("controls-inert", inert);
  }}

  function setOverviewGraphInteractionLocked(locked) {{
    if (!overviewCy) return;
    if (locked) {{
      if (overviewInteractionStateBeforeLayout !== null) return;
      overviewInteractionStateBeforeLayout = {{
        panningEnabled: overviewCy.panningEnabled(),
        zoomingEnabled: overviewCy.zoomingEnabled(),
        autoungrabify: overviewCy.autoungrabify(),
        boxSelectionEnabled: overviewCy.boxSelectionEnabled()
      }};
      overviewCy.panningEnabled(false);
      overviewCy.zoomingEnabled(false);
      overviewCy.autoungrabify(true);
      overviewCy.boxSelectionEnabled(false);
      return;
    }}
    if (overviewInteractionStateBeforeLayout === null) return;
    overviewCy.panningEnabled(overviewInteractionStateBeforeLayout.panningEnabled);
    overviewCy.zoomingEnabled(overviewInteractionStateBeforeLayout.zoomingEnabled);
    overviewCy.autoungrabify(overviewInteractionStateBeforeLayout.autoungrabify);
    overviewCy.boxSelectionEnabled(overviewInteractionStateBeforeLayout.boxSelectionEnabled);
    overviewInteractionStateBeforeLayout = null;
  }}

  function setOverviewLayoutRunning(running) {{
    overviewLayoutRunning = running;
    setOverviewControlsInert(running);
    setOverviewGraphInteractionLocked(running);
    if (!running && overviewGraph) overviewGraph.classList.remove("layout-relayouting");
    if (!running && overviewLayoutWatchdog !== null) {{
      window.clearTimeout(overviewLayoutWatchdog);
      overviewLayoutWatchdog = null;
    }}
  }}

  function relayoutOverviewGraph() {{
    if (!overviewCy || overviewLayoutRunning) return;
    // 箱を並べ直している間と、元の位置へ戻す途中では、sync に任せて、覚えた位置を保つ。
    // 選択や表示条件の反映の途中でも、sync に任せる。ここで計算を始めると、途中の反映が完了しない。
    if (overviewBoxHomePositions || overviewActiveLayout || overviewPositionAnimation || !isOverviewRenderedSelectionCurrent()) {{
      // 全体の配置が古いことにする。途中で割り込まれても、次の sync で計算し直す。
      overviewLaidOutViewSignature = null;
      renderOverviewGraph({{ force: true }});
      return;
    }}
    const layoutToken = ++overviewLayoutToken;
    setOverviewLayoutRunning(true);
    requestOverviewFrame(() => {{
      requestOverviewFrame(() => {{
        if (!overviewCy || layoutToken !== overviewLayoutToken) {{
          setOverviewLayoutRunning(false);
          return;
        }}
        overviewLayoutWatchdog = window.setTimeout(() => {{
          if (layoutToken === overviewLayoutToken) setOverviewLayoutRunning(false);
        }}, 8000);
        runOverviewLayout({{
          manual: true,
          layoutToken: layoutToken,
          onComplete: () => {{
            if (layoutToken === overviewLayoutToken) setOverviewLayoutRunning(false);
          }}
        }});
      }});
    }});
  }}

  // --- 凡例 ---
  const legend = document.getElementById("overviewLegend");
  const legendHeader = document.getElementById("overviewLegendHeader");
  const legendBody = document.getElementById("overviewLegendBody");
  const legendToggle = document.getElementById("overviewLegendToggle");
  const legendCollapse = document.getElementById("overviewLegendCollapse");
  // 見出しを押した位置と、枠の左上との差。ドラッグしていないときは null。
  let legendDragOffset = null;
  let legendWasPlaced = false;

  function legendNodeSvg(shape, background, border, borderWidth, isSelected) {{
    const attributes = " fill=\\"" + escapeXml(background) + "\\" stroke=\\"" + escapeXml(border) + "\\" stroke-width=\\"" + borderWidth + "\\"";
    const outline = " fill=\\"none\\" stroke=\\"" + escapeXml(graphColors().emphasisEdge) + "\\" stroke-width=\\"3\\"";
    return "<svg width=\\"64\\" height=\\"30\\" viewBox=\\"0 0 64 30\\" aria-hidden=\\"true\\">" +
      svgShape(shape, 32, 15, isSelected ? 28 : 34, isSelected ? 14 : 20, attributes) +
      (isSelected ? svgShape(shape, 32, 15, 40, 26, outline) : "") + "</svg>";
  }}

  // 線の見本。左の端が使う側、右の端が使われる側である。
  function legendEdgeSvg(color, width, dashArray, options) {{
    const y = 12;
    const attributes = " stroke=\\"" + escapeXml(color) + "\\" stroke-width=\\"" + width + "\\"";
    const start = options.diamond ? 14 : (options.arrow === "user" ? 10 : 2);
    const end = options.arrow === "used" ? 54 : 62;
    return "<svg width=\\"64\\" height=\\"24\\" viewBox=\\"0 0 64 24\\" aria-hidden=\\"true\\">" +
      "<line x1=\\"" + start + "\\" y1=\\"" + y + "\\" x2=\\"" + end + "\\" y2=\\"" + y + "\\"" + attributes + (dashArray ? " stroke-dasharray=\\"" + dashArray + "\\"" : "") + "/>" +
      (options.diamond ? "<polygon points=\\"2,12 8,8 14,12 8,16\\" fill=\\"" + escapeXml(color) + "\\"/>" : "") +
      (options.arrow === "used" ? "<polygon points=\\"62,12 53,7 53,17\\" fill=\\"" + escapeXml(color) + "\\"/>" : "") +
      (options.arrow === "user" ? "<polygon points=\\"2,12 11,7 11,17\\" fill=\\"" + escapeXml(color) + "\\"/>" : "") +
      (options.label
        ? "<rect x=\\"22\\" y=\\"4\\" width=\\"16\\" height=\\"16\\" fill=\\"" + escapeXml(graphColors().labelBackground) + "\\"/>" + svgText(options.label, 30, 13, 11, graphColors().text, "middle")
        : "") + "</svg>";
  }}

  // 図の色と形は、マップのスタイルと同じ値から作る。テーマを切り替えたときに作り直す。
  function renderLegend() {{
    if (!legend || legend.hidden) return;
    const c = graphColors();
    const widths = SCOPE_BORDER_WIDTHS;
    const relationDashes = {{ call: "", use: "6 3", contain: "", define: "1.6 2.6" }};
    const relationItem = (relation) => [
      legendEdgeSvg(c.edge, 1.6, relationDashes[relation.value], {{ arrow: relation.arrow, diamond: relation.value === "contain" }}),
      relation.label + " (" + relation.note + ")"
    ];
    const sections = [
      ["要素の種類", [
        [legendNodeSvg("ellipse", c.leafBackground, c.leafBorder, 1), "関数 (色は下の「関数の色」)"],
        [legendNodeSvg("hexagon", c.macroBackground, c.macroBorder, 1), "マクロ"],
        [legendNodeSvg("rectangle", c.valueBackground, c.valueBorder, 1), "定数"],
        [legendNodeSvg("round-rectangle", c.valueBackground, c.valueBorder, 1), "変数"],
        [legendNodeSvg("octagon", c.enumBackground, c.enumBorder, 1), "enum"],
        [legendNodeSvg("barrel", c.typeBackground, c.typeBorder, 1), "型 (struct など)"],
        [legendNodeSvg("rhomboid", c.typeBackground, c.typeBorder, 1), "型の別名"]
      ]],
      ["関数の色 (呼び出しの分類)", [
        [legendNodeSvg("ellipse", c.leafBackground, c.leafBorder, 1), "対象範囲の関数を呼び出さない"],
        [legendNodeSvg("ellipse", c.localBackground, c.localBorder, 1), "同じファイルの関数だけを呼び出す"],
        [legendNodeSvg("ellipse", c.callerBackground, c.callerBorder, 1), "別のファイルの関数を呼び出す"]
      ]],
      ["循環", [
        [legendNodeSvg("ellipse", c.dangerBackground, c.dangerBorder, 1), "循環に含まれる要素 (形は種類のまま)"]
      ]],
      ["影響しうる範囲 (枠線の太さ)", ELEMENT_SCOPES.slice().reverse().map((scope) => (
        [legendNodeSvg("ellipse", c.leafBackground, c.leafBorder, widths[scope.value]), scope.label]
      ))],
      ["要素の間の線 (左が使う側)", EDGE_RELATIONS.map(relationItem).concat([
        [legendEdgeSvg(c.edge, 1.6, relationDashes.use, {{ arrow: RELAY_MACRO_EDGE.arrow }}), "中継のマクロの使用 (" + RELAY_MACRO_EDGE.note + ")"]
      ])],
      ["箱の間の線 (左が使う側、数字は件数)", BOX_EDGE_GROUPS.map((group) => (
        [legendEdgeSvg(c.edge, 2, group.isDashed ? "6 3" : "", {{ arrow: group.arrow, label: "3" }}), group.label]
      )).concat([
        [legendEdgeSvg(c.groupEdge, GROUP_PARENT_EDGE_WIDTH, GROUP_PARENT_DASH_PATTERN.join(" "), {{}}), "グループの親子"]
      ])],
      ["そのほか", [
        ["<svg width=\\"64\\" height=\\"30\\" viewBox=\\"0 0 64 30\\" aria-hidden=\\"true\\">" + svgText("⇢ 名前", 32, 15, 13, c.text, "middle") + "</svg>", "中継のマクロ (中身から関数を呼び出す)"],
        [legendNodeSvg("ellipse", c.leafBackground, c.leafBorder, 1, true), "選択中の要素と箱"]
      ]]
    ];
    legendBody.innerHTML = sections.map((section) => (
      "<h3>" + escapeHtml(section[0]) + "</h3><ul>" +
      section[1].map((item) => "<li>" + item[0] + "<span>" + escapeHtml(item[1]) + "</span></li>").join("") + "</ul>"
    )).join("");
  }}

  // 凡例の枠を動かす。ウィンドウの外へ出ない位置に制限する。
  function moveLegend(left, top) {{
    const margin = 8;
    const rect = legend.getBoundingClientRect();
    legend.style.left = Math.max(margin, Math.min(left, window.innerWidth - rect.width - margin)) + "px";
    legend.style.top = Math.max(margin, Math.min(top, window.innerHeight - rect.height - margin)) + "px";
  }}

  function keepLegendInWindow() {{
    const rect = legend.getBoundingClientRect();
    // 閉じているときと、別のタブを開いているときは、大きさが 0 になる。
    if (rect.width === 0) return;
    moveLegend(rect.left, rect.top);
  }}

  function toggleLegend() {{
    legend.hidden = !legend.hidden;
    legendToggle.setAttribute("aria-pressed", legend.hidden ? "false" : "true");
    if (legend.hidden) return;
    renderLegend();
    if (legendWasPlaced) {{
      keepLegendInWindow();
      return;
    }}
    legendWasPlaced = true;
    const map = overviewGraph.getBoundingClientRect();
    moveLegend(map.right - legend.getBoundingClientRect().width - 10, map.top + 10);
  }}

  function toggleLegendBody() {{
    const isCollapsed = legend.classList.toggle("collapsed");
    legendCollapse.setAttribute("aria-expanded", isCollapsed ? "false" : "true");
    legendCollapse.textContent = isCollapsed ? "広げる" : "折りたたむ";
    keepLegendInWindow();
  }}

  function resetOverviewGraphState() {{
    overviewUserDepth = 1;
    overviewDependencyDepth = 1;
    clearSelection();
  }}

  function parseOverviewDepthValue(value) {{
    if (value === "all") return Infinity;
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : 1;
  }}

  // 使用元と使用先の表示深さを変更する。要素の選択中はマップへ即時反映する。
  function setOverviewDepth(kind, value) {{
    const depth = parseOverviewDepthValue(value);
    const changed = kind === "user" ? depth !== overviewUserDepth : depth !== overviewDependencyDepth;
    if (kind === "user") overviewUserDepth = depth; else overviewDependencyDepth = depth;
    if (!changed) return;
    if (selectedId && activeTab === "overviewPanel") forceRenderOverviewGraph();
  }}

  function handleOverviewGraphMenuAction(action) {{
    if (action === "fit") {{
      fitOverviewGraph();
      return true;
    }}
    if (action === "relayout") {{
      relayoutOverviewGraph();
      return true;
    }}
    if (action === "reset") {{
      resetOverviewGraphState();
      return true;
    }}
    if (action === "hide-box") {{
      if (overviewMenuTargetBox) hideOverviewBox(overviewMenuTargetBox);
      return true;
    }}
    return false;
  }}

  function downloadTextFile(fileName, textContent, mimeType) {{
    const url = URL.createObjectURL(new Blob([textContent], {{ type: mimeType }}));
    const tmp = document.createElement("a");
    tmp.href = url;
    tmp.setAttribute("download", fileName);
    document.body.appendChild(tmp);
    tmp.click();
    document.body.removeChild(tmp);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }}

  function graphStyleValue(element, name, fallback) {{
    const value = element.style(name);
    if (value === null || value === undefined || value === "") return fallback;
    return value;
  }}

  // 要素の形の頂点。中心を原点とし、幅と高さの半分を 1 とする。Cytoscape の形と同じ並びである。
  const NODE_SHAPE_POINTS = {{
    "hexagon": [[-1, 0], [-0.5, -1], [0.5, -1], [1, 0], [0.5, 1], [-0.5, 1]],
    "rectangle": [[-1, -1], [1, -1], [1, 1], [-1, 1]],
    "octagon": [[-1, -0.414], [-0.414, -1], [0.414, -1], [1, -0.414], [1, 0.414], [0.414, 1], [-0.414, 1], [-1, 0.414]],
    "rhomboid": [[-1, -1], [0.333, -1], [1, 1], [-0.333, 1]]
  }};

  function svgShape(shape, x, y, width, height, attributes) {{
    const hw = width / 2;
    const hh = height / 2;
    const points = NODE_SHAPE_POINTS[shape];
    if (points) {{
      const coordinates = points.map((point) => (x + point[0] * hw).toFixed(2) + "," + (y + point[1] * hh).toFixed(2));
      return "<polygon points=\\"" + coordinates.join(" ") + "\\"" + attributes + "/>";
    }}
    if (shape === "barrel") {{
      const curve = Math.min(8, hh / 2);
      const left = x - hw;
      const right = x + hw;
      const top = y - hh;
      const bottom = y + hh;
      const path = [
        "M", left, top + curve, "Q", left, top, left + curve * 2, top, "L", right - curve * 2, top, "Q", right, top, right, top + curve,
        "L", right, bottom - curve, "Q", right, bottom, right - curve * 2, bottom, "L", left + curve * 2, bottom, "Q", left, bottom, left, bottom - curve, "Z"
      ].map((part) => (typeof part === "number" ? part.toFixed(2) : part)).join(" ");
      return "<path d=\\"" + path + "\\"" + attributes + "/>";
    }}
    if (shape === "round-rectangle") {{
      return "<rect x=\\"" + (x - hw).toFixed(2) + "\\" y=\\"" + (y - hh).toFixed(2) + "\\" width=\\"" + width.toFixed(2) + "\\" height=\\"" + height.toFixed(2) + "\\" rx=\\"10\\" ry=\\"10\\"" + attributes + "/>";
    }}
    return "<ellipse cx=\\"" + x.toFixed(2) + "\\" cy=\\"" + y.toFixed(2) + "\\" rx=\\"" + hw.toFixed(2) + "\\" ry=\\"" + hh.toFixed(2) + "\\"" + attributes + "/>";
  }}

  function svgText(label, x, y, fontSize, color, anchor) {{
    if (!label) return "";
    return "<text x=\\"" + x.toFixed(2) + "\\" y=\\"" + y.toFixed(2) + "\\" text-anchor=\\"" + escapeXml(anchor || "middle") + "\\" dominant-baseline=\\"middle\\" font-family=\\"system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif\\" font-size=\\"" + escapeXml(fontSize) + "\\" fill=\\"" + escapeXml(color) + "\\">" + escapeXml(label) + "</text>";
  }}

  // canvas の 2D コンテキストの代わりになり、受け取った操作を SVG の要素にして出力する描画先。
  // Cytoscape.js の描画の処理に渡すと、画面のマップと同じ手順で SVG を作れる。
  // マップの描画で使う操作だけを持つ。持っていない操作が呼ばれると、エラーになる。
  // 座標は、倍率を掛ける前の、マップの座標で出力する。
  function createSvgContext() {{
    const measuringContext = document.createElement("canvas").getContext("2d");
    const parts = [];
    let matrix = [1, 0, 0, 1, 0, 0];
    let path = "";
    // 描いている線の、いまの位置。arcTo の計算に使う。
    let current = [0, 0];
    let dash = [];
    // 直前に出力した塗り。同じ形の枠線が続く場合に、1 つの要素にまとめる。
    let lastFill = null;
    // フォントごとの、文字の位置の基準から見た基準線の位置。
    const baselineOffsets = new Map();

    const number = (value) => String(Math.round(value * 100) / 100);
    const point = (x, y) => (
      number(matrix[0] * x + matrix[2] * y + matrix[4]) + " " + number(matrix[1] * x + matrix[3] * y + matrix[5]));
    const scaleOfMatrix = () => Math.sqrt(Math.abs(matrix[0] * matrix[3] - matrix[1] * matrix[2]));
    const multiply = (a, b, c, d, e, f) => {{
      const m = matrix;
      matrix = [
        m[0] * a + m[2] * b, m[1] * a + m[3] * b, m[0] * c + m[2] * d, m[1] * c + m[3] * d,
        m[0] * e + m[2] * f + m[4], m[1] * e + m[3] * f + m[5]
      ];
    }};
    // rgba(赤, 緑, 青, 不透明度) の色を、SVG の属性にする。見えない色では null を返す。
    const paint = (name, value) => {{
      // 描いたものを消す合成は、SVG の要素を並べても再現できない。
      if (context.globalCompositeOperation !== "source-over") {{
        throw new Error("SVG に出力できない合成です: " + context.globalCompositeOperation);
      }}
      const channels = value.slice("rgba(".length, -1).split(",").map(Number);
      const alpha = channels[3];
      if (alpha === 0) return null;
      const color = "#" + channels.slice(0, 3).map((channel) => Math.round(channel).toString(16).padStart(2, "0")).join("");
      return " " + name + "=\\"" + color + "\\"" + (alpha < 1 ? " " + name + "-opacity=\\"" + number(alpha) + "\\"" : "");
    }};
    const strokeAttributes = () => {{
      const color = paint("stroke", context.strokeStyle);
      if (!color || !(context.lineWidth > 0)) return null;
      const scale = scaleOfMatrix();
      return color + " stroke-width=\\"" + number(context.lineWidth * scale) + "\\"" +
        (context.lineCap !== "butt" ? " stroke-linecap=\\"" + context.lineCap + "\\"" : "") +
        (context.lineJoin !== "miter" ? " stroke-linejoin=\\"" + context.lineJoin + "\\"" : "") +
        (dash.length > 0 ? " stroke-dasharray=\\"" + dash.map((length) => number(length * scale)).join(" ") + "\\"" : "") +
        (dash.length > 0 && context.lineDashOffset !== 0 ? " stroke-dashoffset=\\"" + number(context.lineDashOffset * scale) + "\\"" : "");
    }};
    // canvas の文字の位置は、文字の下端で指定される。SVG での下端の指定は、描画ソフトによって解釈が違う。
    // どの描画ソフトでも同じ位置になるように、基準線の位置に直す。
    const baselineOffset = () => {{
      const key = context.textBaseline + " " + context.font;
      if (!baselineOffsets.has(key)) {{
        const ascentFrom = (textBaseline) => {{
          measuringContext.textBaseline = textBaseline;
          return measuringContext.measureText("x").actualBoundingBoxAscent;
        }};
        measuringContext.font = context.font;
        baselineOffsets.set(key, ascentFrom("alphabetic") - ascentFrom(context.textBaseline));
      }}
      return baselineOffsets.get(key);
    }};

    const context = {{
      globalCompositeOperation: "source-over",
      fillStyle: "rgba(0,0,0,1)",
      strokeStyle: "rgba(0,0,0,1)",
      lineWidth: 1,
      lineCap: "butt",
      lineJoin: "miter",
      lineDashOffset: 0,
      font: "normal normal 10px sans-serif",
      textAlign: "start",
      textBaseline: "alphabetic",
      translate: (x, y) => multiply(1, 0, 0, 1, x, y),
      scale: (x, y) => multiply(x, 0, 0, y, 0, 0),
      rotate: (angle) => multiply(Math.cos(angle), Math.sin(angle), -Math.sin(angle), Math.cos(angle), 0, 0),
      setLineDash: (value) => {{ dash = value; }},
      beginPath: () => {{ path = ""; }},
      closePath: () => {{ path += "Z"; }},
      moveTo: (x, y) => {{
        path += "M" + point(x, y);
        current = [x, y];
      }},
      lineTo: (x, y) => {{
        path += (path === "" ? "M" : "L") + point(x, y);
        current = [x, y];
      }},
      quadraticCurveTo: (controlX, controlY, x, y) => {{
        path += "Q" + point(controlX, controlY) + " " + point(x, y);
        current = [x, y];
      }},
      // 角 (cornerX, cornerY) を半径 radius の円弧で丸め、(nextX, nextY) の方向へ進む。
      arcTo: (cornerX, cornerY, nextX, nextY, radius) => {{
        const from = [current[0] - cornerX, current[1] - cornerY];
        const to = [nextX - cornerX, nextY - cornerY];
        const lengths = Math.hypot(from[0], from[1]) * Math.hypot(to[0], to[1]);
        const cross = from[0] * to[1] - from[1] * to[0];
        // 半径がないか、2 つの辺が一直線に並ぶ場合は、丸める角がない。
        if (radius <= 0 || Math.abs(cross) <= 1e-9 * lengths) {{
          context.lineTo(cornerX, cornerY);
          return;
        }}
        const halfAngle = Math.acos(Math.max(-1, Math.min(1, (from[0] * to[0] + from[1] * to[1]) / lengths))) / 2;
        const distance = radius / Math.tan(halfAngle);
        // 角から辺に沿って distance だけ離れた、円弧の端の位置。
        const along = (side) => {{
          const ratio = distance / Math.hypot(side[0], side[1]);
          return [cornerX + side[0] * ratio, cornerY + side[1] * ratio];
        }};
        const start = along(from);
        const end = along(to);
        if (Math.hypot(start[0] - current[0], start[1] - current[1]) > 1e-6) context.lineTo(start[0], start[1]);
        const size = number(radius * scaleOfMatrix());
        path += "A" + size + " " + size + " 0 0 " + (cross > 0 ? 0 : 1) + " " + point(end[0], end[1]);
        current = end;
      }},
      rect: (x, y, width, height) => {{
        path += "M" + point(x, y) + "L" + point(x + width, y) + "L" + point(x + width, y + height) + "L" + point(x, y + height) + "Z";
        current = [x, y];
      }},
      arc: (x, y, radius, start, end, isCounterclockwise) => context.ellipse(x, y, radius, radius, 0, start, end, isCounterclockwise),
      // マップの描画では、楕円を傾けない。rotation は使わない。
      ellipse: (x, y, radiusX, radiusY, rotation, start, end, isCounterclockwise) => {{
        const fullTurn = 2 * Math.PI;
        const at = (angle) => [x + radiusX * Math.cos(angle), y + radiusY * Math.sin(angle)];
        const scale = scaleOfMatrix();
        const sweep = isCounterclockwise ? 0 : 1;
        const arcPath = (isLarge, angle) => (
          "A" + number(radiusX * scale) + " " + number(radiusY * scale) + " 0 " + (isLarge ? 1 : 0) + " " + sweep + " " + point(...at(angle)));
        context.lineTo(...at(start));
        if (Math.abs(end - start) >= fullTurn) {{
          // SVG の円弧は、始点と終点が同じだと描かれない。1 周は、半周ずつに分ける。
          path += arcPath(true, start + Math.PI) + arcPath(true, start);
          return;
        }}
        const angle = (((isCounterclockwise ? start - end : end - start) % fullTurn) + fullTurn) % fullTurn;
        if (angle > 0) path += arcPath(angle > Math.PI, end);
        current = at(end);
      }},
      fill: () => {{
        const color = paint("fill", context.fillStyle);
        if (!color || path === "") return;
        lastFill = {{ path: path, index: parts.length, color: color }};
        parts.push("<path d=\\"" + path + "\\"" + color + "/>");
      }},
      stroke: () => {{
        const attributes = strokeAttributes();
        if (!attributes || path === "") return;
        if (lastFill && lastFill.index === parts.length - 1 && lastFill.path === path) {{
          parts[lastFill.index] = "<path d=\\"" + path + "\\"" + lastFill.color + attributes + "/>";
          lastFill = null;
          return;
        }}
        parts.push("<path d=\\"" + path + "\\" fill=\\"none\\"" + attributes + "/>");
      }},
      fillRect: (x, y, width, height) => {{
        context.beginPath();
        context.rect(x, y, width, height);
        context.fill();
      }},
      fillText: (value, x, y) => {{
        const color = paint("fill", context.fillStyle);
        if (!color || !value) return;
        // Cytoscape.js は、フォントを「形 太さ 大きさ 名前」の並びで指定する。
        const [, style, weight, size, family] = /^(\\S+) (\\S+) ([\\d.]+)px (.+)$/.exec(context.font);
        const anchor = {{ center: "middle", right: "end", end: "end" }}[context.textAlign];
        const isTranslated = matrix[0] === 1 && matrix[1] === 0 && matrix[2] === 0 && matrix[3] === 1;
        const baseline = y + baselineOffset();
        const place = isTranslated
          ? " x=\\"" + number(x + matrix[4]) + "\\" y=\\"" + number(baseline + matrix[5]) + "\\""
          : " x=\\"" + number(x) + "\\" y=\\"" + number(baseline) + "\\" transform=\\"matrix(" + matrix.join(" ") + ")\\"";
        // 折り返した行の末尾には空白が残り、canvas はその幅を含めて文字を中央に置く。SVG でも空白を残す。
        const keepsSpaces = /^\\s|\\s$|\\s\\s/.test(value);
        parts.push("<text" + place + (keepsSpaces ? " xml:space=\\"preserve\\"" : "") + (anchor ? " text-anchor=\\"" + anchor + "\\"" : "") +
          (style !== "normal" ? " font-style=\\"" + style + "\\"" : "") + (weight !== "normal" ? " font-weight=\\"" + weight + "\\"" : "") +
          " font-size=\\"" + size + "\\" font-family=\\"" + escapeXml(family) + "\\"" + color + ">" + escapeXml(value) + "</text>");
      }}
    }};
    return {{ context: context, toString: () => parts.join("\\n") }};
  }}

  // SVG に描く要素を、描く順に並べて返す。表示範囲だけを保存する場合は、範囲の外の要素を除く。
  function overviewSvgElements(scope) {{
    if (!overviewCy) return [];
    const width = overviewCy.width();
    const height = overviewCy.height();
    // getCachedZSortedEles は、Cytoscape.js の公開の API ではない。画面と PNG の描画と同じ順の並びを得るために使う。
    return Array.from(overviewCy.renderer().getCachedZSortedEles()).filter((element) => {{
      // dep-pull-edge は、配置の計算だけに使う見えない線である。
      if (!element.visible() || element.hasClass("dep-pull-edge")) return false;
      if (scope === "full") return true;
      const box = element.renderedBoundingBox();
      return box.x2 >= 0 && box.y2 >= 0 && box.x1 <= width && box.y1 <= height;
    }});
  }}

  // 画面と PNG を描く Cytoscape.js の処理に、canvas の代わりに SVG の描画先を渡して、同じ見た目の SVG を作る。
  // renderer() の drawElements と path2dEnabled は、公開の API ではない。同梱の Cytoscape.js を更新したときは、
  // bin_test/ の画面との一致のテストで確かめる。
  function buildOverviewSvg(scope) {{
    if (!overviewCy) return "";
    finishOverviewPositionAnimation();
    const renderer = overviewCy.renderer();
    // boundingBox は、動かした後の線と文字の位置も計算する。表示範囲だけを保存する場合も、描く前に呼び出す。
    const box = overviewCy.elements().boundingBox();
    // 要素がないマップには全体の範囲がないため、表示範囲と同じ大きさにする。
    const isFull = scope === "full" && overviewCy.elements().length > 0;
    const zoom = isFull ? 1 : overviewCy.zoom();
    const origin = isFull ? {{ x: -box.x1, y: -box.y1 }} : overviewCy.pan();
    const width = Math.max(1, Math.ceil(isFull ? box.w : overviewCy.width()));
    const height = Math.max(1, Math.ceil(isFull ? box.h : overviewCy.height()));
    const svg = createSvgContext();
    // Path2D に描いた形は、後から読み出せない。SVG を作る間だけ Path2D を使わせず、形を描く操作を描画先へ直接渡させる。
    const usesPath2d = renderer.path2dEnabled();
    renderer.path2dEnabled(false);
    try {{
      renderer.drawElements(svg.context, overviewSvgElements(scope));
    }} finally {{
      renderer.path2dEnabled(usesPath2d);
    }}
    // stroke-miterlimit は、線の角を伸ばす長さの上限。SVG の既定値は 4 のため、canvas の既定値の 10 を指定する。
    return "<?xml version=\\"1.0\\" encoding=\\"UTF-8\\"?>\\n" +
      "<svg xmlns=\\"http://www.w3.org/2000/svg\\" width=\\"" + width + "\\" height=\\"" + height + "\\" viewBox=\\"0 0 " + width + " " + height + "\\" role=\\"img\\">\\n" +
      "<title>" + escapeXml("依存関係マップ") + "</title>\\n" +
      "<rect width=\\"" + width + "\\" height=\\"" + height + "\\" fill=\\"" + escapeXml(graphColors().background) + "\\"/>\\n" +
      "<g transform=\\"matrix(" + [zoom, 0, 0, zoom, origin.x, origin.y].join(" ") + ")\\" stroke-miterlimit=\\"10\\">\\n" +
      svg.toString() + "\\n</g>\\n</svg>\\n";
  }}

  function downloadOverviewSvg(scope) {{
    if (!overviewCy) return;
    const safeCategory = safeFileNamePart(reportCategory);
    const suffix = scope === "full" ? "full" : "viewport";
    const svg = buildOverviewSvg(scope);
    if (!svg) return;
    downloadTextFile("dependency-map-" + safeCategory + "-" + suffix + ".svg", svg, "image/svg+xml;charset=utf-8");
  }}

  function downloadOverviewPng(scope) {{
    if (!overviewCy) return;
    finishOverviewPositionAnimation();
    const safeCategory = safeFileNamePart(reportCategory);
    const suffix = scope === "full" ? "full" : "viewport";
    const colors = graphColors();
    const png = overviewCy.png({{
      full: scope === "full",
      bg: colors.background,
      output: "base64uri"
    }});
    if (!png) return;
    const tmp = document.createElement("a");
    tmp.href = png;
    tmp.setAttribute("download", "dependency-map-" + safeCategory + "-" + suffix + ".png");
    document.body.appendChild(tmp);
    tmp.click();
    document.body.removeChild(tmp);
  }}

  // 全体マップに反映する選択。要素、箱、線のどれか 1 つだけが値を持つ。
  function overviewSelectionContext(selection) {{
    return selection || {{ selectedId: selectedId, selectedBoxId: selectedBoxId(), selectedEdgeKey: selectedEdgeKey }};
  }}

  function overviewEmptySelection() {{
    return {{ selectedId: "", selectedBoxId: "", selectedEdgeKey: "" }};
  }}

  // 選択と関係がある箱と、箱の間の線を求める。関係がないものは、薄い色で表示する。
  function overviewSelectionState(selection) {{
    const context = overviewSelectionContext(selection);
    const model = overviewBoxModel();
    const activeBoxes = new Set();
    const activeBoxEdges = new Set();
    const emphasisBoxEdges = new Set();
    const hasSelection = Boolean(context.selectedId || context.selectedBoxId || context.selectedEdgeKey);
    if (context.selectedId) {{
      for (const id of visibleElementIdsForOverview(context)) activeBoxes.add(boxIdOf(byId.get(id)));
    }} else if (context.selectedEdgeKey) {{
      for (const boxId of context.selectedEdgeKey.split("\\n")) activeBoxes.add(boxId);
      for (const edge of model.edges) {{
        if (edge.key === context.selectedEdgeKey) activeBoxEdges.add(edge.id);
      }}
    }} else if (context.selectedBoxId) {{
      activeBoxes.add(context.selectedBoxId);
      for (const edge of model.edges) {{
        if (edge.from !== context.selectedBoxId && edge.to !== context.selectedBoxId) continue;
        activeBoxes.add(edge.from);
        activeBoxes.add(edge.to);
        emphasisBoxEdges.add(edge.id);
      }}
      for (const edge of model.edges) {{
        if (activeBoxes.has(edge.from) && activeBoxes.has(edge.to)) activeBoxEdges.add(edge.id);
      }}
      for (const edge of model.parentEdges) {{
        if (edge.from !== context.selectedBoxId && edge.to !== context.selectedBoxId) continue;
        activeBoxes.add(edge.from);
        activeBoxes.add(edge.to);
        activeBoxEdges.add(edge.id);
      }}
    }}
    return {{ activeBoxes, activeBoxEdges, emphasisBoxEdges, hasSelection }};
  }}

  // マップに表示する箱の id。選択中の要素と箱は、表示条件に合わなくても表示する。
  function overviewBoxIds(selection) {{
    const model = overviewBoxModel();
    const boxIds = model.boxIds.slice();
    const selected = [selection.selectedBoxId].concat(selection.selectedEdgeKey ? selection.selectedEdgeKey.split("\\n") : []);
    if (selection.selectedId) selected.push(boxIdOf(byId.get(selection.selectedId)));
    for (const boxId of selected) {{
      if (boxId && !boxIds.includes(boxId)) boxIds.push(boxId);
    }}
    return boxIds.filter((boxId) => !hiddenOverviewBoxes.has(boxId));
  }}

  function overviewBoxItem(boxId, selection, state) {{
    const members = overviewBoxModel().members.get(boxId) || [];
    const classes = ["dep-box-node"];
    const colorClass = graphBoxClassFor(boxId);
    if (colorClass) classes.push(colorClass);
    if (boxId === selection.selectedBoxId) classes.push("dep-selected-box");
    if (state.hasSelection && !state.activeBoxes.has(boxId)) classes.push("dep-box-node-muted");
    const item = {{
      data: {{
        id: boxId,
        label: isGroupBox(boxId) ? groupById.get(boxId).title : shortPath(boxId),
        weight: Math.max(1, members.length)
      }},
      classes: classes.join(" ")
    }};
    const restorePosition = overviewRestorePositions.get(boxId);
    if (restorePosition) item.position = {{ x: restorePosition.x, y: restorePosition.y }};
    return item;
  }}

  function overviewElementItem(element, index, count, selection) {{
    const classes = ["dep-element-node", "dep-kind-" + element.kind, "dep-scope-" + element.scope, graphColorClassFor(element)];
    if (element.id === selection.selectedId) classes.push("dep-selected-element");
    return {{
      data: {{
        id: element.id,
        label: element.isMacroRelay ? "⇢ " + element.name : element.name,
        parent: boxIdOf(element),
        weight: graphElementWeight(element)
      }},
      position: overviewElementPosition(element, index, count, selection),
      classes: classes.join(" ")
    }};
  }}

  // 選択に応じてマップに表示する箱、線、要素を、1 つずつ作る。
  function* overviewItems(selection) {{
    const context = overviewSelectionContext(selection);
    const model = overviewBoxModel();
    const state = overviewSelectionState(context);
    const boxIds = overviewBoxIds(context);
    const boxIdSet = new Set(boxIds);
    for (const boxId of boxIds) yield overviewBoxItem(boxId, context, state);
    for (const edge of model.edges) {{
      if (!boxIdSet.has(edge.from) || !boxIdSet.has(edge.to)) continue;
      const classes = [edge.classes];
      if (edge.key === context.selectedEdgeKey) classes.push("dep-selected-edge");
      if (state.emphasisBoxEdges.has(edge.id)) classes.push("dep-emphasis-edge");
      if (state.hasSelection && !state.activeBoxEdges.has(edge.id)) classes.push("dep-base-edge-muted");
      yield {{ data: edge.data, classes: classes.join(" ") }};
    }}
    for (const edge of model.parentEdges) {{
      if (!boxIdSet.has(edge.from) || !boxIdSet.has(edge.to)) continue;
      const isMuted = state.hasSelection && !state.activeBoxEdges.has(edge.id);
      yield {{
        data: {{ id: edge.id, source: edge.from, target: edge.to, kind: "group-parent" }},
        classes: "dep-group-parent-edge" + (isMuted ? " dep-base-edge-muted" : "")
      }};
    }}
    const visibleElements = Array.from(visibleElementIdsForOverview(context))
      .map((id) => byId.get(id))
      .filter((element) => boxIdSet.has(boxIdOf(element)))
      .sort((a, b) => {{
        if (a.id === context.selectedId) return -1;
        if (b.id === context.selectedId) return 1;
        return compareBaseOrder(a, b);
      }});
    for (let index = 0; index < visibleElements.length; index++) {{
      yield overviewElementItem(visibleElements[index], index, visibleElements.length, context);
    }}
    if (context.selectedId) {{
      const includedIds = new Set(visibleElements.map((element) => element.id));
      const routeEdgeIds = relatedElementIdsForSelection(context.selectedId).routeEdgeIds;
      const selectedCycleIds = new Set(cycleElementIds(byId.get(context.selectedId)));
      for (const edge of overviewIncludedElementEdges(includedIds, context.selectedId)) {{
        yield {{
          data: {{ id: edge.from + "->" + edge.to, source: edge.from, target: edge.to }},
          classes: overviewElementEdgeClasses(edge, selectedCycleIds, routeEdgeIds)
        }};
      }}
      return;
    }}
    // 箱を選択したときは要素の間の線を表示しないため、見えない線で要素を 1 か所に集める。
    for (let index = 1; index < visibleElements.length; index++) {{
      yield {{
        data: {{ id: "pull-" + visibleElements[index].id, source: visibleElements[0].id, target: visibleElements[index].id }},
        classes: "dep-pull-edge"
      }};
    }}
  }}

  function buildOverviewElements(selection) {{
    return Array.from(overviewItems(selection));
  }}

  // 1 フレームあたりの時間予算の中で少しずつ作る。最初の表示で画面を固めないためである。
  async function buildOverviewElementsAsync(token, selection) {{
    const items = [];
    const iterator = overviewItems(selection);
    while (true) {{
      const frameStart = performance.now();
      while (performance.now() - frameStart < OVERVIEW_CHUNK_FRAME_BUDGET_MS) {{
        const next = iterator.next();
        if (next.done) return items;
        items.push(next.value);
      }}
      await nextOverviewFrame();
      if (!isLatestOverviewSync(token)) return null;
    }}
  }}

  // 選択中の要素から線をたどり、マップに表示する要素の id と、たどった線の id を集める。
  // depth は、0 が非表示、1 が 1 つ先、Infinity がすべて。direction は "user" (使用元) か
  // "dependency" (使用先)。たどった線の id は、要素の間の線の id と同じ "使う側->使われる側" の形で、
  // 選択から続く経路だけを強調するために使う。
  function collectOverviewRelatedIds(startId, depth, direction, ids, routeEdgeIds) {{
    const visited = new Set([startId]);
    let frontier = depth > 0 ? [startId] : [];
    for (let step = 0; step < depth && frontier.length > 0; step++) {{
      const next = [];
      for (const current of frontier) {{
        for (const edge of shownEdgesOf(current, direction, startId)) {{
          const neighbor = direction === "user" ? edge.from : edge.to;
          routeEdgeIds.add(edge.from + "->" + edge.to);
          if (visited.has(neighbor)) continue;
          visited.add(neighbor);
          ids.add(neighbor);
          next.push(neighbor);
        }}
      }}
      frontier = next;
    }}
  }}

  // relatedElementIdsForSelection は 1 回の sync 内で複数箇所から呼ばれるため、直近の結果を
  // メモ化する。結果は、選択、深さの設定、表示条件だけで決まる。
  // 返す Set は読み取り専用として扱うこと (呼び出し側で変更しない)。
  let overviewRelatedSelectionCache = {{ key: null, value: null }};

  // 選択中の要素とともに表示する要素の id と、強調する線の id を求める。同じ循環に含まれる要素は、
  // 深さの設定によらず常に表示する (循環の中の線は overviewElementEdgeClasses で別に強調する)。
  function relatedElementIdsForSelection(selectedId) {{
    const cacheKey = [selectedId, overviewUserDepth, overviewDependencyDepth, viewSignature()].join("|");
    if (overviewRelatedSelectionCache.key === cacheKey) return overviewRelatedSelectionCache.value;
    const ids = new Set([selectedId]);
    const routeEdgeIds = new Set();
    for (const id of cycleElementIds(byId.get(selectedId))) {{
      if (view.ids.has(id)) ids.add(id);
    }}
    collectOverviewRelatedIds(selectedId, overviewUserDepth, "user", ids, routeEdgeIds);
    collectOverviewRelatedIds(selectedId, overviewDependencyDepth, "dependency", ids, routeEdgeIds);
    const value = {{ ids: ids, routeEdgeIds: routeEdgeIds }};
    overviewRelatedSelectionCache = {{ key: cacheKey, value: value }};
    return value;
  }}

  function visibleElementIdsForOverview(selection) {{
    if (selection.selectedId) return relatedElementIdsForSelection(selection.selectedId).ids;
    const members = selection.selectedBoxId ? overviewBoxModel().members.get(selection.selectedBoxId) : null;
    return new Set((members || []).map((element) => element.id));
  }}

  // 表示する要素 (includedIds) の間を結ぶ線を、使う側からたどって集める。
  function overviewIncludedElementEdges(includedIds, anchorId) {{
    const result = [];
    for (const id of includedIds) {{
      for (const edge of shownEdgesOf(id, "dependency", anchorId)) {{
        if (includedIds.has(edge.to)) result.push(edge);
      }}
    }}
    return result;
  }}

  // 強調するのは、選択から続く経路の線と、選択中の要素と同じ循環の中の線だけとする。
  // 表示はされていても経路に含まれない線は、通常の色のままにする。
  function overviewElementEdgeClasses(edge, selectedCycleIds, routeEdgeIds) {{
    const isEmphasized = routeEdgeIds.has(edge.from + "->" + edge.to) || (selectedCycleIds.has(edge.from) && selectedCycleIds.has(edge.to));
    return "dep-relation-" + edge.relation + " " + edgeArrowClass(edgeArrowOf(edge)) + (isEmphasized ? " dep-route-edge" : "");
  }}

  function overviewElementPosition(element, index, count, selection) {{
    if (!overviewCy) return {{ x: 0, y: 0 }};
    const parent = overviewCy.getElementById(boxIdOf(element));
    const center = parent && parent.length > 0 ? parent.position() : {{ x: 0, y: 0 }};
    if (element.id === selection.selectedId) return {{ x: center.x, y: center.y }};
    const ringIndex = selection.selectedId ? Math.max(0, index - 1) : index;
    const ringCount = selection.selectedId ? Math.max(1, count - 1) : Math.max(1, count);
    const radius = 56 + Math.min(72, ringCount * 4);
    const angle = -Math.PI / 2 + (Math.PI * 2 * ringIndex) / ringCount;
    return {{
      x: center.x + Math.cos(angle) * radius,
      y: center.y + Math.sin(angle) * radius
    }};
  }}

  function overviewBoxEdgeLength(edge, maxLength, minLength) {{
    if (edge.hasClass("dep-pull-edge")) return 48;
    const weight = Math.max(1, Number(edge.data("layoutWeight") || 1));
    const normalized = Math.min(1, Math.log2(weight) / 4);
    return (maxLength - (maxLength - minLength) * normalized) * Number(edge.data("lengthScale") || 1);
  }}

  // 進行中のレイアウト (cola / cose) を実際に停止する。layout.stop() は
  // adaptor.stop() を呼ぶが layoutstop の発火は非同期になり得るため、ロックの解除は
  // ここで即座に行い、停止由来の遅延 layoutstop は finishLayout 側の isCurrentLayout()
  // ガードで無害化する。これを呼ばないと、新しい選択で別レイアウトを起動しても旧 cola が
  // maxSimulationTime まで走り続け、同一 overviewCy 上で位置を奪い合って全体が暴れる。
  function stopOverviewActiveLayout() {{
    if (!overviewActiveLayout) return;
    const active = overviewActiveLayout;
    overviewActiveLayout = null;
    // 中止するレイアウトの移動対象は seed のまま取り残されるため、再レイアウト保留として記録する。
    // 次の sync で現存するものを movingNodeIds へ再投入し Phase B をやり直す。
    if (active.movingNodeIds) {{
      for (const id of active.movingNodeIds) overviewPendingRelayoutNodeIds.add(id);
    }}
    if (active.lockedNodes) {{
      try {{ active.lockedNodes.unlock(); }} catch (err) {{ /* 解除済みは無視 */ }}
    }}
    // layout.stop() は layoutstop を同期発火させることがある。その場合、割り込み元 (選択変更)
    // の sync がトークンを更新する前に finishLayout が走るため、isCurrentLayout() だけでは
    // 中止と自然完了を区別できず、「自然完了」と誤認して上で登録した再レイアウト保留を消し、
    // 未収束の seed 座標を最終位置として確定してしまう。中止をハンドル自体へ記録し、
    // finishLayout 側で完了処理を抑止する。
    active.aborted = true;
    if (active.layout && typeof active.layout.stop === "function") {{
      try {{ active.layout.stop(); }} catch (err) {{ /* 停止済みは無視 */ }}
    }}
  }}

  // 要素の間隔 [px]。
  const OVERVIEW_GRID_GAP = 22;
  // 要素を展開していない箱の大きさの最大 [px]。
  const OVERVIEW_MAX_COLLAPSED_BOX_SIZE = 86;
  // 要素を展開していない箱 1 個の、間隔を含む平均の面積 [px]。
  const OVERVIEW_COLLAPSED_BOX_AREA = 88 * 88;
  // 箱の配置を計算し始めるときの広さの、箱の面積の合計に対する比。
  const OVERVIEW_BOX_SPREAD_MARGIN = 2.5;
  // 並べ直した箱の間隔 [px]。
  const OVERVIEW_PACKED_BOX_GAP = 28;
  // 並べ直した箱の名前の文字の大きさ [px] の範囲。全体を画面に収めたときに
  // OVERVIEW_PACKED_LABEL_SCREEN_SIZE [px] 以上で見える、最も小さい値を選ぶ。
  const OVERVIEW_PACKED_LABEL_MIN_SIZE = 12;
  const OVERVIEW_PACKED_LABEL_MAX_SIZE = 96;
  const OVERVIEW_PACKED_LABEL_SCREEN_SIZE = 9;
  // 箱の名前の文字の大きさに対する、行の高さの比。
  const OVERVIEW_PACKED_LABEL_LINE_HEIGHT = 1.3;
  // 並べ直した箱を収める範囲の、マップの端からの余白 [px]。上は、マップに重ねたボタンの列を避ける。
  const OVERVIEW_PACKED_VIEW_MARGIN = {{ x: 30, y: 50 }};

  // 箱の中の要素を、箱の中心のまわりに格子状に並べたときの、列の数と 1 マスの大きさ。
  function overviewGridCells(children) {{
    let width = 0;
    let height = 0;
    children.forEach((child) => {{
      width = Math.max(width, child.outerWidth());
      height = Math.max(height, child.outerHeight());
    }});
    return {{ columns: Math.ceil(Math.sqrt(children.length)), width: width + OVERVIEW_GRID_GAP, height: height + OVERVIEW_GRID_GAP }};
  }}

  function arrangeOverviewElementsInGrids() {{
    overviewCy.batch(() => {{
      overviewCy.nodes(":parent").forEach((box) => {{
        const children = box.children();
        const cells = overviewGridCells(children);
        const rowCount = Math.ceil(children.length / cells.columns);
        const center = {{ x: box.position("x"), y: box.position("y") }};
        children.forEach((child, index) => {{
          child.position({{
            x: center.x + (index % cells.columns - (cells.columns - 1) / 2) * cells.width,
            y: center.y + (Math.floor(index / cells.columns) - (rowCount - 1) / 2) * cells.height
          }});
        }});
      }});
    }});
  }}

  // 長方形を高い順に左から並べ、行の幅を超えたら次の行へ送る。行の幅は、全体を viewSize に収めた
  // ときに最も大きく見える値を選ぶ。その結果、全体の縦横の比は viewSize に近くなる。
  // boxes は {{ id, width, height }} の配列。positions は、全体の左上を原点とする長方形の左上の位置。
  function packOverviewRectangles(boxes, viewSize) {{
    const sorted = boxes.slice().sort((a, b) => b.height - a.height);
    const area = boxes.reduce((sum, box) => sum + box.width * box.height, 0);
    const widest = boxes.reduce((width, box) => Math.max(width, box.width), 0);
    const idealWidth = Math.sqrt(area * viewSize.width / viewSize.height);
    let best = null;
    for (let factor = 0.7; factor < 2; factor += 0.02) {{
      const rowWidth = Math.max(widest, idealWidth * factor);
      const positions = new Map();
      let width = 0;
      let x = 0;
      let y = 0;
      let rowHeight = 0;
      for (const box of sorted) {{
        if (x > 0 && x + box.width > rowWidth) {{
          x = 0;
          y += rowHeight;
          rowHeight = 0;
        }}
        positions.set(box.id, {{ x: x, y: y }});
        x += box.width;
        width = Math.max(width, x);
        rowHeight = Math.max(rowHeight, box.height);
      }}
      const height = y + rowHeight;
      const zoom = Math.min(viewSize.width / width, viewSize.height / height);
      if (!best || zoom > best.zoom) best = {{ positions, width, height, zoom }};
    }}
    return best;
  }}

  // 表示中の箱を、名前も含めて重ならないように、center を中心として並べる。箱の中の要素は、
  // 先に格子状に並べておくこと。
  function packOverviewBoxes(center) {{
    const boxes = overviewCy.nodes(".dep-box-node");
    if (boxes.length === 0) return;
    const context = document.createElement("canvas").getContext("2d");
    context.font = "100px " + boxes[0].style("font-family");
    const items = boxes.map((box) => {{
      // 要素を入れた箱の名前は、箱の上に 1 行で表示する。そのほかの箱の名前は、箱に重ねて表示する。
      const isExpanded = box.isParent();
      const bounds = box.boundingBox({{ includeLabels: !isExpanded, includeOverlays: false }});
      return {{ box, bounds, labelWidth: isExpanded ? context.measureText(box.data("label")).width / 100 : 0 }};
    }});
    const labelHeight = (item, labelSize) => (item.labelWidth > 0 ? labelSize * OVERVIEW_PACKED_LABEL_LINE_HEIGHT : 0);
    const viewSize = {{
      width: Math.max(1, overviewCy.width() - OVERVIEW_PACKED_VIEW_MARGIN.x * 2),
      height: Math.max(1, overviewCy.height() - OVERVIEW_PACKED_VIEW_MARGIN.y * 2)
    }};
    let best = null;
    for (let labelSize = OVERVIEW_PACKED_LABEL_MIN_SIZE; labelSize <= OVERVIEW_PACKED_LABEL_MAX_SIZE; labelSize += 4) {{
      const packed = packOverviewRectangles(items.map((item) => ({{
        id: item.box.id(),
        width: Math.max(item.bounds.w, item.labelWidth * labelSize) + OVERVIEW_PACKED_BOX_GAP,
        height: item.bounds.h + labelHeight(item, labelSize) + OVERVIEW_PACKED_BOX_GAP
      }})), viewSize);
      const screenSize = labelSize * packed.zoom;
      if (!best || screenSize > best.screenSize) best = {{ packed, labelSize, screenSize }};
      if (screenSize >= OVERVIEW_PACKED_LABEL_SCREEN_SIZE) break;
    }}
    const left = center.x - best.packed.width / 2 + OVERVIEW_PACKED_BOX_GAP / 2;
    const top = center.y - best.packed.height / 2 + OVERVIEW_PACKED_BOX_GAP / 2;
    overviewCy.batch(() => {{
      for (const item of items) {{
        const position = best.packed.positions.get(item.box.id());
        const width = Math.max(item.bounds.w, item.labelWidth * best.labelSize);
        const dx = left + position.x + (width - item.bounds.w) / 2 - item.bounds.x1;
        const dy = top + position.y + labelHeight(item, best.labelSize) - item.bounds.y1;
        const moved = item.box.isParent() ? item.box.children() : item.box;
        moved.positions((node) => ({{ x: node.position("x") + dx, y: node.position("y") + dy }}));
      }}
    }});
    setOverviewPackedLabelStyle(best.labelSize);
  }}

  // 並べ直した箱の名前を大きくし、多くの線が重なっても読めるように、名前と箱を線より手前に描く。
  // labelSize が 0 のときは、通常の見た目に戻す。
  function setOverviewPackedLabelStyle(labelSize) {{
    const style = {{
      "font-size": labelSize,
      "text-wrap": "none",
      "text-background-color": graphColors().background,
      "text-background-opacity": 0.8,
      "z-compound-depth": "top",
      "z-index": 4
    }};
    overviewCy.batch(() => {{
      overviewCy.nodes(".dep-box-node").forEach((box) => {{
        box.removeStyle(Object.keys(style).join(" "));
        if (labelSize > 0 && box.isParent()) box.style(style);
      }});
    }});
    overviewPackedLabelSize = labelSize;
  }}

  // 位置を覚えていなければ、いまの箱の位置を覚える。動いている途中の箱は、移動先の位置を覚える。
  function rememberOverviewBoxHomePositions(interruptedTargets) {{
    if (overviewBoxHomePositions) return;
    overviewBoxHomePositions = new Map();
    overviewCy.nodes(".dep-box-node").forEach((box) => {{
      const target = interruptedTargets && !overviewUserMovedNodePositions.has(box.id()) ? interruptedTargets.get(box.id()) : null;
      const position = target || box.position();
      overviewBoxHomePositions.set(box.id(), {{ x: position.x, y: position.y }});
    }});
  }}

  function forgetOverviewBoxHomePositions() {{
    overviewBoxHomePositions = null;
    overviewBoxesPacked = false;
    overviewPackedLabelSize = 0;
  }}

  // 位置を計算し終わった状態から呼ぶ。targetPositions の位置へ、すぐに、または動かしながら移す。
  function moveOverviewNodes(startPositions, targetPositions, opts) {{
    // 並べ直した状態で箱を動かした記録が残っていると、その箱だけが移動先へ動かない。
    overviewUserMovedNodePositions.clear();
    if (opts.instant) {{
      restoreOverviewNodePositions(targetPositions);
      if (opts.fit) fitOverviewGraph();
      if (opts.onComplete) opts.onComplete();
      return;
    }}
    restoreOverviewNodePositions(startPositions);
    animateOverviewPositions(startPositions, targetPositions, {{ fit: opts.fit, onComplete: opts.onComplete }});
  }}

  // 要素を箱ごとに格子状に並べ、箱を重ならないように並べ直す。並べ直す前の箱の位置を覚える。
  function packOverviewLayout(opts) {{
    rememberOverviewBoxHomePositions(null);
    overviewBoxesPacked = false;
    const startPositions = overviewNodePositions();
    arrangeOverviewElementsInGrids();
    const home = Array.from(overviewBoxHomePositions.values());
    const middle = (values) => (Math.min(...values) + Math.max(...values)) / 2;
    packOverviewBoxes({{ x: middle(home.map((position) => position.x)), y: middle(home.map((position) => position.y)) }});
    moveOverviewNodes(startPositions, overviewNodePositions(), Object.assign({{}}, opts, {{
      onComplete: () => {{
        overviewBoxesPacked = true;
        overviewPendingRelayoutNodeIds.clear();
        if (opts.onComplete) opts.onComplete();
      }}
    }}));
  }}

  // 箱を、並べ直す前の位置へ戻す。中の要素は、箱と一緒に動かす。
  function returnOverviewBoxesHome(opts) {{
    const startPositions = overviewNodePositions();
    const targetPositions = new Map(startPositions);
    overviewCy.nodes(".dep-box-node").forEach((box) => {{
      const start = startPositions.get(box.id());
      const home = overviewBoxHomePositions.get(box.id()) || start;
      box.union(box.children()).forEach((node) => {{
        const position = startPositions.get(node.id());
        targetPositions.set(node.id(), {{ x: position.x + home.x - start.x, y: position.y + home.y - start.y }});
      }});
    }});
    moveOverviewNodes(startPositions, targetPositions, Object.assign({{}}, opts, {{
      onComplete: () => {{
        forgetOverviewBoxHomePositions();
        if (opts.onComplete) opts.onComplete();
      }}
    }}));
  }}

  // 箱の配置だけを計算するための、箱と箱の間の線の複製を作る。cola は、要素を展開した箱につながる
  // 線を配置に使わないため、そのまま計算すると、展開した箱がほかの箱から離れてしまう。
  function overviewBoxGraph() {{
    const items = [];
    const boxes = overviewCy.nodes(".dep-box-node");
    let boxArea = 0;
    boxes.forEach((box) => {{
      items.push({{
        data: {{ id: box.id(), width: box.outerWidth(), height: box.outerHeight() }},
        position: {{ x: box.position("x"), y: box.position("y") }}
      }});
      boxArea += (box.outerWidth() + 28) * (box.outerHeight() + 28);
    }});
    // 大きい箱が重なった位置から計算を始めると、cola が重なりを縦方向にだけ広げるため、縦に長い配置になる。
    // 箱の面積の合計が収まる広さまで、中心から均等に広げてから始める。
    const extent = boxes.boundingBox({{ includeLabels: false }});
    const spread = Math.max(1, Math.sqrt(boxArea * OVERVIEW_BOX_SPREAD_MARGIN / Math.max(1, extent.w * extent.h)));
    for (const item of items) {{
      item.position.x = extent.x1 + extent.w / 2 + (item.position.x - extent.x1 - extent.w / 2) * spread;
      item.position.y = extent.y1 + extent.h / 2 + (item.position.y - extent.y1 - extent.h / 2) * spread;
    }}
    // 線の長さも、要素を展開した箱の分だけ広くなる面積に合わせて伸ばす。元の長さのままでは、
    // 線の多い箱のまわりに大きい箱が集まり、重なりを避けるために縦に長い配置になる。
    const lengthScale = Math.max(1, Math.sqrt(boxArea / Math.max(1, boxes.length * OVERVIEW_COLLAPSED_BOX_AREA)));
    overviewCy.edges().forEach((edge) => {{
      if (!edge.source().hasClass("dep-box-node") || edge.data("isExtra")) return;
      items.push({{
        data: {{ id: edge.id(), source: edge.source().id(), target: edge.target().id(), layoutWeight: edge.data("layoutWeight") || 1, lengthScale: lengthScale }}
      }});
    }});
    return cytoscape({{
      headless: true,
      styleEnabled: true,
      elements: items,
      style: [{{ selector: "node", style: {{ "width": "data(width)", "height": "data(height)", "shape": "rectangle" }} }}]
    }});
  }}

  // 複製で計算した箱の位置をマップへ移す。箱の中の要素は、innerPositions での箱との位置関係を保つ。
  function applyOverviewBoxGraph(boxGraph, innerPositions) {{
    overviewCy.batch(() => {{
      boxGraph.nodes().forEach((node) => {{
        const box = overviewCy.getElementById(node.id());
        if (!box.length) return;
        const target = node.position();
        const inner = innerPositions.get(node.id());
        if (!box.isParent()) {{
          box.position({{ x: target.x, y: target.y }});
          return;
        }}
        box.children().forEach((child) => {{
          const position = innerPositions.get(child.id());
          child.position({{ x: position.x + target.x - inner.x, y: position.y + target.y - inner.y }});
        }});
      }});
    }});
  }}

  function runOverviewLayout(opts) {{
    if (!overviewCy) return;
    stopOverviewActiveLayout();
    const fit = Boolean(opts && opts.fit);
    const manual = Boolean(opts && opts.manual);
    const deferPositions = Boolean(opts && opts.deferPositions);
    const animatePositions = !(opts && opts.animatePositions === false);
    const instantPositions = Boolean(opts && opts.instantPositions);
    const fullConvergence = Boolean(opts && opts.fullConvergence);
    const unlockAllDuringLayout = Boolean(opts && opts.unlockAllDuringLayout);
    const scopeToVisibleChildren = Boolean(opts && opts.scopeToVisibleChildren);
    const movingNodeIds = opts && opts.movingNodeIds ? opts.movingNodeIds : null;
    const anchorCenters = opts && opts.anchorCenters ? opts.anchorCenters : new Map();
    const immediate = Boolean(opts && opts.immediate) || !overviewLayoutInitialized;
    const layoutPasses = Math.max(1, Number((opts && opts.layoutPasses) || 1));
    const onComplete = opts && typeof opts.onComplete === "function" ? opts.onComplete : null;
    const layoutToken = opts && opts.layoutToken ? opts.layoutToken : ++overviewLayoutToken;
    const syncToken = opts && opts.syncToken ? opts.syncToken : null;
    const startPositions = overviewNodePositions();
    const lockedNodes = (!unlockAllDuringLayout && movingNodeIds) ? overviewCy.nodes().filter((node) => !movingNodeIds.has(node.id())) : overviewCy.collection();
    // 要素を表示しているときは、まず箱の中の要素の配置だけを計算する。対象を、その計算に効く
    // 部分グラフ (要素を持つ箱、その要素、要素の間の線) に限り、時間を表示中の要素の数に比例させる。
    // cytoscape-cola は渡した eles のノード/エッジだけを計算対象にする。
    // scopeToVisibleChildren (Phase B) では、箱の位置を変えないため、これだけで終わる。
    // そうでない場合 (全体の配置) は、続けて layoutBoxes で箱の配置を計算する。
    // 2 つの箱の間の線を 2 本に分けた場合は、1 本だけを使う。
    let layoutTarget = overviewCy.elements().not(overviewCy.edges((edge) => edge.data("isExtra")));
    const elementCount = overviewCy.nodes(".dep-element-node").length;
    if (elementCount > OVERVIEW_GRID_ELEMENT_COUNT) {{
      overviewLayoutInitialized = true;
      stopOverviewPositionAnimation();
      packOverviewLayout({{ instant: immediate || instantPositions, fit, onComplete }});
      return;
    }}
    if (elementCount > 0) {{
      const layoutParents = overviewCy.nodes(":parent");
      const layoutChildren = layoutParents.children();
      if (layoutChildren.length > 0) {{
        // 要素の配置に効くのは、要素の間の線と dep-pull-edge だけである。
        // 箱の間の線は、端が箱のノードで要素の配置に影響しないため除外する。
        const layoutEdges = overviewCy.edges().filter(
          (edge) => layoutChildren.contains(edge.source()) && layoutChildren.contains(edge.target())
        );
        layoutTarget = layoutParents.union(layoutChildren).union(layoutEdges);
      }}
    }}
    overviewLayoutInitialized = true;
    stopOverviewPositionAnimation();
    const isCurrentLayout = () => (
      layoutToken === overviewLayoutToken && (!syncToken || isLatestOverviewSync(syncToken))
    );
    let startedLayout = null;
    let activeHandle = null;
    let layoutStartMs = 0;
    const finishLayout = async () => {{
      // layoutstop が発火した時点でこのレイアウトは終了。cola の純計算時間を記録する。
      if (layoutStartMs > 0) overviewLastLayoutDurationMs = performance.now() - layoutStartMs;
      // アクティブ ハンドルが自分自身を指しているなら解放する (別レイアウトに更新済みなら触らない)。
      if (overviewActiveLayout && overviewActiveLayout.layout === startedLayout) overviewActiveLayout = null;
      // stopOverviewActiveLayout で中止されたレイアウトは自然完了として扱わない。中止時の
      // layout.stop() が layoutstop を同期発火させると、割り込み元のトークン更新前に到達する
      // ため isCurrentLayout() が真のまま通過し、再レイアウト保留の削除と未収束座標の確定が
      // 誤って行われる (seed 表示中の要素の選択で再レイアウトが失火する実測要因)。
      if (activeHandle && activeHandle.aborted) {{
        lockedNodes.unlock();
        return;
      }}
      if (!isCurrentLayout()) {{
        lockedNodes.unlock();
        return;
      }}
      // このレイアウトは中止されず完了した。レイアウト対象を再レイアウト保留から外す
      // (中止時に stopOverviewActiveLayout が登録するのと対称。これで pending は「最後の
      // レイアウト試行が中止されたノード」だけを保持する)。
      if (movingNodeIds) {{
        for (const id of movingNodeIds) overviewPendingRelayoutNodeIds.delete(id);
      }}
      if (immediate && layoutPasses > 1) {{
        lockedNodes.unlock();
        const nextOpts = Object.assign({{}}, opts || {{}});
        nextOpts.layoutPasses = layoutPasses - 1;
        nextOpts.onComplete = onComplete;
        setTimeout(() => runOverviewLayout(nextOpts), 50);
        return;
      }}
      if (animatePositions || instantPositions) {{
        applyOverviewUserMovedPositions(startPositions, anchorCenters);
        applyOverviewAnchorCentersToCurrentPositions(anchorCenters);
        const targetPositions = overviewNodePositions();
        if (!isCurrentLayout()) {{
          lockedNodes.unlock();
          return;
        }}
        stabilizeOverviewCompoundCenters(targetPositions, anchorCenters);
        stabilizeOverviewLayoutCenter(startPositions, targetPositions, {{ fit, immediate, anchorCenters }});
        restoreOverviewNodePositions(startPositions);
        lockedNodes.unlock();
        if (immediate || instantPositions) {{
          restoreOverviewNodePositions(targetPositions);
          if (fit) fitOverviewGraph();
          if (onComplete) onComplete();
          return;
        }}
        animateOverviewPositions(startPositions, targetPositions, {{ fit, onComplete }});
        return;
      }}
      applyOverviewUserMovedPositions(startPositions, anchorCenters);
      if (!(await applyOverviewAnchorCentersToCurrentPositionsAsync(anchorCenters, syncToken))) {{
        lockedNodes.unlock();
        return;
      }}
      const targetPositions = await overviewNodePositionsAsync(syncToken);
      if (!targetPositions || !isCurrentLayout()) {{
        lockedNodes.unlock();
        return;
      }}
      stabilizeOverviewCompoundCenters(targetPositions, anchorCenters);
      stabilizeOverviewLayoutCenter(startPositions, targetPositions, {{ fit, immediate, anchorCenters }});
      lockedNodes.unlock();
      if (fit) fitOverviewGraph();
      if (onComplete) onComplete();
    }};
    // 実レイアウト (cola / cose) を起動する。target は、マップの要素の一部か、箱の配置だけを
    // 計算するための複製。テスト検証用に起動回数と投入ノード数を記録する (投入ノード数は
    // スコープ化の効果を測る指標)。
    const startLayout = (target, onStop) => {{
      overviewLayoutRunCount += 1;
      overviewLastLayoutNodeCount = target.nodes().length;
      const layout = target.layout(typeof cytoscapeCola === "function" ? {{
        name: "cola",
        animate: false,
        deferPositions: manual || immediate || deferPositions,
        // 箱 (compound) の grab をシミュレーションへ伝えない。webcola はグループの
        // dragstart で全 leaf (要素) を fixed にするため、計算中に箱を押下保持しただけで
        // 降下計算が「収束」と誤判定して早期終了し、中途半端な配置が正常完了として採用される
        // (control 784ms に対し押下ありで 153ms 終了を実測)。箱の位置の反映は finishLayout
        // 以降の anchor と live アンカーが担うため、cola 側での固定は不要。
        // see: https://github.com/tgdwyer/WebCola/blob/master/WebCola/src/layout.ts
        ignoreCompoundDrags: true,
        // 複製には画面の大きさがないため、マップの大きさを渡す。
        boundingBox: {{ x1: 0, y1: 0, w: overviewCy.width(), h: overviewCy.height() }},
        refresh: 1,
        maxSimulationTime: manual ? 450 : (fullConvergence ? 2000 : 900),
        fit: false,
        padding: 30,
        randomize: false,
        avoidOverlap: true,
        handleDisconnected: true,
        nodeSpacing: function (node) {{ return node.isParent() ? 22 : 14; }},
        centerGraph: fullConvergence,
        edgeLength: function (edge) {{ return overviewBoxEdgeLength(edge, 140, 128); }},
        convergenceThreshold: manual ? 0.12 : (fullConvergence ? 0.01 : 0.08),
        unconstrIter: fullConvergence ? undefined : (manual ? 4 : 8),
        userConstIter: fullConvergence ? undefined : (manual ? 4 : 8),
        allConstIter: fullConvergence ? undefined : (manual ? 6 : 12)
      }} : {{
        name: "cose",
        animate: false,
        fit: false,
        padding: 30,
        nodeRepulsion: function (node) {{ return node.isParent() ? 14400 : 3000; }},
        idealEdgeLength: function (edge) {{ return overviewBoxEdgeLength(edge, 128, 116); }},
        edgeElasticity: function (edge) {{ return edge.hasClass("dep-pull-edge") ? 200 : 100; }},
        nestingFactor: 0.4,
        gravity: 120,
        numIter: manual ? 500 : 1500,
        randomize: false
      }});
      startedLayout = layout;
      const handle = {{ layout, lockedNodes, movingNodeIds, aborted: false }};
      activeHandle = handle;
      overviewActiveLayout = handle;
      layout.one("layoutstop", () => onStop(handle.aborted));
      layoutStartMs = performance.now();
      layout.run();
    }};
    lockedNodes.lock();
    // 箱の中の並べ方が決まった後に、箱の配置を計算する。途中の位置を画面に出さないように、
    // 計算の間は元の位置に戻しておく。
    const layoutBoxes = () => {{
      const innerPositions = overviewNodePositions();
      const boxGraph = overviewBoxGraph();
      restoreOverviewNodePositions(startPositions);
      startLayout(boxGraph, (aborted) => {{
        if (overviewCy && !aborted) applyOverviewBoxGraph(boxGraph, innerPositions);
        boxGraph.destroy();
        finishLayout();
      }});
    }};
    startLayout(layoutTarget, (aborted) => {{
      if (aborted || scopeToVisibleChildren || elementCount === 0) {{
        finishLayout();
      }} else {{
        layoutBoxes();
      }}
    }});
  }}

  function overviewNodePositions() {{
    const positions = new Map();
    if (!overviewCy) return positions;
    overviewCy.nodes().forEach((node) => {{
      positions.set(node.id(), {{ x: node.position("x"), y: node.position("y") }});
    }});
    return positions;
  }}

  async function overviewNodePositionsAsync(token) {{
    const positions = new Map();
    if (!overviewCy) return positions;
    const nodes = overviewCy.nodes().toArray();
    if (!(await processOverviewChunks(nodes, token, (chunk) => {{
      for (const node of chunk) {{
        positions.set(node.id(), {{ x: node.position("x"), y: node.position("y") }});
      }}
    }}))) return null;
    return positions;
  }}

  function overviewNodeCenter(positions, referencePositions) {{
    let count = 0;
    let x = 0;
    let y = 0;
    for (const [id, position] of positions) {{
      if (referencePositions && !referencePositions.has(id)) continue;
      x += position.x;
      y += position.y;
      count += 1;
    }}
    if (count === 0) return null;
    return {{ x: x / count, y: y / count }};
  }}

  function translateOverviewPositions(positions, dx, dy) {{
    if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) return;
    for (const position of positions.values()) {{
      position.x += dx;
      position.y += dy;
    }}
  }}

  function stabilizeOverviewLayoutCenter(startPositions, targetPositions, opts) {{
    if (!opts || opts.fit || opts.immediate) return;
    if (opts.anchorCenters && opts.anchorCenters.size > 0) return;
    const startCenter = overviewNodeCenter(startPositions, targetPositions);
    const targetCenter = overviewNodeCenter(targetPositions, startPositions);
    if (!startCenter || !targetCenter) return;
    translateOverviewPositions(targetPositions, startCenter.x - targetCenter.x, startCenter.y - targetCenter.y);
  }}

  function stabilizeOverviewCompoundCenters(targetPositions, anchorCenters) {{
    if (!overviewCy || !anchorCenters || anchorCenters.size === 0) return;
    for (const [parentId, anchor] of anchorCenters) {{
      const parent = overviewCy.getElementById(parentId);
      if (!parent || !parent.length || isOverviewNodeDragging(parent)) continue;
      const targetParent = targetPositions.get(parentId);
      if (!targetParent) continue;
      const dx = anchor.x - targetParent.x;
      const dy = anchor.y - targetParent.y;
      if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) continue;
      targetParent.x += dx;
      targetParent.y += dy;
      parent.descendants().nodes().forEach((child) => {{
        if (isOverviewNodeDragging(child)) return;
        const position = targetPositions.get(child.id());
        if (!position) return;
        position.x += dx;
        position.y += dy;
      }});
    }}
  }}

  function overviewNodeDragIds(node) {{
    const ids = new Set();
    if (!node || !node.length) return ids;
    ids.add(node.id());
    node.descendants().nodes().forEach((child) => ids.add(child.id()));
    return ids;
  }}

  function isOverviewNodeDragging(nodeOrId) {{
    const id = typeof nodeOrId === "string" ? nodeOrId : nodeOrId.id();
    return overviewDraggingNodeIds.has(id);
  }}

  function hasOverviewDraggingNodes() {{
    return overviewDraggingNodeIds.size > 0;
  }}

  function markOverviewElementLayoutInterrupted(node) {{
    if (!overviewCy || !node || !node.length || !node.data("parent")) return;
    const parent = node.parent();
    if (!parent || !parent.length) return;
    parent.children().nodes().forEach((child) => overviewPendingRelayoutNodeIds.add(child.id()));
  }}

  // 要素をドラッグすると、止めた動きの続きは行わない。途中の位置で止まった要素を、次の sync で並べ直す。
  function markOverviewInterruptedAnimationNodes() {{
    if (!overviewInterruptedPositionAnimation) return;
    for (const id of overviewInterruptedPositionAnimation.targetPositions.keys()) {{
      if (overviewCy.getElementById(id).data("parent")) overviewPendingRelayoutNodeIds.add(id);
    }}
    overviewInterruptedPositionAnimation = null;
  }}

  function rememberOverviewUserMovedPositions(node) {{
    if (!overviewCy || !node || !node.length) return;
    for (const id of overviewNodeDragIds(node)) {{
      const element = overviewCy.getElementById(id);
      if (!element || !element.length) continue;
      if (element.data("parent")) continue;
      const position = element.position();
      overviewUserMovedNodePositions.set(id, {{ x: position.x, y: position.y }});
    }}
  }}

  function forgetOverviewNodeRuntimeState(node) {{
    if (!node || !node.length || !node.isNode()) return;
    const ids = overviewNodeDragIds(node);
    for (const id of ids) {{
      overviewUserMovedNodePositions.delete(id);
      overviewDraggingNodeIds.delete(id);
      overviewPendingRelayoutNodeIds.delete(id);
    }}
  }}

  function applyOverviewUserMovedPositions(startPositions, anchorCenters) {{
    if (!overviewCy || overviewUserMovedNodePositions.size === 0) return;
    for (const [id, position] of overviewUserMovedNodePositions) {{
      const element = overviewCy.getElementById(id);
      if (!element || !element.length) continue;
      const previous = startPositions.get(id);
      startPositions.set(id, {{ x: position.x, y: position.y }});
      if (anchorCenters && anchorCenters.has(id)) {{
        anchorCenters.set(id, {{ x: position.x, y: position.y }});
      }}
      // 箱 (compound) がドラッグされた分、その子 (要素) の start 座標も同じだけずらす。
      // これをしないと、finishLayout の restoreOverviewNodePositions が子を古い seed 座標
      // (ドラッグ前の箱の位置基準) へ戻し、seed 配置窓でドラッグした直後のアニメーションが
      // 一瞬戻るように見える。箱のみのドラッグでは子の相対位置は変わらないため、同じ
      // 並進を子の start にも適用するのが正しい。
      if (previous && element.isParent()) {{
        const dx = position.x - previous.x;
        const dy = position.y - previous.y;
        if (dx !== 0 || dy !== 0) {{
          element.descendants().nodes().forEach((child) => {{
            const childStart = startPositions.get(child.id());
            if (childStart) startPositions.set(child.id(), {{ x: childStart.x + dx, y: childStart.y + dy }});
          }});
        }}
      }}
    }}
    overviewUserMovedNodePositions.clear();
  }}

  function applyOverviewDeferredDragPositions(deferred) {{
    if (!overviewCy || !deferred || overviewUserMovedNodePositions.size === 0) return;
    for (const [id] of overviewUserMovedNodePositions) {{
      const node = overviewCy.getElementById(id);
      if (!node || !node.length || node.data("parent")) continue;
      const current = node.position();
      deferred.startPositions.set(id, {{ x: current.x, y: current.y }});
      const targetParent = deferred.targetPositions.get(id);
      let dx = 0;
      let dy = 0;
      if (targetParent) {{
        dx = current.x - targetParent.x;
        dy = current.y - targetParent.y;
        targetParent.x += dx;
        targetParent.y += dy;
      }}
      node.descendants().nodes().forEach((child) => {{
        const childCurrent = child.position();
        deferred.startPositions.set(child.id(), {{ x: childCurrent.x, y: childCurrent.y }});
        const targetChild = deferred.targetPositions.get(child.id());
        if (targetChild) {{
          targetChild.x += dx;
          targetChild.y += dy;
        }}
      }});
    }}
    overviewUserMovedNodePositions.clear();
  }}

  function restoreOverviewNodePositions(positions) {{
    if (!overviewCy) return;
    overviewCy.nodes().forEach((node) => {{
      if (isOverviewNodeDragging(node)) return;
      const position = positions.get(node.id());
      if (position) node.position(position);
    }});
  }}

  function applyOverviewAnchorCentersToCurrentPositions(anchorCenters) {{
    if (!overviewCy || !anchorCenters || anchorCenters.size === 0) return;
    for (const [id, anchor] of anchorCenters) {{
      const node = overviewCy.getElementById(id);
      if (!node || !node.length) continue;
      // ドラッグ中の箱もアンカーへ再センタリングする。anchor は
      // applyOverviewUserMovedPositions が最新のドラッグ位置 (カーソル) へ更新済み。
      // ここでスキップすると、保持ドラッグ中に cola が完了したとき、書き込まれた
      // シミュレーション座標のままクラスタ (と子から導出される箱の位置) が
      // カーソルから離れた場所へ飛ぶ。子レベルのドラッグ スキップは直接ドラッグ
      // された要素を守るためのもので、箱のドラッグで伝播登録された子は
      // 移動対象とする。
      const nodeDragging = isOverviewNodeDragging(node);
      const current = node.position();
      const dx = anchor.x - current.x;
      const dy = anchor.y - current.y;
      if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) continue;
      const movable = node.descendants().nodes(":unlocked");
      movable.positions((child) => {{
        if (!nodeDragging && isOverviewNodeDragging(child)) return undefined;
        const position = child.position();
        return {{ x: position.x + dx, y: position.y + dy }};
      }});
    }}
  }}

  async function applyOverviewAnchorCentersToCurrentPositionsAsync(anchorCenters, token) {{
    if (!overviewCy || !anchorCenters || anchorCenters.size === 0) return true;
    const anchors = Array.from(anchorCenters.entries());
    return processOverviewChunks(anchors, token, (chunk) => {{
      overviewCy.batch(() => {{
        for (const [id, anchor] of chunk) {{
          const node = overviewCy.getElementById(id);
          if (!node || !node.length) continue;
          // 同期版 (applyOverviewAnchorCentersToCurrentPositions) と同じ理由で、
          // ドラッグ中の箱も再センタリングし、直接ドラッグされた子のみ守る。
          const nodeDragging = isOverviewNodeDragging(node);
          const current = node.position();
          const dx = anchor.x - current.x;
          const dy = anchor.y - current.y;
          if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) continue;
          const movable = node.descendants().nodes(":unlocked");
          movable.positions((child) => {{
            if (!nodeDragging && isOverviewNodeDragging(child)) return undefined;
            const position = child.position();
            return {{ x: position.x + dx, y: position.y + dy }};
          }});
        }}
      }});
    }});
  }}

  function exponentialEaseOutProgress(t, impact) {{
    const clamped = Math.max(0, Math.min(1, t));
    if (clamped >= 1) return 1;
    const rate = 5.2 + Math.max(0, Math.min(1, impact)) * 2.0;
    const endValue = 1 - Math.exp(-rate);
    if (endValue <= 0) return 1;
    const value = 1 - Math.exp(-rate * clamped);
    return Math.max(0, Math.min(1, value / endValue));
  }}

  function stopOverviewPositionAnimation() {{
    if (!overviewPositionAnimation) return;
    overviewPositionAnimation.active = false;
    if (overviewPositionAnimation.frameId !== null) {{
      const caf = window.cancelAnimationFrame || window.webkitCancelAnimationFrame || window.clearTimeout;
      caf(overviewPositionAnimation.frameId);
    }}
    overviewPositionAnimation = null;
  }}

  // 動いている途中なら、すぐに移動先へ移して終える。
  function finishOverviewPositionAnimation() {{
    if (overviewPositionAnimation) overviewPositionAnimation.finish();
  }}

  function animateOverviewPositions(startPositions, targetPositions, opts) {{
    if (!overviewCy) return;
    stopOverviewPositionAnimation();
    overviewInterruptedPositionAnimation = null;
    if (overviewElementGrabInterruptedLayout) {{
      const onComplete = opts && typeof opts.onComplete === "function" ? opts.onComplete : null;
      if (onComplete) onComplete();
      return;
    }}
    if (hasOverviewDraggingNodes()) {{
      overviewDeferredPositionAnimation = {{
        startPositions,
        targetPositions,
        opts: Object.assign({{}}, opts || {{}})
      }};
      overviewSyncAfterDrag = true;
      return;
    }}
    overviewDeferredPositionAnimation = null;
    const duration = OVERVIEW_ANIMATION_MS;
    const distances = new Map();
    let maxDistance = 1;
    for (const [id, target] of targetPositions) {{
      const start = startPositions.get(id) || target;
      const distance = Math.hypot(target.x - start.x, target.y - start.y);
      distances.set(id, distance);
      maxDistance = Math.max(maxDistance, distance);
    }}
    const raf = window.requestAnimationFrame || window.webkitRequestAnimationFrame || ((callback) => window.setTimeout(() => callback(Date.now()), 16));
    const startedAt = (window.performance && window.performance.now) ? window.performance.now() : Date.now();
    overviewPositionAnimation = {{ active: true, frameId: null, targetPositions, opts: Object.assign({{}}, opts || {{}}) }};
    // 与えた座標マップ上の「親の箱からの相対オフセット」を親の箱の最新位置へ加えて求める。
    // start (補間の起点) と target (移動目標) の双方に使う。親の箱が実際にドラッグされているか
    // ユーザー移動済みのときだけ live アンカーし、要素は箱へ追従しつつレイアウト結果へ収束する。
    // start も live アンカーするのが要点で、これによりドラッグ後の補間がドラッグ前 (seed) の座標から
    // 始まって「一瞬戻る」動きになるのを防ぎ、常に現在の箱の位置を基準に補間する。通常 (非ドラッグ)
    // は従来どおり絶対座標を使い挙動を変えない。ドラッグ済みのルートの箱は現在位置に留める。
    // 判定は grabbed() ではなくドラッグ集合 (実際の drag イベント) で行う。純タップの静止 grab を
    // アンカーにすると、compound の位置が子から導出されるために錨が子の移動で毎フレーム流れ、
    // クラスタ全体が漂流して重心が箱から離れる。
    const frameParentPositions = new Map();
    const snapshotParentPositions = () => {{
      frameParentPositions.clear();
      overviewCy.nodes(":parent").forEach((parent) => {{
        frameParentPositions.set(parent.id(), {{ x: parent.position("x"), y: parent.position("y") }});
      }});
    }};
    const liveAnchored = (node, posMap) => {{
      const id = node.id();
      const c = posMap.get(id);
      const parent = node.parent();
      const parentAnchored = parent && parent.length
        && (isOverviewNodeDragging(parent.id()) || overviewUserMovedNodePositions.has(parent.id()))
        && posMap.has(parent.id()) && c;
      if (parentAnchored) {{
        const pc = posMap.get(parent.id());
        // 錨となる親位置はフレーム冒頭のスナップショットを使う。子を再配置しながら
        // parent.position() を読むと、同一フレーム内で導出位置が変わり相対配置が歪む。
        const pp = frameParentPositions.get(parent.id()) || parent.position();
        return {{ x: pp.x + (c.x - pc.x), y: pp.y + (c.y - pc.y) }};
      }}
      if ((!parent || !parent.length) && overviewUserMovedNodePositions.has(id)) {{
        const cur = node.position();
        return {{ x: cur.x, y: cur.y }};
      }}
      return c;
    }};
    const liveTarget = (node) => liveAnchored(node, targetPositions);
    const liveStart = (node) => liveAnchored(node, startPositions);
    const frame = (now) => {{
      if (!overviewPositionAnimation || !overviewPositionAnimation.active) return;
      const elapsed = Math.max(0, now - startedAt);
      const t = Math.min(1, elapsed / duration);
      snapshotParentPositions();
      overviewCy.nodes().positions((node) => {{
        // ドラッグ中のルートの箱だけはカーソル追従に任せて触らない。compound の子 (要素) は
        // grabbed() が伝播するが、ここでは live アンカーで動かしたいのでスキップ対象から外す。
        // 純タップ (grab のみでドラッグなし) のルートの箱はスキップせず通常どおり動かす。
        if (node.grabbed() && !node.data("parent") && isOverviewNodeDragging(node.id())) return undefined;
        const target = liveTarget(node);
        if (!target) return undefined;
        const start = liveStart(node) || target;
        const impact = (distances.get(node.id()) || 0) / maxDistance;
        const p = exponentialEaseOutProgress(t, impact);
        return {{
          x: start.x + (target.x - start.x) * p,
          y: start.y + (target.y - start.y) * p
        }};
      }});
      if (t < 1) {{
        overviewPositionAnimation.frameId = raf(frame);
        return;
      }}
      snapshotParentPositions();
      overviewCy.nodes().positions((node) => {{
        if (node.grabbed() && !node.data("parent") && isOverviewNodeDragging(node.id())) return undefined;
        return liveTarget(node) || undefined;
      }});
      const shouldFit = Boolean(opts && opts.fit);
      const onComplete = opts && typeof opts.onComplete === "function" ? opts.onComplete : null;
      stopOverviewPositionAnimation();
      if (shouldFit) fitOverviewGraph();
      if (onComplete) onComplete();
    }};
    overviewPositionAnimation.finish = () => frame(startedAt + duration);
    overviewPositionAnimation.frameId = raf(frame);
  }}

  function isEdgeElement(element) {{
    return element.data && element.data.source && element.data.target;
  }}

  function currentDataDiffers(element, targetData) {{
    for (const key of Object.keys(targetData || {{}})) {{
      if (element.data(key) !== targetData[key]) return true;
    }}
    return false;
  }}

  function classText(classes) {{
    return text(classes)
      .split(/\\s+/)
      .filter(Boolean)
      .sort()
      .join(" ");
  }}

  function currentClassesDiffer(element, targetClasses) {{
    return classText(element.classes().join(" ")) !== classText(targetClasses || "");
  }}

  const OVERVIEW_STATE_CLASSES = new Set([
    "dep-selected-element",
    "dep-selected-box",
    "dep-selected-edge",
    "dep-emphasis-edge",
    "dep-box-node-muted",
    "dep-base-edge-muted",
    // 選択解除時のフェード用 (transition 定義のみ、色を持たない)。構造クラス比較から除外する。
    "dep-overview-fade"
  ]);
  const OVERVIEW_DEFERRED_STATE_CLASSES = new Set([
    "dep-box-node-muted",
    "dep-base-edge-muted"
  ]);

  function overviewStructuralClasses(classes) {{
    return classText(classes || "")
      .split(/\\s+/)
      .filter((name) => name && !OVERVIEW_STATE_CLASSES.has(name))
      .join(" ");
  }}

  function overviewImmediateStateClasses(classes) {{
    return classText(classes || "")
      .split(/\\s+/)
      .filter((name) => name && OVERVIEW_STATE_CLASSES.has(name) && !OVERVIEW_DEFERRED_STATE_CLASSES.has(name))
      .join(" ");
  }}

  function overviewDeferredStateClasses(classes) {{
    return classText(classes || "")
      .split(/\\s+/)
      .filter((name) => name && OVERVIEW_DEFERRED_STATE_CLASSES.has(name))
      .join(" ");
  }}

  function overviewPhaseAClasses(targetClasses, currentClasses) {{
    return classText([
      overviewStructuralClasses(targetClasses),
      overviewImmediateStateClasses(targetClasses),
      overviewDeferredStateClasses(currentClasses)
    ].filter(Boolean).join(" "));
  }}

  function overviewStructureElement(element) {{
    const result = {{ data: Object.assign({{}}, element.data || {{}}) }};
    const classes = overviewStructuralClasses(element.classes || "");
    if (classes) result.classes = classes;
    if (element.position) result.position = {{ x: element.position.x, y: element.position.y }};
    return result;
  }}

  async function seedOverviewInitialPositionsAsync(elements, token) {{
    const rootNodes = elements.filter((element) => (
      !isEdgeElement(element) && element.data && !element.data.parent
    ));
    if (rootNodes.length === 0) return isLatestOverviewSync(token);
    const columns = Math.ceil(Math.sqrt(rootNodes.length));
    const rows = Math.ceil(rootNodes.length / columns);
    const gap = 220;
    const rootPositions = new Map();
    let rootIndex = 0;
    if (!(await processOverviewChunks(rootNodes, token, (chunk) => {{
      for (const node of chunk) {{
        const index = rootIndex;
        rootIndex += 1;
        const column = index % columns;
        const row = Math.floor(index / columns);
        const position = {{
          x: (column - (columns - 1) / 2) * gap,
          y: (row - (rows - 1) / 2) * gap
        }};
        node.position = position;
        rootPositions.set(node.data.id, position);
      }}
    }}))) return false;
    const childCounts = new Map();
    const childElements = [];
    if (!(await processOverviewChunks(elements, token, (chunk) => {{
      for (const element of chunk) {{
        if (isEdgeElement(element) || !element.data || !element.data.parent) continue;
        childElements.push(element);
        childCounts.set(element.data.parent, (childCounts.get(element.data.parent) || 0) + 1);
      }}
    }}))) return false;
    const childIndexes = new Map();
    if (!(await processOverviewChunks(childElements, token, (chunk) => {{
      for (const element of chunk) {{
        const center = rootPositions.get(element.data.parent);
        if (!center) continue;
        const index = childIndexes.get(element.data.parent) || 0;
        const count = childCounts.get(element.data.parent) || 1;
        childIndexes.set(element.data.parent, index + 1);
        const radius = 72 + Math.min(88, count * 5);
        const angle = -Math.PI / 2 + (Math.PI * 2 * index) / count;
        element.position = {{
          x: center.x + Math.cos(angle) * radius,
          y: center.y + Math.sin(angle) * radius
        }};
      }}
    }}))) return false;
    return isLatestOverviewSync(token);
  }}

  function anchorOverviewChildPositions(targetElements, anchorCenters) {{
    if (!anchorCenters || anchorCenters.size === 0) return;
    const childrenByParent = new Map();
    for (const element of targetElements) {{
      if (isEdgeElement(element) || !element.data || !element.data.parent) continue;
      if (!anchorCenters.has(element.data.parent)) continue;
      if (!childrenByParent.has(element.data.parent)) childrenByParent.set(element.data.parent, []);
      childrenByParent.get(element.data.parent).push(element);
    }}
    for (const [parentId, children] of childrenByParent) {{
      const anchor = anchorCenters.get(parentId);
      if (!anchor || children.length === 0) continue;
      let minX = Infinity;
      let maxX = -Infinity;
      let minY = Infinity;
      let maxY = -Infinity;
      for (const child of children) {{
        const position = child.position || anchor;
        minX = Math.min(minX, position.x);
        maxX = Math.max(maxX, position.x);
        minY = Math.min(minY, position.y);
        maxY = Math.max(maxY, position.y);
      }}
      const center = {{ x: (minX + maxX) / 2, y: (minY + maxY) / 2 }};
      const dx = anchor.x - center.x;
      const dy = anchor.y - center.y;
      for (const child of children) {{
        const position = child.position || anchor;
        child.position = {{ x: position.x + dx, y: position.y + dy }};
      }}
    }}
  }}

  function collectOverviewAnchorCenters(previousPositions, targetElements) {{
    const anchorCenters = new Map();
    for (const element of targetElements) {{
      if (isEdgeElement(element) || !element.data || element.data.parent) continue;
      if (previousPositions.has(element.data.id)) {{
        anchorCenters.set(element.data.id, previousPositions.get(element.data.id));
      }}
    }}
    // 非表示から復活した箱は previousPositions に存在しない。保存した元位置を
    // アンカーに加え、再表示後もレイアウトで流されず元の場所へ戻るようにする。
    for (const [boxId, position] of overviewRestorePositions) {{
      if (position) anchorCenters.set(boxId, position);
    }}
    return anchorCenters;
  }}

  // 新しく表示する箱に最初の位置を与える。線でつながる箱の近くで、ほかの箱と重ならない場所を選ぶ。
  // 箱を並べ直している間は、並べ直す前の位置を基準とし、選んだ場所も並べ直す前の位置として覚える。
  // 返り値は、位置を与えた箱の id と位置。
  function placeOverviewNewBoxes(targetElements, previousPositions) {{
    const placed = new Map();
    const newBoxes = targetElements.filter((element) => (
      !isEdgeElement(element) && !element.data.parent && !element.position && !previousPositions.has(element.data.id)
    ));
    if (newBoxes.length === 0) return placed;
    const newBoxIds = new Set(newBoxes.map((element) => element.data.id));
    const neighbors = new Map();
    for (const element of targetElements) {{
      if (!isEdgeElement(element) || !element.data.kind) continue;
      if (newBoxIds.has(element.data.source)) pushTo(neighbors, element.data.source, element.data.target);
      if (newBoxIds.has(element.data.target)) pushTo(neighbors, element.data.target, element.data.source);
    }}
    const NEW_BOX_SIZE = OVERVIEW_MAX_COLLAPSED_BOX_SIZE;
    const occupied = [];
    if (overviewBoxHomePositions) {{
      for (const position of overviewBoxHomePositions.values()) {{
        occupied.push({{ x: position.x, y: position.y, w: NEW_BOX_SIZE, h: NEW_BOX_SIZE }});
      }}
    }} else {{
      overviewCy.nodes(".dep-box-node").forEach((node) => {{
        occupied.push({{ x: node.position("x"), y: node.position("y"), w: node.outerWidth(), h: node.outerHeight() }});
      }});
    }}
    const isFree = (x, y) => occupied.every((box) => (
      Math.abs(box.x - x) > (box.w + NEW_BOX_SIZE) / 2 + 14 || Math.abs(box.y - y) > (box.h + NEW_BOX_SIZE) / 2 + 14
    ));
    const basePositions = overviewBoxHomePositions || previousPositions;
    const mapCenter = overviewNodeCenter(basePositions) || {{ x: 0, y: 0 }};
    const positionOf = (id) => placed.get(id) || basePositions.get(id);
    for (const element of newBoxes) {{
      const home = overviewBoxHomePositions ? overviewBoxHomePositions.get(element.data.id) : null;
      if (home) {{
        element.position = {{ x: home.x, y: home.y }};
        placed.set(element.data.id, element.position);
        continue;
      }}
      const known = (neighbors.get(element.data.id) || []).map(positionOf).filter(Boolean);
      const start = known.length > 0
        ? {{ x: known.reduce((sum, item) => sum + item.x, 0) / known.length, y: known.reduce((sum, item) => sum + item.y, 0) / known.length }}
        : mapCenter;
      let position = start;
      for (let step = 0; step < 4000; step++) {{
        const radius = 34 * Math.sqrt(step);
        const angle = step * 2.399963;
        position = {{ x: start.x + Math.cos(angle) * radius, y: start.y + Math.sin(angle) * radius }};
        if (isFree(position.x, position.y)) break;
      }}
      occupied.push({{ x: position.x, y: position.y, w: NEW_BOX_SIZE, h: NEW_BOX_SIZE }});
      element.position = position;
      placed.set(element.data.id, position);
    }}
    return placed;
  }}

  function nextOverviewFrame() {{
    return new Promise((resolve) => requestOverviewFrame(resolve));
  }}

  function isLatestOverviewSync(token) {{
    return token === overviewSyncToken;
  }}

  function isOverviewSyncTokenActive(token) {{
    return token === null || token === undefined || isLatestOverviewSync(token);
  }}

  function selectionSignatureHasSelection(signature) {{
    if (!signature) return false;
    try {{
      const values = JSON.parse(signature);
      return Array.isArray(values) && values.slice(0, 4).some((value) => Boolean(value));
    }} catch (err) {{
      return false;
    }}
  }}

  function targetElementIdSet(targetElements) {{
    return new Set(targetElements.map((element) => element.data.id));
  }}

  function overviewSyncDiffPlan(targetElements) {{
    const targetIds = targetElementIdSet(targetElements);
    const targetById = new Map(targetElements.map((element) => [element.data.id, element]));
    const stale = overviewCy.elements().toArray().filter((element) => !targetIds.has(element.id()));
    const missing = targetElements.filter((element) => !overviewCy.getElementById(element.data.id).length);
    const parentNodes = missing.filter((element) => !isEdgeElement(element) && !element.data.parent);
    const childNodes = missing.filter((element) => !isEdgeElement(element) && element.data.parent);
    const edgeElements = missing.filter(isEdgeElement);
    return {{
      targetById: targetById,
      stale: stale,
      missingOrdered: parentNodes.concat(childNodes, edgeElements)
    }};
  }}

  // Phase B (cola) が実際に必要かを判定する。箱の位置は anchor で固定されるため、
  // 移動対象がすべて「兄弟を持たない子」であれば箱の中の配置は自明 (親中心) で、
  // cola を走らせても視覚結果は変わらない。次のいずれかを満たす移動対象があるときのみ
  // レイアウトが要る:
  //   - 親を持たない (箱のノード自体の追加/移動 -> 全体配置が要る)
  //   - 親の子数が 2 以上 (兄弟あり -> 箱の中の配置に cola が要る)
  function overviewMovingNodesNeedLayout(movingNodeIds, targetElements) {{
    if (!movingNodeIds || movingNodeIds.size === 0) return false;
    const childCountByParent = new Map();
    for (const element of targetElements) {{
      if (isEdgeElement(element) || !element.data || !element.data.parent) continue;
      childCountByParent.set(
        element.data.parent,
        (childCountByParent.get(element.data.parent) || 0) + 1
      );
    }}
    for (const id of movingNodeIds) {{
      const node = overviewCy.getElementById(id);
      const parent = node && node.length ? node.data("parent") : null;
      if (!parent) return true;
      if ((childCountByParent.get(parent) || 0) >= 2) return true;
    }}
    return false;
  }}

  // 100 件単位のチャンクを、1 フレームあたり OVERVIEW_CHUNK_FRAME_BUDGET_MS の時間予算内で
  // 連続処理する。予算を使い切ったら次フレームへ譲る (応答性の担保)。フレームごとに最低
  // 1 チャンクは処理するため、コールバックが予算より重くても必ず前進する。
  // token 失効チェックはチャンクごとに従来どおり行う。
  async function processOverviewChunks(items, token, callback) {{
    let index = 0;
    while (index < items.length) {{
      const frameStart = performance.now();
      while (index < items.length) {{
        if (!isOverviewSyncTokenActive(token)) return false;
        callback(items.slice(index, index + OVERVIEW_SYNC_CHUNK_SIZE));
        index += OVERVIEW_SYNC_CHUNK_SIZE;
        if (performance.now() - frameStart >= OVERVIEW_CHUNK_FRAME_BUDGET_MS) break;
      }}
      // 従来実装は最終チャンク後にもフレーム待機していたため、末尾の待機も維持する
      // (追加直後の描画・スタイル確定タイミングに依存する呼び出し元への互換)。
      await nextOverviewFrame();
    }}
    return isOverviewSyncTokenActive(token);
  }}

  // 選択と表示条件の変更によるマップ更新を 3 フェーズで反映する。
  //   Phase A: 構造変化 (グループ化・要素のノード・要素間エッジの追加/削除/親移動)、
  //            data 更新、興味対象の強調/非強調、箱のノードの座標補正を
  //            フレーム待機なしの単一 overviewCy.batch() で同期反映する。batch が中間状態の
  //            再描画を合体させるため、グラフを隠さずちらつかせず 1 回の連続描画になる。
  //   Phase B: 箱の中の要素のレイアウトを非同期計算し、アニメーションで反映する。
  //   Phase C: 興味対象外の非強調 (ミュート) を、レイアウト計算開始前までの描画完了後に
  //            全量を単一 batch で同時反映し、クリック応答を阻害しない。
  function syncOverviewElementsCore(targetElements, opts, token) {{
    if (!overviewCy || !isLatestOverviewSync(token)) return false;
    const immediate = Boolean(opts && opts.immediate);
    const onComplete = opts && typeof opts.onComplete === "function" ? opts.onComplete : null;
    const selectionSignature = opts && opts.selectionSignature ? opts.selectionSignature : overviewSelectionSignature();
    // この sync が目指す選択署名を進行中 (pending) として記録する。完了前 (Phase B/C 進行中)
    // でも「マップが現在の選択へ向かっているか」を判定できるようにし、選択が変わったら
    // 確実に再 sync させる。完了時に finishPhaseCIfReady が rendered と一致させる。
    overviewPendingSelectionSignature = selectionSignature;
    const previousPositions = overviewNodePositions();
    const movingNodeIds = new Set();
    const anchorCenters = collectOverviewAnchorCenters(previousPositions, targetElements);
    // 表示条件が変わったときと、「レイアウト再実行」を押したときは、いまの位置から全体の配置を計算し直す。
    // 途中で割り込まれた場合も、次の sync で計算し直す。
    const viewChanged = overviewLaidOutViewSignature !== viewSignature();
    // 要素の数が境の値を超える間は、箱を並べ直す。並べ直す前の位置は、最初の 1 回だけ覚える。
    const willPack = targetElements.filter((element) => element.data.parent).length > OVERVIEW_GRID_ELEMENT_COUNT;
    if (willPack) rememberOverviewBoxHomePositions(opts && opts.interruptedTargets);
    const placedBoxes = placeOverviewNewBoxes(targetElements, previousPositions);
    for (const [boxId, position] of placedBoxes) anchorCenters.set(boxId, position);
    if (overviewBoxHomePositions) {{
      // 新しく現れた箱と、再表示した箱の位置も、戻る先として覚える。
      for (const positions of [placedBoxes, overviewRestorePositions]) {{
        for (const [boxId, position] of positions) {{
          if (position) overviewBoxHomePositions.set(boxId, {{ x: position.x, y: position.y }});
        }}
      }}
    }}
    anchorOverviewChildPositions(targetElements, anchorCenters);
    // 復活させる箱のノードは元位置に固定したい。movingNodeIds から除外することで
    // ロック対象 (非移動) となり、レイアウトで element.position (復活位置) から流されない。
    // 選択に伴って新しく現れた箱も、空いている場所に置いたため、動かさない。
    const restoredBoxIds = new Set([...overviewRestorePositions.keys(), ...placedBoxes.keys()]);
    // 復活位置はこの sync が消費した (要素 position とアンカーへ反映済み)。次回以降に
    // 残さないようクリアする。
    if (overviewRestorePositions.size > 0) overviewRestorePositions.clear();
    const plan = overviewSyncDiffPlan(targetElements);
    // 直前状態は「状態クラスが画面に適用済みの署名」(overviewVisualStateSignature) を使う。
    // rendered は Phase B/C の完了まで更新されないため、seed 窓 (Phase B 進行中) の割り込みでは
    // ミュート適用済みなのに「無選択」を指し、選択解除のフェードが失われる。pending は適用前
    // から目標を指すため、same-tick の連続選択で「未適用なのに適用済み」と誤る。
    const previousSelectionSignature = overviewVisualStateSignature || overviewRenderedSelectionSignature || JSON.stringify(["", "", "", "", ""]);
    const previousHasSelection = selectionSignatureHasSelection(previousSelectionSignature);
    const nextHasSelection = selectionSignatureHasSelection(selectionSignature);
    const deferStateClassChanges = previousHasSelection !== nextHasSelection;

    // --- Phase A (同期・単一 batch) ---
    let layoutNeeded = false;
    const dragRevision = overviewDragRevision;
    const deferredClassTargets = [];
    overviewLastClassUpdatePlan = {{
      previousHasSelection,
      nextHasSelection,
      deferStateClassChanges,
      phaseA: 0,
      phaseC: 0
    }};
    const parentsWithRemovedChildren = new Set();
    overviewCy.batch(() => {{
      if (plan.stale.length > 0) {{
        const staleCollection = overviewCy.collection(plan.stale);
        if (staleCollection.nodes().length > 0) layoutNeeded = true;
        staleCollection.nodes().forEach((node) => {{
          const parentId = node.data("parent");
          if (parentId) parentsWithRemovedChildren.add(parentId);
          forgetOverviewNodeRuntimeState(node);
        }});
        overviewCy.remove(staleCollection);
      }}
      if (plan.missingOrdered.length > 0) {{
        const missingElements = plan.missingOrdered
          .map((element) => plan.targetById.get(element.data.id))
          .filter(Boolean)
          .map((target) => {{
            const structureElement = overviewStructureElement(target);
            // 新規追加ノードは初回描画から最終状態 (ミュート等の遅延状態クラス含む) で生成する。
            // 構造クラスのみで生成すると、状態クラス適用までの 1 フレーム、非ミュートの素の見た目が
            // 露出する (再表示時のちらつき)。画面に存在しなかったノードは Phase C 遅延の対象外。
            const fullClasses = classText(target.classes || "");
            if (fullClasses) structureElement.classes = fullClasses;
            return structureElement;
          }});
        for (const element of missingElements) {{
          if (isEdgeElement(element)) continue;
          // 復活した箱のノードはロックして元位置に固定する。
          if (restoredBoxIds.has(element.data.id)) continue;
          movingNodeIds.add(element.data.id);
        }}
        if (missingElements.length > 0) {{
          overviewCy.add(missingElements);
          layoutNeeded = true;
        }}
      }}
      for (const target of targetElements) {{
        const element = overviewCy.getElementById(target.data.id);
        if (!element.length) continue;
        if (target.data && target.data.parent && element.data("parent") !== target.data.parent) {{
          element.move({{ parent: target.data.parent }});
          movingNodeIds.add(target.data.id);
          layoutNeeded = true;
        }}
        if (currentDataDiffers(element, target.data)) {{
          element.data(target.data);
        }}
        const targetClasses = classText(target.classes || "");
        let phaseAClasses = targetClasses;
        if (deferStateClassChanges) {{
          phaseAClasses = overviewPhaseAClasses(targetClasses, element.classes().join(" "));
          if (classText(phaseAClasses) !== targetClasses) {{
            deferredClassTargets.push({{ id: target.data.id, classes: targetClasses }});
            overviewLastClassUpdatePlan.phaseC += 1;
          }}
        }}
        if (currentClassesDiffer(element, phaseAClasses)) {{
          overviewLastClassUpdatePlan.phaseA += 1;
          element.classes(phaseAClasses);
        }}
      }}
      applyOverviewAnchorCentersToCurrentPositions(anchorCenters);
    }});
    // 遅延なし (選択→選択など) の sync では、状態クラスは上の batch で全量適用済み。
    // 遅延ありの場合は Phase C (startPhaseC) の適用後に更新する。
    if (!deferStateClassChanges) overviewVisualStateSignature = selectionSignature;

    // 中止されたレイアウトで seed のまま取り残された要素を今回の移動対象へ再投入する。直前の
    // レイアウトが操作割り込み (reveal/hide、または seed 表示中の選択変更) で中止されたケースで、
    // 取り残された要素を Phase B で再レイアウトするための再開ロジック。
    // pending は「直前に中止されたレイアウトの移動対象」だけを保持する。割り込み種別 (force 経路か
    // 通常の選択 sync か) に依らず、Phase A 完了後も生存 (可視) している pending ノードは再レイアウト
    // 対象へ戻す。生存しない (stale で削除された) id は pending から取り除く。pending が空の通常 sync
    // では no-op となるため、選択操作の挙動・ノード位置には影響しない。
    // pending の登録は中止時 (stopOverviewActiveLayout)、削除は自然完了時 (finishLayout) と本ループの
    // stale 除去で行う (再投入した要素は新レイアウト完了時に finishLayout が pending から削除する)。
    if (overviewPendingRelayoutNodeIds.size > 0) {{
      for (const id of Array.from(overviewPendingRelayoutNodeIds)) {{
        const node = overviewCy.getElementById(id);
        if (node && node.length) {{
          movingNodeIds.add(id);
        }} else {{
          overviewPendingRelayoutNodeIds.delete(id);
        }}
      }}
      if (movingNodeIds.size > 0) layoutNeeded = true;
    }}

    // stale 除去で子を失った親 (箱) の生存子は、除去前の兄弟集合を前提とした配置のまま
    // 取り残される。箱の選択 (全要素表示) から要素の選択へ縮小する遷移で、新規追加が各箱
    // 単一子のみだと overviewMovingNodesNeedLayout の単一子スキップにより Phase B 全体が失火し、
    // 残存兄弟が旧座標のまま放置される。兄弟集合が縮小した親の生存子を移動対象へ加えることで、
    // 単一子スキップの前提 (レイアウト結果が自明) が崩れるケースを Phase B の対象に戻す。
    if (parentsWithRemovedChildren.size > 0) {{
      for (const parentId of parentsWithRemovedChildren) {{
        const parent = overviewCy.getElementById(parentId);
        if (!parent || !parent.length) continue;
        parent.children().forEach((child) => movingNodeIds.add(child.id()));
      }}
      if (movingNodeIds.size > 0) layoutNeeded = true;
    }}

    // 並べ直した箱を元の位置へ戻すときは、要素を箱ごとの格子状の並びから、通常の配置へ戻す。
    const willReturn = Boolean(overviewBoxHomePositions) && !willPack;
    if (willReturn) {{
      setOverviewPackedLabelStyle(0);
      overviewCy.nodes(".dep-element-node").forEach((node) => movingNodeIds.add(node.id()));
      layoutNeeded = true;
    }}

    if (!isLatestOverviewSync(token)) return false;

    // --- Phase C 本体 ---
    // レイアウト入力へ影響しないミュート クラスを、レイアウト計算開始前までの描画
    // (Phase A の強調 + seed 配置) が確実に画面へ描画された後に、全量を単一 batch で
    // 同時反映する。完了通知は Phase B と Phase C の双方が終わってから行う。
    let phaseCStarted = false;
    let phaseCClassesDone = false;
    let phaseCLayoutDone = true;
    let phaseCFinalized = false;
    const finishPhaseCIfReady = () => {{
      if (phaseCFinalized || !phaseCClassesDone || !phaseCLayoutDone) return;
      phaseCFinalized = true;
      if (!overviewCy || !isLatestOverviewSync(token)) return;
      if (selectionSignature === overviewSelectionSignature()) {{
        overviewRenderedSelectionSignature = selectionSignature;
        overviewPendingSelectionSignature = selectionSignature;
      }}
      if (onComplete) onComplete();
    }};
    const markPhaseCLayoutDone = () => {{
      phaseCLayoutDone = true;
      if (willReturn) forgetOverviewBoxHomePositions();
      finishPhaseCIfReady();
    }};
    const startPhaseC = () => {{
      if (phaseCStarted) return;
      phaseCStarted = true;
      if (!overviewCy || !isLatestOverviewSync(token)) return;
      if (deferredClassTargets.length === 0) {{
        overviewVisualStateSignature = selectionSignature;
        phaseCClassesDone = true;
        finishPhaseCIfReady();
        return;
      }}
      // 操作種別に応じてフェードの扱いを切り替える。
      //   suppressFade (タブ切替・初期化): fadeMode "none" のスタイルで適用して完全即時。
      //     適用後すぐ既定スタイルへ戻す (色が変化しないため補間は走らない)。
      //   選択解除 (選択中 -> 無選択): dep-overview-fade を併せて付与し、ミュート解除も
      //     通常表示へフェードで戻す。フェード完了後にクラスを除去する (タイマー)。
      //   それ以外 (選択変更・選択開始): 既定 "muted" のまま (ミュート化のみフェード)。
      const suppressFade = Boolean(opts && opts.suppressFade);
      const clearingSelection = !suppressFade && previousHasSelection && !nextHasSelection;
      if (suppressFade) {{
        applyOverviewFadeMode("none");
      }}
      overviewCy.batch(() => {{
        for (const target of deferredClassTargets) {{
          const element = overviewCy.getElementById(target.id);
          if (!element.length) continue;
          const nextClasses = clearingSelection
            ? classText((target.classes || "") + " dep-overview-fade")
            : (target.classes || "");
          if (currentClassesDiffer(element, nextClasses)) {{
            // 進行中のスタイル トランジション (ミュート化フェード等) は停止してから
            // クラスを変更する。cytoscape はトランジションをキューイングするため、
            // 停止しないと進行中のフェードが完走してから次の変化が始まり、
            // seed 窓中の選択解除で「ミュート化が続いた後に急に戻る」見た目になる。
            // stop(true, false) は現在色で凍結するため、そこから目標色へ補間される。
            if (clearingSelection) element.stop(true, false);
            element.classes(nextClasses);
          }}
        }}
      }});
      if (suppressFade) {{
        applyOverviewFadeMode("muted");
      }} else if (clearingSelection) {{
        scheduleOverviewFadeClassCleanup();
      }}
      overviewVisualStateSignature = selectionSignature;
      phaseCClassesDone = true;
      finishPhaseCIfReady();
    }};
    // rAF コールバックは「次の描画の直前」に走るため、rAF 1 回では直前フレームの内容が
    // 画面へ描画されたことを保証できない。rAF を 2 回連ねることで間に 1 回の paint が
    // 確実に挟まり、レイアウト計算開始前までの状態の描画完了後に全量適用できる。
    const schedulePhaseCAfterPaint = () => {{
      requestOverviewFrame(() => requestOverviewFrame(startPhaseC));
    }};

    // ドラッグ中はレイアウトを後回しにし、ドラッグ終了後 (handleOverviewNodeFree) に再同期する。
    if (layoutNeeded && (hasOverviewDraggingNodes() || dragRevision !== overviewDragRevision)) {{
      overviewSyncAfterDrag = true;
      startPhaseC();
      return true;
    }}

    const instantPositions = Boolean(opts && opts.hideDuringUpdate);
    if (willPack && (layoutNeeded || viewChanged || !overviewBoxesPacked)) {{
      if (opts) opts.layoutStarted = true;
      phaseCLayoutDone = false;
      // 並べ直した箱は元の位置へ戻すため、表示条件が変わっても、後で全体の配置を計算し直さない。
      overviewLaidOutViewSignature = viewSignature();
      runOverviewLayout({{ instantPositions, syncToken: token, onComplete: markPhaseCLayoutDone }});
      schedulePhaseCAfterPaint();
      return true;
    }}

    if (viewChanged && !willPack) {{
      if (opts) opts.layoutStarted = true;
      phaseCLayoutDone = false;
      const laidOutViewSignature = viewSignature();
      const layoutAll = () => {{
        if (!isLatestOverviewSync(token)) return;
        runOverviewLayout({{
          manual: true,
          animatePositions: !instantPositions,
          instantPositions,
          syncToken: token,
          onComplete: () => {{
            overviewLaidOutViewSignature = laidOutViewSignature;
            overviewPendingRelayoutNodeIds.clear();
            markPhaseCLayoutDone();
          }}
        }});
      }};
      if (willReturn) {{
        returnOverviewBoxesHome({{ instant: instantPositions, onComplete: layoutAll }});
      }} else {{
        applyOverviewUserMovedPositions(previousPositions, anchorCenters);
        layoutAll();
      }}
      schedulePhaseCAfterPaint();
      return true;
    }}

    // --- Phase B (非同期レイアウト + アニメーション) ---
    // 移動対象がすべて単一子 (兄弟なし) のときは箱の中の配置が自明で cola は不要。
    // その場合は Phase B をスキップし、下の「構造変化なし」経路で Phase C を確定する。
    // 単一子は Phase A で親中心へ配置済みのため追加の座標処理は要らないが、pending な
    // ユーザー ドラッグの消費と anchorCenters 反映のため applyOverviewUserMovedPositions は
    // スキップ経路でも 1 回呼ぶ (レイアウトは起動しない)。
    const needsLayout = overviewMovingNodesNeedLayout(movingNodeIds, targetElements);
    if (layoutNeeded && movingNodeIds.size > 0 && needsLayout) {{
      applyOverviewUserMovedPositions(previousPositions, anchorCenters);
      restoreOverviewNodePositions(previousPositions);
      applyOverviewAnchorCentersToCurrentPositions(anchorCenters);
      if (opts) opts.layoutStarted = true;
      phaseCLayoutDone = false;
      if (willReturn) overviewUserMovedNodePositions.clear();
      runOverviewLayout({{
        movingNodeIds,
        // 計算の間は箱をいまの位置に置き、計算が終わったら、並べ直す前の位置へ動かす。
        anchorCenters: willReturn ? new Map(overviewBoxHomePositions) : anchorCenters,
        immediate,
        animatePositions: !(opts && opts.hideDuringUpdate),
        instantPositions: Boolean(opts && opts.hideDuringUpdate),
        onComplete: markPhaseCLayoutDone,
        deferPositions: true,
        fullConvergence: true,
        unlockAllDuringLayout: true,
        scopeToVisibleChildren: true,
        syncToken: token
      }});
      schedulePhaseCAfterPaint();
      return true;
    }}

    if (willReturn) {{
      if (opts) opts.layoutStarted = true;
      phaseCLayoutDone = false;
      returnOverviewBoxesHome({{ instant: instantPositions, onComplete: markPhaseCLayoutDone }});
      schedulePhaseCAfterPaint();
      return true;
    }}

    // 構造変化なし、または移動対象が単一子のみで Phase B スキップ: 興味対象の強調は
    // 反映済み。単一子スキップ時は pending ドラッグの消費と anchorCenters 反映を保つ。
    // ミュートがあれば強調の描画完了後に全量反映し、なければ即座に確定する。
    if (movingNodeIds.size > 0) {{
      applyOverviewUserMovedPositions(previousPositions, anchorCenters);
    }}
    if (deferredClassTargets.length > 0) {{
      schedulePhaseCAfterPaint();
    }} else {{
      startPhaseC();
    }}
    return true;
  }}

  function syncOverviewElements(targetElements, opts) {{
    if (opts) opts.layoutStarted = true;
    runLatestOverviewSync(opts, targetElements);
  }}

  function runLatestOverviewSync(opts, targetElements) {{
    if (!overviewCy) return;
    const token = ++overviewSyncToken;
    ++overviewLayoutToken;
    // 手動レイアウト (relayoutOverviewGraph) の実行中にこの sync が割り込むと、進めた
    // overviewLayoutToken により手動レイアウトの完了/watchdog の解除条件が二度と成立せず、
    // overviewLayoutRunning と操作ロック/controls-inert が孤児化して固着する。差し替える側で
    // 明示的に解放する。
    if (overviewLayoutRunning) setOverviewLayoutRunning(false);
    const interrupted = overviewPositionAnimation || overviewDeferredPositionAnimation || overviewInterruptedPositionAnimation;
    const syncOpts = Object.assign(opts || {{}}, {{ interruptedTargets: interrupted ? interrupted.targetPositions : null }});
    overviewDeferredPositionAnimation = null;
    // 要素を押して止めた動きは、この sync が引き継ぐ。要素を押して選択が変わると、放す前にここへ来る。
    forgetOverviewGrabInterruption();
    stopOverviewPositionAnimation();
    stopOverviewActiveLayout();
    const completed = syncOverviewElementsCore(targetElements || buildOverviewElements(), syncOpts, token);
    if (completed && isLatestOverviewSync(token) && opts && opts.onSyncComplete) opts.onSyncComplete();
  }}

  // 箱 (compound) を掴むと、その子 (要素) ノードにも grab/drag が伝播する。親の箱が
  // 掴まれている子のイベントは、箱のドラッグの副作用であって要素の直接操作ではない。これを
  // 要素の割り込みとして扱うと、箱を少し動かしただけで進行中の要素の配置の計算 (cola) が中止され、
  // 要素が seed 位置のまま取り残される。子のイベントは親の箱側の grab/drag で処理されるため、
  // ここでは無視してよい。
  function isOverviewChildOfGrabbedBox(node) {{
    if (!node || !node.length || !node.data("parent")) return false;
    const parent = node.parent();
    return Boolean(parent && parent.length && parent.grabbed());
  }}

  function forgetOverviewGrabInterruption() {{
    overviewElementGrabInterruptedLayout = false;
    overviewInterruptedPositionAnimation = null;
  }}

  function handleOverviewNodeGrab(node) {{
    if (isOverviewChildOfGrabbedBox(node)) return;
    // grab (mousedown) はタップでも発火する。ここでドラッグ集合へ登録すると、
    // タップ直後の選択 sync がドラッグ後回し分岐に入り Phase B (要素の配置) を
    // 取りこぼす。実際の移動 (drag) があって初めてドラッグ扱いとする。
    if (node && node.length && node.data("parent") && (overviewActiveLayout || overviewPositionAnimation)) {{
      if (overviewActiveLayout) stopOverviewActiveLayout();
      overviewDeferredPositionAnimation = null;
      overviewElementGrabInterruptedLayout = true;
      overviewInterruptedPositionAnimation = overviewPositionAnimation;
      stopOverviewPositionAnimation();
      return;
    }}
    // 箱 (ルート) ノードを cola 後の位置アニメーション中に掴んでも止めない。アニメーションは
    // 親の箱の最新位置に追従して要素を動かすため、ドラッグ中もそのまま継続させる。止めると
    // 完了通知 (onComplete) が失われ、レイアウト結果が採用されないまま固着する。
    if (node && node.length && !node.data("parent")
        && overviewPositionAnimation && overviewPositionAnimation.active) {{
      return;
    }}
    stopOverviewPositionAnimation();
  }}

  function handleOverviewNodeDrag(node) {{
    if (isOverviewChildOfGrabbedBox(node)) return;
    if (node && node.length && node.data("parent") && (overviewActiveLayout || overviewElementGrabInterruptedLayout)) {{
      stopOverviewActiveLayout();
      markOverviewElementLayoutInterrupted(node);
      markOverviewInterruptedAnimationNodes();
      overviewSyncAfterDrag = true;
    }}
    rememberOverviewUserMovedPositions(node);
    let added = false;
    for (const id of overviewNodeDragIds(node)) {{
      if (!overviewDraggingNodeIds.has(id)) {{
        overviewDraggingNodeIds.add(id);
        added = true;
      }}
    }}
    if (added) overviewDragRevision += 1;
  }}

  function handleOverviewNodeFree(node) {{
    // 実ドラッグを伴わない free (純タップ) では userMoved を記録しない。タップで記録すると
    // 箱が「ユーザー移動済み」と誤認され、以後の位置アニメーションが live アンカー経路に
    // 入り、静止した grab を錨とした帰還ループで配置が漂流する。
    if (isOverviewNodeDragging(node)) rememberOverviewUserMovedPositions(node);
    let removed = false;
    for (const id of overviewNodeDragIds(node)) {{
      if (overviewDraggingNodeIds.delete(id)) removed = true;
    }}
    if (removed) overviewDragRevision += 1;
    if (hasOverviewDraggingNodes()) return;
    if (overviewDeferredPositionAnimation && !overviewElementGrabInterruptedLayout) {{
      const deferred = overviewDeferredPositionAnimation;
      overviewDeferredPositionAnimation = null;
      overviewSyncAfterDrag = false;
      applyOverviewDeferredDragPositions(deferred);
      animateOverviewPositions(deferred.startPositions, deferred.targetPositions, deferred.opts);
      return;
    }}
    const wasInterrupted = overviewElementGrabInterruptedLayout;
    const interruptedAnimation = overviewInterruptedPositionAnimation;
    forgetOverviewGrabInterruption();
    overviewDeferredPositionAnimation = null;
    if (interruptedAnimation && !overviewSyncAfterDrag) {{
      // 押しただけで動かさなかった場合は、いまの位置から、止めた動きの続きを行う。
      animateOverviewPositions(overviewNodePositions(), interruptedAnimation.targetPositions, interruptedAnimation.opts);
      return;
    }}
    if (!overviewSyncAfterDrag && !wasInterrupted) return;
    overviewSyncAfterDrag = false;
    runLatestOverviewSync({{ relayoutPending: true }}, buildOverviewElements());
  }}

  // 選択と表示条件を表す文字列。マップが、いまの選択と表示条件を反映しているかどうかの判定に使う。
  function overviewSelectionSignature() {{
    return JSON.stringify([selectedId, selectedFilePath, selectedGroupId, selectedEdgeKey, viewSignature()]);
  }}

  // 要素がない場合 (表示する箱が 1 個もない場合) も、反映済みとみなす。
  function isOverviewRenderedSelectionCurrent() {{
    return Boolean(overviewCy) && overviewRenderedSelectionSignature === overviewSelectionSignature();
  }}

  // 「マップが現在の選択を反映済み、または進行中の sync が現在の選択を対象にしているか」。
  // rendered だけを見る isOverviewRenderedSelectionCurrent と異なり、未完了 (Phase B/C 進行中) の
  // pending も考慮する。これにより、進行中 sync が現在選択と異なる対象を目指している間は、
  // 現在選択が偶然 rendered と一致しても再 sync をスキップせず、状態の食い違いを防ぐ。
  function isOverviewSelectionPendingOrRendered() {{
    return (
      overviewCy &&
      overviewCy.elements().length > 0 &&
      overviewPendingSelectionSignature === overviewSelectionSignature()
    );
  }}

  // 選択操作に応じて、非表示の箱のうち復活条件を満たすものを再表示する。
  // 復活条件: 選択中の箱自身、選択中の要素が入る箱、選択中の要素が循環に含まれる場合に限り
  // 同じ循環の各要素が入る箱。「関連する箱」や「関連する要素が入る箱」だけでは
  // 復活しない。戻り値は復活が発生したか。
  function reconcileHiddenOverviewBoxes() {{
    if (hiddenOverviewBoxes.size === 0) return false;
    const related = [selectedBoxId()];
    const element = byId.get(selectedId);
    if (element) {{
      related.push(boxIdOf(element));
      for (const id of cycleElementIds(element)) related.push(boxIdOf(byId.get(id)));
    }}
    const reveal = new Set(related.filter((boxId) => hiddenOverviewBoxes.has(boxId)));
    if (reveal.size === 0) return false;
    for (const boxId of reveal) {{
      const position = hiddenOverviewBoxes.get(boxId);
      hiddenOverviewBoxes.delete(boxId);
      if (position) overviewRestorePositions.set(boxId, position);
    }}
    updateOverviewHiddenNotice();
    return true;
  }}

  function forceRenderOverviewGraph() {{
    if (activeTab === "overviewPanel") renderOverviewGraph({{ force: true }});
  }}

  function renderOverviewGraph(opts) {{
    if (!overviewCy) return;
    // 分け方を変えたときと、最初の表示の途中で表示条件か選択が変わったときは、最初から作り直す。
    const isInitializing = overviewGraph.classList.contains("layout-initializing");
    if (!isInitializing && overviewCy.elements().length === 0 && isOverviewRenderedSelectionCurrent()) return false;
    const mustReset = isInitializing || overviewCy.elements().length === 0 || overviewRenderedBoxMode !== boxMode();
    if (mustReset) {{
      resetOverviewGraph({{ initializeUnselectedFirst: true }});
      return true;
    }}
    if (!(opts && opts.force) && isOverviewSelectionPendingOrRendered()) {{
      return false;
    }}
    const selectionSignature = overviewSelectionSignature();
    const originalOnComplete = opts && typeof opts.onComplete === "function" ? opts.onComplete : null;
    const renderOpts = Object.assign({{}}, opts || {{}});
    const hideDuringUpdate = Boolean(renderOpts.hideDuringUpdate);
    const viewportBeforeUpdate = hideDuringUpdate ? overviewViewport() : null;
    renderOpts.selectionSignature = selectionSignature;
    renderOpts.hideDuringUpdate = hideDuringUpdate;
    renderOpts.onComplete = () => {{
      if (hideDuringUpdate) {{
        scheduleOverviewRelayoutReveal({{ viewport: viewportBeforeUpdate }});
      }}
      if (originalOnComplete) originalOnComplete();
    }};
    if (hideDuringUpdate) {{
      ++overviewRelayoutRevealToken;
      overviewGraph.classList.add("layout-relayouting");
      setOverviewControlsInert(true);
    }}
    syncOverviewElements(buildOverviewElements(), renderOpts);
    return false;
  }}

  async function resetOverviewGraphAsync(token, opts) {{
    await nextOverviewFrame();
    await nextOverviewFrame();
    if (!overviewCy || !isLatestOverviewSync(token)) return false;
    overviewCy.resize();
    overviewCy.elements().remove();
    await nextOverviewFrame();
    if (!overviewCy || !isLatestOverviewSync(token)) return false;
    overviewRenderedBoxMode = boxMode();
    // 表示する箱がないときは、選択中の要素や箱だけを表示する。それもなければ空のままにする。
    const hasBoxes = overviewBoxModel().boxIds.length > 0;
    const initializeUnselectedFirst = Boolean(opts && opts.initializeUnselectedFirst && hasBoxes && selectionSignatureHasSelection(overviewSelectionSignature()));
    const initialSelection = initializeUnselectedFirst ? overviewEmptySelection() : null;
    const elements = await buildOverviewElementsAsync(token, initialSelection);
    if (!elements || !isLatestOverviewSync(token)) return false;
    if (elements.length === 0) {{
      finishOverviewInitialLayout(token, false);
      return true;
    }}
    if (!(await seedOverviewInitialPositionsAsync(elements, token))) return false;
    if (!(await processOverviewChunks(elements, token, (chunk) => {{
      overviewCy.add(chunk);
    }}))) return false;
    if (!overviewCy || !isLatestOverviewSync(token)) return false;
    runOverviewLayout({{
      immediate: true,
      fit: true,
      layoutPasses: 2,
      layoutToken: overviewLayoutToken,
      onComplete: () => {{
        finishOverviewInitialLayout(token, initializeUnselectedFirst);
      }}
    }});
    return true;
  }}

  async function revealOverviewGraphAfterFit(token) {{
    if (!overviewCy || !isLatestOverviewSync(token)) return;
    setOverviewGraphInteractionLocked(false);
    overviewCy.resize();
    fitOverviewGraph();
    await nextOverviewFrame();
    if (!overviewCy || !isLatestOverviewSync(token)) return;
    setOverviewGraphInteractionLocked(false);
    overviewCy.resize();
    fitOverviewGraph();
    overviewRenderedSelectionSignature = overviewSelectionSignature();
    overviewPendingSelectionSignature = overviewRenderedSelectionSignature;
    overviewGraph.classList.remove("layout-initializing");
    overviewGraph.classList.remove("layout-relayouting");
    setOverviewControlsInert(false);
  }}

  function finishOverviewInitialLayout(token, initializeUnselectedFirst) {{
    if (!overviewCy || !isLatestOverviewSync(token)) return;
    overviewLaidOutViewSignature = viewSignature();
    if (!initializeUnselectedFirst) {{
      revealOverviewGraphAfterFit(token);
      return;
    }}
    overviewGraph.classList.add("layout-relayouting");
    const renderOpts = {{
      immediate: false,
      hideDuringUpdate: false,
      selectionSignature: overviewSelectionSignature(),
      // 初期化はユーザーのクリック操作ではないため、状態クラスのフェードを行わない。
      suppressFade: true,
      onComplete: () => {{
        revealOverviewGraphAfterFit(token);
      }}
    }};
    syncOverviewElementsCore(buildOverviewElements(), renderOpts, token);
  }}

  function resetOverviewGraph(opts) {{
    if (!overviewCy) return;
    // 初期化では非表示を解除し、すべての箱を元の状態へ戻す。
    hiddenOverviewBoxes.clear();
    overviewRestorePositions.clear();
    overviewPendingRelayoutNodeIds.clear();
    updateOverviewHiddenNotice();
    const token = ++overviewSyncToken;
    ++overviewLayoutToken;
    // 手動レイアウト実行中の初期化でも実行状態が孤児化しないよう、自前の再ロック前に解放する。
    if (overviewLayoutRunning) setOverviewLayoutRunning(false);
    stopOverviewActiveLayout();
    overviewRenderedSelectionSignature = null;
    overviewPendingSelectionSignature = null;
    overviewVisualStateSignature = null;
    overviewGraph.classList.add("layout-initializing");
    setOverviewControlsInert(true);
    setOverviewGraphInteractionLocked(true);
    ++overviewRelayoutRevealToken;
    overviewLayoutInitialized = false;
    overviewLaidOutViewSignature = null;
    forgetOverviewBoxHomePositions();
    forgetOverviewGrabInterruption();
    stopOverviewPositionAnimation();
    resetOverviewGraphAsync(token, opts || {{}});
  }}

  function abortOverviewInitializationOnTabLeave(previousTab, nextTab) {{
    if (previousTab !== "overviewPanel" || nextTab === "overviewPanel") return;
    if (!overviewCy || !overviewGraph || !overviewGraph.classList.contains("layout-initializing")) return;
    ++overviewSyncToken;
    ++overviewLayoutToken;
    ++overviewRelayoutRevealToken;
    stopOverviewActiveLayout();
    stopOverviewPositionAnimation();
    setOverviewLayoutRunning(false);
    overviewCy.elements().remove();
    overviewRenderedSelectionSignature = null;
    overviewPendingSelectionSignature = null;
    overviewVisualStateSignature = null;
    overviewLayoutInitialized = false;
    forgetOverviewBoxHomePositions();
    overviewPendingRelayoutNodeIds.clear();
    setOverviewControlsInert(true);
    setOverviewGraphInteractionLocked(true);
  }}

  // ホイールの量に比例して、カーソルの位置を中心に拡大と縮小をする。
  // Cytoscape.js は、マウスのホイールの量だけを小さい値に置き換えるため、
  // マウスとトラック パッドの両方に合う wheelSensitivity がない。
  // see: https://github.com/cytoscape/cytoscape.js/blob/v3.35.1/src/extensions/renderer/base/load-listeners.mjs
  function zoomOverviewByWheel(event) {{
    // ページのスクロール中にマップがカーソルの下へ来たときは、ページのスクロールを続ける。
    if (overviewCy.renderer().scrollingPage) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    // ドラッグの起点がずれないように、ボタンを押している間は拡大も縮小もしない。
    if (event.buttons !== 0) return;
    // deltaMode が 1 のときは、量の単位が行である。
    const pixels = event.deltaMode === 1 ? event.deltaY * 33 : event.deltaY;
    const area = overviewGraph.getBoundingClientRect();
    overviewCy.zoom({{
      level: overviewCy.zoom() * Math.pow(10, pixels / -250 * 0.18),
      renderedPosition: {{
        x: event.clientX - area.left - overviewGraph.clientLeft,
        y: event.clientY - area.top - overviewGraph.clientTop
      }}
    }});
  }}

  function initOverviewGraph() {{
    if (overviewCy || !overviewGraph) return;
    if (typeof cytoscape !== "function") {{
      graphUnavailable(overviewGraph, overviewDetail);
      return;
    }}
    // Cytoscape.js の処理より先に呼ばれるように、cytoscape() より前に登録する。
    overviewGraph.addEventListener("wheel", zoomOverviewByWheel, {{ capture: true, passive: false }});
    // 選択の表示は dep-selected-* のクラスで行うため、Cytoscape の選択の状態は使わない。
    overviewCy = cytoscape({{
      container: overviewGraph,
      elements: [],
      style: graphStyle(),
      autounselectify: true
    }});
    overviewCy.on("tap", "node", (event) => {{
      const node = event.target;
      if (!node.hasClass("dep-box-node")) {{
        selectElement(node.id());
      }} else if (isGroupBox(node.id())) {{
        selectGroup(node.id());
      }} else {{
        selectFile(node.id());
      }}
    }});
    overviewCy.on("tap", "edge", (event) => {{
      const edge = event.target;
      if (edge.data("kind") !== "box-edge") return;
      selectOverviewEdge(edge.data("boxEdgeKey"));
    }});
    overviewCy.on("tap", (event) => {{
      if (event.target !== overviewCy) return;
      if (isOverviewBackgroundTapSuppressed()) return;
      clearOverviewSelection();
    }});
    overviewCy.on("grab", "node", (event) => {{
      handleOverviewNodeGrab(event.target);
    }});
    overviewCy.on("drag", "node", (event) => {{
      handleOverviewNodeDrag(event.target);
    }});
    overviewCy.on("free", "node", (event) => {{
      handleOverviewNodeFree(event.target);
    }});
    function overviewCxtMenuCoords(event) {{
      const originalEvent = event.originalEvent || {{}};
      if (originalEvent.preventDefault) originalEvent.preventDefault();
      let clientX = Number(originalEvent.clientX);
      let clientY = Number(originalEvent.clientY);
      if ((!Number.isFinite(clientX) || !Number.isFinite(clientY)) && event.renderedPosition) {{
        const rect = overviewGraph.getBoundingClientRect();
        clientX = rect.left + event.renderedPosition.x;
        clientY = rect.top + event.renderedPosition.y;
      }}
      return {{ clientX, clientY }};
    }}
    overviewCy.on("cxttap", (event) => {{
      if (event.target !== overviewCy) return;
      const coords = overviewCxtMenuCoords(event);
      if (Number.isFinite(coords.clientX) && Number.isFinite(coords.clientY)) {{
        overviewMenuTargetBox = "";
        showOverviewGraphMenu(coords.clientX, coords.clientY, "background");
      }}
    }});
    overviewCy.on("cxttap", "node.dep-box-node", (event) => {{
      const coords = overviewCxtMenuCoords(event);
      if (Number.isFinite(coords.clientX) && Number.isFinite(coords.clientY)) {{
        overviewMenuTargetBox = event.target.id();
        overviewHideBoxItem.textContent = isGroupBox(overviewMenuTargetBox) ? "このグループを非表示" : "このファイルを非表示";
        showOverviewGraphMenu(coords.clientX, coords.clientY, "node");
      }}
    }});
    overviewGraph.addEventListener("contextmenu", (event) => {{
      event.preventDefault();
    }});
    overviewGraph.addEventListener("mousedown", (event) => {{
      if (event.button !== 1) return;
      event.preventDefault();
    }});
    overviewGraph.addEventListener("auxclick", (event) => {{
      if (event.button !== 1) return;
      event.preventDefault();
      fitOverviewGraph();
    }});
  }}

  function refreshActiveGraph(opts) {{
    if (activeTab === "overviewPanel") {{
      initOverviewGraph();
      // 他タブで選択変更後に全体マップへ遷移した場合も復活条件を評価する。
      const revealed = reconcileHiddenOverviewBoxes();
      // 既にレイアウト済みの全体マップへ別タブから戻る場合は初期化用 immediate を落とすが、
      // マップは最終断面まで隠したまま非アニメーションで選択を反映する。
      // 未初期化 (要素が空) のときだけ immediate のまま resetOverviewGraph へ渡す。
      // 別のタブを開いている間に分け方が変わった場合は、前の分け方の箱を捨てて、最初の表示からやり直す。
      if (overviewCy && overviewRenderedBoxMode !== boxMode()) {{
        overviewCy.elements().remove();
        overviewLayoutInitialized = false;
        forgetOverviewBoxHomePositions();
      }}
      const alreadyLaidOut = Boolean(overviewLayoutInitialized && overviewCy && overviewCy.elements().length > 0);
      const requestedImmediate = Boolean(opts && opts.immediate);
      const immediate = requestedImmediate && !alreadyLaidOut;
      const hideDuringUpdate = requestedImmediate;
      // 初回表示では refresh を 2 フレーム遅延するため、resetOverviewGraph が開始するまでにも
      // 空のキャンバスを露出させない。タブを有効化した時点で初期化中にし、非同期初期化の
      // 完了時だけ revealOverviewGraphAfterFit が解除する。
      if (immediate && overviewCy && overviewCy.elements().length === 0) {{
        overviewGraph.classList.add("layout-initializing");
        setOverviewControlsInert(true);
        setOverviewGraphInteractionLocked(true);
      }}
      // いまの選択を反映済みか、反映の途中なら、マップを隠さずにそのまま見せる。前に戻ったときに隠した
      // ままなら、反映が終わるのを待って見せる。
      if (!revealed && isOverviewSelectionPendingOrRendered()) {{
        if (overviewGraph.classList.contains("layout-relayouting")) scheduleOverviewRelayoutReveal();
        return;
      }}
      if (hideDuringUpdate && overviewCy && overviewCy.elements().length > 0) {{
        ++overviewRelayoutRevealToken;
        overviewGraph.classList.add("layout-relayouting");
        setOverviewControlsInert(true);
      }}
      const requestFrame = window.requestAnimationFrame || window.webkitRequestAnimationFrame || ((callback) => window.setTimeout(() => callback(Date.now()), 16));
      const finishImmediateRefresh = () => {{
        if (!immediate) return;
        if (activeTab === "overviewPanel" && !isOverviewRenderedSelectionCurrent()) {{
          requestFrame(finishImmediateRefresh);
          return;
        }}
        scheduleOverviewRelayoutReveal();
      }};
      const refresh = () => {{
        if (activeTab !== "overviewPanel") {{
          finishImmediateRefresh();
          return;
        }}
        const renderOpts = {{ immediate, hideDuringUpdate, initializeUnselectedFirst: immediate && selectionSignatureHasSelection(overviewSelectionSignature()), onComplete: finishImmediateRefresh, selectionSignature: overviewSelectionSignature(), force: revealed, suppressFade: true }};
        const resetStarted = renderOverviewGraph(renderOpts);
        if (overviewCy && !resetStarted && !renderOpts.layoutStarted) {{
          finishImmediateRefresh();
        }}
      }};
      if (immediate) {{
        requestFrame(() => requestFrame(refresh));
      }} else {{
        requestFrame(refresh);
      }}
    }}
  }}

  function fillOptions() {{
    const addOptions = (values, selects, labelOf) => {{
      for (const value of values) {{
        const option = document.createElement("option");
        option.value = value;
        option.textContent = labelOf ? labelOf(value) : value;
        for (const select of selects) select.appendChild(option.cloneNode(true));
      }}
    }};
    const distinct = (key) => Array.from(new Set(reportElements.map((element) => element[key]))).filter((value) => value !== "");
    addOptions(distinct("level").sort((a, b) => a - b).map(String), [levelFilter, fileLevelFilter], (value) => "level " + value);
    addOptions(distinct("callClass").sort(), [classFilter, fileClassFilter]);
    addOptions(distinct("area").sort(), [areaFilter, fileAreaFilter]);
    addOptions(distinct("file").sort(), [fileFilter]);
  }}

  function matches(element) {{
    const query = search.value.trim().toLowerCase();
    if (query && ![element.name, element.file].concat(element.otherNames).some((value) => value.toLowerCase().includes(query))) return false;
    if (levelFilter.value && String(element.level) !== levelFilter.value) return false;
    if (classFilter.value && element.callClass !== classFilter.value) return false;
    if (staticFilter.value && (element.isStatic ? "yes" : "no") !== staticFilter.value) return false;
    if (areaFilter.value && element.area !== areaFilter.value) return false;
    if (fileFilter.value && element.file !== fileFilter.value) return false;
    return true;
  }}

  function matchesFile(file) {{
    const stats = statsOfFile(file.path);
    const query = fileSearch.value.trim().toLowerCase();
    const searchable = [file.path, file.brief, file.area, countMapText(stats.callClasses)].join(" ").toLowerCase();
    if (query && !searchable.includes(query)) return false;
    if (fileLevelFilter.value && !stats.elements.some((element) => String(element.level) === fileLevelFilter.value)) return false;
    if (fileClassFilter.value && !stats.callClasses[fileClassFilter.value]) return false;
    if (fileStaticFilter.value && (stats.staticCount > 0 ? "yes" : "no") !== fileStaticFilter.value) return false;
    if (fileAreaFilter.value && file.area !== fileAreaFilter.value) return false;
    return true;
  }}

  function matchesGroup(group) {{
    const query = groupSearch.value.trim().toLowerCase();
    return !query || (group.title + " " + group.name).toLowerCase().includes(query);
  }}

  function selectedVisible() {{
    const element = byId.get(selectedId);
    return !element || (view.ids.has(element.id) && matches(element));
  }}

  function selectedFileVisible() {{
    const file = fileByPath.get(selectedFilePath);
    return !file || (view.fileStats.has(file.path) && matchesFile(file));
  }}

  function selectedGroupVisible() {{
    const group = groupById.get(selectedGroupId);
    return !group || (view.groupIds.has(group.id) && matchesGroup(group));
  }}

  function renderNotice() {{
    filterNotice.classList.toggle("visible", !selectedVisible());
  }}

  function renderFileNotice() {{
    fileFilterNotice.classList.toggle("visible", !selectedFileVisible());
  }}

  function renderGroupNotice() {{
    groupFilterNotice.classList.toggle("visible", !selectedGroupVisible());
  }}

  function centerSelectedRow(selectedRow) {{
    const wrap = selectedRow.closest(".dep-table-wrap");
    if (!wrap || wrap.clientHeight === 0) return false;
    const wrapRect = wrap.getBoundingClientRect();
    const rowRect = selectedRow.getBoundingClientRect();
    const currentRowCenter = rowRect.top + rowRect.height / 2;
    const targetCenter = wrapRect.top + wrap.clientHeight / 2;
    wrap.scrollTop += currentRowCenter - targetCenter;
    return true;
  }}

  function syncSelectedRowScroll(forceScroll) {{
    const selectedRow = rows.querySelector("tr.selected");
    if (!selectedRow) {{
      previousSelectedRowVisible = false;
      return;
    }}
    if (forceScroll || !previousSelectedRowVisible) {{
      if (!centerSelectedRow(selectedRow)) {{
        pendingElementListScroll = true;
        return;
      }}
      pendingElementListScroll = false;
    }}
    previousSelectedRowVisible = true;
  }}

  function syncSelectedFileRowScroll(forceScroll) {{
    const selectedRow = fileRows.querySelector("tr.selected");
    if (!selectedRow) {{
      previousSelectedFileRowVisible = false;
      return;
    }}
    if (forceScroll || !previousSelectedFileRowVisible) {{
      if (!centerSelectedRow(selectedRow)) {{
        pendingFileListScroll = true;
        return;
      }}
      pendingFileListScroll = false;
    }}
    previousSelectedFileRowVisible = true;
  }}

  function syncSelectedGroupRowScroll(forceScroll) {{
    const selectedRow = groupRows.querySelector("tr.selected");
    if (!selectedRow) {{
      previousSelectedGroupRowVisible = false;
      return;
    }}
    if (forceScroll || !previousSelectedGroupRowVisible) {{
      if (!centerSelectedRow(selectedRow)) {{
        pendingGroupListScroll = true;
        return;
      }}
      pendingGroupListScroll = false;
    }}
    previousSelectedGroupRowVisible = true;
  }}

  const EMPTY_VIEW_TEXT = "表示する要素がありません。種類と範囲のボタンを確認してください。";

  // 表示中の要素が 1 個もないときは、一覧に案内の行を表示する。絞り込みで 0 行になった場合は表示しない。
  function appendEmptyRow(fragment, columnCount, message) {{
    const tr = document.createElement("tr");
    tr.className = "dep-table-empty";
    tr.innerHTML = "<td colspan=\\"" + columnCount + "\\">" + escapeHtml(message) + "</td>";
    fragment.appendChild(tr);
  }}

  function countWithBreakdown(stats) {{
    if (stats.elements.length === 0) return "0";
    return formatCount(stats.elements.length) + " (" + labeledCounts(stats.kinds, ELEMENT_KINDS) + ")";
  }}

  function renderRows(opts) {{
    const fragment = document.createDocumentFragment();
    if (view.elements.length === 0) appendEmptyRow(fragment, sortButtons.length, EMPTY_VIEW_TEXT);
    for (const element of sortedElements(view.elements.filter(matches))) {{
      const tr = document.createElement("tr");
      tr.setAttribute("data-element-row-id", element.id);
      if (element.id === selectedId) tr.className = "selected";
      tr.innerHTML =
        "<td class=\\"dep-num\\">" + element.level + "</td>" +
        "<td>" + escapeHtml(kindLabel(element)) + "</td>" +
        "<td>" + escapeHtml(scopeLabels.get(element.scope)) + "</td>" +
        "<td>" + escapeHtml(element.name) + "</td>" +
        "<td class=\\"dep-file\\" title=\\"" + escapeHtml(element.file) + "\\">" + escapeHtml(element.file) + "</td>" +
        "<td>" + areaBadge(element.area) + "</td>" +
        "<td>" + (element.isStatic ? "yes" : "") + "</td>" +
        "<td>" + callClassBadge(element.callClass) + "</td>" +
        "<td class=\\"dep-num\\">" + element.dependencyCount + "</td>" +
        "<td class=\\"dep-num\\">" + element.userCount + "</td>" +
        "<td class=\\"dep-num\\">" + element.transitiveUserCount + "</td>" +
        "<td class=\\"dep-num\\">" + element.affectedFileCount + "</td>";
      fragment.appendChild(tr);
    }}
    rows.replaceChildren(fragment);
    renderNotice();
    renderSortMarks(sortButtons, "data-sort-key", sortState);
    syncSelectedRowScroll(Boolean(opts && opts.forceScroll));
  }}

  function renderFileRows(opts) {{
    const fragment = document.createDocumentFragment();
    if (view.elements.length === 0) appendEmptyRow(fragment, fileSortButtons.length, EMPTY_VIEW_TEXT);
    for (const file of sortedFiles(files.filter((item) => view.fileStats.has(item.path) && matchesFile(item)))) {{
      const stats = statsOfFile(file.path);
      const tr = document.createElement("tr");
      tr.setAttribute("data-file-row-path", file.path);
      if (file.path === selectedFilePath) tr.className = "selected";
      tr.innerHTML =
        "<td>" + areaBadge(file.area) + "</td>" +
        "<td class=\\"dep-file\\" title=\\"" + escapeHtml(file.path) + "\\">" + escapeHtml(file.path) + "</td>" +
        "<td>" + escapeHtml(countWithBreakdown(stats)) + "</td>" +
        "<td class=\\"dep-num\\">" + (stats.scopes.public || 0) + "</td>" +
        "<td class=\\"dep-num\\">" + stats.staticCount + "</td>" +
        "<td class=\\"dep-num\\">" + stats.dependencyCount + "</td>" +
        "<td>" + escapeHtml(levelRangeText(stats)) + "</td>" +
        "<td>" + escapeHtml(countMapText(stats.callClasses)) + "</td>";
      fragment.appendChild(tr);
    }}
    fileRows.replaceChildren(fragment);
    renderFileNotice();
    renderSortMarks(fileSortButtons, "data-file-sort-key", fileSortState);
    syncSelectedFileRowScroll(Boolean(opts && opts.forceScroll));
  }}

  function renderGroupRows(opts) {{
    const fragment = document.createDocumentFragment();
    if (groups.length === 0) {{
      appendEmptyRow(fragment, groupSortButtons.length, "グループはありません。");
    }} else if (view.elements.length === 0) {{
      appendEmptyRow(fragment, groupSortButtons.length, EMPTY_VIEW_TEXT);
    }}
    for (const group of sortedGroups(groups.filter((item) => view.groupIds.has(item.id) && matchesGroup(item)))) {{
      const stats = statsOfGroup(group.id);
      const tr = document.createElement("tr");
      tr.setAttribute("data-group-row-id", group.id);
      if (group.id === selectedGroupId) tr.className = "selected";
      tr.innerHTML =
        "<td>" + escapeHtml(group.title) + " <small>" + escapeHtml(group.name) + "</small></td>" +
        "<td>" + escapeHtml(parentTitles(group)) + "</td>" +
        "<td>" + escapeHtml(countWithBreakdown(stats)) + "</td>" +
        "<td class=\\"dep-num\\">" + stats.files.size + "</td>" +
        "<td>" + escapeHtml(labeledCounts(stats.scopes, ELEMENT_SCOPES)) + "</td>";
      fragment.appendChild(tr);
    }}
    groupRows.replaceChildren(fragment);
    renderGroupNotice();
    renderSortMarks(groupSortButtons, "data-group-sort-key", groupSortState);
    syncSelectedGroupRowScroll(Boolean(opts && opts.forceScroll));
  }}

  // 表示条件を変えたときは、表示中のタブの一覧だけを作り直し、ほかの一覧はタブを開いたときに作る。
  const listRenderers = {{ elementListPanel: renderRows, fileListPanel: renderFileRows, groupListPanel: renderGroupRows }};
  const staleListPanels = new Set();

  function renderLists() {{
    for (const panelId of Object.keys(listRenderers)) staleListPanels.add(panelId);
    renderStaleList();
  }}

  function renderStaleList() {{
    if (staleListPanels.delete(activeTab)) listRenderers[activeTab]({{ forceScroll: true }});
  }}

  // 行の内容は選択によって変わらないため、選択を変えたときは、行の強調と案内だけを更新する。
  function refreshRowSelections(opts) {{
    ensureElementRowSelectionRendered();
    ensureFileRowSelectionRendered();
    ensureGroupRowSelectionRendered();
    renderNotice();
    renderFileNotice();
    renderGroupNotice();
    syncSelectedRowScroll(Boolean(opts && opts.scrollElement));
    syncSelectedFileRowScroll(Boolean(opts && opts.scrollFile));
    syncSelectedGroupRowScroll(Boolean(opts && opts.scrollGroup));
  }}

  function ensureRowSelectionRendered(body, attribute, selectedValue) {{
    for (const row of body.querySelectorAll("tr.selected")) {{
      if (row.getAttribute(attribute) !== selectedValue) row.classList.remove("selected");
    }}
    if (!selectedValue) return;
    const row = body.querySelector("[" + attribute + "=\\"" + CSS.escape(selectedValue) + "\\"]");
    if (row) row.classList.add("selected");
  }}

  function ensureElementRowSelectionRendered() {{
    ensureRowSelectionRendered(rows, "data-element-row-id", selectedId);
  }}

  function ensureFileRowSelectionRendered() {{
    ensureRowSelectionRendered(fileRows, "data-file-row-path", selectedFilePath);
  }}

  function ensureGroupRowSelectionRendered() {{
    ensureRowSelectionRendered(groupRows, "data-group-row-id", selectedGroupId);
  }}

  function linkFor(fn, label, source) {{
    const url = source ? (fn.gitUrl || fn.sourceUrl) : fn.htmlUrl;
    if (!url) return "";
    const target = source ? "source-file" : "doxygen-page";
    return "<a href=\\"" + escapeHtml(url) + "\\" target=\\"" + target + "\\">" + escapeHtml(label) + "</a>";
  }}

  // --- make docs 発行ページ (シングルページ md HTML) への page リンク ---
  // ページ種別 (variant) は ja / ja-details / en / en-details など。localStorage に永続化し、
  // 未保存時の既定は「通常 (非 details)」で、言語は自言語が pageLanguages にあれば自言語、
  // なければ en があれば en、それもなければリスト先頭。
  const PAGE_VARIANT_STORAGE_KEY = "doxyfw-dependency-page-variant";

  function defaultPageVariant() {{
    const primary = String(navigator.language || "").split("-")[0].toLowerCase();
    if (pageLanguages.indexOf(primary) !== -1) return primary;
    if (pageLanguages.indexOf("en") !== -1) return "en";
    return pageLanguages[0];
  }}

  function loadPageVariant() {{
    let stored = "";
    try {{
      stored = window.localStorage ? window.localStorage.getItem(PAGE_VARIANT_STORAGE_KEY) || "" : "";
    }} catch (err) {{
      stored = "";
    }}
    if (stored && pageLanguages.indexOf(stored.replace(/-details$/, "")) !== -1) return stored;
    return defaultPageVariant();
  }}

  let pageVariant = loadPageVariant();

  function setPageVariant(variant) {{
    if (variant === pageVariant) return;
    pageVariant = variant;
    try {{
      if (window.localStorage) window.localStorage.setItem(PAGE_VARIANT_STORAGE_KEY, variant);
    }} catch (err) {{
      // localStorage が使えない環境ではページ内のみの設定として扱う。
    }}
    updatePageVariantMenuChecks();
    refreshDetailPanes();
  }}

  function pageUrlForFile(filePath) {{
    if (!filePath) return "";
    if (livedocsPageUrlTemplate) {{
      return livedocsPageUrlTemplate + "/Files/" + filePath + "/";
    }}
    if (!pageUrlTemplate) return "";
    return pageUrlTemplate.replace("{{variant}}", pageVariant) + "/Files/" + filePath + ".html";
  }}

  // 要素の見出しのアンカーは Pandoc の auto identifier (見出しテキストの小文字化)。
  // 同一ページ内の同名見出し衝突時の -N サフィックスは扱わない。
  function pageUrlForElement(element) {{
    const fileUrl = pageUrlForFile(element.file);
    if (!fileUrl) return "";
    // 名前のない enum は、発行ページの見出しの名前が決まらないため、ページの先頭を指す。
    if (element.name.startsWith("(")) return fileUrl;
    // 型と enum の見出しは、名前空間などを含む全体の名前になる。auto identifier は区切りの記号を除く。
    const usesQualifiedName = element.kind === "type" || element.kind === "enum";
    const heading = usesQualifiedName ? element.qualifiedName.replace(/::|\\./g, "") : element.name;
    return fileUrl + "#" + heading.toLowerCase();
  }}

  function pageLinkFor(target, isFile) {{
    if (!pageUrlTemplate && !livedocsPageUrlTemplate) return "";
    const url = isFile ? pageUrlForFile(target.path) : pageUrlForElement(target);
    if (!url) return "";
    return "<a href=\\"" + escapeHtml(url) + "\\" target=\\"doxyfw-dependency-page\\">Page</a>";
  }}

  function linksFor(target, isFile) {{
    return [pageLinkFor(target, isFile), linkFor(target, "Doxygen", false), linkFor(target, "Source", true)].filter(Boolean).join(" / ");
  }}

  // 選択中の要素、箱、線の詳細を、4 つの詳細の欄に表示する。
  function refreshDetailPanes() {{
    const element = byId.get(selectedId);
    renderPane(detail, element ? elementDetailHtml(element) : "", "要素を選択してください。");
    renderPane(fileDetail, selectedFilePath ? fileDetailHtml(selectedFilePath, statsOfFile(selectedFilePath).elements) : "", "ファイルを選択してください。");
    renderPane(
      groupDetail,
      selectedGroupId ? groupDetailHtml(selectedGroupId) : "",
      groups.length > 0 ? "グループを選択してください。" : "グループはありません。"
    );
    let overviewHtml = "";
    if (selectedEdgeKey) {{
      overviewHtml = boxEdgeDetailHtml(selectedEdgeKey);
    }} else if (element) {{
      overviewHtml = elementDetailHtml(element);
    }} else if (selectedGroupId) {{
      overviewHtml = groupDetailHtml(selectedGroupId);
    }} else if (selectedFilePath) {{
      overviewHtml = fileDetailHtml(selectedFilePath, overviewBoxModel().members.get(selectedFilePath) || []);
    }}
    renderPane(overviewDetail, overviewHtml, "箱、要素、線のどれかを選択してください。");
    updateDetailCopyButtons();
  }}

  function renderPane(container, htmlText, emptyText) {{
    container.innerHTML = htmlText || "<p class=\\"dep-empty\\">" + escapeHtml(emptyText) + "</p>";
  }}

  // 詳細の欄の要素、ファイル、グループを押したときに、選択を移す。
  function bindDetailActions(container, options) {{
    container.addEventListener("click", (event) => {{
      const target = event.target.closest("[data-element-id], [data-file-path], [data-group-id]");
      if (!target || !container.contains(target)) return;
      event.preventDefault();
      if (target.hasAttribute("data-element-id")) {{
        selectElement(target.getAttribute("data-element-id"), options.element);
      }} else if (target.hasAttribute("data-file-path")) {{
        selectFile(target.getAttribute("data-file-path"), options.file);
      }} else {{
        selectGroup(target.getAttribute("data-group-id"), options.group);
      }}
    }});
  }}

  function briefHtml(brief) {{
    return brief ? "<p class=\\"dep-brief\\">" + escapeHtml(brief) + "</p>" : "";
  }}

  // [見出し, 内容の HTML] の並びから定義リストを作る。内容が空の項目は出さない。
  function definitionList(items) {{
    return "<dl>" + items
      .filter((item) => item[1] !== "")
      .map((item) => "<dt>" + escapeHtml(item[0]) + "</dt><dd>" + item[1] + "</dd>")
      .join("") + "</dl>";
  }}

  function sortedForDetail(elements) {{
    return elements.slice().sort((a, b) => compareText(a.file, b.file) || compareText(a.name, b.name));
  }}

  function elementItem(element) {{
    const note = element.kind === "function" ? element.file : kindLabel(element) + " " + element.file;
    return "<li>" + elementButton(element) + " <small>" + escapeHtml(note) + "</small></li>";
  }}

  function elementList(ids) {{
    const items = sortedForDetail(ids.map((id) => byId.get(id)).filter(Boolean)).map(elementItem);
    return "<ul>" + items.join("") + "</ul>";
  }}

  function sectionHtml(title, body) {{
    return "<section><strong>" + escapeHtml(title) + "</strong>" + body + "</section>";
  }}

  // 使用先か使用元を、関係の種類ごとの一覧にする。表示中の要素だけを並べ、残りは種類ごとの数を示す。
  function relationSections(element, direction) {{
    const title = direction === "user" ? "使用元" : "使用先";
    const otherIdOf = (edge) => (direction === "user" ? edge.from : edge.to);
    const shown = shownEdgesOf(element.id, direction);
    const sections = [];
    for (const relation of EDGE_RELATIONS) {{
      const ids = shown.filter((edge) => edge.relation === relation.value).map(otherIdOf);
      if (ids.length > 0) sections.push(sectionHtml(title + " (" + relation.label + ")", elementList(ids)));
    }}
    const hidden = ((direction === "user" ? incomingEdges : outgoingEdges).get(element.id) || [])
      .map((edge) => byId.get(otherIdOf(edge)))
      .filter((other) => !view.ids.has(other.id));
    let note = "";
    if (hidden.length > 0) {{
      const counts = {{}};
      for (const other of hidden) counts[other.kind] = (counts[other.kind] || 0) + 1;
      note = (sections.length > 0 ? "ほかに、" : "") + "非表示の要素が " + formatCount(hidden.length) + " 個 (" + labeledCounts(counts, ELEMENT_KINDS) + ")";
      note = "<p class=\\"dep-hidden-count\\">" + escapeHtml(note) + "</p>";
    }}
    if (sections.length === 0) {{
      return sectionHtml(title, note || "<p class=\\"dep-empty\\">" + title + "はありません。</p>");
    }}
    return sections.join("") + note;
  }}

  function cycleElementIds(element) {{
    const cycle = element && element.cycleId ? cycleById.get(element.cycleId) : null;
    return cycle ? cycle.elements : [];
  }}

  function cycleGroupSection(element) {{
    const ids = cycleElementIds(element);
    return ids.length > 0 ? sectionHtml("循環グループ", elementList(ids)) : "";
  }}

  // 値ごとの使用元は、表示条件によらず、すべて表示する。
  function enumValueSection(element) {{
    if (element.kind !== "enum" || !element.enumValues) return "";
    const items = element.enumValues.map((value) => {{
      const definition = value.initializer ? value.name + " = " + value.initializer : value.name;
      const users = value.users || [];
      return "<li><span>" + escapeHtml(definition) + "</span> <small>使用元 " + formatCount(users.length) + "</small>" +
        (users.length > 0 ? elementList(users) : "") + "</li>";
    }});
    return sectionHtml("値", "<ul>" + items.join("") + "</ul>");
  }}

  // このマクロを通る関数の呼び出しを、表示条件によらず、すべて表示する。
  function macroRelaySections(element) {{
    if (!element.isMacroRelay) return "";
    const calls = macroEdges.filter((edge) => (
      edge.relation === "call" && edge.via.includes(element.id) && byId.get(edge.from).kind === "function"
    ));
    const distinct = (ids) => Array.from(new Set(ids));
    return sectionHtml("中継 (このマクロを通って呼び出している関数)", elementList(distinct(calls.map((edge) => edge.from)))) +
      sectionHtml("中継 (呼び出される関数)", elementList(distinct(calls.map((edge) => edge.to))));
  }}

  function externalCalleeSection(element) {{
    const names = element.externalCallees || [];
    if (names.length === 0) return "";
    const items = names.map((callee) => "<li><span class=\\"dep-external-callee\\">" + escapeHtml(callee.name) + "</span></li>");
    return sectionHtml("呼び出し先 (外部)", "<ul>" + items.join("") + "</ul>");
  }}

  function elementKindText(element) {{
    if (element.kind !== "type") return kindLabel(element);
    return element.typeKind + (element.bodyMissing ? " (本体は対象範囲外)" : "");
  }}

  function elementDetailHtml(element) {{
    const isFunction = element.kind === "function";
    const owner = byId.get(element.ownerType);
    const declaredIn = element.declaredIn.map((path) => fileSelectionLink(path, path)).join("、");
    const lead = [
      ["種類", escapeHtml(elementKindText(element))],
      ["範囲", escapeHtml(scopeLabels.get(element.scope)) + (declaredIn ? " (宣言: " + declaredIn + ")" : "")],
      ["level", String(element.level)],
      ["深さ", String(element.depth)],
      ["使用元", formatCount(element.userCount)],
      ["間接使用元", formatCount(element.transitiveUserCount)],
      ["影響ファイル", formatCount(element.affectedFileCount)],
      ["呼び出しの分類", isFunction ? callClassBadge(element.callClass) : ""],
      ["呼び出し種別", isFunction ? escapeHtml(element.callKind) : ""],
      ["別の名前", escapeHtml(element.otherNames.join("、"))],
      ["所属する型", owner ? elementButton(owner) : ""],
      ["全体の名前", element.qualifiedName !== element.name ? escapeHtml(element.qualifiedName) : ""],
      ["グループ", element.groupId ? groupSelectionLink(element.groupId) : ""],
      ["領域", areaBadge(element.area)],
      ["ファイル", fileSelectionLink(element.file, element.file)],
      ["行", escapeHtml(element.line)],
      ["static", element.isStatic ? "yes" : "no"],
      ["リンク", linksFor(element, false)]
    ];
    return "<h2>" + escapeHtml(element.name) + "</h2>" + briefHtml(element.brief) + definitionList(lead) +
      "<div class=\\"dep-neighbors\\">" +
      enumValueSection(element) +
      macroRelaySections(element) +
      relationSections(element, "dependency") +
      externalCalleeSection(element) +
      relationSections(element, "user") +
      cycleGroupSection(element) +
      "</div>";
  }}

  // 箱の中の要素を、種類ごとの一覧にする。
  function memberSections(elements) {{
    if (elements.length === 0) return "<p class=\\"dep-empty\\">表示中の要素はありません。</p>";
    const sections = [];
    for (const kind of ELEMENT_KINDS) {{
      const items = elements
        .filter((element) => element.kind === kind.value)
        .sort((a, b) => compareBaseOrder(a, b))
        .map((element) => "<li>" + elementButton(element) + " <small>" + escapeHtml(element.callClass || scopeLabels.get(element.scope)) + "</small></li>");
      if (items.length > 0) sections.push(sectionHtml(kind.label, "<ul>" + items.join("") + "</ul>"));
    }}
    return "<div class=\\"dep-neighbors\\">" + sections.join("") + "</div>";
  }}

  function statsItems(stats) {{
    return [
      ["要素", escapeHtml(countWithBreakdown(stats))],
      ["範囲", escapeHtml(labeledCounts(stats.scopes, ELEMENT_SCOPES))],
      ["static", String(stats.staticCount)],
      ["使用先", formatCount(stats.dependencyCount)],
      ["level", escapeHtml(levelRangeText(stats))],
      ["呼び出しの分類", escapeHtml(countMapText(stats.callClasses))]
    ];
  }}

  function fileDetailHtml(filePath, elements) {{
    const file = fileByPath.get(filePath);
    return "<h2>" + escapeHtml(shortPath(filePath)) + "</h2>" + briefHtml(file.brief) +
      definitionList([["領域", areaBadge(file.area)], ["ファイル", escapeHtml(filePath)]]
        .concat(statsItems(statsOfFile(filePath)), [["リンク", linksFor(file, true)]])) +
      memberSections(elements);
  }}

  function groupDetailHtml(groupId) {{
    const group = groupById.get(groupId);
    const stats = statsOfGroup(groupId);
    const spannedFiles = Array.from(stats.files).sort(compareText);
    return "<h2>" + escapeHtml(group.title) + "</h2>" + briefHtml(group.brief) +
      definitionList([
        ["グループ名", escapeHtml(group.name)],
        ["親のグループ", group.parents.map(groupSelectionLink).join("、")],
        ["子のグループ", (childGroupIds.get(groupId) || []).map(groupSelectionLink).join("、")]
      ].concat(statsItems(stats), [["リンク", linkFor(group, "Doxygen", false)]])) +
      (spannedFiles.length > 0
        ? sectionHtml("ファイル", "<ul>" + spannedFiles.map((path) => "<li>" + fileSelectionLink(path, path) + "</li>").join("") + "</ul>")
        : "") +
      memberSections(stats.elements);
  }}

  // 要素の組を、マップの線と同じ向きで書く。矢印のない内包は、使う側にひし形を付ける。
  function edgePairHtml(pair) {{
    if (pair.arrow === "user") return elementButton(pair.to) + " -> " + elementButton(pair.from);
    return elementButton(pair.from) + (pair.arrow === "used" ? " -> " : " ◆- ") + elementButton(pair.to);
  }}

  function boxEdgeDetailHtml(edgeKey) {{
    const parts = edgeKey.split("\\n");
    const areaOf = (boxId) => (isGroupBox(boxId) ? "" : " " + areaBadge(fileByPath.get(boxId).area));
    const boxEdge = overviewBoxModel().edgeByKey.get(edgeKey);
    const pairs = (boxEdge ? boxEdge.edges : [])
      .map((edge) => ({{ relation: edge.relation, arrow: edgeArrowOf(edge), from: byId.get(edge.from), to: byId.get(edge.to) }}))
      .sort((a, b) => compareBaseOrder(a.from, b.from) || compareBaseOrder(a.to, b.to));
    const counts = {{}};
    for (const pair of pairs) counts[pair.relation] = (counts[pair.relation] || 0) + 1;
    const sections = EDGE_RELATIONS.map((relation) => {{
      const items = pairs
        .filter((pair) => pair.relation === relation.value)
        .map((pair) => "<li>" + edgePairHtml(pair) + "</li>");
      return items.length > 0 ? sectionHtml(relation.label, "<ul>" + items.join("") + "</ul>") : "";
    }});
    return "<h2>箱の間の依存</h2>" +
      definitionList([
        ["使う側", boxSelectionLink(parts[0]) + areaOf(parts[0])],
        ["使われる側", boxSelectionLink(parts[1]) + areaOf(parts[1])],
        ["件数", formatCount(pairs.length) + (pairs.length > 0 ? " (" + escapeHtml(labeledCounts(counts, EDGE_RELATIONS)) + ")" : "")]
      ]) +
      (pairs.length > 0
        ? "<div class=\\"dep-neighbors\\">" + sections.join("") + "</div>"
        : "<p class=\\"dep-empty\\">表示中の要素の間に依存はありません。</p>");
  }}

  // 選択を変え、一覧、詳細の欄、全体マップ、URL に反映する。
  function applySelection(next, opts) {{
    selectedId = next.elementId || "";
    selectedFilePath = next.filePath || "";
    selectedGroupId = next.groupId || "";
    selectedEdgeKey = next.edgeKey || "";
    reconcileHiddenOverviewBoxes();
    refreshRowSelections(opts);
    refreshDetailPanes();
    updateOverviewSelectionNotice();
    if (opts && opts.panelId) {{
      activateTab(opts.panelId);
    }}
    if (activeTab === "overviewPanel") {{
      renderOverviewGraph();
    }}
    updateUrlHashFromState();
    updateDocumentTitle();
  }}

  function selectElement(id, opts) {{
    const element = byId.get(id);
    if (!element) return;
    if (id === selectedId && !selectedEdgeKey) {{
      ensureElementRowSelectionRendered();
      renderNotice();
      if (reconcileHiddenOverviewBoxes()) forceRenderOverviewGraph();
      if (opts && opts.activateElementList) {{
        pendingElementListScroll = true;
        activateTab("elementListPanel");
      }}
      return;
    }}
    const fromTableRow = Boolean(opts && opts.fromTableRow);
    if (fromTableRow) previousSelectedRowVisible = true;
    applySelection({{ elementId: id, filePath: element.file, groupId: element.groupId }}, {{
      scrollElement: !fromTableRow,
      scrollFile: true,
      scrollGroup: true,
      panelId: opts && opts.activateElementList ? "elementListPanel" : ""
    }});
  }}

  function selectFile(path, opts) {{
    if (!fileByPath.has(path)) return;
    if (path === selectedFilePath && selectedId === "" && selectedGroupId === "" && selectedEdgeKey === "") {{
      ensureFileRowSelectionRendered();
      renderFileNotice();
      if (reconcileHiddenOverviewBoxes()) forceRenderOverviewGraph();
      if (opts && opts.activateFileList) {{
        pendingFileListScroll = true;
        activateTab("fileListPanel");
      }}
      return;
    }}
    const fromFileRow = Boolean(opts && opts.fromFileRow);
    if (fromFileRow) previousSelectedFileRowVisible = true;
    selectBox({{ filePath: path }}, "file", {{ scrollFile: !fromFileRow, panelId: opts && opts.activateFileList ? "fileListPanel" : "" }});
  }}

  function selectGroup(id, opts) {{
    if (!groupById.has(id)) return;
    if (id === selectedGroupId && selectedId === "" && selectedEdgeKey === "") {{
      ensureGroupRowSelectionRendered();
      renderGroupNotice();
      if (reconcileHiddenOverviewBoxes()) forceRenderOverviewGraph();
      if (opts && opts.activateGroupList) {{
        pendingGroupListScroll = true;
        activateTab("groupListPanel");
      }}
      return;
    }}
    const fromGroupRow = Boolean(opts && opts.fromGroupRow);
    if (fromGroupRow) previousSelectedGroupRowVisible = true;
    selectBox({{ groupId: id }}, "group", {{ scrollGroup: !fromGroupRow, panelId: opts && opts.activateGroupList ? "groupListPanel" : "" }});
  }}

  // 全体マップの詳細の欄から、いまの分け方にない箱を選んだ場合は、その箱がある分け方に切り替える。
  function selectBox(next, boxKind, opts) {{
    const boxId = next.filePath || next.groupId;
    if (activeTab === "overviewPanel" && !isBoxInMode(boxId)) {{
      boxModeSetting = boxKind;
      overviewBoxModelCache = null;
      renderViewButtons();
    }}
    applySelection(next, opts);
  }}

  function selectOverviewEdge(edgeKey) {{
    if (!edgeKey) return;
    if (!overviewBoxModel().edgeByKey.has(edgeKey) && !isBoxEdgeInMode(edgeKey)) return;
    applySelection({{ edgeKey: edgeKey }});
  }}

  function clearOverviewSelection() {{
    applySelection({{}});
  }}

  // 選択を解除し、全体マップを最初から作り直す。
  function clearSelection() {{
    selectedId = "";
    selectedFilePath = "";
    selectedGroupId = "";
    selectedEdgeKey = "";
    refreshRowSelections();
    refreshDetailPanes();
    updateOverviewSelectionNotice();
    if (activeTab === "overviewPanel") {{
      resetOverviewGraph();
    }}
    updateUrlHashFromState();
    updateDocumentTitle();
  }}

  function debounce(callback, delayMs) {{
    let timer = null;
    const debounced = () => {{
      if (timer !== null) window.clearTimeout(timer);
      timer = window.setTimeout(() => {{
        timer = null;
        callback();
      }}, delayMs);
    }};
    debounced.cancel = () => {{
      if (timer === null) return;
      window.clearTimeout(timer);
      timer = null;
    }};
    return debounced;
  }}

  const summaryCounts = data.summary || {{}};
  addViewButtons(kindButtons, ELEMENT_KINDS, "data-kind", summaryCounts.kinds, (value) => {{
    setShownFilters(toggledSet(shownKinds, value), shownScopes);
    saveShownKinds();
  }});
  addViewButtons(scopeButtons, ELEMENT_SCOPES, "data-scope", summaryCounts.scopes, (value) => {{
    setShownFilters(shownKinds, toggledSet(shownScopes, value));
    saveShownScopes();
  }});
  view = computeView();
  renderViewButtons();
  renderSummary();
  fillOptions();
  const scheduleRenderRows = debounce(() => renderRows(), 80);
  const scheduleRenderFileRows = debounce(() => renderFileRows(), 80);
  const scheduleRenderGroupRows = debounce(() => renderGroupRows(), 80);
  refreshDetailPanes();
  updateOverviewSelectionNotice();
  applyStateFromUrlHash();
  renderLists();
  window.addEventListener("hashchange", () => {{
    if (applyingUrlHash) return;
    if (window.location.hash === currentUrlHashString()) return;
    applyStateFromUrlHash();
  }});
  const rowSelectEventName = window.PointerEvent ? "pointerdown" : "mousedown";
  rows.addEventListener(rowSelectEventName, (event) => {{
    const row = event.target.closest("[data-element-row-id]");
    if (!row || !rows.contains(row)) return;
    selectElement(row.getAttribute("data-element-row-id"), {{ fromTableRow: true }});
  }});
  groupRows.addEventListener(rowSelectEventName, (event) => {{
    const row = event.target.closest("[data-group-row-id]");
    if (!row || !groupRows.contains(row)) return;
    selectGroup(row.getAttribute("data-group-row-id"), {{ fromGroupRow: true }});
  }});
  bindDetailActions(detail, {{ file: {{ activateFileList: true }}, group: {{ activateGroupList: true }} }});
  bindDetailActions(fileDetail, {{ element: {{ activateElementList: true }}, group: {{ activateGroupList: true }} }});
  bindDetailActions(groupDetail, {{ element: {{ activateElementList: true }}, file: {{ activateFileList: true }} }});
  bindDetailActions(overviewDetail, {{}});
  fileRows.addEventListener(rowSelectEventName, (event) => {{
    const row = event.target.closest("[data-file-row-path]");
    if (!row || !fileRows.contains(row)) return;
    selectFile(row.getAttribute("data-file-row-path"), {{ fromFileRow: true }});
  }});
  for (const control of [search, levelFilter, classFilter, staticFilter, areaFilter, fileFilter]) {{
    control.addEventListener("input", scheduleRenderRows);
    control.addEventListener("change", scheduleRenderRows);
  }}
  for (const control of [fileSearch, fileLevelFilter, fileClassFilter, fileStaticFilter, fileAreaFilter]) {{
    control.addEventListener("input", scheduleRenderFileRows);
    control.addEventListener("change", scheduleRenderFileRows);
  }}
  groupSearch.addEventListener("input", scheduleRenderGroupRows);

  // 同じ列を続けて押すと昇順と降順を切り替え、別の列を押すと昇順から始める。
  function bindSortButtons(buttons, attribute, currentState, apply) {{
    for (const button of buttons) {{
      button.addEventListener("click", () => {{
        const key = button.getAttribute(attribute);
        const current = currentState();
        apply({{ key, direction: current.key === key && current.direction === "asc" ? "desc" : "asc" }});
      }});
    }}
  }}

  bindSortButtons(sortButtons, "data-sort-key", () => sortState, (next) => {{
    sortState = next;
    renderRows();
  }});
  bindSortButtons(fileSortButtons, "data-file-sort-key", () => fileSortState, (next) => {{
    fileSortState = next;
    renderFileRows();
  }});
  bindSortButtons(groupSortButtons, "data-group-sort-key", () => groupSortState, (next) => {{
    groupSortState = next;
    renderGroupRows();
  }});
  for (const button of tabButtons) {{
    button.addEventListener("click", () => {{
      activateTab(button.getAttribute("data-tab-target"));
    }});
  }}
  overviewFit.addEventListener("click", () => {{
    fitOverviewGraph();
  }});
  overviewRelayout.addEventListener("click", () => {{
    relayoutOverviewGraph();
  }});
  overviewReset.addEventListener("click", () => {{
    resetOverviewGraphState();
  }});
  legendToggle.addEventListener("click", toggleLegend);
  legendCollapse.addEventListener("click", toggleLegendBody);
  legendHeader.addEventListener("pointerdown", (event) => {{
    if (event.button !== 0 || event.target.closest("button")) return;
    const rect = legend.getBoundingClientRect();
    legendDragOffset = {{ x: event.clientX - rect.left, y: event.clientY - rect.top }};
    legendHeader.setPointerCapture(event.pointerId);
    event.preventDefault();
  }});
  legendHeader.addEventListener("pointermove", (event) => {{
    if (legendDragOffset) moveLegend(event.clientX - legendDragOffset.x, event.clientY - legendDragOffset.y);
  }});
  for (const eventName of ["pointerup", "pointercancel"]) {{
    legendHeader.addEventListener(eventName, () => {{
      legendDragOffset = null;
    }});
  }}
  window.addEventListener("resize", keepLegendInWindow);
  for (const button of boxModeButtons) {{
    button.addEventListener("click", () => {{
      const mode = button.getAttribute("data-box-mode");
      setBoxMode(mode);
      storeText(VIEW_STORAGE_KEYS.box, mode);
    }});
  }}
  if (overviewHiddenNotice) {{
    for (const eventName of ["pointerdown", "mousedown", "touchstart", "pointerup", "mouseup"]) {{
      overviewHiddenNotice.addEventListener(eventName, (event) => {{
        event.stopPropagation();
      }});
    }}
    overviewHiddenNotice.addEventListener("click", (event) => {{
      event.preventDefault();
      event.stopPropagation();
      suppressOverviewBackgroundTap();
      revealAllOverviewBoxes();
    }});
  }}
  {{
    const themeOptions = document.getElementById("themeOptions");
    if (themeOptions) {{
      for (const button of themeOptions.querySelectorAll("[data-theme-choice]")) {{
        button.addEventListener("click", () => {{
          setThemeChoice(button.getAttribute("data-theme-choice"));
          closeDownloadMenus(null);
        }});
      }}
      updateThemeMenuChecks();
    }}
    // システムの設定 (保存なし) の間は、OS のテーマ変更へ追従する。
    if (window.matchMedia) {{
      const media = window.matchMedia("(prefers-color-scheme: dark)");
      const followSystem = () => {{
        if (currentThemeChoice() === "system") applyTheme(systemPreferredTheme(), false);
      }};
      if (typeof media.addEventListener === "function") media.addEventListener("change", followSystem);
    }}
  }}
  // 詳細ペインの「コピー」ボタン: 表示内容 (プレーン テキスト) と、現在のタブ・選択状態を
  // 表す URL (正規ハッシュ付き) をクリップボードへコピーする。
  function writeTextToClipboard(text) {{
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {{
      return navigator.clipboard.writeText(text);
    }}
    // 非対応環境向けフォールバック: 一時 textarea を選択して execCommand でコピーする。
    return new Promise((resolve, reject) => {{
      const textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.left = "-9999px";
      document.body.appendChild(textarea);
      textarea.select();
      let succeeded = false;
      try {{
        succeeded = document.execCommand("copy");
      }} catch (err) {{
        succeeded = false;
      }}
      document.body.removeChild(textarea);
      if (succeeded) {{
        resolve();
      }} else {{
        reject(new Error("execCommand copy failed"));
      }}
    }});
  }}

  // 詳細ペインの表示内容を Markdown へ変換する。構造は 3 ペイン共通:
  //   h2 (タイトル) -> "# "、section 見出しの strong / h3 -> "## "、
  //   dl の dt/dd ペア -> "- dt: dd"、ul/ol の li -> "- "、p -> 素の段落。
  // 見出しの前後には空行を入れ、Markdown として妥当な体裁にする。
  function detailPaneToMarkdown(root, linkTabs) {{
    const lines = [];
    const baseUrl = window.location.href.split("#")[0];
    // 要素、ファイル、グループのリンクの遷移先タブ。既定はそれぞれの一覧だが、全体マップの
    // 詳細ペインからのコピーでは、どれも全体マップ タブを指す。
    const tabs = linkTabs || {{ el: "elements", file: "files", group: "groups" }};
    const labelOf = (el) => (el.textContent || "").replace(/\\s+/g, " ").trim();
    // インライン変換: リンク類は Markdown リンク表現 [text](url) にする。
    //   - data-element-id、data-file-path、data-group-id -> #tab=...&el=... など
    //   - 実 URL を持つアンカー (Doxygen / source) -> a.href で絶対 URL 化
    const selectionAttributes = [["data-element-id", "el"], ["data-file-path", "file"], ["data-group-id", "group"]];
    const inlineTextOf = (el) => {{
      let text = "";
      for (const node of el.childNodes) {{
        if (node.nodeType === Node.TEXT_NODE) {{
          text += node.textContent;
        }} else if (node.nodeType === Node.ELEMENT_NODE && node.tagName !== "UL") {{
          const selection = selectionAttributes.find((item) => node.hasAttribute(item[0]));
          if (selection) {{
            const value = encodeURIComponent(node.getAttribute(selection[0]));
            text += "[" + labelOf(node) + "](" + baseUrl + "#tab=" + tabs[selection[1]] + "&" + selection[1] + "=" + value + ")";
          }} else if (node.tagName === "A" && (node.getAttribute("href") || "") !== "" && node.getAttribute("href") !== "#") {{
            text += "[" + labelOf(node) + "](" + node.href + ")";
          }} else {{
            text += inlineTextOf(node);
          }}
        }}
      }}
      return text;
    }};
    const textOf = (el) => inlineTextOf(el).replace(/\\s+/g, " ").trim();
    const pushBlank = () => {{
      if (lines.length > 0 && lines[lines.length - 1] !== "") lines.push("");
    }};
    const pushHeading = (prefix, el) => {{
      const text = textOf(el);
      if (!text) return;
      pushBlank();
      lines.push(prefix + " " + text);
      lines.push("");
    }};
    // enum の値ごとの使用元のように、項目の中に一覧がある場合は、字下げして続ける。
    const pushList = (list, indent) => {{
      for (const li of list.children) {{
        lines.push(indent + "- " + textOf(li));
        for (const nested of li.children) {{
          if (nested.tagName === "UL") pushList(nested, indent + "  ");
        }}
      }}
    }};
    const walk = (node) => {{
      for (const child of node.children) {{
        const tag = child.tagName;
        if (tag === "H2") {{
          pushHeading("#", child);
        }} else if (tag === "H3" || tag === "STRONG") {{
          pushHeading("##", child);
        }} else if (tag === "P") {{
          const text = textOf(child);
          if (text) {{
            pushBlank();
            lines.push(text);
          }}
        }} else if (tag === "DL") {{
          pushBlank();
          let term = "";
          for (const item of child.children) {{
            if (item.tagName === "DT") {{
              term = textOf(item);
            }} else if (item.tagName === "DD") {{
              lines.push("- " + term + ": " + textOf(item));
            }}
          }}
        }} else if (tag === "UL" || tag === "OL") {{
          pushBlank();
          pushList(child, "");
        }} else {{
          walk(child);
        }}
      }}
    }};
    walk(root);
    while (lines.length > 0 && lines[lines.length - 1] === "") lines.pop();
    return lines.join("\\n");
  }}

  function showCopyFeedback(button, label) {{
    const original = button.textContent;
    button.textContent = label;
    button.disabled = true;
    button.dataset.copyFeedback = "1";
    window.setTimeout(() => {{
      button.textContent = original;
      delete button.dataset.copyFeedback;
      // 表示復帰時の活性状態は現在の選択状態に従う。
      updateDetailCopyButtons();
    }}, 1500);
  }}

  // 非選択状態ではコピー ボタンを非活性にする。ペインごとの活性条件:
  //   detail (要素一覧) = 要素選択中、fileDetail (ファイル一覧) = ファイル表示中、
  //   groupDetail (グループ一覧) = グループ表示中、overviewDetail (全体マップ) = 要素、箱、線のどれか選択中。
  function updateDetailCopyButtons() {{
    const enabledBySource = {{
      detail: Boolean(selectedId),
      fileDetail: Boolean(selectedFilePath),
      groupDetail: Boolean(selectedGroupId),
      overviewDetail: Boolean(selectedId || selectedFilePath || selectedGroupId || selectedEdgeKey)
    }};
    for (const button of document.querySelectorAll(".dep-detail-copy")) {{
      if (button.dataset.copyFeedback === "1") continue;
      const source = button.getAttribute("data-copy-source") || "";
      button.disabled = !enabledBySource[source];
    }}
  }}

  for (const button of document.querySelectorAll(".dep-detail-copy")) {{
    button.addEventListener("click", () => {{
      const source = document.getElementById(button.getAttribute("data-copy-source") || "");
      if (!source) return;
      // 全体マップの詳細ペインからのコピーでは、どのリンクも全体マップ タブを指す。
      const linkTabs = button.getAttribute("data-copy-source") === "overviewDetail"
        ? {{ el: "overview", file: "overview", group: "overview" }}
        : null;
      const url = window.location.href.split("#")[0] + currentUrlHashString();
      const text = detailPaneToMarkdown(source, linkTabs) + "\\n\\n## 依存関係レポートへのリンク\\n\\n<" + url + ">\\n";
      writeTextToClipboard(text)
        .then(() => showCopyFeedback(button, "コピーしました"))
        .catch(() => showCopyFeedback(button, "コピーできません"));
    }});
  }}
  updateDetailCopyButtons();
  if (overviewGraphMenu) {{
    overviewGraphMenu.addEventListener("contextmenu", (event) => {{
      event.preventDefault();
    }});
    overviewGraphMenu.addEventListener("click", (event) => {{
      const button = event.target.closest("button");
      if (!button) return;
      const scope = button.getAttribute("data-svg-scope");
      const pngScope = button.getAttribute("data-png-scope");
      const userDepth = button.getAttribute("data-user-depth");
      const dependencyDepth = button.getAttribute("data-dependency-depth");
      if (scope) {{
        downloadOverviewSvg(scope);
      }} else if (pngScope) {{
        downloadOverviewPng(pngScope);
      }} else if (userDepth !== null) {{
        setOverviewDepth("user", userDepth);
      }} else if (dependencyDepth !== null) {{
        setOverviewDepth("dependency", dependencyDepth);
      }} else {{
        if (!handleOverviewGraphMenuAction(button.getAttribute("data-action"))) return;
      }}
      hideOverviewGraphMenu();
    }});
    document.addEventListener("click", (event) => {{
      if (!overviewGraphMenu.contains(event.target)) hideOverviewGraphMenu();
    }});
    document.addEventListener("keydown", (event) => {{
      if (event.key === "Escape") hideOverviewGraphMenu();
    }});
    window.addEventListener("resize", hideOverviewGraphMenu);
    window.addEventListener("scroll", hideOverviewGraphMenu, true);
  }}
  function clearElementFilters() {{
    search.value = "";
    levelFilter.value = "";
    classFilter.value = "";
    staticFilter.value = "";
    areaFilter.value = "";
    fileFilter.value = "";
    renderRows();
  }}

  function clearFileListFilters() {{
    fileSearch.value = "";
    fileLevelFilter.value = "";
    fileClassFilter.value = "";
    fileStaticFilter.value = "";
    fileAreaFilter.value = "";
    renderFileRows();
  }}

  function clearGroupListFilters() {{
    groupSearch.value = "";
    renderGroupRows();
  }}

  // 選択中の行が表に現れるように、種類と範囲のボタンを押した状態にする。要素を選択中なら、その要素の
  // 種類と範囲とする。ファイルかグループだけを選択中なら、その中の要素の種類と範囲とする。
  function showKindsAndScopesOf(elements) {{
    const isHidden = elements.length > 0 && !elements.some((element) => view.ids.has(element.id));
    if (!isHidden) return;
    setShownFilters(
      new Set([...shownKinds, ...elements.map((element) => element.kind)]),
      new Set([...shownScopes, ...elements.map((element) => element.scope)])
    );
    saveShownKinds();
    saveShownScopes();
  }}

  function selectedRowElements() {{
    if (selectedId) return [byId.get(selectedId)];
    if (selectedFilePath) return reportElements.filter((element) => element.file === selectedFilePath);
    if (!selectedGroupId) return [];
    const descendants = reportElements.filter((element) => element.groupId && groupsWithAncestors([element.groupId]).has(selectedGroupId));
    const own = descendants.filter((element) => element.groupId === selectedGroupId);
    return own.length > 0 ? own : descendants;
  }}

  clearFilters.addEventListener("click", clearElementFilters);
  clearFileFilters.addEventListener("click", clearFileListFilters);
  clearGroupFilters.addEventListener("click", clearGroupListFilters);
  clearHiddenElementFilters.addEventListener("click", () => {{
    showKindsAndScopesOf(selectedRowElements());
    clearElementFilters();
  }});
  clearHiddenFileFilters.addEventListener("click", () => {{
    showKindsAndScopesOf(selectedRowElements());
    clearFileListFilters();
  }});
  clearHiddenGroupFilters.addEventListener("click", () => {{
    showKindsAndScopesOf(selectedRowElements());
    clearGroupListFilters();
  }});

  function closeDownloadMenus(exceptMenu) {{
    for (const menu of document.querySelectorAll(".dep-download-menu.open")) {{
      if (menu === exceptMenu) continue;
      menu.classList.remove("open");
      const button = menu.querySelector(".dep-download-menu-button");
      const items = menu.querySelector(".dep-download-menu-items");
      if (button) button.setAttribute("aria-expanded", "false");
      if (items) items.hidden = true;
    }}
  }}

  for (const menu of document.querySelectorAll(".dep-download-menu")) {{
    const button = menu.querySelector(".dep-download-menu-button");
    const items = menu.querySelector(".dep-download-menu-items");
    if (!button || !items) continue;
    button.addEventListener("click", () => {{
      const willOpen = !menu.classList.contains("open");
      closeDownloadMenus(menu);
      menu.classList.toggle("open", willOpen);
      button.setAttribute("aria-expanded", willOpen ? "true" : "false");
      items.hidden = !willOpen;
    }});
  }}

  document.addEventListener("click", (event) => {{
    if (event.target.closest(".dep-download-menu")) return;
    closeDownloadMenus(null);
  }});

  // 設定メニュー (ページ種別)。pageUrlTemplate が無いレポートでは非表示のまま。
  const pageVariantOptions = document.getElementById("pageVariantOptions");

  function pageVariantList() {{
    const variants = [];
    for (const lang of pageLanguages) {{
      variants.push(lang);
      variants.push(lang + "-details");
    }}
    return variants;
  }}

  function updatePageVariantMenuChecks() {{
    if (!pageVariantOptions) return;
    for (const button of pageVariantOptions.querySelectorAll("[data-page-variant]")) {{
      button.classList.toggle("checked", button.getAttribute("data-page-variant") === pageVariant);
    }}
  }}

  // 設定メニュー自体は常時表示 (テーマ設定があるため)。ページ種別セクションのみ
  // 発行用 pageUrlTemplate があり、動的発行専用 URL でないレポートで表示する。
  const pageVariantSection = document.getElementById("pageVariantSection");
  if (pageVariantSection && pageVariantOptions && pageUrlTemplate && !livedocsPageUrlTemplate) {{
    pageVariantSection.hidden = false;
    for (const variant of pageVariantList()) {{
      const button = document.createElement("button");
      button.type = "button";
      button.className = "dep-menu-option";
      button.setAttribute("data-page-variant", variant);
      button.textContent = variant;
      button.addEventListener("click", () => {{
        setPageVariant(variant);
        closeDownloadMenus(null);
      }});
      pageVariantOptions.appendChild(button);
    }}
    updatePageVariantMenuChecks();
  }}

  const ELEMENT_CSV_FIELDS = [
    "kind",
    "typeKind",
    "name",
    "qualifiedName",
    "otherNames",
    "scope",
    "level",
    "depth",
    "cycleId",
    "cycleSize",
    "isStatic",
    "isMacroRelay",
    "area",
    "file",
    "line",
    "declaredIn",
    "groupId",
    "groupTitle",
    "dependencyCount",
    "userCount",
    "transitiveUserCount",
    "affectedFileCount",
    "callClass",
    "callKind",
    "calleeCount",
    "callerCount",
    "crossFileCalleeCount",
    "id",
    "htmlUrl",
    "sourceUrl",
    "gitUrl",
    "brief"
  ];

  const EDGE_CSV_FIELDS = [
    "fromKind",
    "fromName",
    "fromFile",
    "toKind",
    "toName",
    "toFile",
    "relation",
    "viaMacro",
    "callKind",
    "fromId",
    "toId"
  ];

  const GROUP_CSV_FIELDS = [
    "name",
    "title",
    "parentId",
    "parentTitle",
    "elementCount",
    "kinds",
    "scopes",
    "fileCount",
    "id",
    "htmlUrl",
    "brief"
  ];

  const FILE_CSV_FIELDS = [
    "path",
    "area",
    "elementCount",
    "kinds",
    "scopes",
    "staticCount",
    "dependencyCount",
    "levels",
    "callClasses",
    "brief",
    "htmlUrl",
    "sourceUrl",
    "gitUrl"
  ];

  // CSV に書く値にする。生成時に出力する CSV (generate-dependency-report.py の csv_value) と同じ規則とする。
  function csvValue(value) {{
    if (Array.isArray(value)) return value.join(";");
    if (value === null || typeof value !== "object") return value;
    // 整数の形のキー (level) もあるため、オブジェクトを作り直さず、文字順に並べて組み立てる。
    return "{{" + Object.keys(value).sort().map((key) => JSON.stringify(key) + ":" + JSON.stringify(value[key])).join(",") + "}}";
  }}

  function csvCell(value) {{
    if (value === null || value === undefined) return "";
    const textValue = String(value);
    if (/[",\\r\\n]/.test(textValue)) {{
      return "\\"" + textValue.replace(/"/g, "\\"\\"") + "\\"";
    }}
    return textValue;
  }}

  function csvText(fieldNames, rows) {{
    const lines = [fieldNames.map(csvCell).join(",")];
    for (const row of rows || []) {{
      lines.push(fieldNames.map((field) => csvCell(csvValue(row[field]))).join(","));
    }}
    return lines.join("\\r\\n") + "\\r\\n";
  }}

  function generatedEdgeCsvRows() {{
    const compareCode = (a, b) => (a < b ? -1 : (a > b ? 1 : 0));
    return edges.concat(macroEdges).map((edge) => {{
      const source = byId.get(edge.from);
      const target = byId.get(edge.to);
      return {{
        fromKind: source.kind,
        fromName: source.name,
        fromFile: source.file,
        toKind: target.kind,
        toName: target.name,
        toFile: target.file,
        relation: edge.relation,
        viaMacro: (edge.via || []).map((id) => byId.get(id).name),
        callKind: edge.callKind,
        fromId: edge.from,
        toId: edge.to
      }};
    }}).sort((a, b) => compareCode(a.fromFile, b.fromFile) || compareCode(a.fromId, b.fromId) || compareCode(a.toId, b.toId));
  }}

  function generatedGroupCsvRows() {{
    return groups.map((group) => Object.assign({{}}, group, {{
      parentId: group.parents,
      parentTitle: group.parents.map((id) => groupById.get(id).title)
    }}));
  }}

  function generatedDownloadText(kind) {{
    if (kind === "json") {{
      return JSON.stringify(data, null, 2) + "\\n";
    }}
    if (kind === "elements-csv") {{
      return csvText(ELEMENT_CSV_FIELDS, reportElements);
    }}
    if (kind === "edges-csv") {{
      return csvText(EDGE_CSV_FIELDS, generatedEdgeCsvRows());
    }}
    if (kind === "groups-csv") {{
      return csvText(GROUP_CSV_FIELDS, generatedGroupCsvRows());
    }}
    if (kind === "files-csv") {{
      return csvText(FILE_CSV_FIELDS, files);
    }}
    return null;
  }}

  function generatedDownloadBlob(link) {{
    const kind = link.getAttribute("data-download-kind") || "";
    let text = generatedDownloadText(kind);
    if (text === null) return null;
    if (link.getAttribute("data-download-bom") === "true") {{
      text = "\\ufeff" + text;
    }}
    return new Blob([text], {{ type: "application/octet-stream" }});
  }}

  function triggerBlobDownload(blob, name) {{
    const url = URL.createObjectURL(new Blob([blob], {{ type: "application/octet-stream" }}));
    const tmp = document.createElement("a");
    tmp.href = url;
    tmp.setAttribute("download", name);
    document.body.appendChild(tmp);
    tmp.click();
    document.body.removeChild(tmp);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }}

  for (const link of document.querySelectorAll(".dep-download")) {{
    link.addEventListener("click", (ev) => {{
      const menu = link.closest(".dep-download-menu");
      if (menu) closeDownloadMenus(null);
      const href = link.getAttribute("href");
      if (!href) return;
      const name = link.getAttribute("data-download-name") || href.split("/").pop();
      const fallbackDownload = () => {{
        const generatedBlob = generatedDownloadBlob(link);
        if (generatedBlob) {{
          triggerBlobDownload(generatedBlob, name);
          return;
        }}
        window.location.href = href;
      }};
      ev.preventDefault();
      if (window.location.protocol !== "http:" && window.location.protocol !== "https:") {{
        fallbackDownload();
        return;
      }}
      fetch(href, {{ cache: "no-store" }})
        .then((res) => {{
          if (!res.ok) throw new Error("HTTP " + res.status);
          return res.blob();
        }})
        .then((blob) => {{
          triggerBlobDownload(blob, name);
        }})
        .catch(() => {{
          fallbackDownload();
        }});
    }});
  }}

  // テスト専用フック。読み込み前に window.__DEP_REPORT_TEST__ を true に設定した場合のみ
  // 公開する。通常の閲覧時はグローバルを汚さない。Puppeteer による全体マップの
  // インタラクション検証 (Phase A 同期反映 / Phase C 遅延) に用いる。
  if (window.__DEP_REPORT_TEST__) {{
    window.depReportOverviewTestApi = {{
      activateOverview: () => activateTab("overviewPanel"),
      isReady: () => Boolean(overviewCy) && overviewCy.elements().length > 0 && isOverviewRenderedSelectionCurrent(),
      isInitializing: () => Boolean(overviewGraph && overviewGraph.classList.contains("layout-initializing")),
      isLayoutRunning: () => Boolean(overviewLayoutRunning) || Boolean(overviewActiveLayout) || Boolean(overviewPositionAnimation && overviewPositionAnimation.active),
      layoutRunCount: () => overviewLayoutRunCount,
      lastLayoutNodeCount: () => overviewLastLayoutNodeCount,
      lastLayoutDurationMs: () => overviewLastLayoutDurationMs,
      totalNodeCount: () => (overviewCy ? overviewCy.nodes().length : 0),
      // 現在の可視状態で、全子ノードを対象に 1 回レイアウトを実行し、投入ノード数と
      // 純計算時間を返す。scope=true で部分コレクション経路、false で全グラフ経路。
      // 部分コレクション化の改善効果 (投入ノード数・時間の削減) を同一条件で比較するための
      // テスト専用フック。視覚結果は問わない (anchorCenters なしで走らせる)。
      measureLayoutForTest: (scope) => new Promise((resolve) => {{
        if (!overviewCy) {{ resolve(null); return; }}
        const movingNodeIds = new Set(overviewCy.nodes(":child").map((node) => node.id()));
        runOverviewLayout({{
          movingNodeIds,
          immediate: true,
          fullConvergence: true,
          unlockAllDuringLayout: true,
          scopeToVisibleChildren: Boolean(scope),
          onComplete: () => resolve({{
            nodeCount: overviewLastLayoutNodeCount,
            durationMs: overviewLastLayoutDurationMs
          }})
        }});
      }}),
      selectFile: (path) => selectFile(path),
      selectElement: (id) => selectElement(id),
      selectEdge: (id) => selectOverviewEdge(id),
      boxEdgeKeys: () => Array.from(overviewBoxModel().edgeByKey.keys()),
      selectGroup: (id) => selectGroup(id),
      boxMode: () => boxMode(),
      boxIds: () => (overviewCy ? overviewCy.nodes(".dep-box-node").map((node) => node.id()) : []),
      elementIds: () => (overviewCy ? overviewCy.nodes(".dep-element-node").map((node) => node.id()) : []),
      gridElementCount: () => OVERVIEW_GRID_ELEMENT_COUNT,
      animationTargetOf: (id) => (overviewPositionAnimation ? overviewPositionAnimation.targetPositions.get(id) || null : null),
      downloadText: (kind) => generatedDownloadText(kind),
      clearSelection: () => clearOverviewSelection(),
      hideBox: (id) => hideOverviewBox(id),
      revealAll: () => revealAllOverviewBoxes(),
      hiddenBoxes: () => Array.from(hiddenOverviewBoxes.keys()),
      hiddenNoticeVisible: () => Boolean(overviewHiddenNotice && overviewHiddenNotice.classList.contains("visible")),
      hiddenNoticeRect: () => {{
        if (!overviewHiddenNotice) return null;
        const rect = overviewHiddenNotice.getBoundingClientRect();
        return {{ left: rect.left, top: rect.top, width: rect.width, height: rect.height }};
      }},
      resetGraph: () => resetOverviewGraphState(),
      setOverviewDepth: (kind, value) => setOverviewDepth(kind, value),
      overviewDepthSettings: () => ({{ user: overviewDepthAttrValue(overviewUserDepth), dependency: overviewDepthAttrValue(overviewDependencyDepth) }}),
      overviewDepthMenuChecked: () => {{
        if (!overviewGraphMenu) return null;
        applyOverviewGraphMenuScope("background");
        const checkedOf = (attribute) => {{
          const item = overviewGraphMenu.querySelector("[" + attribute + "].checked");
          return item ? item.getAttribute(attribute) : null;
        }};
        return {{ user: checkedOf("data-user-depth"), dependency: checkedOf("data-dependency-depth") }};
      }},
      renderedSignature: () => overviewRenderedSelectionSignature,
      pendingSignature: () => overviewPendingSelectionSignature,
      currentSignature: () => overviewSelectionSignature(),
      viewport: () => overviewViewport(),
      lastClassUpdatePlan: () => overviewLastClassUpdatePlan,
      activateElementList: () => activateTab("elementListPanel"),
      activateFileList: () => activateTab("fileListPanel"),
      activateGroupList: () => activateTab("groupListPanel"),
      isRelayoutHidden: () => Boolean(overviewGraph && overviewGraph.classList.contains("layout-relayouting")),
      isPositionAnimationActive: () => Boolean(overviewPositionAnimation && overviewPositionAnimation.active),
      classesOf: (id) => {{
        if (!overviewCy) return null;
        const element = overviewCy.getElementById(id);
        return element && element.length ? element.classes() : null;
      }},
      styleOf: (id, names) => {{
        if (!overviewCy) return null;
        const element = overviewCy.getElementById(id);
        if (!element || !element.length) return null;
        const result = {{}};
        for (const name of (names || [])) {{
          result[name] = graphStyleValue(element, name, "");
        }}
        return result;
      }},
      edgeIds: () => (overviewCy ? overviewCy.edges().map((edge) => edge.id()) : []),
      elementCount: () => (overviewCy ? overviewCy.elements().length : 0),
      buildSvg: (scope) => buildOverviewSvg(scope || "full"),
      svgDrawOrder: () => overviewSvgElements("full").map((element) => element.id()),
      applyThemeForTest: (theme) => applyTheme(theme, false),
      nodeIds: () => (overviewCy ? overviewCy.nodes().map((node) => node.id()) : []),
      childPositions: (parentId) => {{
        if (!overviewCy) return null;
        const parent = overviewCy.getElementById(parentId);
        if (!parent || !parent.length) return null;
        return parent.children().map((child) => {{
          const position = child.position();
          return {{ id: child.id(), x: Math.round(position.x), y: Math.round(position.y) }};
        }});
      }},
      renderedPositionOf: (id) => {{
        if (!overviewCy) return null;
        const element = overviewCy.getElementById(id);
        if (!element || !element.length) return null;
        const rendered = element.renderedPosition();
        const rect = overviewGraph.getBoundingClientRect();
        return {{ x: rect.left + rendered.x, y: rect.top + rendered.y }};
      }},
      renderedBoundingBoxOf: (id) => {{
        if (!overviewCy) return null;
        const element = overviewCy.getElementById(id);
        if (!element || !element.length) return null;
        const box = element.renderedBoundingBox({{ includeLabels: true, includeOverlays: false }});
        return {{ x1: box.x1, y1: box.y1, x2: box.x2, y2: box.y2, w: box.w, h: box.h }};
      }},
      graphSize: () => overviewCy ? {{ width: overviewCy.width(), height: overviewCy.height() }} : null,
      positionOf: (id) => {{
        if (!overviewCy) return null;
        const element = overviewCy.getElementById(id);
        if (!element || !element.length) return null;
        const position = element.position();
        return {{ x: position.x, y: position.y }};
      }}
    }};
  }}
}}());
</script>
</body>
</html>
"""
    (output_dir / "index.html").write_text(html_text, encoding="utf-8")


def copy_graph_assets(output_dir: Path) -> None:
    for asset_name in GRAPH_ASSETS:
        source = SCRIPT_DIR / asset_name
        if not source.is_file():
            raise FileNotFoundError(f"graph asset not found: {source}")
        shutil.copyfile(source, output_dir / asset_name)


def generate_report(
    xml_dir: Path,
    output_dir: Path,
    category_id: str,
    source_dir: Optional[Path] = None,
    page_template: str = "",
    page_langs: Optional[List[str]] = None,
) -> Dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    data = build_report_data(xml_dir, output_dir, category_id, source_dir)
    # make docs (docsfw) が発行するシングルページ md HTML への URL テンプレート。
    # "{variant}" プレースホルダーを ja / ja-details 等のページ種別で置換して使う。
    # 空のときはページ リンク機能を無効にする (従来表示)。
    data["pageUrlTemplate"] = page_template or ""
    data["pageLanguages"] = list(page_langs) if page_langs else []
    write_data_js(output_dir, data)
    write_data_json(output_dir, data)
    write_csv(output_dir, data)
    write_html(output_dir, category_id, collect_git_info(source_dir))
    copy_graph_assets(output_dir)
    return data


def main(argv: List[str]) -> int:
    if len(argv) not in (3, 4, 5, 6, 7):
        print(
            "使用方法: generate-dependency-report.py <xml_directory> <output_directory>"
            " [category_id] [source_directory] [page_url_template] [page_languages]",
            file=sys.stderr,
        )
        return 2

    xml_dir = Path(argv[1])
    output_dir = Path(argv[2])
    category_id = argv[3] if len(argv) >= 4 else ""
    source_dir = Path(argv[4]) if len(argv) >= 5 and argv[4] else None
    page_template = argv[5] if len(argv) >= 6 else ""
    page_langs = argv[6].split() if len(argv) >= 7 and argv[6] else []

    if not xml_dir.is_dir():
        print(f"ERROR: XML directory not found: {xml_dir}", file=sys.stderr)
        return 1

    data = generate_report(xml_dir, output_dir, category_id, source_dir, page_template, page_langs)
    print(
        "Generated dependency report: {} (elements={}, edges={})".format(
            output_dir,
            data["summary"]["elementCount"],
            data["summary"]["edgeCount"],
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
