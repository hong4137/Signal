"""곧 예매 — '예매가 열리는 순간이 사실상 마감'인 공연·행사를 화제와 상관없이 오픈 전에 띄운다.

사용자 규칙(2026-12-05, 알프레드 경유): 좌석이 정해져 있고, 날짜를 바꿀 수 없고, 그 날짜에 사람이 몰리면
예매 오픈 = 사실상 마감. 발표 때 이미 정해지는 네 가지로 가린다(화제·언급량은 매진 뒤에 커지는 늦은 신호라 쓰지 않는다).
  1 공급이 작다   — 회차·좌석·기간 한정, 첫·마지막·N회 한정, 팬미팅·쇼케이스, 공연 기간 3일 이하
  2 수요 정점 날짜 — 크리스마스 이브·당일, 연말·신년, 설·추석, 어린이날, 방학 첫 주말
  3 대체 불가     — 공연·시즌 한정 행사·내한(회차 많은 영화·상설 전시는 아님)
  4 판매자가 수요>공급을 안다 — 선예매·팬클럽·추첨·대기열 예고
둘 이상이면 '곧 예매'. 헛 알림은 일부러 넉넉히(놓침의 손해가 크다). 지난 매진 이력은 새벽 루틴이 가산.
관심: 아이(초1~2)와 갈 가족 공연 우선. 지역은 서울만, 해외 가수 내한은 고양·인천 같은 수도권 대형장까지(사용자 2026-12-06).

입력: data/trend/candidates.json(예매처 오픈 공지) · 출력: data/booking_watch.json — 오픈 시각 순.
"""
import io, json, os, re
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
HORIZON = 21          # 오늘 ~ +21일 안에 열리는 예매만

SUPPLY = re.compile(r"한정|\d+\s*회\s*(한정|공연)|단\s*\d+\s*(회|일)|단\s*하루|첫\s*(내한|단독|팬미팅|콘서트|투어)|마지막|라스트|피날레|"
                    r"내한|팬\s?미팅|팬\s?콘|팬\s?파티|쇼케이스|앙코르|앵콜|추가\s*회차|프리미어|프리뷰|소극장", re.I)
PEAK_WORD = re.compile(r"크리스마스|성탄|크리스마스\s?이브|X-?MAS|연말|송년|신년|새해|카운트다운|제야|설날|설\s?연휴|추석|어린이날|방학", re.I)
PRESALE = re.compile(r"선예매|팬클럽|멤버십|추첨|응모|대기열|사전\s?등록|얼리버드", re.I)
NOT_UNIQUE = re.compile(r"영화|상영|시사회|상설|전시회", re.I)
FAMILY = re.compile(r"가족|어린이|키즈|아동|유아|뽀로로|타요|핑크퐁|티니핑|브레드|신비아파트|겨울왕국|디즈니|지브리|호두까기|산타|인형극|마술|매직|버블", re.I)
# 지역 (사용자 2026-12-06): 서울만. 단 해외 가수 내한은 고양종합운동장 거리(고양·킨텍스·인천 인스파이어 등 수도권 대형장)까지 필수.
SEOUL = re.compile(r"서울|SEOUL|예술의전당|세종문화회관|블루스퀘어|샤롯데|충무아트|LG아트|롯데콘서트홀|KSPO|올림픽|잠실|고척|장충|코엑스|COEX|"
                   r"경희대|평화의전당|연세대|이화여대|고려대|화정체육관|서강대|메리홀|대학로|마포|홍대|신촌|성수|YES24\s?LIVE|예스24\s?라이브|YES24\s?스테이지|"
                   r"예스24스테이지|노들섬|강동아트|국립극장|디큐브|링크아트|광림아트|드림아트|백암아트|플러스씨어터|무신사\s?개러지|롤링홀|웨스트브릿지|벨로주|"
                   r"상상마당|SOL페이|명화라이브|티켓링크\s?라이브|핸드볼경기장|체조경기장|영등포|구로|노원|성북|용산|아이파크몰|한남|광화문", re.I)
