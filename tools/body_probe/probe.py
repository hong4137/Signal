#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
외신 브리핑 원문 확보 측정 — GitHub Actions 회선에서 매체별로 원문이 몇 자 읽히는지 잰다. (2026-12-23, 일회성)

이 저장소는 공개다. 기사 본문은 어디에도 남기지 않는다 — 결과(result.json)와 로그에는 글자 수·상태만 쓴다.
robots.txt 가 막은 주소는 받지 않는다. 유료벽·차단은 뚫지 않는다.
JSON-LD 의 isAccessibleForFree 가 false 면 구독자 전용으로 보고 '막힘'으로 센다.

방법
  html     : 페이지 받아 trafilatura 추출
  para     : 같은 페이지의 <p> 문단 모으기
  jsonld   : 페이지 속 JSON-LD articleBody (공개 기사일 때만 인정)
  wpapi    : 테크크런치 공개 글 API (/wp-json/wp/v2/posts?slug=)
  gnews    : 원문이 1,500자 미만인 카드 — 구글 뉴스 검색 피드(키 없음)로 같은 사건 다른 보도 찾기, 링크가 원 주소로 풀리는지
"""
import json, re, time, html as H
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, quote_plus
from urllib import robotparser
import xml.etree.ElementTree as ET

import requests

HERE = Path(__file__).resolve().parent
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36")
HEAD = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
GOOD = 1500
_robots = {}


def robots_ok(url):
    p = urlparse(url); host = p.scheme + "://" + p.netloc
    if host not in _robots:
        rp = robotparser.RobotFileParser()
        try:
            r = requests.get(host + "/robots.txt", headers=HEAD, timeout=15)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        except Exception:
            rp.parse([])
        _robots[host] = rp
    return _robots[host].can_fetch("*", url)


def strip(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def jsonld(page):
    body, free = "", None
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            d = json.loads(m.group(1).strip())
        except Exception:
            continue
        stack = d if isinstance(d, list) else [d]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x; continue
            if not isinstance(x, dict):
                continue
            stack += [v for v in x.values() if isinstance(v, (list, dict))]
            if x.get("articleBody"):
                b = strip(x["articleBody"])
                if len(b) > len(body):
                    body = b
                    f = x.get("isAccessibleForFree")
                    free = (str(f).lower() not in ("false", "0")) if f is not None else None
    return body, free


def probe(url):
    res = {"url": url, "domain": urlparse(url).netloc.replace("www.", "")}
    if not robots_ok(url):
        res["status"] = "robots"; return res
    t0 = time.time()
    try:
        r = requests.get(url, headers=HEAD, timeout=25, allow_redirects=True)
    except Exception as err:
        res["status"] = "net:" + type(err).__name__; return res
    res["status"], res["sec"] = "http:%d" % r.status_code, round(time.time() - t0, 1)
    if r.status_code != 200:
        if "techcrunch.com" in url:
            res.update(wpapi(url))
        return res
    page = r.text
    try:
        import trafilatura
        res["html"] = len(trafilatura.extract(page, favor_precision=True, url=url) or "")
    except Exception:
        res["html"] = 0
    res["para"] = len(" ".join(p for p in (strip(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S | re.I)) if len(p) > 60))
    jb, free = jsonld(page)
    res["jsonld"], res["free"] = len(jb), free
    res["paywall_hint"] = bool(re.search(r'isAccessibleForFree"?\s*:\s*"?false|paywall|subscriber-only|metered', page, re.I))
    if "techcrunch.com" in url:
        res.update(wpapi(url))
    return res


def wpapi(url):
    slug = urlparse(url).path.rstrip("/").split("/")[-1]
    try:
        r = requests.get("https://techcrunch.com/wp-json/wp/v2/posts", params={"slug": slug, "_fields": "content"},
                         headers=HEAD, timeout=20)
        js = r.json() if r.status_code == 200 else []
        return {"wpapi": len(strip(js[0]["content"]["rendered"])) if js else 0, "wpapi_http": r.status_code}
    except Exception as err:
        return {"wpapi": 0, "wpapi_http": "err:" + type(err).__name__}


def best(res):
    """공개로 인정되는 가장 긴 본문 길이.
    JSON-LD 가 isAccessibleForFree=false(구독자 전용)라고 하면 어떤 방법으로 읽혀도 0 — 유료벽을 넘지 않는다.
    para(문단 모으기)는 관련 기사·메뉴까지 섞여 부풀므로 참고로만 적고 셈에 넣지 않는다."""
    if res.get("free") is False:
        res["status"] = "paywalled"
        return 0
    return max(res.get("html", 0), res.get("wpapi", 0), res.get("jsonld", 0))


def gnews(title):
    q = " ".join(re.findall(r"[A-Za-z0-9$.'-]+", title)[:10])
    u = "https://news.google.com/rss/search?q=%s+when:7d&hl=en-US&gl=US&ceid=US:en" % quote_plus(q)
    out = {"query": q}
    try:
        r = requests.get(u, headers=HEAD, timeout=20)
        out["http"] = r.status_code
        items = ET.fromstring(r.content).findall(".//item") if r.status_code == 200 else []
    except Exception as err:
        out["http"] = "err:" + type(err).__name__; return out
    out["items"] = len(items)
    out["sources"] = [(i.findtext("source") or "")[:40] for i in items[:8]]
    if items:   # 첫 링크가 원 주소로 풀리는지
        link = items[0].findtext("link")
        try:
            rr = requests.get(link, headers=HEAD, timeout=20, allow_redirects=True)
            out["resolve_final"] = urlparse(rr.url).netloc      # news.google.com 이면 원 주소로 안 풀림
            m = re.search(r'data-n-au="([^"]+)"|<a[^>]+href="(https?://(?!news\.google)[^"]+)"', rr.text)
            out["resolve_in_page"] = urlparse((m.group(1) or m.group(2))).netloc if m else ""
        except Exception as err:
            out["resolve_final"] = "err:" + type(err).__name__
    return out


def main():
    urls = json.loads((HERE / "urls.json").read_text(encoding="utf-8"))
    rows = []
    for i, u in enumerate(urls):
        res = probe(u["url"]); res.update(ed=u["ed"], id=u["id"])
        res["best"] = best(res)
        if res["best"] < GOOD:
            res["gnews"] = gnews(u["title"])
        rows.append(res)
        print("%2d %-18s %-9s best=%5d html=%5s para=%5s jsonld=%5s free=%s wp=%s %s" % (
            i, res["domain"][:18], res["status"], res["best"], res.get("html"), res.get("para"),
            res.get("jsonld"), res.get("free"), res.get("wpapi", "-"),
            ("gnews=%s/%s" % (res["gnews"].get("items"), res["gnews"].get("resolve_final"))) if "gnews" in res else ""), flush=True)
        time.sleep(0.8)
    by = defaultdict(Counter)
    for r in rows:
        by[r["domain"]]["n"] += 1
        by[r["domain"]]["good"] += r["best"] >= GOOD
    summary = {d: {"n": c["n"], "good": c["good"]} for d, c in sorted(by.items())}
    (HERE / "result.json").write_text(json.dumps({"run_at": datetime.now(timezone.utc).isoformat(), "min_chars": GOOD,
                                                   "by_domain": summary, "rows": rows}, ensure_ascii=False, indent=1),
                                      encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
