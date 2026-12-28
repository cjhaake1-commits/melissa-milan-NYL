import json
from pathlib import Path

RESEARCH_UPDATED = "2026-12-28"
SCC = "Seminole County Chamber"
SCC_URL = "https://business.seminolebusiness.org/events/catgid/11"
SAN = "Sanford Chamber of Commerce"
SAN_URL = "https://business.mysanfordchamber.com/events/"
OWS = "Oviedo-Winter Springs Regional Chamber of Commerce"
OWS_URL = "https://www.owsrcc.org/chamber-networking-events/"

def ev(date, time, event, city, location, url=SCC_URL, org=SCC, access="Confirm with organizer",
       objective="Introductions", importance=90, verification="Organizer-listed; verify current details"):
    return dict(date=date,time=time,event=event,city=city,location=location,url=url,organization=org,
                access=access,objective=objective,importance=importance,
                fit="Local business owners, professionals and referral partners",
                verification=verification,source_checked=RESEARCH_UPDATED)

def detail(slug):
    return "https://business.seminolebusiness.org/events/details/" + slug

PARTIAL = "Organizer-listed date; confirm time and venue"
NEW_EVENTS = [
 ev("2027-01-04","11:30 AM - 1:00 PM","West Seminole Council Lunch & Learn","Apopka","Bahia Shrine, 3101 E. Semoran Blvd., Apopka",detail("west-seminole-council-lunch-learn-44631"),access="$15 including lunch; advance RSVP required"),
 ev("2027-01-05","7:30 AM - 9:00 AM","River Council Business Networking","Sanford","Central Florida Zoo & Botanical Gardens, Sanford",detail("river-council-business-networking-44632"),access="Free member benefit; RSVP required"),
 ev("2027-01-06","9:30 AM - 10:30 AM","Virtually Seminole Council Networking","", "Online (Zoom), Seminole County",detail("virtually-seminole-council-networking-44633"),access="Members free; non-members $5"),
 ev("2027-01-06","7:30 AM - 9:00 AM","Business Connections Networking Breakfast - Headshots","Sanford","Diadem Pickleball Complex, Sanford",SAN_URL,SAN),
 ev("2027-01-06","See organizer","Entrepreneurs Anonymous: Free Monthly Meetup","Sanford","Sanford area; confirm venue",SAN_URL,SAN,access="Free monthly meetup"),
 ev("2027-01-12","7:30 AM - 9:00 AM","Lake Mary Council Coffee Club","Lake Mary","Holy Cross Lutheran Church, 780 N. Sun Drive, Lake Mary",detail("lake-mary-council-coffee-club-44636"),access="Free member benefit; RSVP required",importance=96),
 ev("2027-01-13","7:30 AM - 9:00 AM","Chamber U New Member Orientation","Heathrow","1055 AAA Drive, Room 138A, Heathrow",detail("chamber-u-new-member-orientation-44637"),access="Free member benefit"),
 ev("2027-01-13","7:30 AM - 9:00 AM","Business Connections Networking Breakfast - Guest Speaker","Sanford","Diadem Pickleball Complex, Sanford",SAN_URL,SAN),
 ev("2027-01-14","5:30 PM - 7:00 PM","Business After Hours - Hall of Fame Happy Hour","Lake Mary","Grand Living Park at Lake Mary, 1021 Royal Gardens Circle, Lake Mary",detail("business-after-hours-hall-of-fame-happy-hour-43091"),access="Free for members; $20 non-members",importance=96),
 ev("2027-01-15","7:30 AM - 9:00 AM","Altamonte Small Business Networking","Altamonte Springs","Eastmonte Park, 830 Magnolia Dr, Altamonte Springs",detail("altamonte-small-business-networking-44634"),access="Free member benefit; RSVP required",objective="Business-owner benefits"),
 ev("2027-01-21","5:30 PM - 7:30 PM","Lead the Way Installation Celebration & Annual Meeting","Sanford","Waste Pro Trash Truck Museum, 3705 St Johns Pkwy, Sanford","https://business.mysanfordchamber.com/events/details/lead-the-way-installation-celebration-annual-meeting-26852",SAN),
 ev("2027-01-27","3:00 PM - 6:30 PM","Seminole Business Expo","Longwood","Northland Church, 522 Dog Track Rd., Longwood",detail("seminole-business-expo-43098"),access="Free to attend; exhibitor registration separate",objective="Business-owner benefits",importance=95),
 ev("2027-01-28","11:30 AM - 1:30 PM","Oviedo-Winter Springs Chamber Quarterly Luncheon","Oviedo","Oviedo / Winter Springs area; venue TBA","https://business.owsrcc.org/events/details/quarterly-luncheon-46033",OWS,access="Registration required; members $25, future members $45"),
 ev("2027-04-21","7:30 AM - 9:00 AM","South Seminole Business Networking","Casselberry","Rhythm & Smooth Event Venue, Casselberry",detail("south-seminole-business-networking-44684"),access="Free member benefit; RSVP required"),
]
for d, name, city in [
 ("2027-01-18","Longwood Council Lunch & Learn","Longwood"),
 ("2027-01-19","River Council Business Networking","Sanford"),
 ("2027-01-20","South Seminole Business Networking","Casselberry"),
 ("2027-01-22","Business Alliance Council","Seminole County"),
 ("2027-01-26","Lake Mary Council Coffee Club","Lake Mary"),
 ("2027-01-26","Ideal Nutrition Oviedo Grand Opening Ribbon Cutting Ceremony","Oviedo"),
 ("2027-02-01","West Seminole Council","Seminole County"),
 ("2027-02-02","River Council Business Networking","Sanford"),
 ("2027-02-03","Virtually Seminole Council Networking","Seminole County"),
 ("2027-02-04","Good Morning Seminole!","Seminole County"),
 ("2027-02-05","Altamonte Small Business Networking","Altamonte Springs"),
 ("2027-02-09","Lake Mary Council Coffee Club","Lake Mary"),
 ("2027-02-10","Chamber U New Member Orientation","Heathrow"),
 ("2027-02-11","Business After Hours","Seminole County"),
 ("2027-02-15","Longwood Council Lunch & Learn","Longwood"),
 ("2027-02-16","River Council Business Networking","Sanford"),
 ("2027-02-17","South Seminole Business Networking","Casselberry"),
 ("2027-02-19","Altamonte Small Business Networking","Altamonte Springs"),
 ("2027-02-19","2027 Annual State of the County Luncheon","Seminole County"),
 ("2027-02-23","Lake Mary Council Coffee Club","Lake Mary"),
 ("2027-02-26","Business Alliance Council Lunch & Learn","Seminole County"),
]:
    NEW_EVENTS.append(ev(d,"See organizer",name,city if city!="Seminole County" else "",city,verification=PARTIAL))

