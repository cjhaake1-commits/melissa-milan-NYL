from datetime import date, timedelta, datetime
import re
import pandas as pd
import streamlit as st
from core.common import *
from core import events_data as ed
from core.search import web_search

def city_of(e):
    if e.get("city"): return e["city"]
    loc=e.get("location","")
    for c in CITIES:
        if c.casefold() in loc.casefold(): return c
    return ""

def market(e):
    if e.get("market"): return e["market"]
    c=city_of(e)
    if c: return CITIES[c][2]
    t=f"{e.get('organization','')} {e.get('location','')}".casefold()
    if any(x in t for x in ("seminole","lake mary","sanford","oviedo","altamonte","casselberry","heathrow","longwood")): return "Seminole County"
    if any(x in t for x in ("orlando","winter park","dr. phillips","dr phillips","west orange","winter garden","windermere","horizon west","ocoee","apopka","maitland")): return "Orange County"
    if any(x in t for x in ("osceola","kissimmee","celebration")): return "Osceola County"
    if any(x in t for x in ("clermont","leesburg","lake county")): return "Lake County"
    if any(x in t for x in ("ocala","marion county")): return "Ocala / Marion County"
    if any(x in t for x in ("debary","volusia","deltona")): return "Volusia County"
    return "Central Florida"

def start_hour(t):
    m=re.search(r"(\d{1,2})(?::(\d{2}))?\s*(AM|PM)?",str(t or ""),re.I)
    if not m: return None
    h=int(m.group(1)); minute=int(m.group(2) or 0)
    ap=m.group(3)
    if not ap:
        later=re.search(r"(AM|PM)",str(t),re.I)
        if not later: return None
        ap=later.group(1)
    h=h%12+(12 if ap.upper()=="PM" else 0)
    return h+minute/60

def catalog():
    p=profile()
    home=CITIES[p["home_city"]][2]
    unique={}
    for e in ed.ORIGINAL["events"]+ed.NEW_EVENTS+store("custom_events",[]):
        try: date.fromisoformat(e["date"])
        except (ValueError,KeyError,TypeError): continue
        key=(e["date"],e["event"].strip().casefold())
        unique[key]=e
    def order(e):
        m=market(e)
        c=city_of(e)
        d=distance(p["home_city"],c) if c else None
        local=m==home or (d is not None and d<=p["radius"])
        return (0 if local else 1,e["date"],-int(e.get("importance",0)))
    return sorted(unique.values(),key=order)

def evening_filter(e,choice):
    if choice=="All times": return True
    h=start_hour(e.get("time"))
    threshold=17 if choice=="5:00 PM or later" else 18
    return h is not None and h>=threshold

def filtered(days,evening,area,query=""):
    p=profile(); t=today()
    out=[]
    for e in catalog():
        d=date.fromisoformat(e["date"])
        if d<t or (days is not None and d>t+timedelta(days=days)): continue
        if not evening_filter(e,evening): continue
        c=city_of(e)
        if area=="Within my home radius":
            dist=distance(p["home_city"],c) if c else None
            if not ((dist is not None and dist<=p["radius"]) or (not c and market(e)==CITIES[p["home_city"]][2])): continue
        elif area!="All Central Florida" and c!=area and market(e)!=area:
            continue
        if query and query.casefold() not in " ".join(str(v) for v in e.values()).casefold(): continue
        out.append(e)
    return out

def event_rows(events):
    return [{"Date":e["date"],"Time":e.get("time","See organizer"),"Market":market(e),"Event":e["event"],
      "Organizer":e.get("organization",""),"Location":e.get("location",""),"Fit":e.get("fit",""),
      "Access / cost":e.get("access","Confirm with organizer"),
      "Verification":e.get("verification","Organizer-listed; verify current details"),
      "Source / RSVP":e.get("url","")} for e in events]

