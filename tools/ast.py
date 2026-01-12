from clang import cindex
import json, os, uuid, re, hashlib, subprocess, tempfile, textwrap, shutil
from pathlib import Path

from agents import function_tool

cindex.Config.set_library_file(os.getenv("LIBCLANG_FILE"))

_INDEX_CACHE = {}
_DEFKIND = {
    cindex.CursorKind.FUNCTION_DECL: "function",
    cindex.CursorKind.VAR_DECL: "var",
    cindex.CursorKind.TYPEDEF_DECL: "typedef",
    cindex.CursorKind.STRUCT_DECL: "struct",
    cindex.CursorKind.ENUM_DECL: "enum",
}

@function_tool
def create_index(repo_root: str, compile_commands: str, clang_args: list[str] = None, max_workers: int = 4):
    """
       Use this tool to create an index of a code repository.
       Args:
           repo_root: The root directory of the code repository.
           compile_commands: The path to the compile commands file.
           clang_args: The arguments to pass to the compiler.
           max_workers: The maximum number of workers to use. Default is 4.
       
       Returns:
           The index_id and the number of translation units.

    """
    idx = cindex.Index.create()
    key = str(uuid.uuid4())
    cc_path = Path(compile_commands)
    if not cc_path.exists():
        raise FileNotFoundError(compile_commands)
    _INDEX_CACHE[key] = {
        "index": idx,
        "repo_root": repo_root,
        "compile_commands": json.loads(Path(compile_commands).read_text()),
        "clang_args": clang_args or []
    }
    return {"index_id": key, "translation_units": len(_INDEX_CACHE[key]["compile_commands"])}

