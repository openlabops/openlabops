# -*- coding: utf-8 -*-
"""
OpenLabOps - L0 輕量模板引擎與條件評估原子模組 (compiler_core)
100% Python 標準庫 (re)，無狀態、零檔案 I/O、零 CLI 耦合 [INV-01]。
"""

import re

_TOKEN_RE = re.compile(r"(\{%-?\s*.*?\s*-?%\}|\{\{\s*.*?\s*\}\})", re.DOTALL)


def regex_replace(s, pattern, replacement):
    """以正則表達式替換字串內容，None 轉空字串。"""
    if s is None:
        return ""
    return re.sub(pattern, replacement, str(s))


def _lookup_path(path_str: str, ctx: dict):
    """在上下文中查找點號路徑或字串字面量，支援 + 字串串接與 .items()"""
    path_str = path_str.strip()
    if "+" in path_str and not (path_str.startswith('"') or path_str.startswith("'")):
        segs = [s.strip() for s in path_str.split("+")]
        return "".join(str(_lookup_path(s, ctx) or "") for s in segs)
    if (path_str.startswith('"') and path_str.endswith('"')) or (path_str.startswith("'") and path_str.endswith("'")):
        return path_str[1:-1]
    if path_str.endswith(".items()"):
        obj = _lookup_path(path_str[:-8], ctx)
        return list(obj.items()) if isinstance(obj, dict) else []
    cur = ctx
    for seg in path_str.split("."):
        if isinstance(cur, dict) and seg in cur:
            cur = cur[seg]
        else:
            return None
    return cur


def _split_top_level_pipes(expr: str):
    """依頂層管線符號 | 切割表達式，忽略引號與括號內的 |。"""
    parts = []
    cur = []
    depth = 0
    in_quote = None
    for ch in expr:
        if in_quote:
            cur.append(ch)
            if ch == in_quote:
                in_quote = None
        else:
            if ch in ('"', "'"):
                in_quote = ch
                cur.append(ch)
            elif ch == "(":
                depth += 1
                cur.append(ch)
            elif ch == ")":
                depth = max(0, depth - 1)
                cur.append(ch)
            elif ch == "|" and depth == 0:
                parts.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
    if cur:
        parts.append("".join(cur).strip())
    return parts


def _stdlib_eval_expr(expr: str, ctx: dict):
    """純標準庫評估模板表達式 (支援行內 if/else 三元運算、點號屬性存取、default、lower、capitalize、upper、regex_replace)"""
    expr = expr.strip()
    m_ternary = re.match(r"^(.*?)\s+if\s+(.*?)\s+else\s+(.*)$", expr)
    if m_ternary:
        true_expr, cond_expr, false_expr = m_ternary.group(1).strip(), m_ternary.group(2).strip(), m_ternary.group(3).strip()
        if _eval_condition(cond_expr, ctx):
            return _stdlib_eval_expr(true_expr, ctx)
        return _stdlib_eval_expr(false_expr, ctx)

    if expr.startswith("(") and expr.endswith(")"):
        expr = expr[1:-1].strip()

    parts = _split_top_level_pipes(expr)
    val = _lookup_path(parts[0], ctx)
    for flt in parts[1:]:
        if flt == "lower" and val is not None:
            val = str(val).lower()
        elif flt == "capitalize" and val is not None:
            val = str(val).capitalize()
        elif flt == "upper" and val is not None:
            val = str(val).upper()
        elif flt.startswith("default(") and flt.endswith(")"):
            if val is None or val == "":
                def_arg = flt[8:-1].strip()
                val = _stdlib_eval_expr(def_arg, ctx) if "|" in def_arg else _lookup_path(def_arg, ctx)
        elif flt.startswith("regex_replace(") and flt.endswith(")"):
            inner = flt[14:-1]
            args = [a.strip().strip('"\'') for a in inner.split(",", 1)]
            if len(args) == 2 and val is not None:
                pattern = args[0].replace("\\\\", "\\")
                val = regex_replace(val, pattern, args[1])
    return "" if val is None else str(val)


