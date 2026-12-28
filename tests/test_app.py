import csv
import io
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from streamlit.testing.v1 import AppTest
from core.common import *
from core.search import *

def lead(**kw):
    base=dict(first="Jane",last="Example",title="Owner",company="Example Veterinary",city="Lake Mary",state="FL",
              country="United States",email="jane@example.com",phone="407-555-0123",source="Digital",
              subsource="Public web research",url="https://example.com/team",role_verified=True,email_verified=True,phone_verified=True)
    base.update(kw)
    return make_lead(**base)

def test_qualification_and_exports():
    good=lead()
    phone=lead(first="John",last="Sample",email="",email_verified=False)
    generic=lead(first="Mary",last="Generic",email="info@example.com",phone="",phone_verified=False)
    outside=lead(first="Alex",last="Outside",email="alex@example.com",state="GA")
    missing=lead(first="Pat",last="Prior",email="pat@example.com",prior="Previous employer")
    duplicate=lead(first="Janet",last="Other")
    duplicate2=lead(email="jane2@example.com")
    groups,removed=split_leads([good,phone,generic,outside,missing,duplicate,duplicate2],["FL"])
    assert [l["first"] for l in groups["Verified email"]]==["Jane"]
    assert [l["first"] for l in groups["Phone only"]]==["John"]
    assert len(groups["Needs review"])==3
    assert removed==2
    rows=list(csv.reader(io.StringIO(to_csv(salesforce_rows(groups["Verified email"]),SF_COLUMNS).decode("utf-8-sig"))))
    assert rows[0]==SF_COLUMNS
    assert len(rows)==2
    assert salesforce_rows([good])[0]["Work Phone"]=="(407) 555-0123"
    assert classify(lead(subsource="x"*256),["FL"])=="Needs review"
    assert classify(lead(country=""),["FL"])=="Needs review"
    assert classify(lead(do_not_contact=True),["FL"])=="Needs review"

def test_profile_roundtrip():
    p=validate_profile(dict(DEFAULT,display_name="Test User",theme="Clean light"))
    assert decode_profile(encode_profile(p))==p

def test_all_pages():
    at=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()
    assert not at.exception
    for name in MODULES:
        at.session_state["navigate_to"]=name
        at.run()
        assert not at.exception, (name,[e.message for e in at.exception])

def test_customize_and_direct_link():
    at=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30)
    at.query_params["customize"]="1"
    at.run()
    assert not at.exception
    assert any("Customize My App" in t.value for t in at.title)
    next(t for t in at.text_input if t.label=="Display name").set_value("Melissa Test")
    next(b for b in at.button if b.label=="Save my customization").click()
    at.run()
    assert not at.exception
    assert at.session_state["profile"]["display_name"]=="Melissa Test"
    encoded=at.query_params["settings"]
    if isinstance(encoded,list): encoded=encoded[0]
    other=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30)
    other.query_params["settings"]=encoded
    other.run()
    assert not other.exception
    assert other.session_state["profile"]["display_name"]=="Melissa Test"

def test_lead_page_with_records():
    at=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()
    at.session_state["leads"]=[lead(),lead(first="John",last="Sample",email="",email_verified=False)]
    at.session_state["navigate_to"]="Lead Generation"
    at.run()
    assert not at.exception
    assert [m.value for m in at.metric][:3]==["1","1","0"]