def _tu_for_file(index_id: str, filepath: str):
    ent = _INDEX_CACHE[index_id]
    args = []
    # pull args from compile_commands for this file if present
    for cmd in ent["compile_commands"]:
        if os.path.abspath(cmd["file"]) == os.path.abspath(filepath):
            args = cmd.get("arguments") or cmd.get("command", "").split()
            # strip compiler and -c/-o parts
            args = [a for a in args if not a.endswith((".o",".obj")) and a not in ("-c","-o")]
            break
    args += ent["clang_args"]
    tu = ent["index"].parse(filepath, args=args, options=cindex.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    return tu

@function_tool
def symbol_defs(index_id: str, name_regex: str = "", kinds: list[str] = ["function", "var", "typedef", "struct", "enum"], max_results: int = 256):
    """
       Use this tool to find the symbol definitions in the code repository. Must create an index first using the create_index tool.
       Args:
           index_id: The id of the index.
           name_regex: The regex of the name of the symbol.
           kinds: The kinds of the symbols. Should be a list of the following: function, var, typedef, struct, enum.
           max_results: The maximum number of results to return. Default is 256.
       
       Returns:
           The symbol definitions.
    """
    ent = _INDEX_CACHE[index_id]
    results = []
    pat = re.compile(name_regex) if name_regex else None
    seen = set()

    # walk all files from compile_commands
    for cmd in ent["compile_commands"]:
        f = cmd["file"]
        tu = _tu_for_file(index_id, f)
        for cur in tu.cursor.walk_preorder():
            if cur.location.file is None: 
                continue
            kind = _DEFKIND.get(cur.kind)
            if not kind: 
                continue
            if kinds and kind not in kinds: 
                continue
            if pat and not pat.search(cur.spelling or ""):
                continue
            usr = cur.get_usr() or f"{cur.spelling}@{cur.location.line}:{cur.location.column}"
            if usr in seen: 
                continue
            seen.add(usr)
            results.append({
                "name": cur.spelling,
                "kind": kind,
                "usr": usr,
                "type_spelling": cur.type.spelling or "",
                "file": os.path.relpath(cur.location.file.name, ent["repo_root"]),
                "line": cur.location.line,
                "col": cur.location.column,
                "extent": {
                    "file": os.path.relpath(cur.extent.start.file.name, ent["repo_root"]),
                    "start_line": cur.extent.start.line,
                    "start_col": cur.extent.start.column,
                    "end_line": cur.extent.end.line,
                    "end_col": cur.extent.end.column,
                }
            })
            if len(results) >= max_results:
                return {"items": results}
    return {"items": results}

@function_tool
def find_struct_initializers(index_id: str, type_name: str, member_names: list[str] = None, file_globs: list[str] = None):
    """
       Use this tool to find the struct initializers in the code repository. Must create an index first using the create_index tool.
       Args:
           index_id: The id of the index.
           type_name: The name of the struct.
           member_names: The names of the members of the struct.
           file_globs: The file globs to search.
       
       Returns:
           The struct initializers.
    """
    ent = _INDEX_CACHE[index_id]
    res = []
    for cmd in ent["compile_commands"]:
        f = cmd["file"]
        tu = _tu_for_file(index_id, f)
        for cur in tu.cursor.walk_preorder():
            if cur.kind != cindex.CursorKind.VAR_DECL:
                continue
            if not cur.type or not cur.type.spelling.startswith(type_name):
                continue
            init = cur.get_children()
            members = []
            h = hashlib.sha1()
            for ch in init:
                if ch.kind == cindex.CursorKind.INIT_LIST_EXPR:
                    for di in ch.get_children():
                        if di.kind == cindex.CursorKind.DESIGNATED_INIT_EXPR:
                            fields = [c.spelling for c in di.get_children() if c.spelling]
                            designator = fields[0] if fields else ""
                            val = next((c for c in di.get_children() if c.kind != cindex.CursorKind.FIELD_DECL), None)
                            value_symbol = val.spelling if val and val.spelling else ""
                            if member_names and designator not in member_names:
                                continue
                            members.append({
                                "designator": designator,
                                "value_symbol": value_symbol,
                                "file": os.path.relpath(val.location.file.name, ent["repo_root"]) if val and val.location.file else f,
                                "line": val.location.line if val and val.location.file else 0,
                                "is_function_ptr": bool(value_symbol)
                            })
                            h.update((designator + ":" + value_symbol).encode())
            if members:
                res.append({
                    "symbol": cur.spelling,
                    "file": os.path.relpath(cur.location.file.name, ent["repo_root"]),
                    "line": cur.location.line,
                    "hash": h.hexdigest()[:8],
                    "members": members
                })
    return {"items": res}

_IOC_DIRS = {0:"NONE", 1:"WRITE", 2:"READ", 3:"READWRITE"} 

# allow-list prefixes we keep from compile_commands
_KEEP_PREFIXES = ("-I", "-isystem", "-include", "-D", "-U", "-nostdinc")
# specific single flags we may keep
_KEEP_EXACT   = {"-m32", "-m64", "-target"}
# anything matching these patterns will be dropped
_DROP_PATTERNS = (
    r"^-f", r"^-m", r"^-W", r"^-O\d?", r"^-g", r"^-pg", r"^--param", r"^-pipe",
    r"^-specs=", r"^-fplugin=", r"^-flto", r"^-fuse-ld=", r"^-static.*",
    r"^-Wl,", r"^--sysroot=", r"^-save-temps", r"^-fanalyzer",
)
_DROP_RX = re.compile("|".join(_DROP_PATTERNS))

def _detect_compilers(compile_commands):
    # returns (preferred_compiler, alternate_compiler)
    comp = None
    for cmd in compile_commands:
        argv = cmd.get("arguments") or cmd.get("command", "").split()
        if not argv:
            continue
        cc0 = os.path.basename(argv[0])
        if "clang" in cc0:
            comp = "clang"
            break
        if "gcc" in cc0 or cc0 in ("cc","gcc","aarch64-linux-gnu-gcc"):
            comp = "gcc"
            break
    if comp == "clang":
        return ("clang", "gcc")
    if comp == "gcc":
        return ("gcc", "clang")
    # fallback to system
    return ("clang" if shutil.which("clang") else "gcc",
            "gcc" if shutil.which("gcc") else "clang")

def _sanitize_args(raw_args):
    out = []
    it = iter(raw_args)
    for a in it:
        if a in ("-c", "-o"):
            # skip this and next if -o
            if a == "-o":
                _ = next(it, None)
            continue
        if a.startswith(_KEEP_PREFIXES):
            out.append(a)
            # keep the next token if this flag expects a value (clang accepts joined form; we already have joined)
            continue
        if a in _KEEP_EXACT:
            out.append(a)
            continue
        if _DROP_RX.search(a):
            continue
        # ignore object files and linker inputs
        if a.endswith((".o", ".a", ".so", ".obj", ".rsp")):
            continue
        # pragma: last-resort: drop unknown bare tokens
    return out

def _gather_args(ent):
    # collect args from first TU as seed
    raw = []
    if ent["compile_commands"]:
        anycmd = ent["compile_commands"][0]
        raw = anycmd.get("arguments") or anycmd.get("command", "").split()
    return _sanitize_args(raw)

def _try_compile(compiler, csrc_path, out_path, args, timeout):
    # choose binary and add de-noise flags
    binpath = shutil.which(compiler) or compiler
    # clang tolerates unknown args with -Qunused-arguments, gcc with -Wno-unused-command-line-argument
    extra = []
    if "clang" in compiler:
        extra = ["-Qunused-arguments", "-Wno-unknown-warning-option", "-Wno-unused-command-line-argument"]
    else:
        extra = ["-w"]  # quiet gcc; we already sanitised args
    cmd = [binpath, csrc_path, "-o", out_path] + extra + args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

@function_tool
def eval_constant_expr(index_id: str, expr: str, headers: list[str] = None, extra_defines: list[str] = None,
                       timeout_ms: int = 1000, compiler_preference: str = "auto", sanitize: bool = True):
    """
       Use this tool to evaluate a constant expression in the code repository. Must create an index first using the create_index tool.
       Args:
           index_id: The id of the index.
           expr: The expression to evaluate.
           headers: The headers to include. Should be a list of strings.
           extra_defines: The extra defines to include. Should be a list of strings.
           timeout_ms: The timeout in milliseconds. Default is 1000.
           compiler_preference: The compiler preference. Default is "auto".
           sanitize: Whether to sanitize the arguments. Default is True.
    """
    ent = _INDEX_CACHE[index_id]
    headers = headers or []
    defs = extra_defines or []
    # choose compilers
    pref, alt = _detect_compilers(ent["compile_commands"])
    if compiler_preference in ("gcc","clang"):
        pref, alt = compiler_preference, (alt if alt != compiler_preference else ("clang" if compiler_preference=="gcc" else "gcc"))

    # prepare source
    code = []
    for d in defs:
        code.append(f"#define {d}")
    for h in headers:
        code.append(f"#include <{h}>")
    code.append(textwrap.dedent(f"""
        #include <stdint.h>
        enum {{ __VAL = ({expr}) }};
        static inline int __ioc_dir(unsigned long x)  {{ return (int)((x >> 30) & 0x3); }}
        static inline int __ioc_type(unsigned long x) {{ return (int)((x >> 8) & 0xFF); }}
        static inline int __ioc_nr(unsigned long x)   {{ return (int)(x & 0xFF); }}
        static inline int __ioc_size(unsigned long x) {{ return (int)((x >> 16) & 0x3FFF); }}
    """))
    probe = textwrap.dedent("""
        #include <stdio.h>
        int main(void){
            unsigned long v = (unsigned long)__VAL;
            printf("%lu\\n", v);
            printf("%d %d %d %d\\n", __ioc_dir(v), __ioc_type(v), __ioc_nr(v), __ioc_size(v));
            return 0;
        }
    """)
    # derive args
    args = _gather_args(ent) if sanitize else []
    # always favour include/define args if present in compile_commands; otherwise caller must pass headers/defs
    with tempfile.TemporaryDirectory() as td:
        srcp = os.path.join(td, "eval.c")
        open(srcp, "w").write("\n".join(code) + "\n" + probe)
        outp = os.path.join(td, "a.out")

        # 1st attempt: preferred compiler
        try:
            r1 = _try_compile(pref, srcp, outp, args, timeout_ms/1000.0)
        except subprocess.TimeoutExpired:
            return {"ok": False, "value": 0, "pp_expr": "", "tokens": [], "ioc": {"present": False, "dir": "NONE", "type": 0, "nr": 0, "size": 0}, "notes": ["compile timeout"]}

        if r1.returncode != 0:
            # 2nd attempt: alternate compiler with same args
            try:
                r2 = _try_compile(alt, srcp, outp, args, timeout_ms/1000.0)
            except subprocess.TimeoutExpired:
                r2 = None
            if not r2 or r2.returncode != 0:
                return {
                    "ok": False, "value": 0, "pp_expr": "",
                    "tokens": re.findall(r"[A-Za-z_][A-Za-z0-9_]*", expr),
                    "ioc": {"present": False, "dir": "NONE", "type": 0, "nr": 0, "size": 0},
                    "notes": [r1.stderr[:512]] + (([r2.stderr[:512]] if r2 else []) )
                }

        run = subprocess.run([outp], capture_output=True, text=True, timeout=timeout_ms/1000.0)
        if run.returncode != 0 or not run.stdout.strip():
            return {"ok": False, "value": 0, "pp_expr": "", "tokens": [], "ioc": {"present": False, "dir": "NONE", "type": 0, "nr": 0, "size": 0}, "notes": [run.stderr[:512]]}
        lines = run.stdout.strip().splitlines()
        val = int(lines[0])
        d, t, n, s = [int(x) for x in lines[1].split()]
        ioc = {"present": bool(t or n or s), "dir": _IOC_DIRS.get(d, "NONE"), "type": t, "nr": n, "size": s}
        toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", expr)
        return {"ok": True, "value": val, "pp_expr": "", "tokens": toks, "ioc": ioc, "notes": []}

@function_tool
def scan_switch_cases(index_id: str, function_name: str, var_names: list[str], max_cases: int = 1024):
    """
       Use this tool to scan the switch cases of a given variable in the given function. Must create an index first using the create_index tool.
       Args:
           index_id: The id of the index.
           function_name: The name of the function to scan.
           var_names: The names of the variables to scan. Should be a list of strings.
           max_cases: The maximum number of cases to scan. Default is 1024.
       
       Returns:
           The switch cases.
    """
    ent = _INDEX_CACHE[index_id]
    out = []
    var_set = set(var_names)
    for cmd in ent["compile_commands"]:
        f = cmd["file"]
        tu = _tu_for_file(index_id, f)
        for cur in tu.cursor.walk_preorder():
            if cur.kind == cindex.CursorKind.FUNCTION_DECL and cur.spelling == function_name:
                for node in cur.get_children():
                    if node.kind == cindex.CursorKind.SWITCH_STMT:
                        # find switch condition text
                        cond = next(node.get_children())
                        cond_txt = cond.spelling or ""
                        target = None
                        for vn in var_set:
                            if vn in cond_txt:
                                target = vn
                                break
                        for ch in node.get_children():
                            if ch.kind == cindex.CursorKind.CASE_STMT:
                                lab = next(ch.get_children())
                                macro = lab.spelling or ""
                                val = 0
                                try:
                                    ev = eval_constant_expr(index_id, macro, headers=["linux/ioctl.h","linux/socket.h"])
                                    if ev["ok"]:
                                        val = int(ev["value"])
                                except Exception:
                                    pass
                                out.append({
                                    "var": target or "",
                                    "macro": macro,
                                    "value": val,
                                    "file": os.path.relpath(ch.location.file.name, ent["repo_root"]),
                                    "line_start": ch.extent.start.line,
                                    "line_end": ch.extent.end.line
                                })
                                if len(out) >= max_cases: 
                                    return {"items": out}
    return {"items": out}

@function_tool
def find_calls(index_id: str, callee_regex: str, within_function: str = "", max_results: int = 256):
    """
       Use this tool to find the calls of a given callee in the code repository. Must create an index first using the create_index tool.
       Args:
           index_id: The id of the index.
           callee_regex: The regex of the callee.
           within_function: The name of the function to search within.
           max_results: The maximum number of results to return. Default is 256.
       
       Returns:
           The calls.
    """
    ent = _INDEX_CACHE[index_id]
    pat = re.compile(callee_regex)
    res = []
    for cmd in ent["compile_commands"]:
        f = cmd["file"]
        tu = _tu_for_file(index_id, f)
        for cur in tu.cursor.walk_preorder():
            if cur.kind == cindex.CursorKind.CALL_EXPR:
                callee = cur.displayname.split('(')[0]
                if not pat.search(callee):
                    continue
                # find containing function
                fn = cur.semantic_parent
                while fn and fn.kind != cindex.CursorKind.FUNCTION_DECL:
                    fn = fn.semantic_parent
                if within_function and (not fn or fn.spelling != within_function):
                    continue
                args = [a.spelling or "" for a in cur.get_arguments()]
                res.append({
                    "callee": callee,
                    "file": os.path.relpath(cur.location.file.name, ent["repo_root"]),
                    "line": cur.location.line,
                    "args": args,
                    "enclosing_function": fn.spelling if fn else "",
                    "if_guards": []  # can be filled by walking parents for IF_STMTs
                })
                if len(res) >= max_results:
                    return {"items": res}
    return {"items": res}

ASTTools = [
    create_index,
    symbol_defs,
    find_struct_initializers,
    eval_constant_expr,
    scan_switch_cases,
    find_calls,
]