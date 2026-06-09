"""
Creative Briefs - Create VE Brief docs in Google Drive
=======================================================
Creates folder structure and populates brief docs from template.

Folder structure: All Clients > {Client} > Creatives > {Brief Folder} > {Brief Doc}
Doc naming: VE Brief {Client} {Angle}
"""

from google_auth import get_drive_service, get_docs_service

# Template doc ID
TEMPLATE_DOC_ID = "12sI8awBoeQ5Q7Jva02gb7KksJhOqVl33SriaaCjkrEw"

# Client folder IDs inside "All Clients"
CLIENTS = {
    "Attic Construction": "1AAo3UtTXHw0ztbLXh37dsyRLKf1pA5lH",
    "Austin Content": "18-utKPFlPoJrW5mfyU0CAMHcIdGsZg7z",
    "Builderwell": "1DiA9wbyeNJOIqWAOBNicdn2UZF4u2Hhu",
    "CreativeOS": "1GP7Hz1esgEPM2gHlUP383CE4x8nXb3uy",
    "Doneverse": "1OGVD5AyHf4HVaWuZhDMUdfWQ888dbJ_Z",
    "Dr Shim": "1HA2r9KIbH9reV388t7sn3dJ46PSfNR4F",
    "Dr. Beltre": "1-h6fKRVuu1EIzH0joJe1s67NfrdmOTQF",
    "Lincoln Institute": "1kY6p8FKTIJmqaM897F09FhYb--zK1dFQ",
    "Melbourne Muscular Therapies": "1fs6ONgMboSrIZvzAkzPrpSoCGZL8MioY",
    "Nero AI": "10eXSAnn2wIUiQBddAL-YlEI5PRguX4-j",
    "PPL": "1Q6_JzsAqURrtiJ343aedfVIl_WrjuxoP",
    "TermPlus": "1pRkTpKSV_hRnPdJdtDROW3w4HJNpyLwu",
    "Zippi": "1J_m7Duc9W05bibeJG2R71NPujgLy5Z8_",
}


