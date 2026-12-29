#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 AnyMovie / TVBox 生成影视点播数据源（个人测试用途）

仅收集公开可访问的接口地址，不托管、不存储任何影视内容。

流程：
1. 拉取仍在维护的 TVBox 配置（含多仓），展开全部站点，相对路径补全为绝对地址
2. CMS 类站点逐个请求接口校验可用性，并读取分类判断是否有电影/剧集/纪录片
3. JS 类站点按名称特征挑选影视向的常用源
4. 输出 source/source.json、多仓入口 source/index.json 与状态报告
"""

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO_ROOT, "source")
STATUS_FILE = os.path.join(REPO_ROOT, "data", "status.json")

UA = "okhttp/3.15"
TIMEOUT = 8
WORKERS = 32
MAX_CMS = 60
MAX_JS = 70

# 公开的主流采集站接口（资源更新快，覆盖最新影视）
CURATED_CMS = [
    ("电影天堂", "https://caiji.dyttzyapi.com/api.php/provide/vod"),
    ("量子资源", "https://cj.lziapi.com/api.php/provide/vod"),
    ("黑木耳", "https://json.heimuer.xyz/api.php/provide/vod"),
    ("非凡资源", "https://api.ffzyapi.com/api.php/provide/vod"),
    ("无尽资源", "https://api.wujinapi.me/api.php/provide/vod"),
    ("如意资源", "https://cj.rycjapi.com/api.php/provide/vod"),
    ("天空资源", "https://api.tiankongapi.com/api.php/provide/vod"),
    ("1080资源", "https://api.1080zyku.com/inc/api.php"),
    ("小猫咪", "https://zy.xiaomaomi.cc/api.php/provide/vod"),
    ("茅台资源", "https://caiji.maotaizy.cc/api.php/provide/vod"),
    ("红牛资源", "https://www.hongniuzy2.com/api.php/provide/vod"),
    ("快看资源", "https://api.kuaikanzy.net/api.php/provide/vod"),
    ("光速资源", "https://api.guangsuapi.com/api.php/provide/vod"),
    ("U酷资源", "https://cj.ukuzy.com/api.php/provide/vod"),
    ("暴风资源", "https://bfzyapi.com/api.php/provide/vod"),
    ("闪电资源", "https://sdzyapi.com/api.php/provide/vod"),
    ("极速资源", "https://jszyapi.com/api.php/provide/vod"),
    ("魔都资源", "https://www.mdzyapi.com/api.php/provide/vod"),
    ("天涯资源", "https://tyyszy.com/api.php/provide/vod"),
    ("新浪资源", "https://api.xinlangapi.com/xinlangapi.php/provide/vod"),
    ("百度云", "https://api.apibdzy.com/api.php/provide/vod"),
    ("最大资源", "https://api.zuidapi.com/api.php/provide/vod"),
    ("豪华资源", "https://hhzyapi.com/api.php/provide/vod"),
    ("索尼资源", "https://suoniapi.com/api.php/provide/vod"),
    ("卧龙资源", "https://collect.wolongzyw.com/api.php/provide/vod"),
]

BASE = "https://raw.githubusercontent.com/gaotianliuyun/gao/master/"
CONFIG_SOURCES = [
    BASE + "0821.json",
    BASE + "0825.json",
    BASE + "0826.json",
    BASE + "0827.json",
    BASE + "XYQ.json",
    BASE + "js.json",
    "https://raw.githubusercontent.com/qist/tvbox/master/jsm.json",
]

JS_NAME_RE = re.compile(
    r"4K|8K|荐片|路飞|玩偶|厂长|豆瓣|磁力|多仓|影视|电影|剧集|剧场|纪录|热播|"
    r"蓝光|高清|资源|南瓜|小苹果|哔哩",
    re.I,
)

# 指定要加入的 4K / 高码率源（JS 引擎源，需播放器支持）
GAO = "https://raw.githubusercontent.com/gaotianliuyun/gao/master/"
DRPY = GAO + "lib/drpy2.min.js"
CURATED_JS = [
    ("厂长资源 4K", DRPY, GAO + "js/%E5%8E%82%E9%95%BF%E8%B5%84%E6%BA%90.js"),
    ("4K电影网", DRPY, GAO + "js/4K%E7%94%B5%E5%BD%B1%E7%BD%91.js"),
    ("Fun4K", DRPY, GAO + "js/Fun4K.js"),
    ("4K HDR 磁力", DRPY, GAO + "js/4khdr.js"),
]

FLAGS = [
    "youku", "qq", "iqiyi", "qiyi", "letv", "sohu", "tudou", "pptv",
    "mgtv", "wasu", "bilibili", "renrenmi",
]

LIVE_M3U = "https://raw.githubusercontent.com/cyy153/IPTV/main/aptv-merged.m3u"


def http_get(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def load_config(url):
    try:
        data = json.loads(http_get(url, 20))
        return data if isinstance(data, dict) else {}
    except Exception as exc:  # noqa: BLE001
        print(f"  [配置] 失败 {url} ({str(exc)[:40]})")
        return {}


def absolute(base, path):
    if not path:
        return path
    if path.startswith("http"):
        return path
    return urllib.parse.urljoin(base, path)


def expand(data, base, depth=0):
    if depth > 2 or not isinstance(data, dict):
        return [], []
    sites = []
    for site in data.get("sites") or []:
        if not isinstance(site, dict):
            continue
        site = dict(site)
        for field in ("api", "ext", "jar", "logo", "icon"):
            if isinstance(site.get(field), str):
                site[field] = absolute(base, site[field])
        sites.append(site)
    parses = list(data.get("parses") or [])
    for sub in data.get("urls") or []:
        sub_url = sub.get("url") if isinstance(sub, dict) else None
        if not sub_url:
            continue
        sub_url = absolute(base, sub_url)
        s2, p2 = expand(load_config(sub_url), sub_url, depth + 1)
        sites.extend(s2)
        parses.extend(p2)
    return sites, parses


def cms_probe(api):
    """三重校验：分类 -> 列表 -> 详情播放串，任何一步为空就判死"""
    base = api.split("?")[0]
    sep = "&" if "?" in base else "?"
    start = time.time()
    try:
        head = json.loads(http_get(f"{base}{sep}ac=list&pg=1"))
    except Exception:  # noqa: BLE001
        return False, [], 99
    names = [c.get("type_name", "") for c in (head.get("class") or []) if isinstance(c, dict)]
    if not names:
        return False, [], 99
    try:
        listing = json.loads(http_get(f"{base}{sep}ac=videolist&pg=1"))
        items = listing.get("list") or []
    except Exception:  # noqa: BLE001
        return False, names, 99
    if not items:
        return False, names, 99
    vid = items[0].get("vod_id")
    if vid in (None, ""):
        return False, names, 99
    try:
        detail = json.loads(http_get(f"{base}{sep}ac=detail&ids={vid}"))
        det = (detail.get("list") or [{}])[0]
    except Exception:  # noqa: BLE001
        return False, names, 99
    play = (det.get("vod_play_url") or "").strip()
    if not play:
        return False, names, round(time.time() - start, 2)
    # 搜索校验：搜索结果为空的话，App 里同一部片只有一条来源
    try:
        found = json.loads(http_get(f"{base}{sep}ac=detail&wd=%E8%AE%A9%E5%AD%90%E5%BC%B9%E9%A3%9E&pg=1"))
        if not (found.get("list") or []):
            return False, names, 99
    except Exception:  # noqa: BLE001
        return False, names, 99
    return True, names, round(time.time() - start, 2)


def main():
    print("[1/4] 拉取配置")
    all_sites, all_parses = [], []
    for url in CONFIG_SOURCES:
        cfg = load_config(url)
        if not cfg:
            continue
        sites, parses = expand(cfg, url)
        print(f"  {url.split('/')[-1]}: 站点 {len(sites)}")
        all_sites.extend(sites)
        all_parses.extend(parses)

    cms, js = {}, {}
    for cname, capi in CURATED_CMS:
        cms.setdefault(capi, (cname, {"name": cname, "api": capi, "type": 1}))
    for s in all_sites:
        api = (s.get("api") or "").strip()
        name = (s.get("name") or "").strip()
        if not api:
            continue
        if s.get("jar"):
            continue  # 依赖 jar 爬虫的源不纳入
        if re.search(r"provide/vod|api\.php|/api\.php|inc/api", api):
            cms.setdefault(api.split("?")[0], (name, s))
        elif api.endswith(".js") and JS_NAME_RE.search(name):
            ext_key = s.get("ext")
            ext_key = ext_key if isinstance(ext_key, str) else json.dumps(ext_key, ensure_ascii=False)
            js.setdefault(api + "|" + (ext_key or ""), (name, s))
    print(f"[2/4] CMS 站点 {len(cms)} 个 / JS 影视站点 {len(js)} 个")

    check = lambda item: (lambda a: (a[0], a[1], a[2], item[0], item[1][0], item[1][1]))(cms_probe(item[0]))  # noqa: E731
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(check, list(cms.items())))
    # 同一域名的重复站只留响应最快的一条
    best_host = {}
    for r in results:
        if not r[0]:
            continue
        host = urllib.parse.urlparse(r[3]).netloc.lower()
        if host not in best_host or r[2] < best_host[host][2]:
            best_host[host] = r
    good = sorted(best_host.values(), key=lambda r: -(len(r[1]) * 2 - r[2]))
    print(f"[3/4] CMS 可用 {len(good)} / {len(cms)}")

    sites_out = []
    for i, (nm, api, ext) in enumerate(CURATED_JS, 1):
        sites_out.append(
            {
                "key": f"hd{i:02d}",
                "name": nm,
                "type": 3,
                "api": api,
                "ext": ext,
                "searchable": 1,
                "quickSearch": 1,
                "filterable": 1,
            }
        )
    for i, (ok, cats, cost, api, name, site) in enumerate(good[:MAX_CMS], 1):
        entry = {
            "key": f"cms{i:03d}",
            "name": f"{name or '影视'}·{i}",
            "type": 1,
            "api": api,
            "searchable": 1,
            "quickSearch": 1,
            "filterable": 1,
        }
        if site.get("ext"):
            entry["ext"] = site["ext"]
        sites_out.append(entry)

    js_sorted = sorted(js.values(), key=lambda x: 0 if re.search(r"4K|8K|荐片|路飞", x[0]) else 1)
    for i, (name, site) in enumerate(js_sorted[:MAX_JS], 1):
        api = site["api"]
        entry = {
            "key": f"js{i:03d}",
            "name": f"{name or '影视JS'}",
            "type": 3,
            "api": api,
            "searchable": int(site.get("searchable") or 1),
            "quickSearch": int(site.get("quickSearch") or 1),
            "filterable": 1,
        }
        ext = site.get("ext")
        entry["ext"] = ext if isinstance(ext, str) else (json.dumps(ext, ensure_ascii=False) if ext else "")
        sites_out.append(entry)

    parses, seen = [], set()
    for p in all_parses:
        name, url = (p.get("name") or "").strip(), (p.get("url") or "").strip()
        if not name or not url or url in seen or "解析" in name:
            continue
        seen.add(url)
        parses.append({"name": name, "type": int(p.get("type") or 1), "url": url, "ext": p.get("ext") or {}})

    cfg = {
        "name": "个人测试影视源（自动维护）",
        "notice": "个人测试用途，仅收集公开可访问的接口地址，不托管、不存储任何影视内容",
        "sites": [x for x in sites_out if str(x["key"]).startswith("hd")]
        + [x for x in sites_out if x["type"] == 1],
        "parses": parses[:10],
        "flags": FLAGS,
        "lives": [{"name": "IPTV 直播", "type": 0, "url": LIVE_M3U, "playerType": 1}],
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "source.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)

    # 完整版（含 JS 源，需要播放器支持 JS 引擎）
    full = dict(cfg)
    full["sites"] = sites_out
    full["name"] = "个人测试影视源（含JS源）"
    with open(os.path.join(OUT_DIR, "full.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(full, fh, ensure_ascii=False, indent=2)

    # 纯 CMS 版本：不依赖 JS 引擎，兼容性最好
    cms_only = dict(cfg)
    cms_only["sites"] = [x for x in sites_out if x["type"] == 1]
    cms_only["name"] = "个人测试影视源（纯采集站）"
    with open(os.path.join(OUT_DIR, "cms.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cms_only, fh, ensure_ascii=False, indent=2)

    # 多仓入口（字符串数组写法，兼容更多分支）
    with open(os.path.join(OUT_DIR, "multi.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(
            {
                "name": "个人测试影视源（多仓）",
                "urls": [
                    "https://gh-proxy.com/https://raw.githubusercontent.com/cyy153/AnyMovie-Source/main/source/source.json"
                ],
            },
            fh,
            ensure_ascii=False,
            indent=2,
        )

    with open(os.path.join(OUT_DIR, "index.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(
            {
                "name": "个人测试影视源",
                "urls": [
                    {
                        "name": "影视点播（自动更新）",
                        "url": "https://gh-proxy.com/https://raw.githubusercontent.com/cyy153/AnyMovie-Source/main/source/source.json",
                    }
                ],
            },
            fh,
            ensure_ascii=False,
            indent=2,
        )

    doc_sites = sum(1 for r in good[:MAX_CMS] if re.search(r"纪录|纪实|记录", " ".join(r[1])))
    stats = {
        "cms_candidates": len(cms),
        "cms_alive": len(good),
        "js_sites": min(len(js_sorted), MAX_JS),
        "total_sites": len(sites_out),
        "sites_with_documentary": doc_sites,
        "parses": len(cfg["parses"]),
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    os.makedirs(os.path.dirname(STATUS_FILE), exist_ok=True)
    with open(STATUS_FILE, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=2)

    print("  可用采集站:", "、".join(r[4] for r in good))
    print(f"[4/4] 输出站点 {len(sites_out)} 个（CMS {len(sites_out) - min(len(js_sorted), MAX_JS)} + JS {min(len(js_sorted), MAX_JS)}），含纪录片分类的 CMS 站点 {doc_sites} 个")
    for r in good[:8]:
        print(f"  {r[4][:20]:22s} 分类 {len(r[1]):2d} 耗时 {r[2]:>5}s")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print(f"执行失败: {exc}", file=sys.stderr)
        sys.exit(1)