NEAR = re.compile(r"고양|일산|킨텍스|KINTEX|GOYANG|ILSAN|인스파이어|INSPIRE|인천|INCHEON|송도|문학|수원|SUWON|성남|분당|부천|하남|안양|용인|과천|광명|김포|의정부|남양주|경기", re.I)
NAEHAN = re.compile(r"내한|LIVE\s?IN\s?(KOREA|SEOUL)|IN\s?KOREA|ASIA\s?TOUR|아시아\s?투어|첫\s?단독\s?공연\s?in", re.I)
REGION_OUT = re.compile(r"부산|대구|광주|대전|울산|창원|전주|청주|천안|포항|진주|제주|강릉|원주|순천|여수|목포|김해|구미|경산|칠곡|진해|안동|의성|경주|군산|익산|"
                        r"이천|평택|화성|오산|안성|여주|양평|가평|파주|BUSAN|DAEGU|세종예술의전당|세종시|세종\s*\(|-\s*세종\b", re.I)
PEAK_DAYS = {"12-24", "12-25", "12-31", "01-01", "05-05"}
# 설·추석 연휴(해마다 바뀐다 — 연간 시즌표에서 확인해 늘린다). 2027 설 연휴 앞뒤 넉넉히 2/5~2/9(⚠ 공식 공휴일 확인 필요)
PEAK_DATES = {"2027-02-05", "2027-02-06", "2027-02-07", "2027-02-08", "2027-02-09"}


def load(p, d):
    try:
        return json.load(io.open(p, encoding="utf-8"))
    except Exception:
        return d


def peak_date(start, end):
    """공연 기간이 7일 이하이면서 정점 날짜를 품을 때만 — 석 달짜리 장기 공연은 그 날짜 회차만 붐빈다(장기 공연은 제목에 '크리스마스' 같은 말이 있을 때만)."""
    if not start:
        return False
    try:
        a = datetime.strptime(start[:10], "%Y-%m-%d")
        b = datetime.strptime((end or start)[:10], "%Y-%m-%d")
    except ValueError:
        return False
    if (b - a).days > 6:
        return False
    d = a
    while d <= b and (d - a).days < 120:
        if d.strftime("%m-%d") in PEAK_DAYS or d.strftime("%Y-%m-%d") in PEAK_DATES:
            return True
        d += timedelta(days=1)
    return False


def short_run(start, end):
    try:
        return (datetime.strptime(end[:10], "%Y-%m-%d") - datetime.strptime(start[:10], "%Y-%m-%d")).days <= 2
    except (TypeError, ValueError):
        return False


def judge(c):
    t = c.get("title") or ""
    flags, why = [], []
    if SUPPLY.search(t) or short_run(c.get("start"), c.get("end")):
        flags.append("공급")
        m = SUPPLY.search(t)
        why.append("공연 기간 3일 이하" if not m else f"'{m.group(0)}'")
    if PEAK_WORD.search(t) or peak_date(c.get("start"), c.get("end")):
        flags.append("날짜")
        m = PEAK_WORD.search(t)
        why.append(f"'{m.group(0)}'" if m else "수요 정점 날짜에 공연")
    if not NOT_UNIQUE.search(t):
        flags.append("대체불가")
    if c.get("presale") or PRESALE.search(t):
        flags.append("선예매")
        why.append("선예매·추첨 있음")
    place = f"{t} {c.get('venue') or ''}"
    # 지방 표시를 먼저 본다 — '세종예술의전당'(세종시)이 '예술의전당'으로 서울에 걸리지 않게
    region = "지방" if REGION_OUT.search(place) else ("서울" if SEOUL.search(place) else ("수도권" if NEAR.search(place) else "미상"))
    return flags, why, region, bool(FAMILY.search(t) or "가족" in (c.get("genre") or "") or "아동" in (c.get("genre") or ""))


