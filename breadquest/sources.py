"""Adapters for public job feeds. Each returns a list of Posting; none of them log in.

`fetch(url, method="GET", headers=None, data=None) -> (status, text)` is injected so tests can
replay saved responses. A failing source raises SourceError; the run records it as a coverage
gap instead of pretending the source had no jobs.
"""

import datetime as dt
import html
import json
import re
import time
import urllib.error
import urllib.parse
import http.client
import urllib.request
from dataclasses import dataclass, field

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) personal-job-search/1.0"


class SourceError(Exception):
    pass


@dataclass
class Posting:
    source: str                 # feed id, e.g. "greenhouse:agilerobotsse" or "ba"
    feed_ref: str               # id inside that feed
    employer: str
    title: str
    url: str
    employer_feed: bool         # True = the employer's own ATS; False = job board
    city: str | None = None
    lat: float | None = None
    lon: float | None = None
    req_id: str | None = None
    apply_url: str | None = None
    posted: str | None = None   # YYYY-MM-DD; employer date if employer_feed else board date
    hours: str | None = None
    hint: str | None = None     # feed's own employment-type label
    extra: dict = field(default_factory=dict)


def http_fetch(url, method="GET", headers=None, data=None, timeout=25, pause=0.4):
    req = urllib.request.Request(url, method=method, data=data,
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/xml, text/html;q=0.9, */*;q=0.5",
                                          **(headers or {})})
    time.sleep(pause)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, http.client.HTTPException, ConnectionError) as e:
        raise SourceError(f"{url}: {e}") from e


def _get_json(fetch, url, **kw):
    status, text = fetch(url, **kw)
    if status != 200:
        raise SourceError(f"{url}: HTTP {status}")
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise SourceError(f"{url}: not JSON") from e


def _date(value):
    return value[:10] if value else None


def _clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def recruitee(cfg, fetch):
    data = _get_json(fetch, cfg["url"])
    src = f"recruitee:{urllib.parse.urlparse(cfg['url']).netloc}"
    out = []
    for o in data.get("offers", []):
        hours = f"{o['min_hours']}–{o['max_hours']}" if o.get("min_hours") else None
        out.append(Posting(src, str(o["id"]), cfg["name"], o["title"].strip(), o.get("careers_url"), True,
                           city=o.get("city"), apply_url=o.get("careers_apply_url"),
                           posted=_date(o.get("published_at")), hours=hours, hint=o.get("employment_type_code")))
    return out


def greenhouse(cfg, fetch):
    board = cfg["board"]
    data = _get_json(fetch, f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs")
    out = []
    for j in data.get("jobs", []):
        out.append(Posting(f"greenhouse:{board}", str(j["id"]), cfg["name"], j["title"].strip(), j["absolute_url"], True,
                           city=(j.get("location") or {}).get("name"),
                           posted=_date(j.get("first_published") or j.get("updated_at")),
                           extra={"date_kind": "first_published" if j.get("first_published") else "updated_at"}))
    return out


def ashby(cfg, fetch):
    """Ashby public posting API (Applied Intuition, The Exploration Company, Tacto, ...)."""
    board = cfg["board"]
    data = _get_json(fetch, f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        # Secondary locations matter: "Barcelona; Berlin; Munich" must still screen as Munich.
        places = [j.get("location") or ""] + [x.get("location", "") for x in j.get("secondaryLocations") or []]
        out.append(Posting(f"ashby:{board}", str(j["id"]), cfg["name"], j["title"].strip(), j.get("jobUrl"), True,
                           city="; ".join(p for p in places if p) or None, apply_url=j.get("applyUrl"),
                           posted=_date(j.get("publishedAt")), hint=j.get("employmentType")))
    return out


def lever(cfg, fetch):
    """Lever public postings API. EU-hosted boards (jobs.eu.lever.co) use api.eu.lever.co."""
    company = cfg["company"]
    host = "api.eu.lever.co" if cfg.get("region") == "eu" else "api.lever.co"
    status, text = fetch(f"https://{host}/v0/postings/{company}?mode=json")
    if status != 200:
        raise SourceError(f"lever:{company}: HTTP {status}")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise SourceError(f"lever:{company}: not JSON") from e
    out = []
    for j in data:
        cats = j.get("categories") or {}
        created = j.get("createdAt")
        posted = dt.datetime.fromtimestamp(created / 1000, dt.timezone.utc).date().isoformat() if created else None
        places = [cats.get("location") or ""] + list(cats.get("allLocations") or [])
        out.append(Posting(f"lever:{company}", j["id"], cfg["name"], j["text"].strip(), j.get("hostedUrl"), True,
                           city="; ".join(dict.fromkeys(p for p in places if p)) or None, apply_url=j.get("applyUrl"),
                           posted=posted, hint=cats.get("commitment")))
    return out


def personio(cfg, fetch):
    slug = cfg["slug"]
    status, text = fetch(f"https://{slug}.jobs.personio.de/xml?language=en")
    if status != 200 or "<workzag-jobs" not in text:
        raise SourceError(f"personio:{slug}: HTTP {status}")
    out = []
    for block in re.findall(r"<position>(.*?)</position>", text, re.S):
        def tag(name):
            m = re.search(rf"<{name}>(.*?)</{name}>", block, re.S)
            return html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1))).strip() if m else None
        pid = tag("id")
        out.append(Posting(f"personio:{slug}", pid, cfg["name"], tag("name"),
                           f"https://{slug}.jobs.personio.de/job/{pid}", True, city=tag("office"),
                           posted=_date(tag("createdAt")), hint=" ".join(filter(None, [tag("employmentType"), tag("schedule")]))))
    return out


def smartrecruiters(cfg, fetch):
    company = cfg["company"]
    params = {"limit": 100, "country": "de", **cfg.get("params", {})}
    out, offset = [], 0
    while True:
        url = f"https://api.smartrecruiters.com/v1/companies/{company}/postings?" + urllib.parse.urlencode({**params, "offset": offset})
        data = _get_json(fetch, url)
        for p in data.get("content", []):
            out.append(Posting(f"smartrecruiters:{company}", p["id"], cfg["name"], p["name"].strip(),
                               f"https://jobs.smartrecruiters.com/{company}/{p['id']}", True,
                               city=(p.get("location") or {}).get("city"), req_id=p.get("refNumber"),
                               posted=_date(p.get("releasedDate")), hint=(p.get("typeOfEmployment") or {}).get("label")))
        offset += params["limit"]
        if offset >= data.get("totalFound", 0) or offset >= 1000:
            return out


def _workday_date(posted_on, today):
    text = (posted_on or "").lower()
    if "today" in text:
        return today.isoformat()
    if "yesterday" in text:
        return (today - dt.timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)\+? days? ago", text)
    if m and "+" not in text:
        return (today - dt.timedelta(days=int(m.group(1)))).isoformat()
    return None  # "30+ Days Ago": unknown exact date


def workday(cfg, fetch, today=None):
    today = today or dt.date.today()
    seen, out = set(), []
    for term in cfg.get("search", [""]):
        offset = 0
        while offset < 200:
            body = json.dumps({"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": term}).encode()
            data = _get_json(fetch, cfg["url"], method="POST", headers={"Content-Type": "application/json"}, data=body)
            jobs = data.get("jobPostings", [])
            for j in jobs:
                path = j.get("externalPath", "")
                if path in seen or not j.get("title"):  # Workday sometimes returns entries without a title
                    continue
                seen.add(path)
                req = (j.get("bulletFields") or [None])[0]
                out.append(Posting(f"workday:{cfg['name'].lower()}", path, cfg["name"], j["title"].strip(), cfg["site"] + path, True,
                                   city=j.get("locationsText"), req_id=req, posted=_workday_date(j.get("postedOn"), today),
                                   extra={"posted_on": j.get("postedOn")}))
            offset += 20
            if offset >= data.get("total", 0) or not jobs:
                break
    return out


def bamboohr(cfg, fetch):
    slug = cfg["slug"]
    data = _get_json(fetch, f"https://{slug}.bamboohr.com/careers/list")
    return [Posting(f"bamboohr:{slug}", str(j["id"]), cfg["name"], j["jobOpeningName"].strip(),
                    f"https://{slug}.bamboohr.com/careers/{j['id']}", True, city=(j.get("location") or {}).get("city"),
                    hint=j.get("employmentStatusLabel"))
            for j in data.get("result", [])]


def dlr_rss(cfg, fetch):
    """SAP SuccessFactors career-site RSS (DLR, MAN/TRATON, Canon Production Printing)."""
    out, seen = [], set()
    for term in cfg.get("search", [""]):
        status, text = fetch(cfg["url"] + urllib.parse.quote(f"({term})" if term else ""))
        if status != 200:
            raise SourceError(f"dlr_rss {term!r}: HTTP {status}")
        for item in re.findall(r"<item>(.*?)</item>", text, re.S):
            def tag(name):
                m = re.search(rf"<{name}>(.*?)</{name}>", item, re.S)
                return html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1))).strip() if m else ""
            link = tag("link")
            m = re.search(r"/(\d{6,})/", link)
            if not m or m.group(1) in seen:
                continue
            seen.add(m.group(1))
            title = tag("title")
            city = re.search(r"\(([^()]*)\)\s*$", title)
            if cfg.get("city") and (not city or "Default" in city.group(1)):
                city = re.match(r"(.*)", cfg["city"])      # SAP placeholder location ("DefaultSFJobLocation")
            pub = tag("pubDate")
            try:
                posted = dt.datetime.strptime(pub[:16], "%a, %d %b %Y").date().isoformat()
            except ValueError:
                posted = None
            out.append(Posting("dlr_rss", m.group(1), cfg["name"], re.sub(r"\s*\([^()]*\)\s*$", "", title),
                               link.split("?")[0], True, city=city.group(1) if city else None, posted=posted))
    return out


def rexx(cfg, fetch):
    status, text = fetch(cfg["url"])
    if status != 200:
        raise SourceError(f"rexx {cfg['url']}: HTTP {status}")
    out, seen = [], set()
    base = cfg["url"].rstrip("/")
    for href, ref, title in re.findall(r'href="([^"]*-j(\d+)\.html)"[^>]*>([^<]+)<', text):
        if ref in seen or not title.strip():
            continue
        seen.add(ref)
        url = href if href.startswith("http") else base + "/" + href.lstrip("/")
        out.append(Posting(f"rexx:{urllib.parse.urlparse(base).netloc}", f"j{ref}", cfg["name"], _clean(title), url, True,
                           city=cfg.get("city")))
    return out


def eightfold(cfg, fetch):
    """Eightfold careers search (Infineon). `/api/pcsx/search` answers without login, ten jobs per page.

    It lists every job at each configured location label (no keyword or role filter), so the feed is
    complete for those places. A label that Eightfold geocodes wrongly ("Mch CAMP" = Munich Campeon,
    placed in South Africa) is searched by its own name and renamed through `location_aliases`."""
    host, domain = cfg["host"], cfg["domain"]
    aliases = cfg.get("location_aliases", {})
    cap = cfg.get("max_jobs", 1000)
    src = f"eightfold:{domain}"
    out, seen = [], set()
    for place in cfg.get("locations", [""]):
        start = 0
        while True:
            # Newest first: a job posted while we page only repeats a row, it never pushes one out.
            params = {"domain": domain, "location": place, "start": start, "sort_by": "timestamp", **cfg.get("params", {})}
            data = _get_json(fetch, f"https://{host}/api/pcsx/search?" + urllib.parse.urlencode(params))
            body = data.get("data") if isinstance(data, dict) else None
            if not isinstance(body, dict) or "positions" not in body:
                raise SourceError(f"eightfold:{domain} {place!r}: no job list in the answer")
            jobs = body["positions"] or []
            for j in jobs:
                pid = str(j["id"])
                if pid in seen:
                    continue
                seen.add(pid)
                places = [aliases.get(x, x) for x in j.get("locations") or []]
                ts = j.get("postedTs")
                posted = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat() if ts else None
                req = j.get("displayJobId") or j.get("atsJobId")
                title = _clean(j["name"])
                if req:  # some titles end in their own id: "... (f/m/div) - HRC1807752"
                    title = re.sub(rf"\s*[-–]\s*{re.escape(req)}$", "", title)
                out.append(Posting(src, pid, cfg["name"], title, f"https://{host}/careers?pid={pid}", True,
                                   city="; ".join(dict.fromkeys(places)) or None, req_id=req, posted=posted,
                                   extra={"department": j.get("department"), "work_location": j.get("workLocationOption")}))
            start += len(jobs)
            if not jobs or start >= body.get("count", 0):
                break
            if start >= cap:  # a cut-off list would make a complete feed report removals that are not real
                raise SourceError(f"eightfold:{domain} {place!r}: more than {cap} jobs, listing cut off")
    return out


RS_PAGE = 30  # rows per page on the Rohde & Schwarz job board; `offset=30, 60, ...` loads the next ones
RS_HEADERS = {"Accept": "text/html"}  # with the default Accept header the board answers 200 with an empty body


def _rs_detail(fetch, url):
    """Posting date, Ref. Number and employment type from an R&S job page; {} if the page fails."""
    try:
        status, text = fetch(url, headers=RS_HEADERS)
    except SourceError:
        return {}
    if status != 200:
        return {}
    info = {}
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', text, re.S):
        try:
            j = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(j, dict) and j.get("@type") == "JobPosting":
            info["posted"] = _date(j.get("datePosted"))
            ref = (j.get("identifier") or {}).get("value")
            if ref:
                info["ref"] = str(ref)
    m = re.search(r"Employment Type\s+(.*?)\s+Ref\. Number\s+(\d+)", _clean(text))
    if m:
        info["employment"] = m.group(1)
        info.setdefault("ref", m.group(2))
    return info


def rohde_schwarz(cfg, fetch):
    """Rohde & Schwarz job board: server-rendered HTML, 30 rows per page.

    `url` carries the board's own filters (city, entry level). Each row's `data-job-id` is the
    posting's Ref. Number, the id the registry already uses (`rohde-schwarz:2613`). With
    `details = true` each row's job page is read for the posting date and employment type; a job
    page that fails only leaves those empty."""
    base, cap = cfg["url"], cfg.get("max_jobs", 300)
    out, seen, offset = [], set(), 0
    while True:
        url = base + (("&" if "?" in base else "?") + f"offset={offset}" if offset else "")
        status, text = fetch(url, headers=RS_HEADERS)
        if status != 200 or 'data-view="jobboard-table"' not in text:
            raise SourceError(f"rohde_schwarz offset {offset}: " + (f"HTTP {status}" if status != 200 else "no job table"))
        rows = [r for r in re.split(r'<div class="module-accordion\b', text)[1:] if "data-job-id=" in r]
        for row in rows:
            ref = re.search(r'data-job-id="(\d+)"', row).group(1)
            title = re.search(r'id="jobboard-search-table-heading-\d+"[^>]*>(.*?)</div>', row, re.S)
            link = re.search(r'href="([^"]*_\d+-\d+\.html)"', row)
            if ref in seen or not title or not link:
                continue
            seen.add(ref)
            fields = {_clean(k): _clean(v) for k, v in re.findall(
                r'accordion-table-list-item-type">(.*?)</div>\s*<div class="accordion-table-list-item-info">(.*?)</div>', row, re.S)}
            job_url = urllib.parse.urljoin(base, html.unescape(link.group(1)))
            detail = _rs_detail(fetch, job_url) if cfg.get("details") else {}
            hint = "; ".join(filter(None, [fields.get("Entry level"), detail.get("employment")])) or None
            out.append(Posting("rohde_schwarz", ref, cfg["name"], _clean(title.group(1)), job_url, True,
                               city=fields.get("City/region"), req_id=ref, posted=detail.get("posted"), hint=hint,
                               extra={"functional_area": fields.get("Functional area"), "country": fields.get("Location"),
                                      **({"detail_ref": detail["ref"]} if detail.get("ref") not in (None, ref) else {})}))
        if len(rows) < RS_PAGE:
            return out
        offset += RS_PAGE
        if offset >= cap:  # a cut-off list would make a complete feed report removals that are not real
            raise SourceError(f"rohde_schwarz: more than {cap} jobs, listing cut off")


SF_PAGE = 10  # fixed page size of the SuccessFactors Career Site Builder search API


def _sf_date(value):
    """Career Site Builder dates: "30.10.26" (de_DE) or "6/18/26" (en_US)."""
    for fmt in ("%d.%m.%y", "%m/%d/%y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime((value or "").strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def successfactors(cfg, fetch):
    """SAP SuccessFactors Career Site Builder boards (BMW, MTU Aero Engines). Public, no login.

    `POST {origin}/services/recruiting/v1/jobs` answers ten jobs per page. A posting is only returned in a
    locale it was published in, so every configured locale is asked, each with every location filter
    ("München" in de_DE, "Munich" in en_US). The feed is complete for those places; titles are screened later.
    Approach taken from career-ops (MIT, providers/successfactors.mjs). The order is not fully stable
    between pages, so the listing is swept again until the count matches the total."""
    origin = cfg["origin"].rstrip("/")
    host = urllib.parse.urlparse(origin).netloc
    src = f"successfactors:{host}"
    cap = cfg.get("max_jobs", 1000)
    out, seen = [], set()
    for locale in cfg.get("locales", ["de_DE", "en_US"]):
        for place in cfg.get("locations", [""]):
            ids, total = set(), 0
            for _sweep in range(3):
                page = 0
                while True:
                    body = json.dumps({"keywords": "", "locale": locale, "location": place, "pageNumber": page,
                                       "sortBy": "date"}).encode()
                    data = _get_json(fetch, origin + "/services/recruiting/v1/jobs", method="POST", data=body,
                                     headers={"Content-Type": "application/json", "Accept": "application/json"})
                    if not isinstance(data, dict) or not ("jobSearchResult" in data or "totalJobs" in data):
                        raise SourceError(f"{src} {locale} {place!r}: no job list in the answer")
                    total = data.get("totalJobs") or 0
                    if total > cap:  # a cut-off list would make a complete feed report removals that are not real
                        raise SourceError(f"{src} {locale} {place!r}: {total} jobs, more than {cap}")
                    rows = data.get("jobSearchResult") or []
                    for row in rows:
                        j = row.get("response") or {}
                        jid = str(j.get("id") or "")
                        title = _clean(j.get("unifiedStandardTitle") or "")
                        if not jid or not title:
                            continue
                        ids.add(jid)
                        if jid in seen:
                            continue
                        seen.add(jid)
                        places = [_clean(p) for p in j.get("jobLocationShort") or [] if p and _clean(p)]
                        url_title = j.get("unifiedUrlTitle") or j.get("urlTitle") or "job"
                        out.append(Posting(src, jid, cfg["name"], title, f"{origin}/job/{url_title}/{jid}-{locale}", True,
                                           city="; ".join(places) or place or cfg.get("city"), req_id=jid,
                                           posted=_sf_date(j.get("unifiedStandardStart")),
                                           extra={"locale": locale, "ends": _sf_date(j.get("unifiedStandardEnd"))}))
                    page += 1
                    if not rows or page * SF_PAGE >= total:
                        break
                if len(ids) >= total:
                    break
            if len(ids) < total:
                raise SourceError(f"{src} {locale} {place!r}: read {len(ids)} of {total} jobs after three sweeps")
    return out


def ba(cfg, fetch, queries=None):
    """Bundesagentur für Arbeit job search. A job board: dates are board dates."""
    out, seen = [], set()
    for q in queries or cfg["queries"]:
        params = {"was": q, "wo": cfg["wo"], "umkreis": cfg["umkreis"], "size": cfg["size"], "page": 1}
        data = _get_json(fetch, cfg["endpoint"] + "?" + urllib.parse.urlencode(params), headers={"X-API-Key": cfg["api_key"]})
        for j in data.get("ergebnisliste", []):
            ref = j.get("referenznummer")
            if not ref or ref in seen:
                continue
            seen.add(ref)
            loc = (j.get("stellenlokationen") or [{}])[0]
            out.append(Posting("ba", ref, j.get("firma") or "?", (j.get("stellenangebotsTitel") or "").strip(),
                               f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}", False,
                               city=(loc.get("adresse") or {}).get("ort"), lat=loc.get("breite"), lon=loc.get("laenge"),
                               req_id=j.get("chiffrenummer"), posted=j.get("datumErsteVeroeffentlichung"),
                               hint=j.get("stellenangebotsart"),
                               extra={"query": q, "vollzeit": j.get("arbeitszeitVollzeit")}))
    return out


ADAPTERS = {
    "recruitee": recruitee, "greenhouse": greenhouse, "personio": personio, "smartrecruiters": smartrecruiters,
    "workday": workday, "bamboohr": bamboohr, "dlr_rss": dlr_rss, "rexx": rexx, "ashby": ashby, "lever": lever,
    "eightfold": eightfold, "rohde_schwarz": rohde_schwarz, "successfactors": successfactors,
}


def source_id(cfg):
    """The feed id an employer config produces (matches Posting.source)."""
    kind = cfg["kind"]
    if kind == "recruitee":
        return f"recruitee:{urllib.parse.urlparse(cfg['url']).netloc}"
    if kind in ("greenhouse", "ashby"):
        return f"{kind}:{cfg['board']}"
    if kind in ("personio", "bamboohr"):
        return f"{kind}:{cfg['slug']}"
    if kind in ("smartrecruiters", "lever"):
        return f"{kind}:{cfg['company']}"
    if kind == "workday":
        return f"workday:{cfg['name'].lower()}"
    if kind == "rexx":
        return f"rexx:{urllib.parse.urlparse(cfg['url'].rstrip('/')).netloc}"
    if kind == "eightfold":
        return f"eightfold:{cfg['domain']}"
    if kind == "successfactors":
        return f"successfactors:{urllib.parse.urlparse(cfg['origin']).netloc}"
    return kind
