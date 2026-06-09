"""
Creative Briefs Pipeline
=========================
Full flow: newsletter concepts -> ad scripts -> Google Docs -> ClickUp tasks

Usage:
    python pipeline.py --client attic
    python pipeline.py --client attic --dry-run
    python pipeline.py --client attic --concepts 0,1,2
"""

import json
import sys
import os
from pathlib import Path

SCRIPT_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
NEWSLETTER_DIR = Path(os.path.dirname(os.path.abspath(__file__))) / ".." / "newsletter-package-ryan"

sys.path.insert(0, str(SCRIPT_DIR))

from script_generator import generate_scripts, load_client_profile
from create_brief import (
    get_or_create_folder, create_brief_doc, populate_brief,
    get_drive_service, get_docs_service, CLIENTS,
    find_assets_folder, folder_url,
)


def load_concepts(client_id):
    """Load newsletter concepts from briefs_{client_id}.json."""
    briefs_path = NEWSLETTER_DIR / "data" / f"briefs_{client_id}.json"
    if not briefs_path.exists():
        raise FileNotFoundError(f"No briefs file: {briefs_path}")
    with open(briefs_path, "r") as f:
        return json.load(f)


def load_clickup_config():
    """Load ClickUp token from newsletter package .env."""
    env_path = NEWSLETTER_DIR / ".env"
    if not env_path.exists():
        return None
    token = None
    with open(env_path) as f:
        for line in f:
            if line.strip().startswith("CLICKUP_TOKEN="):
                token = line.strip().split("=", 1)[1].strip()
    return token


def create_clickup_task(token, task_name, description, doc_url, client_id,
                        creative_type="Video", list_id="901613128828"):
    """Create a ClickUp task with brief link."""
    import requests as req

    # Import mappings from newsletter package
    sys.path.insert(0, str(NEWSLETTER_DIR))

    url = f"https://api.clickup.com/api/v2/list/{list_id}/task"
    headers = {
        "Authorization": token,
        "Content-Type": "application/json",
    }

    payload = {
        "name": task_name,
        "description": description,
        "status": "backlog",
        "custom_fields": [],
    }

    # Add brief link
    if doc_url:
        payload["custom_fields"].append({
            "id": "5064918e-ccb4-442f-8d8e-556f4fdeff01",
            "value": doc_url,
        })

    resp = req.post(url, headers=headers, json=payload, timeout=30)
    if resp.status_code not in (200, 201):
        raise Exception(f"ClickUp error ({resp.status_code}): {resp.text}")

    result = resp.json()
    return result.get("id"), f"https://app.clickup.com/t/{result.get('id')}"


