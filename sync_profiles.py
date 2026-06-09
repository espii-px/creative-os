"""
Sync Profiles - Pull client profiles from Google Sheets + transcripts from Drive
=================================================================================
Scans each client folder for a "Client Profile" sheet and a "Sales Transcripts"
folder. Reads both and writes to client_profiles.json.

Usage:
    python sync_profiles.py              # Sync all clients
    python sync_profiles.py --client attic   # Sync one client
"""

import json
import os
from pathlib import Path
from google_auth import get_drive_service, get_sheets_service, get_docs_service

SCRIPT_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
PROFILES_PATH = SCRIPT_DIR / "client_profiles.json"

ALL_CLIENTS_FOLDER = "18xJY9X3qyykQlNX-XTSR3MQr6oBK8eFL"

# Max words to pull from sales transcripts per client
MAX_TRANSCRIPT_WORDS = 3000


def list_client_folders(drive):
    """List all client folders in All Clients."""
    results = drive.files().list(
        q=f"'{ALL_CLIENTS_FOLDER}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false",
        fields="files(id, name)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
        pageSize=100,
    ).execute()
    return {f["name"]: f["id"] for f in results.get("files", [])}


def find_profile_sheet(drive, folder_id):
    """Find 'Client Profile' sheet(s) in a client folder.

    Returns list of (sheet_id, sheet_name) tuples. Supports multiple
    profiles per folder (e.g. Zippi Auto, Zippi Restaurant, Zippi Medical).
    """
    query = (
        f"'{folder_id}' in parents "
        f"and mimeType='application/vnd.google-apps.spreadsheet' "
        f"and name contains 'Client Profile' "
        f"and trashed=false"
    )
    results = drive.files().list(
        q=query,
        fields="files(id, name)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute()
    files = results.get("files", [])
    return [(f["id"], f["name"]) for f in files]


def find_assets_folder(drive, folder_id):
    """Find ASSETS folder in a client folder."""
    query = (
        f"'{folder_id}' in parents "
        f"and mimeType='application/vnd.google-apps.folder' "
        f"and trashed=false "
        f"and (name='ASSETS' or name='Assets' or name='assets')"
    )
    results = drive.files().list(
        q=query,
        fields="files(id, name)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute()
    files = results.get("files", [])
    return files[0]["id"] if files else None


def find_transcripts_folder(drive, folder_id):
    """Find 'Sales Transcripts' folder in a client folder."""
    query = (
        f"'{folder_id}' in parents "
        f"and mimeType='application/vnd.google-apps.folder' "
        f"and name contains 'Sales Transcript' "
        f"and trashed=false"
    )
    results = drive.files().list(
        q=query,
        fields="files(id, name)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute()
    files = results.get("files", [])
    return files[0]["id"] if files else None


def read_profile_sheet(sheets, sheet_id):
    """Read the Brand Profile tab and return a structured dict."""
    result = sheets.spreadsheets().values().get(
        spreadsheetId=sheet_id,
        range="Brand Profile!A1:B100",
    ).execute()
    rows = result.get("values", [])

    profile = {}
    landing_pages = []
    pain_points = []
    proof_points = []

    for row in rows[1:]:  # skip header
        if len(row) < 2 or not row[0].strip():
            continue
        field = row[0].strip()
        value = row[1].strip() if len(row) > 1 else ""

        # Skip section headers
        if field in ("IDENTITY", "BRAND DESIGN", "AUDIENCE & OFFER", "CREATIVE DIRECTION",
                     "META & TRACKING", "OUTPUT REQUIREMENTS"):
            continue

        if not value:
            continue

        # Map fields to profile keys
        field_map = {
            "Client Slug": "slug",
            "Client Name": "client_name",
            "Founder / Spokesperson Name": "founder_name",
            "Spokesperson Type": "spokesperson_type",
            "Business Type": "business_type",
            "Tagline": "tagline",
            "Mission Statement": "mission_statement",
            "Primary Color (hex)": "primary_color",
            "Secondary Color (hex)": "secondary_color",
            "Accent Color (hex)": "accent_color",
            "Caption / Subtitle Color (hex)": "caption_color",
            "Primary Font": "primary_font",
            "Secondary Font": "secondary_font",
            "Logo Drive Link": "logo_link",
            "Target Audience": "target_audience",
            "Primary Offer": "primary_offer",
            "Core Promise": "core_promise",
            "CTA": "cta",
            "Brand Tone": "brand_tone",
            "Default Format": "default_format",
            "Visual References": "visual_references",
            "B-Roll Notes": "broll_notes",
            "Prohibited Words / Phrases": "prohibited_words",
            "Competitor Differentiation": "competitor_differentiation",
            "Brand Do's": "brand_dos",
            "Brand Don'ts": "brand_donts",
            "Meta Account ID": "meta_account_id",
            "Campaign Filter": "campaign_filter",
            "Event 1 (Top of Funnel)": "event_1",
            "Event 1 Label": "event_1_label",
            "Event 1 Cost Label": "event_1_cost_label",
            "Event 2 (Mid Funnel)": "event_2",
            "Event 2 Label": "event_2_label",
            "Event 2 Cost Label": "event_2_cost_label",
            "Event 3 (Bottom of Funnel)": "event_3",
            "Event 3 Label": "event_3_label",
            "Event 3 Cost Label": "event_3_cost_label",
            "Iterations Per Winner": "iterations_per_winner",
            "New Video Concepts": "new_video_concepts",
            "New Static Concepts": "new_static_concepts",
            "ClickUp Label": "clickup_label",
        }

        if field in field_map:
            profile[field_map[field]] = value
        elif field.startswith("Landing Page"):
            landing_pages.append(value)
        elif field.startswith("Pain Point"):
            pain_points.append(value)
        elif field.startswith("Proof Point"):
            proof_points.append(value)

    if landing_pages:
        profile["landing_pages"] = landing_pages
    if pain_points:
        profile["key_pain_points"] = pain_points
    if proof_points:
        profile["proof_points"] = proof_points

    return profile


def read_angles_tab(sheets, sheet_id):
    """Read the Angles & Insights tab."""
    try:
        result = sheets.spreadsheets().values().get(
            spreadsheetId=sheet_id,
            range="Angles & Insights!A2:D100",
        ).execute()
    except Exception:
        return []

    rows = result.get("values", [])
    angles = []
    for row in rows:
        if row and row[0].strip():
            angles.append({
                "angle": row[0].strip(),
                "source": row[1].strip() if len(row) > 1 else "",
                "date": row[2].strip() if len(row) > 2 else "",
                "notes": row[3].strip() if len(row) > 3 else "",
            })
    return angles


def read_transcripts(drive, docs, folder_id):
    """Read all Google Docs in a Sales Transcripts folder."""
    query = (
        f"'{folder_id}' in parents "
        f"and mimeType='application/vnd.google-apps.document' "
        f"and trashed=false"
    )
    results = drive.files().list(
        q=query,
        fields="files(id, name)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
        pageSize=20,
    ).execute()

    transcripts = []
    total_words = 0

    for f in results.get("files", []):
        if total_words >= MAX_TRANSCRIPT_WORDS:
            break

        try:
            doc = docs.documents().get(documentId=f["id"]).execute()
            text = ""
            for element in doc.get("body", {}).get("content", []):
                if "paragraph" in element:
                    for el in element["paragraph"].get("elements", []):
                        if "textRun" in el:
                            text += el["textRun"].get("content", "")

            text = text.strip()
            if text:
                words = text.split()
                remaining = MAX_TRANSCRIPT_WORDS - total_words
                if len(words) > remaining:
                    text = " ".join(words[:remaining])
                total_words += len(words)
                transcripts.append({
                    "title": f["name"],
                    "text": text,
                })
        except Exception as e:
            print(f"    Warning: Could not read transcript '{f['name']}': {e}")

    return transcripts


def sync_client(drive, sheets, docs, client_name, folder_id):
    """Sync profile(s) from a client's Drive folder.

    Supports multiple profile sheets per folder (e.g. Zippi has 3).
    Returns list of (slug, profile) tuples.
    """
    profile_sheets = find_profile_sheet(drive, folder_id)
    if not profile_sheets:
        return []

    # Shared resources for all profiles in this folder
    assets_id = find_assets_folder(drive, folder_id)
    transcript_folder_id = find_transcripts_folder(drive, folder_id)
    transcripts = []
    if transcript_folder_id:
        transcripts = read_transcripts(drive, docs, transcript_folder_id)

    results = []
    for sheet_id, sheet_name in profile_sheets:
        print(f"  Found profile sheet: {sheet_name}")

        profile = read_profile_sheet(sheets, sheet_id)
        if not profile.get("slug"):
            print(f"    Warning: No slug found in profile, skipping")
            continue

        # Add Drive folder IDs
        profile["drive_folder_id"] = folder_id
        if assets_id:
            profile["assets_folder_id"] = assets_id

        # Read angles
        angles = read_angles_tab(sheets, sheet_id)
        if angles:
            profile["angles"] = angles
            print(f"    {len(angles)} angles found")

        # Attach shared transcripts
        if transcripts:
            profile["sales_transcripts"] = transcripts
            print(f"    {len(transcripts)} transcripts loaded")

        results.append((profile["slug"], profile))

    return results


def sync_all(client_filter=None):
    """Sync all client profiles from Drive.

    Args:
        client_filter: Optional client name substring to filter by

    Returns:
        Dict of slug -> profile
    """
    drive = get_drive_service()
    sheets = get_sheets_service()
    docs = get_docs_service()

    # Load existing profiles to preserve any manual additions
    existing = {}
    if PROFILES_PATH.exists():
        with open(PROFILES_PATH) as f:
            existing = json.load(f)

    # List all client folders
    client_folders = list_client_folders(drive)
    print(f"Found {len(client_folders)} client folders")

    synced = {}
    for client_name, folder_id in sorted(client_folders.items()):
        if client_filter and client_filter.lower() not in client_name.lower():
            continue

        # Skip non-client folders
        if client_name in ("Offboarded Clients",):
            continue

        print(f"\nSyncing: {client_name}...")
        results = sync_client(drive, sheets, docs, client_name, folder_id)

        if results:
            for slug, profile in results:
                synced[slug] = profile
                print(f"  Synced as '{slug}'")
        else:
            print(f"  No profile sheet found, skipping")

    # Merge: synced profiles override existing, but keep existing ones not in Drive
    merged = {**existing, **synced}

    # Write to file
    with open(PROFILES_PATH, "w") as f:
        json.dump(merged, f, indent=2)

    print(f"\nDone. {len(synced)} profiles synced, {len(merged)} total in {PROFILES_PATH.name}")
    return merged


if __name__ == "__main__":
    import sys

    client_filter = None
    if len(sys.argv) > 2 and sys.argv[1] == "--client":
        client_filter = sys.argv[2]

    sync_all(client_filter)
