#!/usr/bin/env python3
"""PreToolUse: blocca ogni modifica a dashboard_wm.py (exit 2 = blocco)."""
import json, re, sys

PROTECTED = "dashboard_wm.py"
# shortcut: euristica sui comandi shell, non un parser bash; copre sed/perl -i, redirect, tee, mv, cp, rm, truncate, git checkout/restore/rm/mv, apply/patch.
WRITE = re.compile(
    r"(sed|perl)\s+[^|;&]*-i|>>?\s*\S*dashboard_wm\.py|\btee\b|\bmv\b|\brm\b|\bcp\b|\btruncate\b"
    r"|\bgit\s+(checkout|restore|rm|mv|apply|stash|reset)\b|\bpatch\b|open\([^)]*dashboard_wm\.py[^)]*['\"][wa]"
)

data = json.load(sys.stdin)
tool, inp = data.get("tool_name", ""), data.get("tool_input", {}) or {}
path = str(inp.get("file_path") or inp.get("notebook_path") or "")
cmd = str(inp.get("command") or "")

blocked = (path.endswith(PROTECTED) if tool != "Bash"
           else PROTECTED in cmd and WRITE.search(cmd) is not None)
if blocked:
    print(f"BLOCCATO: {PROTECTED} è protetto (dashboard già in uso, vedi CLAUDE.md). "
          "Nessuna modifica consentita senza autorizzazione esplicita di Ettore, "
          "che deve rimuovere questo hook da .claude/settings.json.", file=sys.stderr)
    sys.exit(2)
