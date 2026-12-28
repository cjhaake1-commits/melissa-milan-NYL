# Melissa Millan Command Center

A mobile-responsive Streamlit command center modeled on Christopher Haake's NYL Command Center, customized for Melissa Millan in Lake Mary, Florida and surrounding communities.

## Features

- **Customize My App:** available in the top bar and sidebar, or by opening the app with `?customize=1`. Change name, title, branding, theme, home city, radius, niches, licensed states, outreach tone and language, visible modules, and bookmarks. Copy a customized link or export/import a JSON preset.
- **Lead Generation:** natural-language public web search, qualification gates, review tools, and separate verified-email Salesforce, phone-only, and dossier exports.
- **Event Prospecting and Event Schedule:** retains the original Central Florida event catalog and adds Lake Mary, Heathrow, Sanford, Longwood, Altamonte Springs, Winter Springs, Oviedo, Casselberry, Lake Monroe, and DeBary.
- Daily activity planning, pipeline, relationship tracking, outreach drafts in English and Spanish, marketing, meeting preparation, and coaching.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Run tests with `python -m pytest -q tests`.

## Deploy

In Streamlit Community Cloud, create an app from this repository, select the `main` branch, and set the main file path to `app.py`. No API keys or database are required.

## Data and privacy

The repository contains no client records, lead lists, or credentials. Each visitor's leads and activity remain in that browser session. Download a workspace backup from **Customize My App** to retain work after closing the session. Customization links contain preferences only.

Public search engines may limit automated requests. The app then provides external search links. Unverified candidates remain on hold until reviewed. Publicly listed contact information is not a guarantee of deliverability or permission to contact someone.

The default Salesforce download preserves the 18-column NYL Consumers Import Template, including trailing spaces in its headers. An optional export adds Country/Territory. All qualified records are checked against the user's licensed states.

Event listings are research only. The app never registers for events, contacts organizers, or sends outreach.
