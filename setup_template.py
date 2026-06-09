"""
Setup Template - Create the Client Profile Google Sheet template
================================================================
Creates a formatted Google Sheet template in Google Drive that the
onboarding team duplicates per client.

Usage:
    python setup_template.py                    # Create template in root Drive
    python setup_template.py --client attic     # Create directly in a client folder
"""

from google_auth import get_drive_service, get_sheets_service

# All Clients folder ID
ALL_CLIENTS_FOLDER = "18xJY9X3qyykQlNX-XTSR3MQr6oBK8eFL"

TEMPLATE_NAME = "Client Profile Template"

# Brand Profile tab - field/value layout with section headers
BRAND_PROFILE_DATA = [
    # Section: Identity
    ["IDENTITY", ""],
    ["Client Slug", ""],
    ["Client Name", ""],
    ["Founder / Spokesperson Name", ""],
    ["Spokesperson Type", "e.g. Founder, AI Ambassador, UGC Actor"],
    ["Business Type", "What the business does"],
    ["Tagline", ""],
    ["Mission Statement", ""],
    ["", ""],

    # Section: Brand Design
    ["BRAND DESIGN", ""],
    ["Primary Color (hex)", "e.g. #FF6B00"],
    ["Secondary Color (hex)", "e.g. #1A1A2E"],
    ["Accent Color (hex)", ""],
    ["Caption / Subtitle Color (hex)", ""],
    ["Primary Font", ""],
    ["Secondary Font", ""],
    ["Logo Drive Link", "Link to logo file in Drive"],
    ["", ""],

    # Section: Audience & Offer
    ["AUDIENCE & OFFER", ""],
    ["Target Audience", "Who they serve, demographics, psychographics"],
    ["Primary Offer", "Main CTA offer"],
    ["Landing Page 1", ""],
    ["Landing Page 2", ""],
    ["Landing Page 3", ""],
    ["Core Promise", "The transformation / outcome"],
    ["Pain Point 1", ""],
    ["Pain Point 2", ""],
    ["Pain Point 3", ""],
    ["Pain Point 4", ""],
    ["Pain Point 5", ""],
    ["Pain Point 6", ""],
    ["Proof Point 1", "Case studies, numbers, testimonials, credentials"],
    ["Proof Point 2", ""],
    ["Proof Point 3", ""],
    ["Proof Point 4", ""],
    ["CTA", "Default call-to-action line"],
    ["", ""],

    # Section: Creative Direction
    ["CREATIVE DIRECTION", ""],
    ["Brand Tone", "e.g. Educational, direct, warm, clinical, casual"],
    ["Default Format", "e.g. UGC Ambassador, Founder Video"],
    ["Visual References", "Links or notes"],
    ["B-Roll Notes", "What B-roll to use in video ads"],
    ["Prohibited Words / Phrases", "Words to never use"],
    ["Competitor Differentiation", "What makes this client different"],
    ["Brand Do's", "Things to always include or emphasize"],
    ["Brand Don'ts", "Things to never say or show"],
    ["", ""],

    # Section: Meta / Tracking
    ["META & TRACKING", ""],
    ["Meta Account ID", "Facebook ad account ID (digits only)"],
    ["Campaign Filter", "e.g. PX or PX,AUTO (filter by campaign name)"],
    ["Event 1 (Top of Funnel)", "e.g. lead"],
    ["Event 1 Label", "e.g. Leads"],
    ["Event 1 Cost Label", "e.g. CPL"],
    ["Event 2 (Mid Funnel)", "e.g. schedule_total, or appointment scheduled event"],
    ["Event 2 Label", "e.g. Appointments Scheduled"],
    ["Event 2 Cost Label", "e.g. Cost per Appointment"],
    ["Event 3 (Bottom of Funnel)", "e.g. purchase"],
    ["Event 3 Label", "e.g. Purchases"],
    ["Event 3 Cost Label", "e.g. Cost per Purchase"],
    ["", ""],

    # Section: Output Requirements
    ["OUTPUT REQUIREMENTS", ""],
    ["Iterations Per Winner", "3"],
    ["New Video Concepts", "1"],
    ["New Static Concepts", "1"],
    ["ClickUp Label", "Client label in ClickUp"],
]

# Angles & Insights tab
ANGLES_HEADER = ["Angle", "Source", "Date Added", "Notes"]