UA = {"User-Agent": "TrendsetterBot/0.1 (+https://signal.sharktalk.co.kr; feeds@sharktalk.co.kr)"}
CACHE = os.path.join(ROOT, "data", "booking_watch_cache.json")


def detail(c, cache):
    """YES24·멜론 오픈 공지 목록엔 장소·공연일이 없다 — 상세를 한 번 읽어 장소·일시를 캐시(자기 공지 페이지, 예매 경로 아님)."""
    if c["id"] in cache:
        return cache[c["id"]]
    import time, urllib.parse, urllib.request
    from html import unescape
    nid = c["id"].split(":", 1)[1]
    try:
        time.sleep(1.0)
        if c["source"] == "yes24":
            req = urllib.request.Request("https://ticket.yes24.com/New/Notice/Ajax/axRead.aspx",
                                         data=urllib.parse.urlencode({"bId": nid, "genre": "", "province": "", "order": "1"}).encode(),
                                         headers={**UA, "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
        else:
            req = urllib.request.Request(f"https://ticket.melon.com/csoon/detail.htm?csoonId={nid}", headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            h = r.read().decode("utf-8", "replace")
    except Exception:
        return {}
    t = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", h)))
    v = re.search(r"(?:공연\s?)?장소\s*[:：]\s*([^:：]{2,40}?)(?=\s+-|\s+(?:티켓|관람|러닝|예매|공연\s?소개|가격|출연)|$)", t)
    w = re.search(r"일시\s*[:：]\s*([^:：]{4,60}?)(?=\s+-|\s+(?:공연\s?)?장소|$)", t)
    days = []
    if w:
        m = re.search(r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일", w.group(1))
        if m:
            y, mo = int(m.group(1)), int(m.group(2))
            days = [int(m.group(3))] + [int(x) for x in re.findall(r"[,~·]\s*(\d{1,2})\s*일", w.group(1))]
            days = [f"{y}-{mo:02d}-{d:02d}" for d in days if 1 <= d <= 31]
    res = {"venue": v.group(1).strip() if v else None, "start": min(days) if days else None, "end": max(days) if days else None}
    cache[c["id"]] = res
    return res


# ───────── 한정 드롭 (v0.2, 사용자 2026-12-16 "한정 드롭까지 넓혀") ─────────
# 판매도 같은 규칙이다 — 수량이 정해져 있고 시각이 정해져 있으면 열리는 순간이 마감. 온라인·전국이라 지역 제한 없음.
HYPE = re.compile(r"조던\s*(1|3|4|5|6|11|12)\b|에어\s?조던\s*(1|3|4|5|6|11|12)\b|덩크|코비\s*\d+\s*프로트로|트래비스|Travis|니고|Nigo|지드래곤|G-?Dragon|"
                  r"피스마이너스원|오프\s?화이트|Off-?White|스투시|Stussy|사카이|sacai|언더커버|자크뮈스|Jacquemus|슈프림|Supreme|팔라스|Palace|"
                  r"제이홉|j-?hope|스누피|Snoopy|코르테이즈|Corteiz", re.I)
APPAREL = re.compile(r"팬츠|티셔츠|후디|재킷|크루넥|스웻|\b탑\b|조거|베스트|쇼츠|양말|모자|캡\b|가방|백팩|풀오버|셔츠|양말|레깅스|브라", re.I)
KIDS = re.compile(r"키즈|베이비|리틀|주니어|토들러|\bGS\b|\bPS\b|\bTD\b", re.I)
DROP_KW = {
    "starbucks": re.compile(r"MD|텀블러|컬렉션|프리퀀시|한정|에디션|콜라보|협업|케이크|사전\s?예약|출시", re.I),
    "pokemon": re.compile(r"발매|응모|추첨|예약|한정|선착순|판매|확장팩|프리미엄|스페셜\s?세트", re.I),
    "linefriends": re.compile(r".", re.I),     # 드롭 게시판 글은 전부 협업·한정 드롭
}
DROP_SKIP = re.compile(r"캠페인|일회용컵|라이브\s*공연|공연\s*일정|Share|HOME|메달|업데이트|대회|개최|플레이어|리그|이용\s?약관|안내\s?드립니다$", re.I)


def find_when(text, ref):
    """글에서 출시·예약·응모 날짜와 시각 — '12월 2일', '2026.12.11 10:00', '12/19(금) 오전 10시'. 연도 없으면 가까운 미래로."""
    m = re.search(r"(?:(\d{4})\s*[.년\-/]\s*)?(\d{1,2})\s*(?:월|[./])\s*(\d{1,2})\s*일?(?:\s*\([월화수목금토일]\))?"
                  r"(?:\s*(오전|오후)?\s*(\d{1,2})\s*(?:시|:)\s*(\d{2})?)?", text or "")
    if not m:
        return None, None
    y, mo, d, ap, h, mi = m.groups()
    try:
        mo, d = int(mo), int(d)
        y = int(y) if y else (ref.year + (1 if mo < ref.month - 6 else 0))
        day = datetime(y, mo, d)
    except ValueError:
        return None, None
    if h:
        hh = int(h) + (12 if ap == "오후" and int(h) < 12 else 0)
        if hh < 24:
            return day.strftime("%Y-%m-%d"), f"{hh:02d}:{int(mi or 0):02d}"
    return day.strftime("%Y-%m-%d"), None


def drop_detail(c, cache):
    """제목에 날짜가 없는 드롭 공지 — 공지 페이지를 한 번 읽어 출시·예약·응모 문장 근처의 날짜를 캐시."""
    if c["id"] in cache:
        return cache[c["id"]]
    import time, urllib.request
    from html import unescape
    res = {}
    try:
        time.sleep(1.0)
        with urllib.request.urlopen(urllib.request.Request(c["url"], headers=UA), timeout=30) as r:
            h = r.read().decode("utf-8", "replace")
        t = re.sub(r"\s+", " ", unescape(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", h, flags=re.S)))
        for m in re.finditer(r"출시|판매|발매|예약|응모|추첨|오픈|런칭", t):
            day, hm = find_when(t[m.start():m.start() + 80], NOW)
            if day and day >= NOW.strftime("%Y-%m-%d"):
                res = {"day": day, "time": hm}
                break
    except Exception:
        pass
    cache[c["id"]] = res
    return res


def drops(cands, cache):
    """SNKRS(응모 전부 + 유명 협업·인기 레트로 신발 선착순) · 스타벅스 MD·케이크 예약 · 포켓몬 발매·응모 · 라인프렌즈 드롭."""
    today, hi = NOW.strftime("%Y-%m-%d"), (NOW + timedelta(days=HORIZON)).strftime("%Y-%m-%d")
    out, seen = [], set()
    for c in cands:
        src, t = c.get("source"), c.get("title") or ""
        if src == "snkrs":
            if not c.get("open") or not (today <= c["open"][:10] <= hi) or KIDS.search(t):
                continue
            draw = c.get("method") == "DRAW"
            if not draw and (APPAREL.search(t) or not HYPE.search(t)):
                continue
            key = re.sub(r"[^0-9A-Za-z가-힣]", "", re.sub(r"(남성|여성)\s*신발|신발|농구화", "", t))[:16] + c["open"]
            if key in seen:
                continue
            seen.add(key)
            out.append({"id": c["id"], "kind": "drop", "title": t, "open": c["open"], "allday": False, "source": src, "url": c.get("url"),
                        "how": "응모" if draw else "선착순 발매", "price": c.get("price"), "close": c.get("close"),
                        "flags": ["공급", "대체불가"] + (["선예매"] if draw else []), "why": ["SNKRS " + ("응모(추첨)" if draw else "선착순")],
                        "region": "온라인", "family": False})
            continue
        if src not in DROP_KW or (src == "linefriends" and c.get("kind") != "drop"):
            continue
        if DROP_SKIP.search(t) or not DROP_KW[src].search(t):
            continue
        day, hm = find_when(t, NOW)
        if not day:
            x = drop_detail(c, cache) if c.get("url") else {}
            day, hm = x.get("day"), x.get("time")
        if not day or not (today <= day <= hi):
            continue
        how = "응모" if re.search(r"응모|추첨", t) else ("사전 예약" if re.search(r"예약", t) else "출시")
        out.append({"id": c["id"], "kind": "drop", "title": t, "open": f"{day} {hm or '12:00'}", "allday": not hm, "source": src,
                    "url": c.get("url"), "how": how, "flags": ["공급", "대체불가"] + (["선예매"] if how == "응모" else []),
                    "why": [{"starbucks": "스타벅스 한정", "pokemon": "포켓몬 발매·응모", "linefriends": "라인프렌즈 드롭"}[src]],
                    "region": "온라인·매장", "family": src == "pokemon"})
    return out


def main():
    cands = load(os.path.join(ROOT, "data", "trend", "candidates.json"), {"items": []})["items"]
    cache = load(CACHE, {})
    lo, hi = NOW.strftime("%Y-%m-%d %H:%M"), (NOW + timedelta(days=HORIZON)).strftime("%Y-%m-%d %H:%M")
    out, seen = [], {}
    for c in cands:
        if c.get("kind") != "ticket" or not c.get("open") or not (lo <= c["open"] <= hi):
            continue
        if c["source"] in ("yes24", "melon") and not c.get("venue"):
            c = {**c, **{k: v for k, v in detail(c, cache).items() if v}}
        flags, why, region, family = judge(c)
        naehan = bool(NAEHAN.search(c.get("title") or ""))
        if not (region == "서울" or (naehan and region == "수도권")):
            continue                        # 서울만 — 내한은 고양·인천까지
        # 대체불가는 공연이면 거의 늘 켜져 있으니 '둘 이상' = 다른 신호가 하나 이상
        if len([f for f in flags if f != "대체불가"]) < 1 or "대체불가" not in flags:
            continue
        key = re.sub(r"단독판매|티켓\s*오픈|오픈|안내|[^0-9A-Za-z가-힣]", "", c["title"])[:14] + c["open"][:10]
        item = {"id": c["id"], "title": c["title"], "open": c["open"], "source": c["source"], "url": c.get("url"), "naehan": naehan,
                "venue": c.get("venue"), "show": f"{c['start']}~{c['end']}" if c.get("start") else None,
                "presale": c.get("presale"), "flags": flags, "why": why, "region": region, "family": family,
                "views": (c.get("signals") or {}).get("views")}
        if key in seen:                     # 같은 공연이 예매처 여러 곳에 — 하나로
            seen[key]["also"] = seen[key].get("also", []) + [c["source"]]
            continue
        seen[key] = item
        out.append(item)
    for x in out:
        x.setdefault("kind", "ticket")
    out += drops(cands, cache)
    # 순서: 오픈 날짜 → 가족 → 신호 수 → 오픈 시각
    out.sort(key=lambda x: (x["open"][:10], not x["family"], -len(x["flags"]), x["open"]))
    io.open(CACHE, "w", encoding="utf-8", newline="\n").write(json.dumps(cache, ensure_ascii=False, indent=1))
    res = {"updated": NOW.strftime("%Y-%m-%d %H:%M"), "rule": "공연: 공급·날짜·대체불가·선예매 중 둘 이상 / 한정 드롭: SNKRS 응모·유명 협업, 스타벅스 MD·케이크 예약, 포켓몬 발매·응모, 라인프렌즈 드롭", "horizon_days": HORIZON, "items": out}
    io.open(os.path.join(ROOT, "data", "booking_watch.json"), "w", encoding="utf-8", newline="\n").write(json.dumps(res, ensure_ascii=False, indent=1))
    print("곧 예매", len(out), "건")


if __name__ == "__main__":
    main()