def get_or_create_folder(drive, name, parent_id):
    """Find existing folder by name in parent, or create it."""
    escaped_name = name.replace("'", "\\'")
    query = (
        f"name='{escaped_name}' and '{parent_id}' in parents "
        f"and mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    results = drive.files().list(
        q=query,
        fields="files(id, name)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute()

    files = results.get("files", [])
    if files:
        return files[0]["id"]

    metadata = {
        "name": name,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [parent_id],
    }
    folder = drive.files().create(
        body=metadata,
        fields="id",
        supportsAllDrives=True,
    ).execute()
    return folder["id"]


def find_assets_folder(drive, client_folder_id):
    """Find the ASSETS folder inside a client folder."""
    query = (
        f"'{client_folder_id}' in parents "
        f"and mimeType='application/vnd.google-apps.folder' and trashed=false "
        f"and (name='ASSETS' or name='Assets' or name='assets')"
    )
    results = drive.files().list(
        q=query,
        fields="files(id, name)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute()
    files = results.get("files", [])
    if files:
        return files[0]["id"]
    return None


def folder_url(folder_id):
    """Get a Google Drive folder URL from its ID."""
    return f"https://drive.google.com/drive/folders/{folder_id}"


def create_brief_doc(drive, folder_id, doc_name):
    """Copy the template doc into the target folder. Skips if doc already exists."""
    # Check for existing doc with same name
    escaped_name = doc_name.replace("'", "\\'")
    existing = drive.files().list(
        q=f"name='{escaped_name}' and '{folder_id}' in parents and trashed=false",
        fields="files(id, webViewLink)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute().get("files", [])
    if existing:
        doc_id = existing[0]["id"]
        web_link = existing[0].get("webViewLink", f"https://docs.google.com/document/d/{doc_id}/edit")
        return doc_id, web_link

    copy_metadata = {
        "name": doc_name,
        "parents": [folder_id],
    }
    doc = drive.files().copy(
        fileId=TEMPLATE_DOC_ID,
        body=copy_metadata,
        fields="id, webViewLink",
        supportsAllDrives=True,
    ).execute()
    return doc["id"], doc["webViewLink"]


def _replace_cell(docs, doc_id, label, value, as_link=False):
    """Replace a table cell's value by finding its label in column A.

    Args:
        docs: Google Docs API service
        doc_id: Document ID
        label: Text to match in the first column (e.g. "Brand Requirements")
        value: Text to put in the second column
        as_link: If True, style URLs as clickable links
    """
    if not value:
        return

    doc = docs.documents().get(documentId=doc_id).execute()
    for element in doc["body"]["content"]:
        if "table" not in element:
            continue
        for row in element["table"]["tableRows"]:
            cells = row["tableCells"]
            if len(cells) < 2:
                continue
            first_cell_text = ""
            for content in cells[0]["content"]:
                if "paragraph" in content:
                    for el in content["paragraph"]["elements"]:
                        if "textRun" in el:
                            first_cell_text += el["textRun"]["content"]
            if label not in first_cell_text:
                continue

            cell = cells[1]
            cell_start = cell["startIndex"] + 1
            cell_end = cell["endIndex"] - 1
            reqs = []
            if cell_end > cell_start:
                reqs.append({"deleteContentRange": {"range": {"startIndex": cell_start, "endIndex": cell_end}}})

            if as_link:
                urls = [u.strip() for u in value.split("\n") if u.strip()]
                insert_text = "\n".join(urls)
                reqs.append({"insertText": {"location": {"index": cell_start}, "text": insert_text}})
                offset = cell_start
                for url in urls:
                    reqs.append({"updateTextStyle": {
                        "range": {"startIndex": offset, "endIndex": offset + len(url)},
                        "textStyle": {
                            "link": {"url": url}, "underline": True,
                            "foregroundColor": {"color": {"rgbColor": {"red": 0.067, "green": 0.333, "blue": 0.8}}},
                        },
                        "fields": "link,underline,foregroundColor",
                    }})
                    offset += len(url) + 1
            else:
                reqs.append({"insertText": {"location": {"index": cell_start}, "text": value}})

            docs.documents().batchUpdate(documentId=doc_id, body={"requests": reqs}).execute()
            return


def populate_brief(docs, doc_id, data):
    """Replace template content with brief data.

    data dict keys:
        deliverables, loom, asset_folder_url, broll_folder_url,
        landing_page, brand_requirements, direction_url,
        angle, sub_niche, format, script_hook,
        notes, script_title, hooks (list of str), body, cta
    """
    # Step 1: Read the copied doc to get current indices
    doc = docs.documents().get(documentId=doc_id).execute()
    body = doc["body"]["content"]

    # Find where table ends
    table_end = None
    doc_end = body[-1]["endIndex"]
    for element in body:
        if "table" in element:
            table_end = element["endIndex"]

    if not table_end:
        print("WARNING: Could not find table in doc")
        return

    # Step 2: Delete everything after the table
    requests = []
    if doc_end > table_end + 1:
        requests.append({
            "deleteContentRange": {
                "range": {
                    "startIndex": table_end,
                    "endIndex": doc_end - 1,
                }
            }
        })

    if requests:
        docs.documents().batchUpdate(
            documentId=doc_id, body={"requests": requests}
        ).execute()

    # Step 3: Replace table cell values via replaceAllText
    table_replacements = {
        "4 Edited Hooks - on top of 1 body and cta": data.get("deliverables", "4 Edited Hooks\nOn top of 1 body and CTA"),
        "https://www.loom.com/share/3bf16126479846fdbcca9004d5ecdb7f": data.get("loom", ""),
        "Try have the captions use the colours of their logo": data.get("brand_requirements", ""),
        "https://f.io/JsAV_w5p": "",
        "https://f.io/uO338-77": "",
        "Alan messes up at times, has breaks between lines - minor recording issues": data.get("notes", ""),
        "PLEASE MAKE SURE YOU CHOP THIS TOGETHER SO IT FLOWS WELL.": "",
        "All 3 scripts are recorded in the same video - please make sure you separate them before proceeding with the edits.": "",
    }

    replace_requests = []
    for old, new in table_replacements.items():
        replace_requests.append({
            "replaceAllText": {
                "containsText": {"text": old, "matchCase": False},
                "replaceText": new,
            }
        })

    if replace_requests:
        docs.documents().batchUpdate(
            documentId=doc_id, body={"requests": replace_requests}
        ).execute()

    # Step 4: Insert script content after the table (clean format matching example)
    doc = docs.documents().get(documentId=doc_id).execute()
    body = doc["body"]["content"]
    insert_idx = None
    for element in body:
        if "table" in element:
            insert_idx = element["endIndex"]

    if not insert_idx:
        return

    lines = []
    lines.append("")

    if data.get("script_title"):
        lines.append(data["script_title"])

    if data.get("hooks"):
        lines.append("HOOKS:")
        lines.append("")
        for i, hook in enumerate(data["hooks"], 1):
            lines.append(f"HOOK {i}:")
            lines.append(hook)
            lines.append("")

    if data.get("body"):
        lines.append("BODY:")
        lines.append("")
        lines.append(data["body"])
        lines.append("")

    if data.get("cta"):
        lines.append("CTA:")
        lines.append("")
        lines.append(data["cta"])

    content_text = "\n".join(lines)

    insert_requests = [
        {"insertText": {"location": {"index": insert_idx}, "text": content_text}}
    ]

    content_end = insert_idx + len(content_text)
    insert_requests.append({
        "updateTextStyle": {
            "range": {"startIndex": insert_idx, "endIndex": content_end},
            "textStyle": {"underline": False, "bold": False},
            "fields": "underline,bold",
        }
    })

    if data.get("script_title"):
        title_start = insert_idx + 1
        title_end = title_start + len(data["script_title"]) + 1
        insert_requests.append({
            "updateParagraphStyle": {
                "range": {"startIndex": title_start, "endIndex": title_end},
                "paragraphStyle": {"namedStyleType": "HEADING_3"},
                "fields": "namedStyleType",
            }
        })
        insert_requests.append({
            "updateTextStyle": {
                "range": {"startIndex": title_start, "endIndex": title_end},
                "textStyle": {"bold": True},
                "fields": "bold",
            }
        })

    docs.documents().batchUpdate(
        documentId=doc_id, body={"requests": insert_requests}
    ).execute()

    # Step 5: Fill link cells and data cells
    _replace_cell(docs, doc_id, "Asset Folder", data.get("asset_folder_url", ""), as_link=True)
    _replace_cell(docs, doc_id, "B-Roll", data.get("broll_folder_url", ""), as_link=True)
    _replace_cell(docs, doc_id, "Landing Page", data.get("landing_page", ""), as_link=True)
    _replace_cell(docs, doc_id, "Direction", data.get("direction_url", ""), as_link=True)

    # Build Data cell content: Angle, Sub-Niche, Format, Script Hook
    data_parts = []
    if data.get("angle"):
        data_parts.append(f"Angle: {data['angle']}")
    if data.get("sub_niche"):
        data_parts.append(f"Sub-Niche: {data['sub_niche']}")
    if data.get("format"):
        data_parts.append(f"Format: {data['format']}")
    if data.get("script_hook"):
        data_parts.append(f"Script Hook: {data['script_hook']}")
    if data_parts:
        _replace_cell(docs, doc_id, "Data", "\n".join(data_parts))
        # If template doesn't have a Data row, put it in Notes as fallback
        if not data.get("notes"):
            pass  # Data row handled above


def create_batch(client, briefs):
    """Create multiple briefs, each in its own folder under Creatives.

    Args:
        client: Client name
        briefs: List of dicts with 'folder_name', 'angle', and 'data' keys

    Returns:
        List of (doc_id, doc_url) tuples
    """
    if client not in CLIENTS:
        raise ValueError(f"Unknown client: {client}. Available: {list(CLIENTS.keys())}")

    drive = get_drive_service()
    docs = get_docs_service()

    client_folder_id = CLIENTS[client]
    creatives_folder_id = get_or_create_folder(drive, "Creatives", client_folder_id)

    # Find ASSETS folder for B-Roll link
    assets_folder_id = find_assets_folder(drive, client_folder_id)
    broll_url = folder_url(assets_folder_id) if assets_folder_id else ""
    if assets_folder_id:
        print(f"B-Roll linked to ASSETS folder: {broll_url}")
    else:
        print("WARNING: No ASSETS folder found in client directory")

    results = []
    for brief in briefs:
        folder_name = brief["folder_name"]
        angle = brief["angle"]
        data = brief["data"]

        # Each brief gets its own folder
        brief_folder_id = get_or_create_folder(drive, folder_name, creatives_folder_id)

        # Set links
        data["asset_folder_url"] = folder_url(brief_folder_id)
        data["broll_folder_url"] = broll_url

        # Create brief doc
        doc_name = f"VE Brief {client} {angle}"
        doc_id, doc_url = create_brief_doc(drive, brief_folder_id, doc_name)
        populate_brief(docs, doc_id, data)

        print(f"Created: {doc_name}")
        print(f"Folder: {folder_name}")
        print(f"URL: {doc_url}")
        print()

        results.append((doc_id, doc_url))

    return results


if __name__ == "__main__":
    CLIENT = "Attic Construction"

    briefs = [
        {
            "folder_name": "Attic AI Ambassador - Ad 1 - Before You Buy Solar",
            "angle": "Before You Buy Solar",
            "data": {
                "deliverables": "4 Edited Hooks\nOn top of 1 body and CTA",
                "loom": "https://www.loom.com/share/3bf16126479846fdbcca9004d5ecdb7f",
                "notes": (
                    "All 4 hooks should use the same body and CTA.\n"
                    "Please separate each hook version before proceeding with the edits.\n\n"
                    "Use attic / insulation / energy bill B-roll throughout.\n"
                    "Prioritize visuals that make the cost comparison feel obvious: solar panels, "
                    "high utility bills, attic inspection, damaged insulation, technician footage, "
                    "and clean insulation install."
                ),
                "script_title": "SCRIPT 1 - BEFORE YOU BUY SOLAR",
                "hooks": [
                    "Before you spend $30,000 to $50,000 on solar, here's the lower-cost upgrade most homeowners skip first.",
                    "If your energy bill is out of control, solar might not be the first thing you should look at.",
                    "Thinking about solar to lower your electric bill? Check your attic first.",
                    "Most homeowners look at solar when their energy bills spike, but the real issue might be sitting right above their ceiling.",
                ],
                "body": (
                    "If your energy bill keeps climbing, it makes sense that solar feels like the obvious next move.\n\n"
                    "But before you commit to a massive solar project, there's one part of the home most people forget to check.\n\n"
                    "Your attic.\n\n"
                    "If your attic insulation is old, damaged, thin, or not performing properly, your home may be losing cooled air every single day.\n\n"
                    "That means your AC has to work harder.\n\n"
                    "Your energy bill stays higher.\n\n"
                    "And you could end up spending tens of thousands on a bigger solution before fixing the part of your home that helps control efficiency in the first place.\n\n"
                    "This is why so many solar and HVAC companies end up talking about insulation after the fact.\n\n"
                    "Because your attic plays a major role in how hard your home has to work to stay comfortable.\n\n"
                    "At Attic Construction, we help homeowners identify whether their attic is contributing to high energy bills, poor comfort, or wasted energy.\n\n"
                    "So before you spend $30,000 to $50,000 on solar, start with the part of the home most homeowners skip.\n\n"
                    "Your attic."
                ),
                "cta": "Click below to take the quick attic check and see if your home may qualify for an insulation upgrade.",
            },
        },
        {
            "folder_name": "Attic AI Ambassador - Ad 2 - The AC Is Working",
            "angle": "The AC Is Working",
            "data": {
                "deliverables": "4 Edited Hooks\nOn top of 1 body and CTA",
                "loom": "https://www.loom.com/share/3bf16126479846fdbcca9004d5ecdb7f",
                "notes": (
                    "All 4 hooks should use the same body and CTA.\n"
                    "Please separate each hook version before proceeding with the edits.\n\n"
                    "Use strong comfort-related B-roll: thermostat, AC unit, hot rooms, homeowner frustration, "
                    "attic heat, bad insulation, technician inspection, clean install.\n\n"
                    "This should feel educational and problem-aware, not overly salesy."
                ),
                "script_title": "SCRIPT 2 - THE AC IS WORKING. YOUR ATTIC ISN'T.",
                "hooks": [
                    "If your AC runs all day and your house still feels hot, here's the hidden reason most homeowners never think to check.",
                    "Before you replace your AC, there's one place in your home you should inspect first.",
                    "Your AC might not be the problem. Your attic might be making it impossible for your home to stay cool.",
                    "If one room is always hot no matter how low you set the thermostat, your attic could be the reason.",
                ],
                "body": (
                    "A lot of homeowners blame their AC when the house won't stay cool.\n\n"
                    "And it makes sense.\n\n"
                    "The AC is running all day.\n\n"
                    "The thermostat is set low.\n\n"
                    "But the house still feels hot, uncomfortable, or uneven from room to room.\n\n"
                    "So most people call an HVAC company.\n\n"
                    "They get a tune-up.\n\n"
                    "They replace parts.\n\n"
                    "Some even consider replacing the entire system.\n\n"
                    "But if your attic insulation is old, damaged, or underperforming, your AC may not be the real issue.\n\n"
                    "Your attic could be allowing heat to push into the home, forcing your AC to work harder just to keep up.\n\n"
                    "That means more wear on your system, higher energy bills, and a home that still does not feel the way it should.\n\n"
                    "At Attic Construction, we inspect what's happening above your ceiling to see whether your insulation is contributing to the comfort problem.\n\n"
                    "Because sometimes the AC is working.\n\n"
                    "The attic just isn't helping."
                ),
                "cta": "Click below to take the quick attic check and see if your attic could be driving up your energy bill.",
            },
        },
        {
            "folder_name": "Attic AI Ambassador - Ad 3 - Pest Control Won't Fix This",
            "angle": "Pest Control Won't Fix This",
            "data": {
                "deliverables": "4 Edited Hooks\nOn top of 1 body and CTA",
                "loom": "https://www.loom.com/share/3bf16126479846fdbcca9004d5ecdb7f",
                "notes": (
                    "All 4 hooks should use the same body and CTA.\n"
                    "Please separate each hook version before proceeding with the edits.\n\n"
                    "This ad should feel slightly more intense and emotionally urgent.\n"
                    "Use B-roll of dirty insulation, attic damage, rodent signs, protective gear, "
                    "removal, cleanup, and clean insulation replacement.\n\n"
                    "Avoid making it sound like Attic replaces pest control. The frame is: pest control "
                    "handles pests, Attic helps fix the attic damage left behind."
                ),
                "script_title": "SCRIPT 3 - PEST CONTROL WON'T FIX THIS",
                "hooks": [
                    "If you've had rats in your attic, here's why trapping them is not the same as actually fixing the problem.",
                    "Your pest control company may catch the rats, but who fixes what they left behind?",
                    "If rodents have been in your attic, the problem may not be over when the traps are empty.",
                    "Pest control can help stop the pests. But it usually does not fix the damaged insulation sitting above your ceiling.",
                ],
                "body": (
                    "If you've had rats or rodents in your attic, pest control is usually the first call.\n\n"
                    "And that makes sense.\n\n"
                    "They can set traps, help control the pest issue, and reduce activity in the home.\n\n"
                    "But here's what most homeowners miss.\n\n"
                    "Catching the rats is not the same thing as fixing the attic.\n\n"
                    "If rodents have been living in your attic, they may have damaged the insulation, left contamination behind, or created conditions that still need to be cleaned up and replaced.\n\n"
                    "That damaged insulation does not magically fix itself once the traps are empty.\n\n"
                    "And if the attic is left untouched, you may still be living under the mess they left behind.\n\n"
                    "At Attic Construction, we do not replace your pest control company.\n\n"
                    "We help fix the attic damage pest control usually does not handle.\n\n"
                    "That means inspecting the insulation, removing damaged material when needed, and helping restore the attic so your home is cleaner, safer, and better protected.\n\n"
                    "So if you've had rodents in your attic, do not stop at the traps.\n\n"
                    "Make sure the attic itself gets checked."
                ),
                "cta": "Click below to take the quick attic check and see if your home may need insulation removal or replacement.",
            },
        },
        {
            "folder_name": "Attic AI Ambassador - Ad 4 - Wise Homeowner Upgrade",
            "angle": "Wise Homeowner Upgrade",
            "data": {
                "deliverables": "4 Edited Hooks\nOn top of 1 body and CTA",
                "loom": "https://www.loom.com/share/3bf16126479846fdbcca9004d5ecdb7f",
                "notes": (
                    "All 4 hooks should use the same body and CTA.\n"
                    "Please separate each hook version before proceeding with the edits.\n\n"
                    "This should feel like a smart homeowner identity ad.\n"
                    "Not fear-based. More \"you know better now.\"\n\n"
                    "Use B-roll of cosmetic upgrades, nice homes, high bills, thermostat, attic inspection, "
                    "insulation install, and comfortable family/homeowner moments."
                ),
                "script_title": "SCRIPT 4 - THE WISE HOMEOWNER UPGRADE",
                "hooks": [
                    "First-time homeowners upgrade what people can see. Smart homeowners upgrade what actually makes the home perform better.",
                    "When you first buy a house, you care about how it looks. After a few years, you care about what it costs to run.",
                    "The smartest upgrade in your home might be the one your guests never see.",
                    "If you've owned your home for more than 15 years, your attic may be costing you more than you think.",
                ],
                "body": (
                    "When people first buy a home, they usually focus on the things everyone can see.\n\n"
                    "Paint.\n\n"
                    "Furniture.\n\n"
                    "Accent walls.\n\n"
                    "New TVs.\n\n"
                    "The fun stuff.\n\n"
                    "But after you've lived in a home for a while, you start paying attention to the things that actually affect your daily life.\n\n"
                    "The energy bills.\n\n"
                    "The hot rooms.\n\n"
                    "The allergies.\n\n"
                    "The comfort issues.\n\n"
                    "The monthly costs that never seem to go down.\n\n"
                    "And one of the most overlooked parts of the home is the attic.\n\n"
                    "If your insulation is old, damaged, or underperforming, your home may be harder to cool, more expensive to run, and less comfortable than it should be.\n\n"
                    "That's why experienced homeowners eventually stop only upgrading what looks good and start upgrading what makes the home perform better.\n\n"
                    "At Attic Construction, we help homeowners inspect their attic, identify insulation issues, and understand whether their home is due for an upgrade.\n\n"
                    "Because the best home improvement is not always the one people see.\n\n"
                    "Sometimes it is the one that saves you money every month."
                ),
                "cta": "Click below to take the quick attic check and see if your home may qualify for an insulation upgrade.",
            },
        },
    ]

    results = create_batch(CLIENT, briefs)
    print(f"Done! Created {len(results)} briefs.")