def create_template_sheet(sheets_service, drive_service, parent_folder_id=None, name=None):
    """Create the client profile template Google Sheet.

    Args:
        sheets_service: Google Sheets API service
        drive_service: Google Drive API service
        parent_folder_id: Drive folder to create in (None = root)
        name: Sheet name (default: TEMPLATE_NAME)

    Returns:
        (sheet_id, sheet_url)
    """
    sheet_name = name or TEMPLATE_NAME

    # Create the spreadsheet
    spreadsheet = sheets_service.spreadsheets().create(
        body={
            "properties": {"title": sheet_name},
            "sheets": [
                {"properties": {"title": "Brand Profile", "sheetId": 0}},
                {"properties": {"title": "Angles & Insights", "sheetId": 1}},
            ],
        },
        fields="spreadsheetId,spreadsheetUrl",
    ).execute()

    sheet_id = spreadsheet["spreadsheetId"]
    sheet_url = spreadsheet["spreadsheetUrl"]

    # Populate Brand Profile tab
    sheets_service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range="Brand Profile!A1",
        valueInputOption="RAW",
        body={"values": [["Field", "Value"]] + BRAND_PROFILE_DATA},
    ).execute()

    # Populate Angles & Insights tab
    sheets_service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range="Angles & Insights!A1",
        valueInputOption="RAW",
        body={"values": [ANGLES_HEADER]},
    ).execute()

    # Format the sheet - bold headers and section rows
    section_rows = []
    for i, row in enumerate(BRAND_PROFILE_DATA):
        if row[0] in ("IDENTITY", "BRAND DESIGN", "AUDIENCE & OFFER", "CREATIVE DIRECTION"):
            section_rows.append(i + 1)  # +1 for header row

    format_requests = [
        # Bold the header row
        {
            "repeatCell": {
                "range": {"sheetId": 0, "startRowIndex": 0, "endRowIndex": 1},
                "cell": {
                    "userEnteredFormat": {
                        "textFormat": {"bold": True},
                        "backgroundColor": {"red": 0.9, "green": 0.9, "blue": 0.9},
                    }
                },
                "fields": "userEnteredFormat(textFormat,backgroundColor)",
            }
        },
        # Bold the Angles header row
        {
            "repeatCell": {
                "range": {"sheetId": 1, "startRowIndex": 0, "endRowIndex": 1},
                "cell": {
                    "userEnteredFormat": {
                        "textFormat": {"bold": True},
                        "backgroundColor": {"red": 0.9, "green": 0.9, "blue": 0.9},
                    }
                },
                "fields": "userEnteredFormat(textFormat,backgroundColor)",
            }
        },
        # Set column widths for Brand Profile
        {
            "updateDimensionProperties": {
                "range": {"sheetId": 0, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1},
                "properties": {"pixelSize": 250},
                "fields": "pixelSize",
            }
        },
        {
            "updateDimensionProperties": {
                "range": {"sheetId": 0, "dimension": "COLUMNS", "startIndex": 1, "endIndex": 2},
                "properties": {"pixelSize": 500},
                "fields": "pixelSize",
            }
        },
        # Set column widths for Angles tab
        {
            "updateDimensionProperties": {
                "range": {"sheetId": 1, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1},
                "properties": {"pixelSize": 300},
                "fields": "pixelSize",
            }
        },
        {
            "updateDimensionProperties": {
                "range": {"sheetId": 1, "dimension": "COLUMNS", "startIndex": 3, "endIndex": 4},
                "properties": {"pixelSize": 400},
                "fields": "pixelSize",
            }
        },
    ]

    # Bold and color section header rows
    for row_idx in section_rows:
        format_requests.append({
            "repeatCell": {
                "range": {"sheetId": 0, "startRowIndex": row_idx, "endRowIndex": row_idx + 1},
                "cell": {
                    "userEnteredFormat": {
                        "textFormat": {"bold": True, "fontSize": 11},
                        "backgroundColor": {"red": 0.85, "green": 0.92, "blue": 1.0},
                    }
                },
                "fields": "userEnteredFormat(textFormat,backgroundColor)",
            }
        })

    sheets_service.spreadsheets().batchUpdate(
        spreadsheetId=sheet_id,
        body={"requests": format_requests},
    ).execute()

    # Move to target folder if specified
    if parent_folder_id:
        drive_service.files().update(
            fileId=sheet_id,
            addParents=parent_folder_id,
            removeParents="root",
            fields="id, parents",
            supportsAllDrives=True,
        ).execute()

    return sheet_id, sheet_url


def deploy_to_client(client_name, client_folder_id):
    """Create a client profile sheet directly in a client's folder."""
    drive = get_drive_service()
    sheets = get_sheets_service()

    sheet_name = f"Client Profile - {client_name}"
    sheet_id, sheet_url = create_template_sheet(
        sheets, drive, parent_folder_id=client_folder_id, name=sheet_name
    )
    print(f"Created: {sheet_name}")
    print(f"URL: {sheet_url}")
    return sheet_id, sheet_url


if __name__ == "__main__":
    import sys

    drive = get_drive_service()
    sheets = get_sheets_service()

    if len(sys.argv) > 2 and sys.argv[1] == "--client":
        # Deploy to a specific client
        from create_brief import CLIENTS
        client_arg = sys.argv[2]

        # Find client by slug or name
        matched = None
        for name, folder_id in CLIENTS.items():
            if client_arg.lower() in name.lower():
                matched = (name, folder_id)
                break

        if matched:
            deploy_to_client(matched[0], matched[1])
        else:
            print(f"Client not found: {client_arg}")
            print(f"Available: {list(CLIENTS.keys())}")
    else:
        # Create template in All Clients folder
        sheet_id, sheet_url = create_template_sheet(
            sheets, drive, parent_folder_id=ALL_CLIENTS_FOLDER
        )
        print(f"Template created: {TEMPLATE_NAME}")
        print(f"URL: {sheet_url}")
        print(f"\nDuplicate this sheet into each client's folder and rename to 'Client Profile - {{Client Name}}'")