def filters(key,default=1):
    p=profile()
    a,b=st.columns(2)
    horizon=a.selectbox("Show events",["Next 30 days","Next 60 days","All upcoming"],index=default,key=key+"_h")
    evening=b.selectbox("Start time",["All times","5:00 PM or later","6:00 PM or later"],key=key+"_e")
    areas=["All Central Florida","Within my home radius","Seminole County","Orange County","Volusia County"]+list(CITIES)
    area=st.selectbox("Area",areas,key=key+"_a")
    st.caption(f"{p['home_city']} and surrounding areas are shown first. Evening filters include only events with a known start time.")
    return {"Next 30 days":30,"Next 60 days":60}.get(horizon),evening,area

def recurring(key):
    st.subheader("Recurring and unconfirmed networking")
    st.caption("These are recurring patterns, not confirmation of a specific upcoming occurrence.")
    table(ed.RECURRING,links=["Source"])
    download("Download recurring events CSV",ed.RECURRING,"recurring_events.csv",key+"_rec")

def refresh(key):
    with st.expander("Refresh Log and event updates"):
        logs=store("refresh_log",[
          {"Checked (ET)":"2026-10-21","Scope":"Original Central Florida catalog","Result":f"{len(ed.ORIGINAL['events'])} original events retained; past dates are hidden automatically."},
          {"Checked (ET)":"2026-12-28","Scope":"Lake Mary, Seminole County and surrounding areas","Result":f"{len(ed.NEW_EVENTS)} organizer-listed dates added; {len(ed.RECURRING)} recurring groups listed separately."}
        ])
        st.caption("Refresh searches the public web for new event leads. Search results remain unverified until you check the organizer's page. The app does not register for events or contact organizers.")
        if st.button("Refresh event search",key=key+"_refresh"):
            p=profile()
            q=f"{p['home_city']} Florida business networking chamber events {today():%B %Y}"
            with st.spinner("Checking public event listings…"):
                found,provider=web_search(q,10)
            st.session_state.event_search=found
            logs.append({"Checked (ET)":now().strftime("%Y-%m-%d %I:%M %p"),"Scope":q,"Result":f"{len(found)} unverified search results; {provider}"})
        if st.session_state.get("event_search"):
            table([{"Unverified result":r["title"],"Summary":r["snippet"],"Source":r["url"]} for r in st.session_state.event_search],links=["Source"])
        table(logs)
        download("Download refresh log CSV",logs,"event_refresh_log.csv",key+"_log")
    with st.expander("Add an event"):
        with st.form(key+"_add"):
            name=st.text_input("Event name")
            a,b=st.columns(2)
            d=a.date_input("Event date",value=today(),min_value=today())
            time=b.text_input("Time",placeholder="6:00 PM - 7:30 PM")
            city=st.selectbox("Event city",list(CITIES),index=list(CITIES).index(profile()["home_city"]))
            venue=st.text_input("Venue")
            org=st.text_input("Organizer")
            url=st.text_input("Organizer URL")
            objective=st.selectbox("Objective",["Introductions","401(k) rollovers","Business-owner benefits"])
            checked=st.checkbox("I checked this date and event on the organizer's page")
            add=st.form_submit_button("Add event")
        if add:
            if not name.strip() or not safe_url(url):
                st.error("Enter an event name and a valid organizer URL.")
            else:
                store("custom_events",[]).append(ed.ev(d.isoformat(),time.strip() or "See organizer",name.strip(),city,
                  f"{venue.strip()}, {city}" if venue.strip() else city,url.strip(),org.strip(),objective=objective,
                  verification="Organizer-listed; checked by user" if checked else "User entry — unconfirmed"))
                store("refresh_log",[]).append({"Checked (ET)":now().strftime("%Y-%m-%d %I:%M %p"),"Scope":name.strip(),"Result":"User added event"})
                st.success("Event added for this session.")
                st.rerun()

def calendars():
    st.markdown("**Lake Mary and surrounding organizer calendars:** "+" · ".join(md_link(k,v) for k,v in list(ed.CALENDARS.items())[:3]))
    st.markdown("**Other Central Florida calendars:** "+" · ".join(md_link(k,v) for k,v in list(ed.CALENDARS.items())[3:]))