def run_pipeline(client_id, concept_indices=None, format_type=None,
                 dry_run=False, skip_clickup=False):
    """Run the full pipeline for a client.

    Args:
        client_id: Client slug (e.g. 'attic')
        concept_indices: List of concept indices to process (None = all)
        format_type: 'founder' or 'ugc' (None = auto from profile)
        dry_run: If True, skip Drive and ClickUp creation
        skip_clickup: If True, skip ClickUp task creation
    """
    # Load client profile and concepts
    profile = load_client_profile(client_id)
    client_name = profile["client_name"]
    concepts = load_concepts(client_id)

    print(f"Client: {client_name}")
    print(f"Total concepts available: {len(concepts)}")

    # Filter concepts if specified
    if concept_indices is not None:
        concepts = [concepts[i] for i in concept_indices if i < len(concepts)]

    print(f"Processing: {len(concepts)} concepts")
    print()

    # Step 1: Generate scripts from concepts
    print("Generating scripts...")
    scripts, raw_output = generate_scripts(client_id, concepts, format_type)
    print(f"Generated {len(scripts)} scripts")

    # Save raw output for reference
    output_dir = SCRIPT_DIR / "output"
    output_dir.mkdir(exist_ok=True)
    raw_path = output_dir / f"scripts_{client_id}_raw.txt"
    with open(raw_path, "w") as f:
        f.write(raw_output)
    print(f"Raw scripts saved: {raw_path}")
    print()

    if dry_run:
        for i, script in enumerate(scripts):
            print(f"--- Script {i+1}: {script['script_title']} ---")
            print(f"Hooks: {len(script['hooks'])}")
            for j, h in enumerate(script['hooks'], 1):
                print(f"  Hook {j}: {h[:80]}...")
            print(f"Body: {len(script['body'])} chars")
            print(f"CTA: {script['cta'][:80]}...")
            print()
        print("Dry run complete. No Drive docs or ClickUp tasks created.")
        return

    # Step 2: Create Drive folders and docs
    drive = get_drive_service()
    docs = get_docs_service()

    # Resolve client Drive folder
    drive_folder_id = profile.get("drive_folder_id")
    if not drive_folder_id:
        # Try to find from CLIENTS dict
        drive_folder_id = CLIENTS.get(client_name)
    if not drive_folder_id:
        print(f"ERROR: No Drive folder ID for {client_name}")
        return

    creatives_folder_id = get_or_create_folder(drive, "Creatives", drive_folder_id)

    # Find assets folder for B-Roll
    assets_folder_id = profile.get("assets_folder_id") or find_assets_folder(drive, drive_folder_id)
    broll_url = folder_url(assets_folder_id) if assets_folder_id else ""

    # Landing pages
    landing_pages = profile.get("landing_pages", [])
    landing_page_str = "\n".join(landing_pages) if landing_pages else ""

    # ClickUp setup
    clickup_token = None
    if not skip_clickup:
        clickup_token = load_clickup_config()
        if not clickup_token:
            print("WARNING: No ClickUp token found, skipping task creation")
            skip_clickup = True

    results = []

    for i, script in enumerate(scripts):
        concept = script.get("concept", concepts[i] if i < len(concepts) else {})
        angle = script["script_title"] or concept.get("concept_name", f"Ad {i+1}")

        # Clean angle for folder/doc naming
        clean_angle = angle.replace("SCRIPT ", "").replace(" - ", " ").strip("# *")
        if not clean_angle:
            clean_angle = concept.get("concept_name", f"Ad {i+1}")

        # Include sprint in folder name
        from datetime import datetime as _dt
        _now = _dt.now()
        _sprint_suffix = "A" if _now.day <= 14 else "B"
        _sprint_label = f"{_now.strftime('%B')} {_sprint_suffix}"
        folder_name = f"{_sprint_label} - {client_name} - {clean_angle}"
        doc_name = f"VE Brief {client_name} {clean_angle}"

        print(f"Creating: {doc_name}")

        # Create folder and doc
        brief_folder_id = get_or_create_folder(drive, folder_name, creatives_folder_id)
        doc_id, doc_url = create_brief_doc(drive, brief_folder_id, doc_name)

        # Build data dict for populate_brief
        brand_parts = []
        if profile.get("primary_color"):
            brand_parts.append(f"Primary: {profile['primary_color']}")
        if profile.get("secondary_color"):
            brand_parts.append(f"Secondary: {profile['secondary_color']}")
        if profile.get("primary_font"):
            brand_parts.append(f"Font: {profile['primary_font']}")
        if profile.get("brand_dos"):
            brand_parts.append(profile["brand_dos"])

        notes_parts = [
            "All 4 hooks should use the same body and CTA.",
            "Please separate each hook version before proceeding with the edits.",
        ]
        if profile.get("broll_notes"):
            notes_parts.append(f"B-roll direction: {profile['broll_notes']}")

        data = {
            "deliverables": "4 Edited Hooks\nOn top of 1 body and CTA",
            "loom": "",
            "broll_folder_url": broll_url,
            "asset_folder_url": folder_url(brief_folder_id),
            "landing_page": landing_page_str,
            "brand_requirements": "\n".join(brand_parts) if brand_parts else "",
            "direction_url": concept.get("reference_ad_link", ""),
            "angle": concept.get("angle", ""),
            "sub_niche": concept.get("sub_niche", ""),
            "format": concept.get("format", ""),
            "script_hook": script["hooks"][0] if script.get("hooks") else "",
            "notes": "\n".join(notes_parts),
            "script_title": script.get("script_title", ""),
            "hooks": script.get("hooks", []),
            "body": script.get("body", ""),
            "cta": script.get("cta", ""),
        }

        populate_brief(docs, doc_id, data)
        print(f"  Doc: {doc_url}")

        # Step 3: Create ClickUp task
        task_url = None
        if not skip_clickup and clickup_token:
            try:
                task_name = f"{client_name} | {concept.get('creative_type', 'Video')} | {concept.get('creative_category', 'New')} | {clean_angle}"
                task_desc = f"Creative Brief Doc: {doc_url}\n\nAngle: {concept.get('angle', '')}\nSub-Niche: {concept.get('sub_niche', '')}\nFormat: {concept.get('format', '')}"
                task_id, task_url = create_clickup_task(
                    clickup_token, task_name, task_desc, doc_url, client_id
                )
                print(f"  ClickUp: {task_url}")
            except Exception as e:
                print(f"  ClickUp ERROR: {e}")

        results.append({
            "angle": clean_angle,
            "doc_url": doc_url,
            "doc_id": doc_id,
            "folder_id": brief_folder_id,
            "task_url": task_url,
        })
        print()

    # Save results
    results_path = output_dir / f"results_{client_id}.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"Done! {len(results)} briefs created.")
    print(f"Results saved: {results_path}")
    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Creative Briefs Pipeline")
    parser.add_argument("--client", required=True, help="Client slug (e.g. attic)")
    parser.add_argument("--concepts", type=str, default=None,
                        help="Comma-separated concept indices (e.g. 0,1,2). Default: all")
    parser.add_argument("--format", choices=["founder", "ugc"], default=None,
                        help="Script format type. Default: auto from profile")
    parser.add_argument("--dry-run", action="store_true",
                        help="Generate scripts but skip Drive/ClickUp")
    parser.add_argument("--skip-clickup", action="store_true",
                        help="Create docs but skip ClickUp tasks")
    args = parser.parse_args()

    indices = None
    if args.concepts:
        indices = [int(x.strip()) for x in args.concepts.split(",")]

    run_pipeline(
        client_id=args.client,
        concept_indices=indices,
        format_type=args.format,
        dry_run=args.dry_run,
        skip_clickup=args.skip_clickup,
    )