RECURRING = [
 dict(Event="Lake Mary Council Coffee Club",Area="Lake Mary",Pattern="2nd and 4th Tuesday; 7:30–9:00 AM",Source=detail("lake-mary-council-coffee-club-44636")),
 dict(Event="Seminole Business After Hours",Area="Seminole County",Pattern="2nd Thursday of each month; confirm time and venue",Source=detail("business-after-hours-hall-of-fame-happy-hour-43091")),
 dict(Event="River Council Business Networking",Area="Sanford",Pattern="1st and 3rd Tuesday",Source=detail("river-council-business-networking-44632")),
 dict(Event="Altamonte Small Business Networking",Area="Altamonte Springs",Pattern="1st and 3rd Friday",Source=detail("altamonte-small-business-networking-44634")),
 dict(Event="South Seminole Business Networking",Area="Casselberry",Pattern="3rd Wednesday",Source=detail("south-seminole-business-networking-44684")),
 dict(Event="Chamber After 5 (CA5)",Area="Oviedo / Winter Springs",Pattern="1st Tuesday, 5:30–7:00 PM; venue varies",Source=OWS_URL),
 dict(Event="OWS Business Alliance",Area="Oviedo / Winter Springs",Pattern="3rd Monday, 11:30 AM–1:00 PM; venue varies",Source=OWS_URL),
 dict(Event="Daybreak in DeBary",Area="DeBary",Pattern="Previously monthly morning networking; prior Eventbrite listing ended",Source="https://www.eventbrite.com/e/daybreak-in-debary-monthly-business-networking-tickets-1984889092708"),
]
for r in RECURRING:
    r["Verification"]="Recurring — confirm individual date"
    r["Checked"]=RESEARCH_UPDATED

ORIGINAL=json.loads((Path(__file__).resolve().parents[1]/"data"/"original_events.json").read_text())
CALENDARS = {
 "Seminole County Chamber":SCC_URL,
 "Sanford Chamber":SAN_URL,
 "Oviedo-Winter Springs Regional Chamber":OWS_URL,
 "West Orange Chamber":"https://biz.wochamber.com/events/",
 "Orlando Chamber":"https://my.orlandochamberofcommerce.com/events",
 "Winter Park Chamber":"https://business.winterpark.org/events/",
 "Dr. Phillips Chamber":"https://drphillipschamber.org/organizer/dr-phillips-chamber-of-commerce/",
}