def _eval_condition(cond_str: str, ctx: dict) -> bool:
    """純標準庫評估 {% if ... %} 條件表達式 (支援 and, or, not, bool 字面量, is defined, is mapping, is iterable, ==, !=)"""
    cond_str = cond_str.strip()
    if cond_str in ("true", "True"):
        return True
    if cond_str in ("false", "False"):
        return False
    if " or " in cond_str:
        return any(_eval_condition(part, ctx) for part in cond_str.split(" or "))
    if " and " in cond_str:
        return all(_eval_condition(part, ctx) for part in cond_str.split(" and "))
    if cond_str.startswith("not "):
        return not _eval_condition(cond_str[4:], ctx)
    if cond_str.endswith(" is not defined"):
        var_path = cond_str[:-15].strip()
        return _lookup_path(var_path, ctx) is None
    if cond_str.endswith(" is defined"):
        var_path = cond_str[:-11].strip()
        return _lookup_path(var_path, ctx) is not None
    if cond_str.endswith(" is not mapping"):
        var_path = cond_str[:-15].strip()
        return not isinstance(_lookup_path(var_path, ctx), dict)
    if cond_str.endswith(" is mapping"):
        var_path = cond_str[:-11].strip()
        return isinstance(_lookup_path(var_path, ctx), dict)
    if cond_str.endswith(" is iterable"):
        var_path = cond_str[:-12].strip()
        val = _lookup_path(var_path, ctx)
        return isinstance(val, (list, tuple, dict, set))
    if "==" in cond_str:
        lhs, rhs = cond_str.split("==", 1)
        lval = _lookup_path(lhs, ctx)
        rval = _lookup_path(rhs, ctx)
        if lval is None or rval is None:
            return False
        return str(lval) == str(rval)
    if "!=" in cond_str:
        lhs, rhs = cond_str.split("!=", 1)
        lval = _lookup_path(lhs, ctx)
        rval = _lookup_path(rhs, ctx)
        if lval is None and rval is None:
            return False
        if lval is None or rval is None:
            return True
        return str(lval) != str(rval)
    val = _lookup_path(cond_str, ctx)
    return bool(val)


def _stdlib_render_j2(template_str: str, ctx: dict) -> str:
    """100% Python 標準庫實現之輕量級模板渲染器 (支援 raw, if/elif/else/endif, for/endfor, {{ }}) [INV-01]"""
    raw_blocks = []

    def _save_raw(m):
        raw_blocks.append(m.group(1))
        return f"__RAW_BLOCK_{len(raw_blocks) - 1}__"

    s = re.sub(r"\{%-?\s*raw\s*-?%\}(.*?)\{%-?\s*endraw\s*-?%\}", _save_raw, template_str, flags=re.DOTALL)
    tokens = _TOKEN_RE.split(s)

    # Normalize whitespace control tags ({%- and -%})
    for i, tok in enumerate(tokens):
        if tok.startswith("{%-") and i > 0:
            tokens[i - 1] = re.sub(r"[ \t]*\r?\n[ \t]*$", "", tokens[i - 1])
        if tok.endswith("-%}") and i + 1 < len(tokens):
            tokens[i + 1] = re.sub(r"^[ \t]*\r?\n", "", tokens[i + 1])

    def _render_range(start: int, end: int, local_ctx: dict) -> str:
        out = []
        idx = start
        while idx < end:
            tok = tokens[idx]
            if tok.startswith("{{") and tok.endswith("}}"):
                expr = tok[2:-2].strip()
                out.append(_stdlib_eval_expr(expr, local_ctx))
                idx += 1
            elif tok.startswith("{%") and tok.endswith("%}"):
                tag = tok[2:-2].strip().lstrip("-").rstrip("-").strip()
                if tag.startswith("for ") and " in " in tag:
                    # Find matching endfor
                    depth = 1
                    end_idx = idx + 1
                    while end_idx < end and depth > 0:
                        t_inner = tokens[end_idx]
                        if t_inner.startswith("{%"):
                            inner_tag = t_inner[2:-2].strip().lstrip("-").rstrip("-").strip()
                            if inner_tag.startswith("for "):
                                depth += 1
                            elif inner_tag == "endfor":
                                depth -= 1
                        end_idx += 1
                    body_end = end_idx - 1
                    spec = tag[4:].strip()
                    var_part, iter_part = [x.strip() for x in spec.split(" in ", 1)]
                    iterable = _lookup_path(iter_part, local_ctx) or []
                    var_names = [v.strip() for v in var_part.split(",")]
                    for item in iterable:
                        loop_ctx = dict(local_ctx)
                        if len(var_names) == 2 and isinstance(item, (tuple, list)) and len(item) == 2:
                            loop_ctx[var_names[0]] = item[0]
                            loop_ctx[var_names[1]] = item[1]
                        else:
                            loop_ctx[var_names[0]] = item
                        out.append(_render_range(idx + 1, body_end, loop_ctx))
                    idx = end_idx
                elif tag.startswith("if "):
                    # Collect branches (if / elif / else) until matching endif
                    depth = 1
                    scan = idx + 1
                    branches = []
                    cur_cond = tag[3:].strip()
                    cur_start = idx + 1
                    while scan < end and depth > 0:
                        t_inner = tokens[scan]
                        if t_inner.startswith("{%"):
                            inner_tag = t_inner[2:-2].strip().lstrip("-").rstrip("-").strip()
                            if inner_tag.startswith("if "):
                                depth += 1
                            elif inner_tag == "endif":
                                depth -= 1
                                if depth == 0:
                                    branches.append((cur_cond, cur_start, scan))
                                    break
                            elif depth == 1 and inner_tag.startswith("elif "):
                                branches.append((cur_cond, cur_start, scan))
                                cur_cond = inner_tag[5:].strip()
                                cur_start = scan + 1
                            elif depth == 1 and inner_tag == "else":
                                branches.append((cur_cond, cur_start, scan))
                                cur_cond = "true"
                                cur_start = scan + 1
                        scan += 1
                    for b_cond, b_start, b_end in branches:
                        if _eval_condition(b_cond, local_ctx):
                            out.append(_render_range(b_start, b_end, local_ctx))
                            break
                    idx = scan + 1
                else:
                    idx += 1
            else:
                out.append(tok)
                idx += 1
        return "".join(out)

    rendered = _render_range(0, len(tokens), ctx)
    for r_idx, r_val in enumerate(raw_blocks):
        rendered = rendered.replace(f"__RAW_BLOCK_{r_idx}__", r_val)
    return rendered