def verified(e):
    return "unconfirmed" not in e.get("verification","").lower()

def schedule():
    st.title("🗓️ Event Schedule")
    st.caption(f"Organizer-listed networking events. {profile()['home_city']} and surrounding areas are prioritized, while the original Central Florida events remain available.")
    st.caption(f"Lake Mary catalog checked {ed.RESEARCH_UPDATED}. Original catalog checked 2026-10-21. Confirm registration, access, and NYL requirements with the organizer.")
    days,evening,area=filters("schedule")
    query=st.text_input("Search events",key="schedule_query")
    events=filtered(days,evening,area,query)
    rows=event_rows([e for e in events if verified(e)])
    st.metric("Scheduled opportunities",len(rows))
    st.subheader("Verified organizer-listed events")
    if rows:
        table(rows,links=["Source / RSVP"])
    else:
        st.info("No catalogued events fall within this date range. Check the live search links on Event Prospecting for current listings.")
    download("Download schedule CSV",rows,f"event_schedule_{today():%Y%m%d}.csv","schedule_csv")
    other=event_rows([e for e in events if not verified(e)])
    if other:
        st.subheader("Unconfirmed entries")
        table(other,links=["Source / RSVP"])
    recurring("schedule")
    calendars()
    refresh("schedule")
    st.warning("Listings are public organizer information, not confirmed attendance or eligibility. Verify current date, venue, registration, fees, and New York Life approval before attending or conducting business.")

TARGETS=[
 ("Seminole County Chamber networking","Introductions","High","Lake Mary / Heathrow"),
 ("Sanford Historic Downtown business networking","Introductions","High","Sanford"),
 ("Lake Mary Rotary community networking","Introductions","Medium","Lake Mary"),
 ("Oviedo and Winter Springs business networking","Introductions","High","Oviedo / Winter Springs"),
 ("Longwood, Altamonte Springs and Casselberry networking","Introductions","Medium","South Seminole"),
 ("DeBary and Lake Monroe business networking","Introductions","Medium","DeBary / Lake Monroe"),
 ("Seminole County BNI chapters","Introductions","High","Seminole County"),
 ("Seminole County educators and 403(b) financial education","401(k) rollovers","High","Seminole County"),
 ("Heathrow employer and HR networking","Business-owner benefits","High","Heathrow"),
 ("Greater Orlando business chamber networking","Introductions","High","Central Florida"),
 ("Winter Park Chamber networking calendar","Introductions","High","Central Florida"),
 ("Central Florida Estate Planning Council events","Introductions","High","Central Florida"),
 ("Florida Institute of CPAs local CPE and networking","Introductions","High","Central Florida"),
 ("Orlando commercial real estate networking","Introductions","Medium","Central Florida"),
 ("SHRM Greater Orlando HR leadership events","Business-owner benefits","High","Central Florida"),
 ("Orlando SCORE small-business workshops","Business-owner benefits","Medium","Central Florida"),
 ("National Association of Insurance and Financial Advisors Florida events","Introductions","Medium","Central Florida"),
 ("Orlando entrepreneur and business-owner meetups","Business-owner benefits","Medium","Central Florida"),
 ("Central Florida retirement-plan advisor and benefits events","401(k) rollovers","High","Central Florida"),
 ("Orlando 401(k)/403(b) financial education and HR events","401(k) rollovers","High","Central Florida"),
]

