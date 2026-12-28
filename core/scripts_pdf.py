from __future__ import annotations

from fpdf import FPDF

from core.common import today
from core.search import (
    clean,
    formal_greeting,
    normalize_phone,
    outreach_draft_starter,
    split_leads,
)

LIFE_FIXED_SCOPE = "Life & Fixed Products Only"


def _ascii(text: str) -> str:
    """Convert Unicode punctuation into clean Latin-1/ASCII so core Helvetica never fails."""
    s = str(text or "")
    replacements = {
        "\u2014": " - ",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u2026": "...",
        "\u00a0": " ",
        "\u2011": "-",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    return s.encode("latin-1", errors="replace").decode("latin-1")


class _ScriptsPDF(FPDF):
    def __init__(self, header_title: str, scope_label: str):
        super().__init__(orientation="P", unit="mm", format="Letter")
        self._header_title = _ascii(header_title)
        self._scope_label = _ascii(scope_label)
        self.set_auto_page_break(auto=True, margin=15)
        self.set_margins(15, 15, 15)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 110, 125)
        self.cell(0, 6, f"{self._header_title}  |  Scope: {self._scope_label}", align="L")
        self.ln(8)
        self.set_text_color(20, 32, 46)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(110, 120, 135)
        self.cell(0, 6, f"Page {self.page_no()}  |  One-to-One Outreach Guide  |  New York Life", align="C")
        self.set_text_color(20, 32, 46)

    def section_heading(self, title: str):
        self.ln(3)
        self.set_fill_color(16, 34, 59)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 11)
        self.cell(0, 8, "  " + _ascii(title), fill=True, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(20, 32, 46)
        self.ln(2)

    def sub_heading(self, title: str):
        self.ln(2)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(16, 55, 92)
        self.multi_cell(0, 5.5, _ascii(title), new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(20, 32, 46)

    def body_text(self, text: str, italic: bool = False):
        self.set_font("Helvetica", "I" if italic else "", 9.5)
        self.multi_cell(0, 5, _ascii(text), new_x="LMARGIN", new_y="NEXT")
        self.ln(1.5)

    def script_box(self, label: str, text: str):
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(50, 65, 85)
        self.cell(0, 5, _ascii(label), new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(20, 32, 46)
        self.set_fill_color(246, 248, 251)
        self.set_draw_color(210, 218, 228)
        self.set_font("Helvetica", "", 9)
        self.multi_cell(0, 4.8, _ascii(text), border=1, fill=True, padding=2.5, new_x="LMARGIN", new_y="NEXT")
        self.ln(2.5)


def _vertical_templates(p: dict) -> list[dict]:
    sender = clean(p.get("display_name")) or "Melissa Millan"
    title = clean(p.get("title")) or "Financial Professional"
    city = clean(p.get("home_city")) or "Lake Mary"
    scope = p.get("registration_scope", LIFE_FIXED_SCOPE)
    is_life_fixed = scope == LIFE_FIXED_SCOPE

    sig = f"Warm regards,\n{sender}\n{title}, New York Life\n\nIf you would prefer not to receive future emails from me, just reply and let me know."
    extra_scope = (
        ""
        if is_life_fixed
        else " We can also coordinate broader long-term retirement planning alongside your guaranteed fixed income floor."
    )

    return [
        {
            "name": "1. Higher-Ed Faculty & Educators (Greeting: Dear Professor LastName,)",
            "subject": f"Quick hello from a fellow {city}-area professional",
            "email": (
                "Dear Professor [LastName],\n\n"
                f"I came across your faculty profile at [University/College] and wanted to send a brief note from here in the {city} area. "
                "Many faculty members I meet have built strong university retirement benefits over the years, and sometimes also have older plans from prior institutions, "
                "yet want to explore how a guaranteed, pension-like fixed lifetime income floor and family life protection fit alongside what they already have in place."
                f"{extra_scope}\n\n"
                "There is no fee or hourly charge to compare notes - evaluating a situation is complimentary, and New York Life compensates me only if someone chooses to participate. "
                "Would a brief 15-minute conversation at your convenience be helpful?\n\n"
                + sig
            ),
            "phone": (
                f"Hi Professor [LastName], this is {sender} with New York Life here in {city}. "
                "I work with local university faculty on coordinating existing benefits, family life protection, and building a guaranteed, pension-like fixed income floor for retirement. "
                "I am not calling with a sales pitch - just seeing if a quick 15-minute introductory call next week would ever be useful. What day usually works best for you?"
            ),
            "voicemail": (
                f"Hello Professor [LastName], this is {sender} with New York Life in {city}. "
                "I work with local educators on life protection and guaranteed fixed retirement income options that complement university benefits. "
                "No rush at all - if you would like to compare notes for 15 minutes, you can reach me at [Your Phone]. Have a wonderful week."
            ),
        },
        {
            "name": "2. Physicians & Dentists (Greeting: Dear Dr. LastName,)",
            "subject": f"Brief introduction - {city} protection & guaranteed income planning",
            "email": (
                "Dear Dr. [LastName],\n\n"
                f"I saw your practice profile in {city} and wanted to reach out briefly. "
                "Between caring for patients and managing a busy clinical schedule, many physicians and dentists tell me they rarely have time to review "
                "whether their family life protection, long-term care planning, and a carved-out guaranteed fixed lifetime income stream ('self-pensioning') "
                "are aligned alongside what they have already built."
                f"{extra_scope}\n\n"
                "Evaluating a situation is completely complimentary with no fee or hourly rate - New York Life compensates me based on participation. "
                "If a brief 15-minute conversation at a time that fits your clinic schedule would be helpful, I would love to connect.\n\n"
                + sig
            ),
            "phone": (
                f"Hello Dr. [LastName], this is {sender} with New York Life here in {city}. "
                "I know your clinic schedule is full, so I will be very brief. I help local physicians and dentists review family protection, long-term care, "
                "and carving out a predictable, guaranteed fixed lifetime income floor alongside their existing plans. "
                "Would you be open to a quick 15-minute introduction later this month?"
            ),
            "voicemail": (
                f"Hello Dr. [LastName], this is {sender} with New York Life in {city}. "
                "I work with local clinicians on family protection and guaranteed fixed lifetime income planning. "
                "If a complimentary 15-minute review is ever helpful, my direct number is [Your Phone]. Wishing you a smooth week at the practice."
            ),
        },
        {
            "name": "3. Law Firm Partners & Attorneys (Greeting: Hi FirstName,)",
            "subject": f"Quick hello from {city} - [Firm Name]",
            "email": (
                "Hi [FirstName],\n\n"
                f"I came across your profile as [Title] at [Firm Name] and wanted to introduce myself from here in the {city} area. "
                "I work with local attorneys and firm partners on practical family and partnership life protection, long-term care planning, "
                "and building a guaranteed, pension-like fixed income stream for retirement - including coordinating older benefit plans from prior firms or public service."
                f"{extra_scope}\n\n"
                "There is no fee or hourly rate to talk through options; New York Life compensates me only if someone chooses to participate. "
                "If a 15-minute conversation is ever helpful, I would be glad to connect at your convenience.\n\n"
                + sig
            ),
            "phone": (
                f"Hi [FirstName], this is {sender} with New York Life in {city}. "
                "I work with local law firm partners on family and partner life protection and building a predictable, guaranteed fixed lifetime income floor. "
                "No sales pressure at all - would a brief 15-minute call next week make sense to compare notes?"
            ),
            "voicemail": (
                f"Hi [FirstName], {sender} with New York Life here in {city}. "
                "I work with local attorneys on life protection and guaranteed fixed income planning. "
                "If you ever want an independent, complimentary second look, my number is [Your Phone]. Hope your week is going well."
            ),
        },
        {
            "name": "4. Veterinary Clinic Owners & Practice Owners (Greeting: Dear Dr. LastName, or Hi FirstName,)",
            "subject": f"Quick hello from a fellow {city} professional - [Clinic Name]",
            "email": (
                "Dear Dr. [LastName],\n\n"
                f"I came across [Clinic Name] here in {city} and admired the work your team is doing for local families and their pets. "
                "Many practice owners I speak with have put tremendous energy into building their clinic, and want to make sure their practice protection "
                "(such as key-person or buy-sell life coverage), family protection, and a personal guaranteed fixed lifetime income floor outside the practice "
                "are set up cleanly."
                f"{extra_scope}\n\n"
                "There is no fee or hourly charge for an evaluation - New York Life compensates me based on participation. "
                "If a brief 15-minute conversation at your convenience would be useful, I would enjoy hearing about your goals for the year.\n\n"
                + sig
            ),
            "phone": (
                f"Hi Dr. [LastName], this is {sender} with New York Life here in {city}. "
                "I work with local veterinary and practice owners on practice continuity life coverage and building a guaranteed fixed income floor outside the clinic. "
                "Would you have 15 minutes next week for a relaxed introductory chat?"
            ),
            "voicemail": (
                f"Hello Dr. [LastName], this is {sender} with New York Life in {city}. "
                "I work with local veterinary clinic owners on practice life protection and guaranteed fixed retirement income. "
                "Feel free to reach me at [Your Phone] if a complimentary 15-minute conversation is ever helpful."
            ),
        },
        {
            "name": "5. 501(c)(3) Nonprofit Leaders (Greeting: Hi FirstName,)",
            "subject": f"Hello from {city} - [Organization Name]",
            "email": (
                "Hi [FirstName],\n\n"
                f"Thank you for the leadership you and your team provide at [Organization Name] here in our {city} / Central Florida community. "
                "Nonprofit executives often spend all day taking care of their mission and staff, while having very little time to look at how to supplement "
                "nonprofit benefits with family life protection, long-term care planning, and a guaranteed, pension-like fixed lifetime income floor."
                f"{extra_scope}\n\n"
                "Evaluating a situation is complimentary with no fee or hourly rate, and New York Life compensates me only if someone chooses to participate. "
                "If a brief 15-minute conversation is ever helpful, I would be glad to connect.\n\n"
                + sig
            ),
            "phone": (
                f"Hi [FirstName], this is {sender} with New York Life here in {city}. "
                "I really appreciate the work [Organization Name] does in our community. "
                "I help nonprofit leaders supplement their existing benefits with family life protection and guaranteed fixed lifetime income. "
                "Would you be open to a quick 15-minute call sometime next week?"
            ),
            "voicemail": (
                f"Hi [FirstName], this is {sender} with New York Life in {city}. "
                "I work with local nonprofit leaders on family protection and guaranteed fixed retirement income options. "
                "If you would like to connect for a complimentary 15-minute chat, my number is [Your Phone]."
            ),
        },
        {
            "name": "6. Local Business Owners & CPAs (Greeting: Hi FirstName,)",
            "subject": f"Quick hello from {city} - [Company Name]",
            "email": (
                "Hi [FirstName],\n\n"
                f"I came across [Company Name] here in {city} and wanted to send a brief introduction. "
                "I work with local business owners and CPAs on practical business continuity life protection (key-person and buy-sell funding), "
                "family protection, and establishing a predictable, guaranteed fixed lifetime income floor for retirement."
                f"{extra_scope}\n\n"
                "There is no fee or hourly charge to compare notes - New York Life compensates me based on participation. "
                "Would a brief 15-minute introductory conversation at your convenience be useful?\n\n"
                + sig
            ),
            "phone": (
                f"Hi [FirstName], this is {sender} with New York Life in {city}. "
                "I work with local business owners and CPAs on business continuity life protection and guaranteed fixed retirement income. "
                "No sales pitch - just seeing if a quick 15-minute introduction next week would be helpful."
            ),
            "voicemail": (
                f"Hi [FirstName], {sender} with New York Life here in {city}. "
                "I work with local business owners on continuity protection and predictable fixed lifetime income. "
                "If a brief 15-minute conversation is ever helpful, you can reach me at [Your Phone]."
            ),
        },
    ]


def _reply_scripts(p: dict) -> list[tuple[str, str]]:
    sender = clean(p.get("display_name")) or "Melissa Millan"
    return [
        (
            "Reply A: 'I'm already covered / I already have an advisor'",
            "Thank you for letting me know, and congratulations on having a trusted advisor and plan in place. "
            "I never look to replace what is already working well for someone - my outreach was simply about whether carving out a portion "
            "for predictable, guaranteed pension-like fixed lifetime income or supplemental life/long-term care protection could ever complement your current setup. "
            f"I work smoothly alongside existing advisors and CPAs. Wishing you a wonderful rest of the year! - {sender}",
        ),
        (
            "Reply B: 'My spouse handles our planning'",
            "That is wonderful - it sounds like you are in great hands! "
            "If the two of you ever want to look at New York Life's guaranteed fixed income or life protection options together as a supplemental piece, "
            f"I would be glad to be a resource anytime. Wishing you both all the best! - {sender}",
        ),
        (
            "Reply C: 'What do you charge? / Do you charge a fee?'",
            "Great question - I do not charge clients a fee or an hourly rate. "
            "Evaluating your situation and reviewing options is completely complimentary, and New York Life compensates me based on participation "
            f"only if you ever decide a solution makes sense for you. - {sender}",
        ),
        (
            "Reply D: Opt-Out / Unsubscribe Request (MANDATORY RULE)",
            "Reply briefly and politely confirming removal ('Thank you for letting me know - I have removed you from my list and will not reach out again.'), "
            "mark the lead 'Do not contact / opted out' in the Pipeline immediately, and never contact them again.",
        ),
    ]


def build_scripts_pdf(p: dict, leads: list[dict] | None = None) -> bytes:
    sender = clean(p.get("display_name")) or "Melissa Millan"
    title = clean(p.get("title")) or "Financial Professional"
    subtitle = clean(p.get("subtitle")) or f"{clean(p.get('home_city')) or 'Lake Mary'} & Central Florida"
    scope = p.get("registration_scope", LIFE_FIXED_SCOPE)
    licensed = ", ".join(p.get("licensed_states") or ["FL"])
    is_life_fixed = scope == LIFE_FIXED_SCOPE

    pdf = _ScriptsPDF(f"{sender} - Email Templates & Outreach Scripts", scope)
    pdf.add_page()

    # Title Banner
    pdf.set_fill_color(16, 34, 59)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 11, _ascii(f"  {sender} - Email Templates & Call Scripts"), fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 7, _ascii(f"  {title}, New York Life  |  {subtitle}  |  Generated {today().isoformat()}"), fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20, 32, 46)
    pdf.ln(3)

    # Compliance & Registration Scope Banner
    pdf.set_fill_color(255, 248, 232)
    pdf.set_draw_color(215, 164, 73)
    pdf.set_font("Helvetica", "B", 9.5)
    scope_note = (
        f"REGISTRATION SCOPE: {scope}  |  LICENSED STATES: {licensed}\n"
        + (
            "IMPORTANT: Stay strictly within Life Insurance (whole life, term life, key-person/buy-sell), Fixed Annuities, "
            "Guaranteed Lifetime Income ('self-pensioning' / predictable fixed income floor), and Long-Term Care protection. "
            "Do NOT discuss or imply non-fixed market products until additional exams and registrations are active."
            if is_life_fixed
            else "Expanded registration scope enabled. Always follow New York Life compliance and required disclosures."
        )
        + "\nOUTREACH RULES: Send strictly one-to-one (never mass blasts). Verify current role and direct contact before sending. "
        "Never send cold outreach before 8:00 AM in the recipient's local time zone. Include your automatic NYL signature and opt-out line. "
        "Evaluating a situation is complimentary (no client fee or hourly rate); New York Life compensates you based on participation. "
        "Never promise anything beyond contractual guarantees."
    )
    pdf.multi_cell(0, 4.8, _ascii(scope_note), border=1, fill=True, padding=3, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Section 1: Vertical-by-Vertical Email Templates & Phone/Voicemail Scripts
    pdf.section_heading("Section 1: Vertical Email Templates & Phone / Voicemail Scripts")
    pdf.body_text(
        "Use these templates as a warm, curious, non-salesy starting point and personalize every single email one-to-one "
        "with the recipient's actual title, organization, and city. Use 'Dear Dr. LastName,' for physicians, dentists, "
        "veterinarians, and PhDs; 'Dear Professor LastName,' for university faculty; and 'Hi FirstName,' for business owners, "
        "attorneys, and nonprofit leaders.",
        italic=True,
    )

    for v in _vertical_templates(p):
        pdf.sub_heading(v["name"])
        pdf.script_box(f"One-to-One Email  |  Subject: {v['subject']}", v["email"])
        pdf.script_box("Phone Call Opener", v["phone"])
        pdf.script_box("Voicemail Script", v["voicemail"])

    # Section 2: Common Reply Scripts
    pdf.section_heading("Section 2: Warm One-to-One Reply Scripts & Opt-Out Protocol")
    for label, text in _reply_scripts(p):
        pdf.script_box(label, text)

    # Section 3: Tailored Drafts for Current Generated Leads (when present)
    if leads:
        groups, _ = split_leads(leads, p.get("licensed_states") or ["FL"])
        ver_email = groups["Verified email"]
        phone_only = groups["Phone only"]
        if ver_email or phone_only:
            pdf.add_page()
            pdf.section_heading(
                f"Section 3: Tailored One-to-One Drafts for Current Leads ({len(ver_email)} Email, {len(phone_only)} Phone)"
            )
            if ver_email:
                pdf.sub_heading(f"Individualized One-to-One Email Drafts ({len(ver_email)} Verified-Email Leads)")
                for l in ver_email[:30]:
                    subj, body = outreach_draft_starter(l, p)
                    header_line = (
                        f"{l['first']} {l['last']} - {l['title']}, {l['company']} "
                        f"({l['city']}, {l['state']})  |  To: {l['email']}"
                    )
                    pdf.script_box(header_line, f"Subject: {subj}\n\n{body}")
            if phone_only:
                pdf.sub_heading(f"Tailored Phone Call Openers ({len(phone_only)} Phone-Only Leads)")
                for l in phone_only[:30]:
                    gr = formal_greeting(l).rstrip(",")
                    ph = normalize_phone(l.get("phone")) or clean(l.get("phone"))
                    opener = (
                        f"{gr}, this is {sender} with New York Life here in {clean(l.get('city')) or p.get('home_city', 'Lake Mary')}. "
                        f"I saw your work as {clean(l.get('title')) or 'a leader'} at {clean(l.get('company')) or 'your organization'} "
                        "and wanted to briefly introduce myself. I help local professionals review family and business life protection "
                        "and explore guaranteed, pension-like fixed lifetime income options alongside what they already have in place. "
                        "Evaluating a situation is complimentary with no fee - would a quick 15-minute call next week ever be helpful?"
                    )
                    header_line = f"{l['first']} {l['last']} - {l['title']}, {l['company']}  |  Phone: {ph}"
                    pdf.script_box(header_line, opener)

    return bytes(pdf.output())
