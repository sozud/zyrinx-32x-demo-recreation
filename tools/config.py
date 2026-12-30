"""The settings of config.mk and local.mk, for the Python tools: config.get("FURNACE"). The environment goes before local.mk, and that before config.mk."""

import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get(name):
    if os.environ.get(name):
        return os.environ[name]
    v = {"ROOT": ROOT}
    for f in ("config.mk", "local.mk"):
        for l in open(f"{ROOT}/{f}") if os.path.exists(f"{ROOT}/{f}") else ():
            m = re.match(r"(\w+)\s*[?:]?=\s*(.*?)\s*$", l)
            if m and m[1] != "ROOT":
                v[m[1]] = m[2]
    x = v[name]
    while m := re.search(r"\$\((\w+)\)", x):
        x = x.replace(m[0], v[m[1]])
    return os.path.expanduser(x)
