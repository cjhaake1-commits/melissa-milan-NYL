from __future__ import annotations
import concurrent.futures
import ipaddress
import json
import re
import socket
from urllib.parse import urlparse, parse_qs, unquote, urljoin, quote_plus
import xml.etree.ElementTree as ET

import requests
from bs4 import BeautifulSoup
from core.common import CITIES, STATES, today, safe_url

HEADERS = {"User-Agent":"Mozilla/5.0 (compatible; LocalBusinessResearch/1.0)"}
SOURCES = ["Canvassing","CI","Digital","Field Event","Initial Market","Networking","Personal Introduction","Personal Observation","Seminars","Worksite","Other"]
SEGMENTS = ["","Affluent Mid-Career Families","Affluent Pre-Retirees","Affluent Retirees","Mid-Career Families","Small Business","Young Childfree","Young Families"]
SF_COLUMNS = ["First Name","Middle Name","Last Name","Source","Sub-Source","Target Segment","Home Phone","Mobile Phone ","Work Phone","Personal Email","Work Email ","Other Email","Date Of Birth","Gender","Street","City","State","Postal Code"]
SF_COUNTRY_COLUMNS = SF_COLUMNS + ["Country/Territory"]

GENERIC = {"info","office","admin","administration","contact","contactus","hello","support","sales","team","help","service","services","customerservice","reception","frontdesk","appointments","appointment","mail","general","inquiries","inquiry","marketing","hr","careers","jobs","billing","accounts","staff","webmaster","noreply","no-reply","media","press","events","membership","enquiries","booking","bookings","clinic","patients","referrals","referral","privacy","legal","accounting","scheduling","desk","customers","feedback","welcome","hi"}
DIRECTORIES = ("bizapedia.com","rocketreach.co","buzzfile.com","petmedicus.com","mycritters.com","privco.com","britannica.com","merriam-webster.com","yelp.com","facebook.com","instagram.com","linkedin.com","yellowpages.com","bbb.org","mapquest.com","indeed.com","ziprecruiter.com","glassdoor.com","wikipedia.org","reddit.com","nextdoor.com","tripadvisor.com","youtube.com","apollo.io","zoominfo.com","tiktok.com","x.com","twitter.com","thumbtack.com","angi.com","healthgrades.com","zocdoc.com","manta.com","chamberofcommerce.com","eventbrite.com","meetup.com","bing.com","google.com","duckduckgo.com")
VERTICALS = {
 "Any":"",
 "Veterinary":"veterinary clinic owner",
 "Legal":"law firm partner attorney",
 "Dental":"dentist dental practice owner",
 "Medical":"physician medical practice",
 "Education / 403(b)":"school principal educator",
 "Accounting / CPA":"CPA accounting firm partner",
 "Real estate":"real estate broker owner",
 "Construction / home services":"contractor business owner",
 "Nonprofits":"nonprofit executive director",
 "Women-owned businesses":"women-owned business owner",
 "Technology":"technology company founder",
 "Restaurants / hospitality":"restaurant owner",
}
STATE_NAMES = {"florida":"FL","pennsylvania":"PA","california":"CA","maryland":"MD","new york":"NY","new jersey":"NJ","michigan":"MI","georgia":"GA","texas":"TX","north carolina":"NC"}

def clean(v):
    if v is None: return ""
    s=str(v).strip()
    return "" if s.lower() in ("nan","none","null") else s

def truth(v):
    return v is True or clean(v).lower() in ("true","yes","y","1","verified")

def normalize_phone(v):
    s=clean(v)
    if not s: return ""
    ext=""
    m=re.search(r"(?:ext\.?|extension|x)\s*(\d{1,6})\s*$",s,re.I)
    if m:
        ext=" ext. "+m.group(1)
        s=s[:m.start()]
    d=re.sub(r"\D","",s)
    if len(d)==11 and d.startswith("1"): d=d[1:]
    if len(d)!=10 or d[0] in "01" or d[3] in "01": return ""
    return f"({d[:3]}) {d[3:6]}-{d[6:]}{ext}"

def normalize_state(v):
    s=clean(v)
    if s.upper() in STATES: return s.upper()
    return STATE_NAMES.get(s.lower(),s)

def norm(v):
    return re.sub(r"[^a-z0-9]","",clean(v).casefold())