def prospecting():
    p=profile();t=today()
    st.title("🤝 Event Prospecting & Introductions")
    st.caption(f"Networking and Marketing use the same event catalog (Lake Mary additions {ed.RESEARCH_UPDATED}). Confirm RSVP and NYL requirements before attending.")
    actions=store("event_actions",{})
    all60=filtered(60,"All times","All Central Florida")
    a,b,c,d=st.columns(4)
    a.metric("Upcoming organizer-listed events",len([e for e in all60 if verified(e)]))
    b.metric("To verify",len(TARGETS)+len(ed.RECURRING))
    c.metric("Recorded introductions",sum(int(v["introductions"]) for v in actions.values()))
    d.metric("Appointments booked",sum(int(v["appointments"]) for v in actions.values()))
    objectives=["Introductions","401(k) rollovers","Business-owner benefits"]
    goal=st.multiselect("Prospecting objectives",objectives,default=objectives)

    st.subheader("Live evening event finder")
    st.caption("Generate current public-search links for two event types on each date. Search results are not verified event records.")
    regions=[
      "Seminole (home market): Lake Mary, Heathrow, Sanford, Longwood, Altamonte Springs, Winter Springs, Oviedo, Casselberry, Lake Monroe, DeBary",
      "Lake Mary and Heathrow","Sanford and Lake Monroe","Longwood, Altamonte Springs and Casselberry",
      "Oviedo and Winter Springs","DeBary and Deltona",
      "Orange County: Orlando, Winter Park, Dr. Phillips, Winter Garden, Windermere, Horizon West",
      "West Orange: Winter Garden, Windermere, Horizon West","Orlando and Winter Park",
      "Osceola: Kissimmee and Celebration","Lake County: Clermont and Leesburg",
      "Polk County: Lakeland and Winter Haven","Volusia: DeLand and Daytona Beach","Tampa Bay","Jacksonville"]
    if p["home_city"]!="Lake Mary":
        regions.insert(0,f"{p['home_city']} (home market): "+", ".join(nearby_cities()))
    left,right=st.columns(2)
    region=left.selectbox("Search market",regions)
    after=right.selectbox("Preferred start time",["After 5:00 PM","After 6:00 PM"],index=1)
    window=right.date_input("Daily event search window",value=(t,t+timedelta(days=13)),min_value=t,max_value=t+timedelta(days=60))
    if isinstance(window,(tuple,list)):
        first=window[0] if window else t
        last=window[-1] if window else t
    else: first=last=window
    live=[];day=first
    while day<=last:
        ds=day.strftime("%B %d, %Y")
        live.append({"Date":day.isoformat(),
          "Search lane 1 — chamber / business after-hours":google(f"business networking chamber after hours {region} {ds} {after}"),
          "Search lane 2 — entrepreneur / professional":google(f"entrepreneur small business professional meetup happy hour {region} {ds} {after}")})
        day+=timedelta(days=1)
    with st.expander("Daily evening search links",expanded=False):
        table(live,links=list(live[0].keys())[1:] if live else [])
    calendars()
    st.markdown("**Additional discovery:** "+md_link("Eventbrite Lake Mary","https://www.eventbrite.com/d/fl--lake-mary/business--events/")+" · "+md_link("Meetup Lake Mary","https://www.meetup.com/find/?keywords=business%20networking&location=us--fl--lake-mary"))
    st.warning("Verify date, time, venue, cost, registration, audience fit, and travel before attending. Confirm NYL approval and organizer rules before solicitation, marketing, sponsorship, or lead collection.")

    st.subheader("Event opportunities")
    a,b=st.columns(2)
    evening=a.selectbox("Filter catalog by start time",["All times","5:00 PM or later","6:00 PM or later"],key="ep_evening")
    area=b.selectbox("Filter catalog by area",["All Central Florida","Within my home radius","Seminole County"]+list(CITIES),key="ep_area")
    show=st.toggle("Show unverified research targets",value=True)
    rows=[]
    for e in filtered(60,evening,area):
        if e.get("objective","Introductions") in goal and verified(e):
            imp=int(e.get("importance",0))
            rows.append(dict(Event=e["event"],Date=e["date"],Time=e.get("time",""),Market=market(e),Area=e.get("location",""),
              Objective=e.get("objective","Introductions"),Priority="High" if imp>=90 else ("Medium" if imp>=80 else "Low"),
              Verification=e.get("verification",""),Source=e.get("url",""),Target_audience=e.get("fit",""),Access=e.get("access","")))
    st.subheader("Verified organizer-listed events — next 60 days")
    table(rows,links=["Source"])
    target_rows=[]
    if show:
        for name,category,priority,location in TARGETS:
            if category in goal:
                target_rows.append(dict(Event=name,Date="",Time="",Market="Research target",Area=location,Objective=category,Priority=priority,
                  Verification="Research target — no date confirmed",Source=google(name+" Florida"),Target_audience="Find a future scheduled event and verify details",Access="Not a scheduled event"))
        for e in filtered(60,evening,area):
            if not verified(e) and e.get("objective","Introductions") in goal:
                target_rows.append(dict(Event=e["event"],Date=e["date"],Time=e["time"],Market=market(e),Area=e["location"],Objective=e["objective"],
                  Priority="Medium",Verification=e["verification"],Source=e["url"],Target_audience=e["fit"],Access=e["access"]))
        with st.expander("Unverified research targets"):
            table(target_rows,links=["Source"])
    download("Download prospecting research CSV",rows+target_rows,f"event_prospecting_{t:%Y%m%d}.csv","ep_csv")
    recurring("ep")

    st.subheader("Booth and Exhibitor Research")
    st.caption("Potential applications and sponsor inquiries, not reservations. Verify each deadline, category rules and NYL compliance approval.")
    booths=list(ed.ORIGINAL["booths"])+[dict(date="2027-01-27",event="Seminole Business Expo",location="Northland Church, 522 Dog Track Rd., Longwood",
       participation_type="Exhibitor / sponsorship",application_deadline=None,application_status="Organizer invites exhibitor registration; confirm availability and eligibility",
       fit="Local business owners, chamber members and employees",url=ed.detail("seminole-business-expo-43098"))]
    booth_rows=[{k:b.get(k) for k in ["date","event","location","participation_type","application_deadline","application_status","fit","url"]}
                for b in booths if t<=date.fromisoformat(b["date"])<=t+timedelta(days=60)]
    booth_rows.sort(key=lambda b:b["date"])
    table(booth_rows,links=["url"])
    download("Download booth research CSV",booth_rows,"booth_research.csv","booth_csv")

    st.subheader("Event action plan")
    st.markdown("""**Before:** Verify organizer details and NYL requirements; RSVP; identify 3–5 relevant professional or business-owner roles; prepare two non-product opening questions.
**At event:** Focus on personal introductions, listen for planning triggers, request permission to reconnect; avoid collecting sensitive client data.
**Within 24–48 hours:** Send individually reviewed follow-up through approved channels; offer a discovery meeting; request a warm introduction only with permission.
**Track:** Conversations → permission-based introductions → follow-ups → appointments. These are activity measurements, not promised sales.
**Compliance:** No investment recommendations, client financial details, automatic outreach, or Salesforce exports from this module. Confirm NYL rules on events, advertising, gifts and recordkeeping.""")
    st.caption("Suggested per-event target: 5 substantive conversations, 2 permission-based introductions, 3 follow-ups, 1 meeting. Adjustable goals, not performance claims.")
    st.subheader("Record an event outcome")
    names=list(dict.fromkeys(x["Event"] for x in rows+target_rows))
    if names:
        chosen=st.selectbox("Event / research target",names)
        current=actions.get(chosen,{})
        with st.form("event_action_"+chosen):
            statuses=["Research","RSVP pending","Registered","Attended","Follow-up","Completed","Declined"]
            status=st.selectbox("Status",statuses,index=statuses.index(current.get("status","Research")))
            cols=st.columns(4)
            vals={}
            for col,k in zip(cols,["conversations","introductions","followups","appointments"]):
                vals[k]=int(col.number_input(k.title(),min_value=0,value=int(current.get(k,0))))
            notes=st.text_area("Non-sensitive notes only",value=current.get("notes",""))
            if st.form_submit_button("Save activity"):
                actions[chosen]=dict(status=status,notes=notes,**vals)
                st.success("Event activity saved.")
                st.rerun()
    if actions:
        download("Download event activity CSV",[dict(Event=k,**v) for k,v in actions.items()],"event_activity.csv","event_activity_csv")
    refresh("ep")