def tools_lib_rename(rel_path: str, basename: str) -> str:
    """將私有工具檔名前綴 lab_ 轉為開源版 lab_。"""
    if basename.startswith("lab_"):
        return "lab_" + basename[5:]
    return basename


def docs_rename(rel_path: str, basename: str) -> str:
    """將私有文件檔名前綴 lab- 轉為開源版 lab-。"""
    if basename.startswith("lab-"):
        return "lab-" + basename[5:]
    return basename


OPENLAB_ALLOWED_DOCS = {
    # 根手冊
    "README.md",
    # Ansible 通用手冊
    "ansible/README.md",
    "ansible/custom-package-facts.md",
    "ansible/inventory.md",
    "ansible/roles-modularization-spec.md",
    "ansible/playbooks/dotfiles-deployment.md",
    "ansible/playbooks/endpoint-bootstrap.md",
    "ansible/playbooks/node-provisioning.md",
    "ansible/playbooks/package-management.md",
    "ansible/playbooks/playbooks-overview.md",
    "ansible/scripts/audit-nodes.md",
    "ansible/scripts/sync-host-package-vars.md",
    # 架構核心規格
    "architecture/ansible-architecture.md",
    "architecture/code-config-separation-plan.md",
    "architecture/dagger-testing-environment-spec.md",
    "architecture/federation-synthesis-spec.md",
    "architecture/incubator-and-initialization-spec.md",
    "architecture/node-onboarding-and-ingestion-spec.md",
    "architecture/package-information-spec.md",
    "architecture/playbook-parameterized-abstraction-spec.md",
    "architecture/template-compiler-and-neutral-roles.md",
    "architecture/tools-architecture.md",
    "architecture/tools-workflow-playbook-mapping.md",
    # 安全通用規格
    "security/action-secrets-spec.md",
    "security/ssh-key-mapping.md",
    "security/ssh-keys-spec.md",
    # 工具庫手冊
    "tools/README.md",
    "tools/curses-tui-spec.md",
    "tools/endpoint-ssh-tools.md",
    "tools/installation-spec.md",
    "tools/lab-backup.md",
    "tools/lab-info.md",
    "tools/lab-node.md",
    "tools/lab-setup.md",
    "tools/lab-ssh.md",
    "tools/lab-status.md",
    "tools/lab-tools.md",
    "tools/lab-upgrade.md",
    "tools/ssh-tools-integration.md",
    "tools/todo.md",
    "tools/versioning-spec.md",
    "tools/core/config.md",
    "tools/core/gitea-api.md",
    "tools/core/live-probe.md",
    "tools/core/render-node-doc.md",
    "tools/core/ui-menu.md",
    "tools/core/ui-theme.md",
    "tools/core/version.md",
    # 使用者操作手冊
    "user_manual/README.md",
    # Workflows 通用指南
    "workflows/README.md",
    "workflows/post-push-trigger.md",
    "workflows/sync-package-inventory.md",
    "workflows/workflows-guide.md",
}


def is_openlab_doc_allowed(rel_doc_path: str) -> bool:
    """依據 docs/architecture/openlab-distill-sanitization-spec.md §3 判定手冊是否在白名單內"""
    if rel_doc_path.startswith("user_manual/"):
        return True
    norm_path = rel_doc_path.replace("tools/lab-", "tools/lab-")
    return rel_doc_path in OPENLAB_ALLOWED_DOCS or norm_path in OPENLAB_ALLOWED_DOCS
