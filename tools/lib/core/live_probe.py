#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenLabOps Live Cluster Probe Engine (Zero-Cache Real-Time Telemetry)
並行活體探測全網節點之 authorized_keys (含各帳號與 Comment) 與系統套件即時待更新狀態。
"""

import logging
import os
import sys
import time
import json
import shlex
import base64
import hashlib
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from core.config import get_cluster_targets
_CLUSTER_TARGETS_CACHE = None


def get_live_cluster_targets(force_refresh: bool = False) -> list:
    """延遲載入叢集節點目標清單，避免模組 import 時即觸發 Gitea Runner 派發"""
    global _CLUSTER_TARGETS_CACHE
    if _CLUSTER_TARGETS_CACHE is None or force_refresh:
        _CLUSTER_TARGETS_CACHE = get_cluster_targets()
    return _CLUSTER_TARGETS_CACHE

REMOTE_PYTHON_PROBE = r'''
import os, glob, hashlib, base64, json, subprocess

candidates = []
for p in sorted(glob.glob("/home/*/.ssh/authorized_keys") + glob.glob("/root/.ssh/authorized_keys") + glob.glob("/etc/ssh/keys-root/authorized_keys") + glob.glob("/cf/conf/authorized_keys")):
    parts = p.split("/")
    acc = "root"
    if "/home/" in p:
        idx = parts.index("home")
        if len(parts) > idx + 1: acc = parts[idx+1]
    candidates.append((acc, p))

known_types = {"ssh-ed25519", "ssh-rsa", "ssh-dss", "ecdsa-sha2-nistp256", "ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521"}
keys = []
for acc, fpath in candidates:
    raw_lines = []
    try:
        with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
            raw_lines = f.readlines()
    except Exception:
        try:
            r = subprocess.run(["sudo", "cat", str(fpath)], capture_output=True, text=True)
            if r.returncode == 0:
                raw_lines = r.stdout.splitlines()
        except Exception:
            pass
    if not raw_lines: continue
    for line in raw_lines:
        line = line.strip()
        if not line or line.startswith("#"): continue
        try:
            parts = line.split()
            opts, ktype, b64, comment = "", "", "", ""
            if parts[0] in known_types:
                ktype = parts[0]
                b64 = parts[1] if len(parts) > 1 else ""
                comment = " ".join(parts[2:]) if len(parts) > 2 else ""
            else:
                for i, p in enumerate(parts):
                    if p in known_types:
                        opts = " ".join(parts[:i])
                        ktype = p
                        b64 = parts[i+1] if len(parts) > i+1 else ""
                        comment = " ".join(parts[i+2:]) if len(parts) > i+2 else ""
                        break
            fp = ""
            if b64:
                try: fp = "SHA256:" + base64.b64encode(hashlib.sha256(base64.b64decode(b64)).digest()).decode("ascii").rstrip("=")
                except: pass
            keys.append({"account": acc, "options": opts or "(無 IP 限制)", "key_type": ktype, "comment": comment, "fingerprint": fp, "b64": b64})
        except: pass

upg_count = 0
upg_samples = []
detected_mgr = ""
detected_os = ""
fu_count = 0
fu_sample = ""
try:
    if os.path.exists("/usr/bin/pacman") or os.path.exists("/bin/pacman"):
        detected_mgr = "pacman"
        res = subprocess.run("pacman -Qu 2>/dev/null", shell=True, capture_output=True, text=True)
        lines = [l.split()[0] for l in res.stdout.strip().split("\n") if l.strip()]
        upg_count = len(lines)
        upg_samples = lines[:3]
    elif os.path.exists("/usr/bin/tdnf"):
        detected_mgr = "tdnf"
        dry = subprocess.run("sudo -n tdnf update --assumeno 2>&1", shell=True, capture_output=True, text=True)
        if dry.returncode == 0 and "Nothing to do." in dry.stdout:
            upg_count = 0
            upg_samples = []
        else:
            res = subprocess.run("sudo -n tdnf check-update 2>/dev/null || tdnf check-update 2>/dev/null", shell=True, capture_output=True, text=True)
            lines = []
            for raw_l in res.stdout.replace("\r", "\n").splitlines():
                s = raw_l.strip()
                if not s or s.startswith(("Loading", "Refreshing", "waiting", "%s", "photon-")):
                    continue
                tok = s.split()[0]
                if "." in tok and not tok[0].isdigit():
                    lines.append(tok)
            upg_count = len(lines)
            upg_samples = lines[:3]
    elif os.path.exists("/usr/bin/dnf"):
        detected_mgr = "dnf"
        res = subprocess.run("sudo dnf check-update 2>/dev/null", shell=True, capture_output=True, text=True)
        lines = [l.split()[0] for l in res.stdout.strip().split("\n") if any(l.endswith(arch) for arch in [".aarch64", ".noarch", ".x86_64", "ol10_appstream", "ol10_baseos_latest"])]
        upg_count = len(lines)
        upg_samples = [l.split(".")[0] for l in lines[:3]]
    elif os.path.exists("/sbin/apk") or os.path.exists("/usr/bin/apk"):
        detected_mgr = "apk"
        res = subprocess.run("apk version -v -l '<' 2>/dev/null", shell=True, capture_output=True, text=True)
        lines = [l.split()[0] for l in res.stdout.strip().split("\n") if l.strip() and "<" in l]
        upg_count = len(lines)
        upg_samples = lines[:3]
    elif os.path.exists("/usr/bin/apt-get") or os.path.exists("/usr/bin/apt"):
        detected_mgr = "apt"
        res = subprocess.run("apt-get -s upgrade 2>/dev/null", shell=True, capture_output=True, text=True)
        lines = [l.split()[1] for l in res.stdout.strip().split("\n") if l.startswith("Inst ")]
        upg_count = len(lines)
        upg_samples = lines[:3]
    elif os.path.exists("/usr/sbin/pkg"):
        detected_mgr = "pkg"
        res = subprocess.run("pkg upgrade -n 2>/dev/null", shell=True, capture_output=True, text=True)
        for line in res.stdout.split("\n"):
            if "to be upgraded" in line:
                for w in line.split():
                    if w.isdigit(): upg_count = int(w); break
            if "->" in line:
                pkg_name = line.split(":")[0].strip()
                if pkg_name and len(upg_samples) < 3: upg_samples.append(pkg_name)
except Exception as _exc:
    sys.stderr.write(f"probe package warning: {_exc}\n")

try:
    if not detected_os and os.path.exists("/etc/os-release"):
        _os_kv = {}
        with open("/etc/os-release", "r", encoding="utf-8", errors="ignore") as _f:
            for _l in _f:
                if "=" in _l:
                    _k, _v = _l.strip().split("=", 1)
                    _os_kv[_k] = _v.strip().strip('"').strip("'")
        _raw_os = _os_kv.get("PRETTY_NAME") or _os_kv.get("NAME") or _os_kv.get("ID") or ""
        _low_os = _raw_os.lower()
        if "photon" in _low_os:
            detected_os = "Photon OS"
        elif "arch" in _low_os:
            detected_os = "Arch Linux"
        elif "oracle" in _low_os:
            detected_os = "Oracle Linux"
        elif "ubuntu" in _low_os:
            detected_os = "Ubuntu"
        elif "debian" in _low_os:
            detected_os = "Debian"
        elif "alpine" in _low_os:
            detected_os = "Alpine Linux"
        elif "rocky" in _low_os:
            detected_os = "Rocky Linux"
        elif "alma" in _low_os:
            detected_os = "AlmaLinux"
        elif "fedora" in _low_os:
            detected_os = "Fedora"
        elif "suse" in _low_os:
            detected_os = "openSUSE"
        elif _raw_os:
            detected_os = _raw_os[:32]
except Exception as _exc:
    sys.stderr.write(f"probe os-release warning: {_exc}\n")

reboot_required = False
reboot_reason = ""
try:
    if os.path.exists("/var/run/reboot-required") or os.path.exists("/run/reboot-required"):
        reboot_required = True
        reboot_reason = "flag_file"
    elif os.path.exists("/etc/arch-release"):
        running_k = os.uname().release
        if not os.path.exists(f"/usr/lib/modules/{running_k}"):
            reboot_required = True
            reboot_reason = "kernel_replaced"
    elif os.path.exists("/usr/bin/needs-restarting"):
        res = subprocess.run("sudo needs-restarting -r", shell=True, capture_output=True)
        if res.returncode == 1:
            reboot_required = True
            reboot_reason = "core_libraries"
    elif os.path.exists("/usr/bin/tdnf"):
        res = subprocess.run("rpm -q --last linux-esx linux 2>/dev/null | grep -E '^linux' | head -n 1", shell=True, capture_output=True, text=True)
        if res.stdout:
            pkg_name = res.stdout.split()[0]
            pkg_ver = pkg_name.rsplit(".", 1)[0]
            if pkg_ver.startswith("linux-esx-"): pkg_ver = pkg_ver[len("linux-esx-"):]
            elif pkg_ver.startswith("linux-"): pkg_ver = pkg_ver[len("linux-"):]
            running_ver = os.uname().release
            if running_ver.endswith("-esx"): running_ver = running_ver[:-len("-esx")]
            if pkg_ver and running_ver and pkg_ver != running_ver:
                reboot_required = True
                reboot_reason = "kernel_updated"
except Exception as _exc:
    sys.stderr.write(f"probe reboot warning: {_exc}\n")

git_repos = []
try:
    import glob as _glob
    _git_env = os.environ.copy()
    _git_env["GIT_OPTIONAL_LOCKS"] = "0"
    _seen_paths = set()
    _candidates = []
    for _cf in sorted(_glob.glob("/run/*/git-watch.json") + _glob.glob("/home/*/.cache/*/git-watch.json") + ["/root/.cache/openlab/git-watch.json", "/root/.cache/openlab/git-watch.json"]):
        if os.path.exists(_cf):
            try:
                _cdata = json.loads(open(_cf, "r", encoding="utf-8").read())
                for _item in _cdata.get("repos", []):
                    _p = _item.get("path", "")
                    if _p and os.path.isdir(os.path.join(_p, ".git")) and _p not in _seen_paths:
                        _seen_paths.add(_p)
                        _candidates.append((_item.get("name") or os.path.basename(_p), _p, _item.get("mode", "fetch_only"), _item.get("state", ""), _item.get("error", "")))
            except Exception:
                pass
    for _gp in sorted(["/root/docker-compose"] + _glob.glob("/home/*/docker-compose") + _glob.glob("/home/*/openlabops") + _glob.glob("/home/*/openlabops")):
        if os.path.isdir(os.path.join(_gp, ".git")) and _gp not in _seen_paths:
            _seen_paths.add(_gp)
            _mode = "auto_pull" if _gp == "/root/docker-compose" else "fetch_only"
            _candidates.append((os.path.basename(_gp), _gp, _mode, "", ""))
    for _name, _rp, _mode, _c_state, _c_err in _candidates:
        _br, _dirty, _ahead, _behind = "unknown", 0, 0, 0
        try:
            _r_br = subprocess.run(["git", "-C", _rp, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, timeout=3, env=_git_env)
            if _r_br.returncode == 0 and _r_br.stdout.strip():
                _br = _r_br.stdout.strip()
            _r_st = subprocess.run(["git", "-C", _rp, "status", "--porcelain"], capture_output=True, text=True, timeout=3, env=_git_env)
            if _r_st.returncode == 0:
                _dirty = len([l for l in _r_st.stdout.splitlines() if l.strip()])
            _r_lr = subprocess.run(["git", "-C", _rp, "rev-list", "--left-right", "--count", "HEAD...@{u}"], capture_output=True, text=True, timeout=3, env=_git_env)
            if _r_lr.returncode == 0 and _r_lr.stdout.strip():
                _pts = _r_lr.stdout.strip().split()
                if len(_pts) == 2 and _pts[0].isdigit() and _pts[1].isdigit():
                    _ahead, _behind = int(_pts[0]), int(_pts[1])
        except Exception:
            pass
        if _dirty > 0 and _ahead > 0:
            _st = "DIRTY_AHEAD_HOLD"
        elif _dirty > 0:
            _st = "DIRTY_HOLD"
        elif _ahead > 0 and _behind > 0:
            _st = "DIVERGED_HOLD"
        elif _ahead > 0:
            _st = "AHEAD_HOLD"
        elif _c_state == "PULL_ERR":
            _st = "PULL_ERR"
        elif _behind > 0:
            _st = "BEHIND"
        elif _c_state == "FETCH_ERR":
            _st = "FETCH_ERR"
        else:
            _st = "SYNCED"
        git_repos.append({
            "name": _name, "path": _rp, "branch": _br, "mode": _mode,
            "state": _st, "dirty_count": _dirty, "ahead": _ahead, "behind": _behind,
            "error": _c_err,
        })
except Exception:
    pass

synced_commit = ""
for _cf in ("/etc/openlab/last_synced_commit", "/etc/openlab/last_synced_commit"):
    if os.path.exists(_cf):
        try:
            synced_commit = open(_cf, "r", encoding="utf-8").read().strip()
            if synced_commit:
                break
        except Exception:
            pass

import glob as _glob
token_sha = ""
_token_candidates = (
    sorted(_glob.glob("/usr/local/etc/openlab/.gitea_token*"))
    + sorted(_glob.glob("/usr/local/etc/openlab/.gitea_token*"))
    + ["/usr/local/bin/openlab/.gitea_token", "/usr/local/bin/openlab/.gitea_token", os.path.expanduser("~/.gitea_token")]
)
for _tf in _token_candidates:
    if os.path.exists(_tf):
        try:
            _tv = open(_tf, "r", encoding="utf-8").read().strip()
            if _tv:
                token_sha = hashlib.sha256(_tv.encode("utf-8")).hexdigest()[:12]
                break
        except Exception:
            pass

print(json.dumps({"keys": keys, "upg_count": upg_count, "upg_samples": upg_samples, "fu_count": fu_count, "fu_sample": fu_sample, "os": detected_os, "package_manager": detected_mgr, "reboot_required": reboot_required, "reboot_reason": reboot_reason, "git_repos": git_repos, "synced_commit": synced_commit, "token_sha": token_sha}))
'''


REMOTE_POSIX_SH_PROBE = r'''
keys_json=""
for f in /home/*/.ssh/authorized_keys /root/.ssh/authorized_keys /etc/ssh/keys-root/authorized_keys /cf/conf/authorized_keys; do
    [ -f "$f" ] || continue
    acc="root"
    case "$f" in
        /home/*)
            acc=$(echo "$f" | awk -F/ '{print $3}')
            ;;
    esac
    while IFS= read -r line || [ -n "$line" ]; do
        case "$line" in
            ""|\#*) continue ;;
        esac
        first=$(echo "$line" | awk '{print $1}')
        case "$first" in
            ssh-*|ecdsa-*)
                opts=""
                ktype=$first
                b64=$(echo "$line" | awk '{print $2}')
                comment=$(echo "$line" | awk '{$1=""; $2=""; sub(/^  */, ""); print}')
                ;;
            *)
                opts=$first
                ktype=$(echo "$line" | awk '{print $2}')
                b64=$(echo "$line" | awk '{print $3}')
                comment=$(echo "$line" | awk '{$1=""; $2=""; $3=""; sub(/^  */, ""); print}')
                ;;
        esac
        fp=""
        if [ -n "$b64" ]; then
            raw_fp=$(printf "%s" "$b64" | openssl base64 -d -A 2>/dev/null | openssl dgst -sha256 -binary 2>/dev/null | openssl base64 2>/dev/null | tr -d "\n" | sed 's/=*$//')
            if [ -n "$raw_fp" ]; then fp="SHA256:$raw_fp"; fi
        fi
        opts_disp="${opts:-(無 IP 限制)}"
        opts_esc=$(echo "$opts_disp" | sed 's/"/\\"/g')
        comment_esc=$(echo "$comment" | sed 's/"/\\"/g')
        item="{\"account\":\"$acc\",\"options\":\"$opts_esc\",\"key_type\":\"$ktype\",\"comment\":\"$comment_esc\",\"fingerprint\":\"$fp\",\"b64\":\"$b64\"}"
        if [ -n "$keys_json" ]; then keys_json="$keys_json,$item"; else keys_json="$item"; fi
    done < "$f"
done

upg_count=0
upg_samples=""
det_mgr=""
det_os=""
if [ -x /usr/sbin/pkg ]; then
    det_mgr="pkg"
    out=$(pkg upgrade -n 2>/dev/null)
    cnt=$(echo "$out" | grep -i "to be upgraded" | awk '{for(i=1;i<=NF;i++) if($i~/^[0-9]+$/) {print $i; exit}}')
    if [ -n "$cnt" ]; then upg_count=$cnt; fi
    samples=$(echo "$out" | grep -E "->|to be upgraded" | grep ":" | head -n 3 | cut -d: -f1 | tr '\n' ',' | sed 's/,$//')
    if [ -n "$samples" ]; then upg_samples="$samples"; fi
elif [ -x /usr/bin/pacman ] || [ -x /bin/pacman ]; then
    det_mgr="pacman"
    out=$(pacman -Qu 2>/dev/null)
    cnt=$(echo "$out" | grep -c '^[a-zA-Z0-9]' || true)
    upg_count=$cnt
    samples=$(echo "$out" | head -n 3 | awk '{print $1}' | tr '\n' ',' | sed 's/,$//')
    if [ -n "$samples" ]; then upg_samples="$samples"; fi
elif [ -x /sbin/apk ] || [ -x /usr/bin/apk ]; then
    det_mgr="apk"
    out=$(apk version -v -l '<' 2>/dev/null)
    cnt=$(echo "$out" | grep -c '<' || true)
    upg_count=$cnt
    samples=$(echo "$out" | grep '<' | head -n 3 | awk '{print $1}' | tr '\n' ',' | sed 's/,$//')
    if [ -n "$samples" ]; then upg_samples="$samples"; fi
elif [ -x /usr/bin/apt-get ]; then
    det_mgr="apt"
    out=$(apt-get -s upgrade 2>/dev/null)
    cnt=$(echo "$out" | grep -c '^Inst ' || true)
    upg_count=$cnt
    samples=$(echo "$out" | grep '^Inst ' | head -n 3 | awk '{print $2}' | tr '\n' ',' | sed 's/,$//')
    if [ -n "$samples" ]; then upg_samples="$samples"; fi
elif [ -x /usr/bin/tdnf ]; then
    det_mgr="tdnf"
    dry=$(sudo -n tdnf update --assumeno 2>&1 || tdnf update --assumeno 2>&1 || true)
    if echo "$dry" | grep -q "Nothing to do."; then
        upg_count=0
    else
        out=$( (sudo -n tdnf check-update 2>/dev/null || tdnf check-update 2>/dev/null || true) | tr '\r' '\n' | sed 's/^[[:space:]]*//' | grep -v -E '^(Loading|Refreshing|waiting|%s|photon-|$)' | awk '{print $1}' | grep -E '\.(x86_64|aarch64|noarch)$' || true )
        cnt=$(echo "$out" | grep -c '^[a-zA-Z0-9]' || true)
        upg_count=$cnt
        samples=$(echo "$out" | head -n 3 | tr '\n' ',' | sed 's/,$//')
        if [ -n "$samples" ]; then upg_samples="$samples"; fi
    fi
elif [ -x /usr/bin/dnf ]; then
    det_mgr="dnf"
    out=$(dnf check-update 2>/dev/null || true)
    cnt=$(echo "$out" | grep -E '\.(aarch64|x86_64|noarch)' | wc -l || true)
    upg_count=$cnt
    samples=$(echo "$out" | grep -E '\.(aarch64|x86_64|noarch)' | head -n 3 | awk '{print $1}' | cut -d. -f1 | tr '\n' ',' | sed 's/,$//')
    if [ -n "$samples" ]; then upg_samples="$samples"; fi
fi

fu_count=0
fu_sample=""
reboot_required="false"
reboot_reason=""
if [ -f /var/run/reboot-required ] || [ -f /run/reboot-required ]; then
    reboot_required="true"
    reboot_reason="flag_file"
fi

if [ -f /etc/os-release ]; then
    raw_os=$(awk -F= '/^(PRETTY_NAME|NAME)=/{gsub(/^["'"'"']|["'"'"']$/, "", $2); if($1=="PRETTY_NAME") p=$2; else n=$2} END{print (p ? p : n)}' /etc/os-release 2>/dev/null)
    case "$raw_os" in
        *Photon*|*photon*) det_os="Photon OS" ;;
        *Arch*|*arch*) det_os="Arch Linux" ;;
        *Oracle*|*oracle*) det_os="Oracle Linux" ;;
        *Ubuntu*|*ubuntu*) det_os="Ubuntu" ;;
        *Debian*|*debian*) det_os="Debian" ;;
        *Alpine*|*alpine*) det_os="Alpine Linux" ;;
        *) det_os=$(printf "%s" "$raw_os" | tr -d '"' | cut -c1-32) ;;
    esac
fi

samples_json=""
if [ -n "$upg_samples" ]; then
    old_ifs=$IFS
    IFS=','
    for s in $upg_samples; do
        s_trimmed=$(echo "$s" | tr -d ' ')
        [ -n "$s_trimmed" ] || continue
        if [ -n "$samples_json" ]; then
            samples_json="$samples_json,\"$s_trimmed\""
        else
            samples_json="\"$s_trimmed\""
        fi
    done
    IFS=$old_ifs
fi

synced_commit=""
for _cf in /etc/openlab/last_synced_commit /etc/openlab/last_synced_commit; do
    if [ -r "$_cf" ]; then
        synced_commit=$(tr -d ' \r\n' < "$_cf" 2>/dev/null)
        [ -n "$synced_commit" ] && break
    fi
done

token_sha=""
for _tf in /usr/local/etc/openlab/.gitea_token* /usr/local/etc/openlab/.gitea_token* /usr/local/bin/openlab/.gitea_token /usr/local/bin/openlab/.gitea_token "$HOME/.gitea_token"; do
    if [ -r "$_tf" ]; then
        _tv=$(tr -d ' \r\n' < "$_tf" 2>/dev/null)
        if [ -n "$_tv" ]; then
            if command -v sha256sum >/dev/null 2>&1; then
                token_sha=$(printf '%s' "$_tv" | sha256sum | cut -c1-12)
            elif command -v sha256 >/dev/null 2>&1; then
                token_sha=$(printf '%s' "$_tv" | sha256 -q | cut -c1-12)
            elif command -v openssl >/dev/null 2>&1; then
                token_sha=$(printf '%s' "$_tv" | openssl dgst -sha256 | awk '{print $NF}' | cut -c1-12)
            fi
            [ -n "$token_sha" ] && break
        fi
    fi
done

printf '{"keys":[%s],"upg_count":%d,"upg_samples":[%s],"fu_count":%d,"fu_sample":"%s","os":"%s","package_manager":"%s","reboot_required":%s,"reboot_reason":"%s","synced_commit":"%s","token_sha":"%s"}\n' \
    "$keys_json" "$upg_count" "$samples_json" "$fu_count" "$fu_sample" "$det_os" "$det_mgr" "$reboot_required" "$reboot_reason" "$synced_commit" "$token_sha"
'''


def _parse_authorized_keys_lines(raw_text: str, account: str = "root") -> list:
    """解析 SSH authorized_keys 文字並計算 SHA256 指紋"""
    known_types = {"ssh-ed25519", "ssh-rsa", "ssh-dss", "ecdsa-sha2-nistp256", "ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521"}
    keys = []
    for line in str(raw_text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        opts, ktype, b64, comment = "", "", "", ""
        if parts[0] in known_types:
            ktype = parts[0]
            b64 = parts[1] if len(parts) > 1 else ""
            comment = " ".join(parts[2:]) if len(parts) > 2 else ""
        else:
            for i, p in enumerate(parts):
                if p in known_types:
                    opts = " ".join(parts[:i])
                    ktype = p
                    b64 = parts[i + 1] if len(parts) > i + 1 else ""
                    comment = " ".join(parts[i + 2:]) if len(parts) > i + 2 else ""
                    break
        if not ktype or not b64:
            continue
        fp = ""
        try:
            fp = "SHA256:" + base64.b64encode(hashlib.sha256(base64.b64decode(b64)).digest()).decode("ascii").rstrip("=")
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/live_probe.py", 494, _exc)
        keys.append({
            "account": account,
            "options": opts or "(無 IP 限制)",
            "key_type": ktype,
            "comment": comment,
            "fingerprint": fp,
            "b64": b64,
        })
    return keys




def probe_single_node(node: dict, debug: bool = False) -> dict:
    t0 = time.time()
    hname = node["name"]
    is_local = node.get("is_local", False)
    os_name = node.get("os", "Linux")
    mgr = node.get("mgr", "generic")

    debug_info = {
        "ssh_cmd": "",
        "returncode": None,
        "stderr": "",
        "stdout": "",
        "error_type": "OK",
        "method": "unknown",
        "attempts": []
    }

    raw_out = ""
    try:
        if is_local:
            debug_info["method"] = "local_python"
            res = subprocess.run([sys.executable, "-c", REMOTE_PYTHON_PROBE], capture_output=True, text=True, timeout=5)
            debug_info["returncode"] = res.returncode
            debug_info["stderr"] = res.stderr.strip()
            debug_info["stdout"] = res.stdout.strip()
            raw_out = res.stdout.strip()
        else:
            targets_to_try = []
            if hname and hname not in targets_to_try:
                targets_to_try.append(hname)
            if node.get("ssh_target") and node["ssh_target"] not in targets_to_try:
                targets_to_try.append(node["ssh_target"])
            host_val = node.get("host")
            if host_val:
                # 優先嘗試原生 host_val，以便直接套用 ~/.ssh/config 之 User 與 IdentityFile
                if host_val not in targets_to_try:
                    targets_to_try.append(host_val)
                for u in [node.get("target_user"), "lab", "ansible", "labadmin", "root"]:
                    if not u:
                        continue
                    for k in [f"~/.ssh/{u}.key", "~/.ssh/ansible.key", "~/.ssh/id_user.key"]:
                        kp = Path(os.path.expanduser(k))
                        if kp.exists():
                            tgt_str = f"-i {kp} -o IdentitiesOnly=yes {u}@{host_val}"
                            if tgt_str not in targets_to_try:
                                targets_to_try.append(tgt_str)
                            break
                    tgt_simple = f"{u}@{host_val}"
                    if tgt_simple not in targets_to_try:
                        targets_to_try.append(tgt_simple)

            success = False

            for cur_target in targets_to_try:
                # 拆分目標參數並展開 ~ 路徑
                target_args = []
                has_identity_file = False
                has_identities_only = False
                for token in shlex.split(cur_target):
                    if token == "-i":
                        has_identity_file = True
                    elif "IdentitiesOnly" in token:
                        has_identities_only = True
                    if token.startswith("~"):
                        token = os.path.expanduser(token)
                    target_args.append(token)
                if has_identity_file and not has_identities_only:
                    target_args = ["-o", "IdentitiesOnly=yes"] + target_args

                base_ssh = [
                    "ssh",
                    "-o", "BatchMode=yes",
                    "-o", "StrictHostKeyChecking=accept-new",
                    "-o", "UserKnownHostsFile=/dev/null",
                    "-o", "LogLevel=ERROR",
                    "-o", "ConnectTimeout=3",
                ] + target_args

                # 嘗試 1: 使用 Python 探針 (直接調用，杜絕 shell 嵌套引號丟失 bug)
                py_cmd = base_ssh + ["python3 - 2>/dev/null || /usr/local/bin/python3 - 2>/dev/null || python -"]
                debug_info["ssh_cmd"] = " ".join(py_cmd)
                try:
                    res = subprocess.run(py_cmd, input=REMOTE_PYTHON_PROBE, capture_output=True, text=True, timeout=15)
                    debug_info["returncode"] = res.returncode
                    debug_info["stderr"] = res.stderr.strip()
                    debug_info["stdout"] = res.stdout.strip()
                    debug_info["attempts"].append({
                        "target": cur_target,
                        "method": "python3",
                        "code": res.returncode,
                        "stderr": res.stderr.strip()
                    })

                    if res.returncode == 0 and res.stdout.strip().startswith("{"):
                        raw_out = res.stdout.strip()
                        debug_info["method"] = "python3"
                        success = True
                        break

                    # 若 SSH 連線本身失敗 (255: 連線逾時/拒絕連線/認證失敗)，無需重複以相同金鑰重試 posix_sh
                    err_low = res.stderr.strip().lower()
                    if res.returncode == 255:
                        if any(k in err_low for k in ("timed out", "connection refused", "no route to host", "network is unreachable")):
                            break
                        continue

                    # 嘗試 2: 若遠端無 Python 或回傳碼非 0，嘗試純 POSIX sh 探針
                    sh_cmd = base_ssh + ["sh"]
                    sh_res = subprocess.run(sh_cmd, input=REMOTE_POSIX_SH_PROBE, capture_output=True, text=True, timeout=15)
                    debug_info["attempts"].append({
                        "target": cur_target,
                        "method": "posix_sh",
                        "code": sh_res.returncode,
                        "stderr": sh_res.stderr.strip()
                    })
                    if sh_res.returncode == 0 and sh_res.stdout.strip().startswith("{"):
                        raw_out = sh_res.stdout.strip()
                        debug_info["method"] = "posix_sh"
                        debug_info["returncode"] = 0
                        success = True
                        break
                    else:
                        debug_info["stderr"] = sh_res.stderr.strip()
                        debug_info["returncode"] = sh_res.returncode
                except subprocess.TimeoutExpired:
                    debug_info["attempts"].append({"target": cur_target, "method": "timeout", "code": -1, "stderr": "Connection timed out"})
                except Exception as e:
                    debug_info["attempts"].append({"target": cur_target, "method": "exception", "code": -1, "stderr": str(e)})

                if success:
                    break
    except Exception as e:
        debug_info["stderr"] = str(e)
        debug_info["error_type"] = "EXCEPTION"

    el = time.time() - t0
    data = {
        "hostname": hname,
        "os": os_name,
        "package_manager": mgr,
        "status": "OFFLINE",
        "keys": [],
        "upg_count": 0,
        "upg_samples": [],
        "reboot_required": False,
        "reboot_reason": "",
        "git_repos": [],
        "synced_commit": "",
        "token_sha": "",
        "elapsed": el,
        "debug_info": debug_info
    }

    if raw_out:
        try:
            parsed = json.loads(raw_out)
            data["status"] = "ONLINE"
            data["keys"] = parsed.get("keys", [])
            data["upg_count"] = parsed.get("upg_count", 0)
            data["upg_samples"] = parsed.get("upg_samples", [])
            data["fu_count"] = parsed.get("fu_count", 0)
            data["fu_sample"] = parsed.get("fu_sample", "")
            p_os = str(parsed.get("os", "")).strip()
            p_mgr = str(parsed.get("package_manager", "")).strip()
            if p_os and (p_os.lower() != "linux" or data["os"] in ("Linux", "Unknown", "")):
                data["os"] = p_os
            if p_mgr:
                data["package_manager"] = p_mgr
            data["reboot_required"] = parsed.get("reboot_required", False)
            data["reboot_reason"] = parsed.get("reboot_reason", "")
            data["git_repos"] = parsed.get("git_repos", [])
            data["synced_commit"] = parsed.get("synced_commit", "")
            data["token_sha"] = parsed.get("token_sha", "")
            debug_info["error_type"] = "OK"
        except Exception:
            debug_info["error_type"] = "JSON_PARSE_ERROR"
    else:
        # 分類錯誤原因
        err = debug_info.get("stderr", "").lower()
        if "permission denied" in err:
            debug_info["error_type"] = "SSH_AUTH_FAIL"
        elif "no route to host" in err or "could not resolve" in err or "connection refused" in err:
            debug_info["error_type"] = "HOST_UNREACHABLE"
        elif "password is required" in err:
            debug_info["error_type"] = "SUDO_PASSWORD_REQUIRED"
        elif "command not found" in err or "not found" in err:
            debug_info["error_type"] = "COMMAND_NOT_FOUND"
        elif debug_info.get("returncode") == 255:
            debug_info["error_type"] = "SSH_CONNECT_FAIL"
        elif not debug_info.get("error_type") or debug_info["error_type"] == "OK":
            debug_info["error_type"] = "TIMEOUT"

    return data


def probe_single_node_by_name(hostname: str, debug: bool = True) -> dict:
    """單獨探測指定節點 (除錯測試專用)"""
    targets = get_live_cluster_targets()
    target = next((t for t in targets if t["name"].lower() == hostname.lower() or t["host"].lower() == hostname.lower()), None)
    if not target:
        target = {"name": hostname, "host": hostname, "os": "Unknown", "mgr": "pkg"}
    return probe_single_node(target, debug=debug)


def fast_tcp_alive_check(targets: list = None, timeout: float = 0.8) -> dict:
    """
    極速並行 TCP 22 存活預檢（< 1s），先辨識主機是否開機可達，供介面即時渲染使用。
    """
    import socket

    t_list = list(targets if targets is not None else get_live_cluster_targets())
    if not t_list:
        return {}

    def _check_one(tgt):
        name = tgt.get("name", "")
        if tgt.get("is_local"):
            return name, True
        addr = tgt.get("host") or name
        port = 22
        try:
            g = subprocess.run(["ssh", "-G", name], capture_output=True, text=True, timeout=1.5)
            if g.returncode == 0:
                for ln in g.stdout.splitlines():
                    if ln.startswith("hostname "):
                        v = ln.split(" ", 1)[1].strip()
                        if v:
                            addr = v
                    elif ln.startswith("port "):
                        try:
                            port = int(ln.split(" ", 1)[1].strip())
                        except ValueError as _exc:
                            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/live_probe.py", 740, _exc)
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/live_probe.py", 742, _exc)
        try:
            with socket.create_connection((addr, port), timeout=timeout):
                return name, True
        except Exception:
            return name, False

    with ThreadPoolExecutor(max_workers=min(16, len(t_list))) as ex:
        return dict(ex.map(_check_one, t_list))


def probe_all_cluster_nodes(max_workers: int = 12, debug: bool = False, on_node_done=None) -> tuple:
    """
    並行活體探測全網節點之 authorized_keys 與即時更新狀態。
    若提供 on_node_done(result_dict) 回呼，每完成一台節點即即時觸發。
    回傳 (probe_results_dict, total_wall_clock_time)
    """
    from concurrent.futures import as_completed

    t_start = time.time()
    targets = list(get_live_cluster_targets())
    if not targets:
        try:
            from core.gitea_api import fetch_remote_node_facts
            from core.config import get_ansible_user, _resolve_target_key_path
            remote_nodes, _, is_online = fetch_remote_node_facts()
            if is_online and remote_nodes:
                ans_u = get_ansible_user()
                for n in remote_nodes:
                    hname = n.get("hostname", "")
                    hip = n.get("primary_ip", hname)
                    if not hname or not hip:
                        continue
                    t_user = "root" if n.get("node_category") in ("appliance", "hypervisor") else ans_u
                    k_path = _resolve_target_key_path(t_user)
                    targets.append({
                        "name": hname,
                        "host": hip,
                        "os": n.get("distribution", n.get("os_family", "Linux")),
                        "mgr": "generic",
                        "pkg_manager": "generic",
                        "role": n.get("node_category", "server"),
                        "appliance_type": n.get("appliance_type", "none"),
                        "ssh_target": f"-i {k_path} {t_user}@{hip}",
                        "target_user": t_user,
                        "use_sudo": (t_user != "root"),
                        "is_local": (hname in ("control-node", "control-node") or hip in ("127.0.0.1", "localhost")),
                    })
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/live_probe.py", 791, _exc)

    out_map = {}
    if targets:
        with ThreadPoolExecutor(max_workers=min(max_workers, len(targets))) as executor:
            futures = {executor.submit(probe_single_node, tgt, debug): tgt for tgt in targets}
            for fut in as_completed(futures):
                try:
                    res = fut.result()
                    out_map[res["hostname"]] = res
                    if on_node_done is not None:
                        on_node_done(res)
                except Exception as _exc:
                    logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/live_probe.py", 804, _exc)
    total_elapsed = time.time() - t_start
    return out_map, total_elapsed
