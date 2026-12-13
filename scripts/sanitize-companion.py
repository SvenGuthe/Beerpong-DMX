#!/usr/bin/env python3
"""Remove credentials from a Companion export: sanitize-companion.py <export> <output>.

Clears the Spotify connection's client ID/secret, tokens, auth URL and device ID, and every connection secret,
so the file can be committed. After importing it, enter the Spotify credentials again (docs/companion.md).
"""
import json
import re
import sys

SENSITIVE = re.compile(r"secret|token|client|code|auth|device|password|apikey|api_key", re.I)
KEEP = {"redirectUri", "pollInterval", "host", "port"}

cfg = json.load(open(sys.argv[1]))
cleared = []
for conn in cfg.get("instances", {}).values():
    for key, value in list((conn.get("config") or {}).items()):
        if key not in KEEP and SENSITIVE.search(key) and value not in ("", None):
            conn["config"][key] = ""
            cleared.append(f"{conn.get('label')}.{key}")
    if isinstance(conn.get("secrets"), dict):
        conn["secrets"] = {k: "" for k in conn["secrets"]}
json.dump(cfg, open(sys.argv[2], "w"), ensure_ascii=False, indent="\t")
print("written", sys.argv[2], "- cleared:", ", ".join(cleared) or "nothing")
