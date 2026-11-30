# -*- coding: utf-8 -*-
"""开发调试：单站点单靶标检索。用法：python -m app.debug_test ptg p21"""

import json
import sys

from .engine import Engine
from .sites import get_site


def main():
    site_key = sys.argv[1]
    target = sys.argv[2]
    if site_key == "all":
        eng = Engine(save_snapshot=False)
        for k in eng.site_keys:
            rec, log = eng._one(k, target)
            print(json.dumps({"rec": rec, "log": log}, ensure_ascii=False, indent=1)[:1800])
        return
    site = get_site(site_key)
    cands = site.search(target)
    print(f"[{site_key}] 候选 {len(cands)} 个")
    for c in cands[:6]:
        print("  -", c.name, "|", c.catalog, "|", c.url)
    if cands:
        print(json.dumps(site.detail(cands[0]), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