def domain(url):
    try: return (urlparse(url).hostname or "").lower().removeprefix("www.")
    except ValueError: return ""

def is_directory(url):
    d=domain(url)
    return any(d==x or d.endswith("."+x) for x in DIRECTORIES)

def valid_email(e):
    return bool(re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_\x60{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",clean(e)))

def generic_email(e):
    local=clean(e).lower().split("@")[0].split("+")[0]
    return local in GENERIC or re.sub(r"[._-]","",local) in GENERIC

def named(l):
    first,last=clean(l.get("first")),clean(l.get("last"))
    full=(first+" "+last).strip()
    if not first or not last: return False
    if not all(re.search(r"[^\W\d_]",x) for x in (first,last)): return False
    bad={"info","office","admin","unknown","contact","team","staff","owner","business","company","front","desk","n/a"}
    if first.lower() in bad or last.lower() in bad: return False
    if norm(full)==norm(l.get("company")): return False
    return True

FIELDS=["id","first","middle","last","title","company","city","state","country","zip","street","email","phone","source","subsource","url","snippet","vertical","size","age_band","prior","prior_timing","segment","checked","outreach","phone_type"]
def make_lead(**kw):
    import uuid
    l={k:"" for k in FIELDS}
    l.update(role_verified=False,email_verified=False,phone_verified=False,stage="New",follow_up="",notes="",do_not_contact=False)
    l.update({k:v for k,v in kw.items() if v is not None})
    l["id"]=l.get("id") or uuid.uuid4().hex[:12]
    l["email"]=clean(l["email"]).lower()
    l["state"]=normalize_state(l["state"])
    l["checked"]=l["checked"] or today().isoformat()
    return l

def gates(l,licensed):
    email=clean(l.get("email"))
    phone=clean(l.get("phone"))
    np=normalize_phone(phone)
    state=normalize_state(l.get("state"))
    country=clean(l.get("country"))
    sub=clean(l.get("subsource"))
    email_ok=valid_email(email) and not generic_email(email) and truth(l.get("email_verified"))
    phone_ok=bool(np) and truth(l.get("phone_verified"))
    try:
        from datetime import date
        age=(today()-date.fromisoformat(clean(l.get("checked")))).days
        fresh=0<=age<=30
    except ValueError:
        fresh=False
    return {
      "Named individual":named(l),
      "Verified direct contact":email_ok or phone_ok,
      "Current employer and role verified":bool(clean(l.get("company")) and clean(l.get("title")) and truth(l.get("role_verified")) and safe_url(l.get("url")) and fresh),
      "Prior employer / plan timing":not clean(l.get("prior")) or bool(clean(l.get("prior_timing"))),
      "Valid Source and Sub-Source":clean(l.get("source")) in SOURCES and 0<len(sub)<=255,
      "Normalized phone":not phone or bool(np),
      "Country/Territory and licensed State":country in ("United States","US","USA") and state in STATES and state in licensed,
      "Eligible for contact":not truth(l.get("do_not_contact")),
    }

def classify(l,licensed):
    g=gates(l,licensed)
    if not all(g.values()): return "Needs review"
    if valid_email(l.get("email")) and not generic_email(l.get("email")) and truth(l.get("email_verified")):
        return "Verified email"
    return "Phone only"

def dedupe(leads,licensed=None):
    licensed=licensed or ["FL"]
    rank={"Verified email":2,"Phone only":1,"Needs review":0}
    ordered=sorted(leads,key=lambda l:rank[classify(l,licensed)],reverse=True)
    kept=[]; emails=set(); names=set(); removed=0
    for l in ordered:
        e=clean(l.get("email")).lower()
        n=(norm(clean(l.get("first"))+" "+clean(l.get("last"))),norm(l.get("company")))
        has_n=bool(n[0] and n[1])
        if (e and e in emails) or (has_n and n in names):
            removed+=1
            continue
        if e: emails.add(e)
        if has_n: names.add(n)
        kept.append(l)
    return kept,removed

def outreach_angle(l):
    if clean(l.get("outreach")): return clean(l["outreach"])
    company=clean(l.get("company")) or "their organization"
    city=clean(l.get("city")) or "the local area"
    title=clean(l.get("title")) or "your role"
    return f"Ask about their experience as {title} at {company} and what matters most to their team in {city} this year."

def score(l,licensed):
    g=gates(l,licensed)
    return round(100*sum(g.values())/len(g))

def salesforce_rows(leads):
    rows=[]
    for l in leads:
        r={c:"" for c in SF_COLUMNS}
        r.update({
          "First Name":l["first"],"Middle Name":l.get("middle",""),"Last Name":l["last"],
          "Source":l["source"],"Sub-Source":l["subsource"],"Target Segment":l.get("segment","") if l.get("segment","") in SEGMENTS else "",
          "Street":l.get("street",""),"City":l.get("city",""),"State":normalize_state(l.get("state")),"Postal Code":l.get("zip",""),
        })
        phone=normalize_phone(l.get("phone"))
        if phone:
            r["Mobile Phone " if l.get("phone_type")=="Mobile" else "Work Phone"]=phone
        r["Work Email "]=l.get("email","") if truth(l.get("email_verified")) and not generic_email(l.get("email")) else ""
        rows.append(r)
    return rows

def split_leads(leads,licensed):
    unique,removed=dedupe(leads,licensed)
    out={"Verified email":[],"Phone only":[],"Needs review":[]}
    for l in unique: out[classify(l,licensed)].append(l)
    return out,removed

def parse_prompt(prompt,home="Lake Mary"):
    p=clean(prompt)
    city=""
    for c in sorted(CITIES,key=len,reverse=True):
        if re.search(r"\b"+re.escape(c)+r"\b",p,re.I):
            city=c;break
    if not city:
        m=re.search(r"\b(?:in|near|around)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,2})",p)
        if m: city=m.group(1)
    if not city:
        m=re.search(r"\b(?:in|near|around)\s+(.+?)(?:[,.!?]|$)",p,re.I)
        if m: city=re.sub(r"\b(florida|fl)\b","",m.group(1),flags=re.I).strip(" ,")
    z=re.search(r"\b\d{5}\b",p)
    if z:
        for c,v in CITIES.items():
            if z.group(0) in v[3] and not city:
                city=c;break
    state=""
    for name,code in STATE_NAMES.items():
        if re.search(r"\b"+name+r"\b",p,re.I): state=code
    m=re.search(r"(?:,|\s)([A-Z]{2})(?:\s+\d{5})?\b",p)
    if m and m.group(1) in STATES: state=m.group(1)
    topic=p
    if city:
        topic=re.sub(r"\b(?:in|near|around|from)?\s*"+re.escape(city)+r"\b","",topic,flags=re.I)
    topic=re.sub(r"^(?:please\s+)?(?:find|search for|show me|get|generate|look for|i need|i want|give me)\s+(?:me\s+)?(?:a list of\s+)?","",topic,flags=re.I)
    topic=re.sub(r"\b(?:florida|fl)\b","",topic,flags=re.I)
    topic=re.sub(r"\s+"," ",topic).strip(" ,.?")
    return {"topic":topic or p,"city":city or home,"state":state or "FL","zip":z.group(0) if z else ""}

def web_search(query,limit=10):
    errors=[]
    try:
        r=requests.post("https://html.duckduckgo.com/html/",data={"q":query},headers={"User-Agent":"Mozilla/5.0"},timeout=12)
        r.raise_for_status()
        soup=BeautifulSoup(r.text,"html.parser")
        out=[]
        for node in soup.select(".result"):
            a=node.select_one("a.result__a")
            if not a: continue
            url=a.get("href","")
            if url.startswith("//"): url="https:"+url
            if "duckduckgo.com" in domain(url):
                qs=parse_qs(urlparse(url).query)
                url=unquote(qs.get("uddg",[""])[0])
            if not safe_url(url): continue
            sn=node.select_one(".result__snippet")
            out.append({"title":a.get_text(" ",strip=True),"url":url,"snippet":sn.get_text(" ",strip=True) if sn else ""})
            if len(out)>=limit: break
        if out: return out,"DuckDuckGo"
        errors.append("DuckDuckGo returned no results")
    except requests.RequestException as e:
        errors.append("DuckDuckGo: "+type(e).__name__)
    try:
        r=requests.get("https://www.bing.com/search",params={"q":query,"format":"rss"},headers={"User-Agent":"Mozilla/5.0"},timeout=12)
        r.raise_for_status()
        root=ET.fromstring(r.content)
        out=[]
        for item in root.findall("./channel/item")[:limit]:
            url=safe_url(item.findtext("link"))
            if url:
                out.append({"title":item.findtext("title") or url,"url":url,"snippet":BeautifulSoup(item.findtext("description") or "","html.parser").get_text(" ",strip=True)})
        if out: return out,"Bing"
    except (requests.RequestException,ET.ParseError) as e:
        errors.append("Bing: "+type(e).__name__)
    return [],"; ".join(errors) or "No results"

def public_host(url):
    try:
        p=urlparse(url)
        if p.scheme not in ("http","https") or not p.hostname or p.username or p.password: return False
        if p.port not in (None,80,443): return False
        addrs=socket.getaddrinfo(p.hostname,p.port or (443 if p.scheme=="https" else 80),type=socket.SOCK_STREAM)
        return bool(addrs) and all(ipaddress.ip_address(a[4][0]).is_global for a in addrs)
    except (ValueError,OSError):
        return False

def fetch_page(url):
    for _ in range(4):
        if not public_host(url): return None,url
        try:
            with requests.get(url,headers=HEADERS,timeout=8,allow_redirects=False,stream=True) as r:
                if r.is_redirect or r.is_permanent_redirect:
                    url=urljoin(url,r.headers.get("Location",""))
                    continue
                if r.status_code!=200: return None,url
                ct=r.headers.get("Content-Type","").lower()
                if "html" not in ct: return None,url
                chunks=[]; size=0
                for chunk in r.iter_content(16384):
                    chunks.append(chunk);size+=len(chunk)
                    if size>1_500_000: break
                return BeautifulSoup(b"".join(chunks),"html.parser"),url
        except requests.RequestException:
            return None,url
    return None,url

ROLE=r"(?:Chief Executive Officer|Chief Financial Officer|Chief Operating Officer|Executive Director|Managing Partner|Managing Attorney|Managing Director|Medical Director|Practice Manager|Business Owner|Co-Founder|Co-Owner|Founder|Owner|President|Principal|Partner|Director|CEO|CFO|COO|Attorney|Veterinarian|Dentist|Superintendent|Vice President|Manager|Professor|Teacher|Broker)"
NAME=r"(?:Dr\.\s+)?[A-Z][a-zA-Z'’\-]+\s+(?:[A-Z]\.\s+)?[A-Z][a-zA-Z'’\-]+"
EMAIL_RE=r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"
PHONE_RE=r"(?<!\d)(?:\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]\d{3}[\s.\-]\d{4}(?!\d)"

def split_name(name):
    name=re.sub(r"^(?:Dr|Mr|Mrs|Ms|Prof)\.?\s+","",clean(name),flags=re.I)
    name=name.split(",")[0]
    parts=[x for x in name.split() if x.lower().strip(".") not in ("jr","sr","ii","iii","dvm","dds","md","phd","esq")]
    if len(parts)<2: return "", "", ""
    return parts[0]," ".join(parts[1:-1]),parts[-1]

def plausible_name(name):
    f,m,l=split_name(name)
    if not f: return False
    bad=set("our team meet contact about learn read more lake mary heathrow sanford longwood winter springs oviedo florida seminole county veterinary clinic animal hospital dental law firm office services business owner founder president director principal partner the and welcome home privacy policy call email view all staff leadership board chief executive managing attorney family health care center school north south new".split())
    return not any(x.lower().strip(".") in bad for x in (f,l))

def email_matches(email,first,last):
    local=norm(email.split("@")[0])
    f,l=norm(first),norm(last)
    if not f or not l: return False
    candidates={f,f+l,f[0]+l,f+l[0],l+f,l,l+f[0],f[0]+l[0]}
    return local in candidates or (len(l)>=3 and l in local) or (len(f)>=3 and f in local)

def extract_people(soup,url,base):
    """Extract only explicitly published people; never guess email addresses."""
    people=[]
    org=base.get("company","")
    def add(name,title,company="",email="",phone="",address=None,structured=False):
        if not plausible_name(name): return
        f,m,l=split_name(name)
        address=address if isinstance(address,dict) else {}
        country=address.get("addressCountry","")
        if isinstance(country,dict): country=country.get("name","")
        email=clean(email).replace("mailto:","").split("?")[0].lower()
        if generic_email(email): email=""
        people.append(dict(first=f,middle=m,last=l,title=clean(title),company=clean(company) or org,
                           email=email,phone=normalize_phone(phone),url=url,
                           city=clean(address.get("addressLocality")),state=normalize_state(address.get("addressRegion")),
                           country="United States" if clean(country).lower() in ("us","usa","united states") else clean(country),
                           zip=clean(address.get("postalCode")),street=clean(address.get("streetAddress")),
                           structured=structured))
    def walk(o,parent=None):
        if isinstance(o,list):
            for x in o: walk(x,parent)
            return
        if not isinstance(o,dict): return
        typ=o.get("@type",[])
        typ=[typ] if isinstance(typ,str) else typ
        is_person="Person" in typ
        if is_person:
            works=o.get("worksFor") or {}
            if isinstance(works,list): works=works[0] if works else {}
            company=works.get("name","") if isinstance(works,dict) else clean(works)
            if not company and parent: company=parent.get("name","")
            addr=o.get("address") or (works.get("address") if isinstance(works,dict) else None) or (parent.get("address") if parent else None) or {}
            add(clean(o.get("name")),clean(o.get("jobTitle")),company,o.get("email",""),o.get("telephone",""),addr,True)
        for k,v in o.items():
            if isinstance(v,(dict,list)):
                walk(v,o if k in ("founder","founders","employee","employees","member","members") else parent)
    for script in soup.find_all("script",type="application/ld+json"):
        try: walk(json.loads(script.string or script.get_text()))
        except (ValueError,TypeError): pass

    for tag in soup(["script","style","noscript","svg"]): tag.decompose()
    lines=[re.sub(r"\s+"," ",x).strip() for x in soup.get_text("\n").splitlines()]
    lines=[x for x in lines if x]
    patterns=[
      re.compile(r"^("+NAME+r")\s*[,|–—:\-]\s*("+ROLE+r")(?:\b.*)?$"),
      re.compile(r"^("+ROLE+r")\s*[,|–—:\-]\s*("+NAME+r")$"),
    ]
    for i,line in enumerate(lines):
        name=title=""
        m=patterns[0].match(line)
        if m: name,title=m.group(1),m.group(2)
        else:
            m=patterns[1].match(line)
            if m: title,name=m.group(1),m.group(2)
        if not name and i+1<len(lines) and re.fullmatch(NAME,line) and re.fullmatch(ROLE+r"(?:\s+(?:and|&)\s+"+ROLE+r")?",lines[i+1]):
            name,title=line,lines[i+1]
        if not name and i+1<len(lines) and re.fullmatch(ROLE,line) and re.fullmatch(NAME,lines[i+1]):
            title,name=line,lines[i+1]
        if name and plausible_name(name):
            f,_,l=split_name(name)
            context=" ".join(lines[max(0,i-1):min(len(lines),i+4)])
            emails=[e.lower().rstrip(".") for e in re.findall(EMAIL_RE,context)]
            direct=[e for e in emails if not generic_email(e) and email_matches(e,f,l)]
            add(name,title,email=direct[0] if direct else "")

    # Associate published mailto addresses only when the local part identifies a known person.
    mailtos=[]
    for a in soup.select('a[href^="mailto:"]'):
        mailtos.append(unquote(a.get("href","")[7:].split("?")[0]).lower())
    for p in people:
        if not p["email"]:
            matches=[e for e in mailtos if valid_email(e) and not generic_email(e) and email_matches(e,p["first"],p["last"])]
            if len(set(matches))==1: p["email"]=matches[0]
    return people[:30]

def company_from_title(title):
    parts=re.split(r"\s+[|–—-]\s+",clean(title))
    return parts[0][:120] if parts else clean(title)

def inspect_result(result,context):
    url=result["url"]
    company=company_from_title(result["title"])
    base=dict(company=company)
    leads=[]
    if is_directory(url): return leads
    soup,final=fetch_page(url)
    if soup is None: return leads
    site=soup.find("meta",property="og:site_name")
    if site and site.get("content"): base["company"]=clean(site["content"])
    pages=[(soup,final)]
    # Follow one team/about/contact page on the same public website.
    follow=None
    for a in soup.find_all("a",href=True):
        label=(a.get_text(" ",strip=True)+" "+a["href"]).lower()
        target=urljoin(final,a["href"]).split("#")[0]
        if domain(target)==domain(final) and target!=final and re.search(r"\b(our team|team|leadership|attorneys|staff|about us|about)\b",label):
            follow=target;break
    if follow:
        s2,u2=fetch_page(follow)
        if s2 is not None: pages.append((s2,u2))
    for s,u in pages:
        text=s.get_text(" ",strip=True)
        city=context["city"]
        city_found=bool(city and re.search(r"\b"+re.escape(city)+r"\b",text,re.I))
        address_match=re.search(re.escape(city)+r"\s*,?\s*(?:FL|Florida|"+re.escape(context["state"])+r")\s*(\d{5})?",text,re.I) if city else None
        for p in extract_people(s,u,base):
            structured=p.pop("structured",False)
            p["city"]=p["city"] or (city if city_found else "")
            if not p["state"] and address_match:
                p["state"]=context["state"]
            if p["state"] and not p["country"]:
                p["country"]="United States"
            if not p["zip"] and address_match and address_match.group(1):
                p["zip"]=address_match.group(1)
            # Published structured profiles provide stronger evidence. Other candidates require review.
            role_ok=bool(structured and p["title"] and p["company"])
            email_ok=bool(p["email"] and structured)
            phone_ok=bool(p["phone"] and structured)
            leads.append(make_lead(**p,source="Digital",subsource=context["subsource"][:255],
                snippet=result["snippet"],vertical=context["vertical"],role_verified=role_ok,
                email_verified=email_ok,phone_verified=phone_ok))
    return leads

def search_links(topic,city,state,size="",vertical=""):
    loc=f"{city}, {state}".strip(", ")
    extra=" ".join(x for x in [vertical if vertical!="Any" else "",size if size!="Any" else ""] if x)
    q=" ".join(x for x in [topic,extra,loc] if x)
    g=lambda x:"https://www.google.com/search?q="+quote_plus(x)
    return {
      "Google":g(q),
      "Google Maps":"https://www.google.com/maps/search/"+quote_plus(q),
      "LinkedIn people":"https://www.linkedin.com/search/results/people/?keywords="+quote_plus(q),
      "LinkedIn public profiles":g("site:linkedin.com/in "+q),
      "Sunbiz entity search":"https://search.sunbiz.org/Inquiry/CorporationSearch/ByName",
      "Sunbiz indexed records":g("site:search.sunbiz.org "+q),
      "Apollo":"https://app.apollo.io/#/people",
      "Apollo public search":g("site:apollo.io "+q),
      "Seminole Chamber directory":"https://business.seminolebusiness.org/list/",
    }

def generate(prompt,p,filters):
    parsed=parse_prompt(prompt,p["home_city"])
    city=filters.get("city") or parsed["city"]
    state=filters.get("state") or parsed["state"]
    vertical=filters.get("vertical","Any")
    topic=parsed["topic"]
    if vertical!="Any" and not prompt.strip(): topic=VERTICALS.get(vertical,vertical)
    size=filters.get("size","Any")
    loc=f"{city} {state}".strip()
    extra=""
    if vertical!="Any" and VERTICALS.get(vertical,"").lower() not in topic.lower():
        extra=VERTICALS.get(vertical,vertical)
    size_q="" if size=="Any" else size+" employees"
    queries=[
      " ".join(x for x in [topic,extra,loc,size_q,"owner leadership team"] if x),
      " ".join(x for x in [topic,extra,loc,size_q,"director founder email"] if x),
    ]
    if filters.get("expand"):
        from core.common import distance
        near=[c for c in CITIES if c!=city and distance(city,c) is not None and distance(city,c)<=p["radius"]]
        for c in near[:2]:
            queries.append(" ".join(x for x in [topic,extra,c,state,"owner"] if x))
    results=[]; providers=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for found,provider in ex.map(lambda q:web_search(q,8),queries):
            providers.append(provider)
            results.extend(found)
    unique=[];seen=set()
    for r in results:
        if r["url"] not in seen:
            seen.add(r["url"]);unique.append(r)
    context=dict(city=city,state=state,vertical="" if vertical=="Any" else vertical,
                 subsource=f"Public web research; {topic}; {loc}"[:255])
    leads=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futures=[ex.submit(inspect_result,r,context) for r in unique[:12]]
        for f in futures:
            try: leads.extend(f.result())
            except Exception: continue
    leads,removed=dedupe(leads,p["licensed_states"])
    return dict(leads=leads,results=unique,queries=queries,providers=list(dict.fromkeys(providers)),
                city=city,state=state,topic=topic,removed=removed)

# Additional extraction for publicly written professional biographies.
_original_extract_people=extract_people

def extract_people(soup,url,base):
    text=soup.get_text(" ",strip=True)
    people=_original_extract_people(soup,url,base)
    patterns=[
      (re.compile(r"(?P<name>(?:Dr\.\s*)?"+NAME+r")\s+(?:is|serves as|became)\s+(?:the\s+|a\s+|an\s+)?(?:current\s+)?(?P<title>(?i:"+ROLE+r"|practice owner))"),False),
      (re.compile(r"(?P<name>"+NAME+r")\s*,\s*(?P<title>"+ROLE+r")\b"),False),
    ]
    seen={(norm(p["first"]),norm(p["last"])) for p in people}
    for pattern,_ in patterns:
      for m in pattern.finditer(text):
        name=m.group("name")
        if not plausible_name(name): continue
        f,mid,l=split_name(name)
        key=(norm(f),norm(l))
        if key in seen: continue
        seen.add(key)
        people.append(dict(first=f,middle=mid,last=l,title=m.group("title").title(),company=base.get("company",""),
          email="",phone="",url=url,city="",state="",country="",zip="",street="",structured=False))
    return people[:30]

_original_public_host=public_host
def public_host(url):
    if _original_public_host(url): return True
    # Some hosting environments resolve public domains through a synthetic proxy.
    # Verify the actual public DNS answer without allowing private destinations.
    try:
        p=urlparse(url)
        if p.scheme not in ("http","https") or not p.hostname or p.username or p.password: return False
        if p.port not in (None,80,443): return False
        addrs=socket.getaddrinfo(p.hostname,p.port or 443,type=socket.SOCK_STREAM)
        synthetic=ipaddress.ip_network("198.18.0.0/15")
        if not addrs or not all(ipaddress.ip_address(a[4][0]) in synthetic for a in addrs): return False
        r=requests.get("https://dns.google/resolve",params={"name":p.hostname,"type":"A"},timeout=5)
        r.raise_for_status()
        answers=[a["data"] for a in r.json().get("Answer",[]) if a.get("type") in (1,28)]
        return bool(answers) and all(ipaddress.ip_address(a).is_global for a in answers)
    except (ValueError,OSError,requests.RequestException):
        return False

_original_generate=generate
def generate(prompt,p,filters):
    parsed=parse_prompt(prompt,p["home_city"])
    city=filters.get("city") or parsed["city"]
    state=filters.get("state") or parsed["state"]
    vertical=filters.get("vertical","Any")
    topic=parsed["topic"]
    if vertical!="Any" and not prompt.strip(): topic=VERTICALS.get(vertical,vertical)
    size=filters.get("size","Any")
    loc=f'"{city}" {state}'.strip()
    extra=VERTICALS.get(vertical,vertical) if vertical!="Any" else ""
    size_q="" if size=="Any" else size+" employees"
    subject=" ".join(x for x in [topic,extra] if x)
    queries=[
      " ".join(x for x in [subject,loc,size_q] if x),
      " ".join(x for x in [subject,loc,size_q,"owner OR founder OR director"] if x),
    ]
    if filters.get("expand"):
        from core.common import distance
        near=sorted([c for c in CITIES if c!=city and distance(city,c) is not None and distance(city,c)<=p["radius"]],key=lambda c:distance(city,c))
        for c in near[:2]:
            queries.append(f'{subject} "{c}" {state}')
    results=[];providers=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        for found,provider in ex.map(lambda q:web_search(q,10),queries):
            providers.append(provider)
            results.extend(found)

    local_terms=[city]+([c for c in CITIES if filters.get("expand") and c!=city])
    if filters.get("expand"):
        from core.common import distance
        local_terms=[city]+[c for c in CITIES if distance(city,c) is not None and distance(city,c)<=p["radius"]]
    unique=[];seen=set()
    for r in results:
        blob=(r["title"]+" "+r["snippet"]+" "+r["url"]).casefold()
        if r["url"] in seen: continue
        seen.add(r["url"])
        if city and not any(c.casefold() in blob for c in local_terms if c): continue
        unique.append(r)

    context=dict(city=city,state=state,vertical="" if vertical=="Any" else vertical,
                 subsource=f"Public web research; {topic}; {city} {state}"[:255])
    candidates=[];domains=set()
    for r in unique:
        d=domain(r["url"])
        if not is_directory(d and r["url"]) and d not in domains:
            domains.add(d);candidates.append(r)

    leads=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futures=[ex.submit(inspect_result,r,context) for r in candidates[:12]]
        for f in futures:
            try: leads.extend(f.result())
            except Exception: continue

    # Preserve explicitly named professionals found in search snippets as unverified candidates.
    for r in unique:
        text=r["title"]+" . "+r["snippet"]
        parts=re.split(r"\s+[|–—]\s+",r["title"])
        company=""
        if len(parts)>1:
            company=parts[-1].strip()
        m=re.match(r"^(?:Dr\.\s*)?("+NAME+r")\s*\(([^)]+)\)",r["title"])
        if m:
            name=m.group(1);company=m.group(2)
        else:
            m=re.match(r"^(?:Dr\.\s*)?("+NAME+r")\s+[-–—|]\s+(.+)$",r["title"])
            name=m.group(1) if m else ""
        if name and plausible_name(name) and re.search(r"\b"+ROLE+r"\b",text,re.I):
            f,mid,l=split_name(name)
            role=re.search(r"\b"+ROLE+r"\b",text,re.I)
            leads.append(make_lead(first=f,middle=mid,last=l,title=role.group(0).title() if role else "",
                company=company,city=city if city.casefold() in text.casefold() else "",
                state=state if city.casefold() in text.casefold() else "",
                country="United States" if city.casefold() in text.casefold() else "",
                source="Digital",subsource=context["subsource"],url=r["url"],snippet=r["snippet"],
                vertical=context["vertical"]))
    leads,removed=dedupe(leads,p["licensed_states"])
    return dict(leads=leads,results=unique,queries=queries,providers=list(dict.fromkeys(providers)),
                city=city,state=state,topic=topic,removed=removed)

_base_plausible_name=plausible_name
def plausible_name(name):
    if not _base_plausible_name(name): return False
    extra=set("""google reviewer reviews now for co-founder co-owner search senior junior marketing client clients
    customer customers sales manager assistant associate regional general operations operation technical
    best top rated find your you we us our with from this that these these visit schedule book appointment
    appointments pet pets veterinary veterinarians urgent emergency medical doctor doctors practice
    services service support success human resources resource finance financial accounts account
    ceo cfo coo vice secretary treasurer chairman member members community local local's
    learn more about us meet the our get started why choose what when where how
    trusted trusted-by quality professional professionals group groups company companies
    clinic clinics hospital hospitals care caring animal animals""".split())
    return not any(w.lower().strip(".,") in extra for w in name.split())

_generated=generate
def generate(prompt,p,filters):
    import html
    from collections import Counter
    result=_generated(prompt,p,filters)
    city=result["city"]
    allowed={city.casefold()} if city else set()
    if filters.get("expand"):
        from core.common import distance
        allowed.update(c.casefold() for c in CITIES if distance(city,c) is not None and distance(city,c)<=p["radius"])
    kept=[]
    phone_counts=Counter(l["phone"] for l in result["leads"] if l["phone"])
    for l in result["leads"]:
        for k in FIELDS:
            if isinstance(l.get(k),str):
                l[k]=html.unescape(l[k])
        if allowed and l["city"] and l["city"].casefold() not in allowed:
            continue
        if l["company"].casefold() in ("findlaw","best lawyers","martindale","avvo","justia","super lawyers"):
            l["company"]=""
            l["role_verified"]=False
        if l["phone"] and phone_counts[l["phone"]]>1:
            l["phone_verified"]=False
        if allowed and not l["city"]:
            l["role_verified"]=False
        kept.append(l)
    result["leads"],removed=dedupe(kept,p["licensed_states"])
    result["removed"]+=removed
    return result
