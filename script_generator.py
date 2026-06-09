"""
Script Generator - Turn newsletter concepts into full ad scripts
================================================================
Takes brief concepts from the newsletter pipeline + client profile context,
sends them through Claude to generate production-ready scripts with hooks,
body, and CTA.

Two prompt modes:
  - Founder: founder-led, direct-to-camera
  - UGC Ambassador: spokesperson/testimonial style
"""

import json
import os
from pathlib import Path
from dotenv import load_dotenv
from anthropic import Anthropic

SCRIPT_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
NEWSLETTER_DIR = SCRIPT_DIR / ".." / "newsletter-package-ryan"

# Load API key from newsletter package .env
load_dotenv(NEWSLETTER_DIR / ".env")

client = Anthropic()


def load_client_profile(client_id):
    """Load client profile from client_profiles.json."""
    profiles_path = SCRIPT_DIR / "client_profiles.json"
    with open(profiles_path, "r") as f:
        profiles = json.load(f)
    if client_id not in profiles:
        raise ValueError(f"No profile for '{client_id}'. Available: {list(profiles.keys())}")
    return profiles[client_id]


def _build_context_section(profile):
    """Build sales transcript and angles context if available."""
    sections = []

    transcripts = profile.get("sales_transcripts", [])
    if transcripts:
        sections.append(f"SALES TRANSCRIPT INSIGHTS:")
        sections.append(f"The following are excerpts from real sales conversations with {profile['client_name']}'s customers.")
        sections.append("Use these to mine angles, objections, language patterns, and emotional triggers:\n")
        for t in transcripts:
            sections.append(f"--- {t['title']} ---")
            sections.append(t["text"])
            sections.append("")

    angles = profile.get("angles", [])
    if angles:
        sections.append("ADDITIONAL ANGLES FROM THE TEAM:")
        for a in angles:
            line = f"- {a['angle']}"
            if a.get("source"):
                line += f" (Source: {a['source']})"
            if a.get("notes"):
                line += f" -- {a['notes']}"
            sections.append(line)
        sections.append("")

    # Brand guardrails
    guardrails = []
    if profile.get("prohibited_words"):
        guardrails.append(f"- Never use these words/phrases: {profile['prohibited_words']}")
    if profile.get("brand_dos"):
        guardrails.append(f"- Always: {profile['brand_dos']}")
    if profile.get("brand_donts"):
        guardrails.append(f"- Never: {profile['brand_donts']}")
    if profile.get("competitor_differentiation"):
        guardrails.append(f"- Key differentiator: {profile['competitor_differentiation']}")
    if guardrails:
        sections.append("BRAND GUARDRAILS:")
        sections.extend(guardrails)
        sections.append("")

    return "\n".join(sections)


def _build_script_prompt(profile, concepts):
    """Build the script writing prompt using client context and concepts."""
    num_scripts = len(concepts)
    landing_pages = "\n".join(profile.get("landing_pages", [profile.get("landing_page", "")]))
    context_section = _build_context_section(profile)

    # Build angles + audiences block
    angles_block = ""
    for i, concept in enumerate(concepts, 1):
        angles_block += f"""Script {i}:
Angle: {concept.get('angle', '')}
Audience: {concept.get('sub_niche', '')}
Format: {concept.get('format', '')}
Messaging: {concept.get('messaging', '')}
Hook Ideas: {', '.join(concept.get('hook_ideas', []))}

"""

    # Build source material from client profile
    source_material = f"""CLIENT: {profile.get('client_name', '')}
Business Type: {profile.get('business_type', '')}
Target Audience: {profile.get('target_audience', '')}
Primary Offer: {profile.get('primary_offer', '')}
Landing Page: {landing_pages}
Core Promise: {profile.get('core_promise', '')}
Key Pain Points: {', '.join(profile.get('key_pain_points', []))}
Proof Points: {', '.join(profile.get('proof_points', []))}
CTA: {profile.get('cta', '')}

{context_section}"""

    prompt = f"""You are an expert direct response copywriter and creative strategist who writes paid social ad scripts from customer insights, sales calls, transcripts, and raw angle notes.

I'm going to give you:
1. Source material, such as a transcript, call notes, or angle brainstorm
2. The number of ad scripts I need
3. The angle and audience for each script

Your job is to turn the source material into clean, video-ready ad scripts.

Each script must include:
- 4 edited hook options
- 1 shared body that works with all 4 hooks
- 1 CTA

Only output the script sections.
Do not include strategy explanation.
Do not include deliverables.
Do not include asset folders.
Do not include Loom links.
Do not include editing instructions unless I specifically ask.
Do not summarize the transcript.
Do not over-explain.
Do not use em dashes anywhere.

Each script should be built around:

Angle + Audience

Prioritize:
- Clear buyer pain
- Specific customer psychology
- Strong emotional trigger
- Clear problem mechanism
- A natural reason to click
- Language pulled from the source material when possible

Use this exact output format:

# SCRIPT [Number] - [SCRIPT NAME IN CAPS]

### HOOKS

**HOOK 1:**
[Hook variation 1]

**HOOK 2:**
[Hook variation 2]

**HOOK 3:**
[Hook variation 3]

**HOOK 4:**
[Hook variation 4]

---

### BODY

[Write one shared body script that works after any of the four hooks.

The body should:
- Expand the core problem
- Make the viewer feel understood
- Explain the hidden mechanism behind the problem
- Position the client as the logical solution
- Stay conversational and easy to edit
- Use short lines for video pacing
- Avoid sounding like a corporate explainer
- Avoid repeating the hook too heavily]

---

### CTA

[Write one clear CTA tied to the offer, quiz, booking page, consultation, or next step. IMPORTANT: These are Meta/Facebook ads. Never reference a website URL in the CTA. Instead of "go to example.com", say "click below" or "hit the link below" or "tap the button below". The viewer clicks a button on the ad, not a URL.]

---

Now create {num_scripts} scripts using the source material below.

Important constraints:
- Each script should be based on one distinct Angle + Audience.
- Each script should include 4 edited hooks, 1 shared body, and 1 CTA.
- Hooks should be punchy, scroll-stopping, and easy to use as separate edited versions.
- The body should be video-friendly, with short lines and natural pacing.
- Write in direct-response style, but keep it believable and not overhyped.
- Use customer language from the source material whenever possible.
- Use specific numbers, locations, objections, and pain points from the source material when available.
- Keep the output clean and paste-ready.
- Only output the scripts.
- NEVER reference a website URL in the CTA or body. These are Meta ads. Say "click below", "hit the link below", or "tap the button below" instead of mentioning any URL.

WRITING RULES (follow strictly):

HARD BANNED PHRASES - never use any of these:
- "It is important to note that"
- "But here's the catch"
- "This underscores the importance of"
- "It cannot be denied that"
- "In today's fast-paced world" / "In this ever-evolving landscape" / "In the digital age"
- "In conclusion" / "To summarize" / "Finally"
- "Let's delve into" / "delve deeper" / "At its core"
- "Game-changer" / "uncharted waters" / "embark on a journey"
- "treasure trove" / "digital realm" / "dynamic world of"
- No "X isn't the problem, Y is" constructions
- No "they don't just X, they Y" constructions
- No "the transformation isn't X, it's Y" constructions
- No "rule of three" lists inside a sentence (e.g. "more features, more ads, or more discounts")
- No "And the X?" as a dramatic emphasis device

RESTRICTED WORDS - max 2 per script:
- leverage, optimize, enhance, utilize, synergy, pivotal, crucial, groundbreaking, cutting-edge
- comprehensive, robust, streamlined, innovative, dynamic, holistic

WRITING STYLE:
- Mix sentence lengths. At least 20-30% of sentences should be under 10 words.
- Use contractions naturally (you're, don't, can't, isn't)
- Use occasional sentence fragments for emphasis
- Write like you're explaining to someone over coffee, not presenting on stage
- Use specific numbers instead of "many" or "several"
- Be direct and opinionated, not wishy-washy
- Vary paragraph lengths (some 1 line, others 3-4 lines)
- Use natural transitions, not formulaic words like "Moreover" or "Furthermore"
- Replace vague claims with specific mechanisms or processes
- If a line could be written about any topic by any AI, rewrite it to be specific to this client and audience

EMERGENCY REPLACEMENTS:
- Instead of "Moreover/Furthermore" use "Plus," "And," or just start with the point
- Instead of "It's crucial to" use "You need to" or "Make sure you"
- Instead of "Leverage this" use "Use this" or "Try this"
- Instead of "In today's landscape" use "Right now" or drop it entirely
- Instead of "Optimize your strategy" use "Fix your approach" or "Improve your results"

Angles + Audiences:
{angles_block}

Source material:
{source_material}"""

    return prompt


def generate_scripts(client_id, concepts, format_type=None):
    """Generate full ad scripts from newsletter concepts.

    Args:
        client_id: Client slug (e.g. 'attic')
        concepts: List of concept dicts from briefs_{client}.json
        format_type: Ignored (kept for backwards compat). Single prompt for all formats.

    Returns:
        List of parsed script dicts with keys:
            script_title, hooks (list), body, cta
    """
    profile = load_client_profile(client_id)
    prompt = _build_script_prompt(profile, concepts)

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8000,
        messages=[{"role": "user", "content": prompt}],
    )

    raw_text = response.content[0].text

    # Parse the response into individual scripts
    scripts = _parse_scripts(raw_text, len(concepts))

    # Attach concept metadata to each script
    for i, script in enumerate(scripts):
        if i < len(concepts):
            script["concept"] = concepts[i]

    return scripts, raw_text


def _clean_markdown(text):
    """Strip markdown formatting from text."""
    import re
    text = re.sub(r'\*\*', '', text)  # bold
    text = re.sub(r'^\s*#{1,6}\s*', '', text, flags=re.MULTILINE)  # headings
    text = re.sub(r'^\s*---+\s*$', '', text, flags=re.MULTILINE)  # horizontal rules
    text = re.sub(r'^\s*\*\s+', '', text, flags=re.MULTILINE)  # bullet points
    text = re.sub(r'\n{3,}', '\n\n', text)  # collapse excess newlines
    return text.strip()


def _parse_scripts(text, expected_count):
    """Parse Claude's output into structured script dicts."""
    import re

    scripts = []

    # Split by SCRIPT markers (# SCRIPT 1 - TITLE)
    concept_splits = re.split(r'(?=^#\s*SCRIPT\s+\d)', text, flags=re.MULTILINE | re.IGNORECASE)
    if len(concept_splits) <= 1:
        concept_splits = re.split(r'(?=SCRIPT\s+\d\s*[-:])', text, flags=re.IGNORECASE)
    if len(concept_splits) <= 1:
        # Try CONCEPT markers as fallback
        concept_splits = re.split(r'(?=^#\s*CONCEPT\s+\d)', text, flags=re.MULTILINE | re.IGNORECASE)
    if len(concept_splits) <= 1:
        concept_splits = [text]

    concept_splits = [s.strip() for s in concept_splits if s.strip() and len(s.strip()) > 50]

    for section in concept_splits:
        script = {
            "script_title": "",
            "hooks": [],
            "body": "",
            "cta": "",
            "production_notes": "",
        }

        # Extract script title - matches "# SCRIPT 1 - TITLE" or "SCRIPT TITLE: ..."
        title_match = re.search(r'SCRIPT\s+\d+\s*[-:]\s*(.+?)(?:\n|$)', section, re.IGNORECASE)
        if not title_match:
            title_match = re.search(r'SCRIPT\s+TITLE[:\s]*\n?\s*[*"]*([^"\n*]+)', section, re.IGNORECASE)
        if title_match:
            script["script_title"] = title_match.group(1).strip().strip('*"#: ')

        # Extract hooks - match **HOOK N:** or HOOK N: followed by text
        hook_pattern = r'\*?\*?HOOK\s*(\d)\s*:\*?\*?\s*\n(.*?)(?=\*?\*?HOOK\s*\d|#{1,3}\s*BODY|###\s|---|\Z)'
        hook_matches = re.findall(hook_pattern, section, re.IGNORECASE | re.DOTALL)
        for _, hook_text in hook_matches:
            clean = _clean_markdown(hook_text).strip('" \n')
            if clean and len(clean) > 10:
                script["hooks"].append(clean)

        # Extract body - everything between BODY/FULL BODY and CTA LINE/CTA/PRODUCTION
        body_match = re.search(
            r'(?:FULL\s+)?BODY\s*(?:SCRIPT)?[:\s]*\n(.*?)(?=\n\s*(?:CTA\s*(?:LINE)?|#{1,3}\s*CTA|PRODUCTION\s*NOTES))',
            section, re.IGNORECASE | re.DOTALL
        )
        if body_match:
            body = body_match.group(1)
            # Clean markdown section markers like [HOOK], [PROBLEM SECTION], etc.
            body = re.sub(r'\[([A-Z][A-Z /]+)\]', '', body)
            body = _clean_markdown(body)
            # Remove leading hook repeat (body often starts with hook text repeated)
            script["body"] = body.strip('" \n')

        # Extract CTA - look for ### CTA or CTA: or CTA LINE
        cta_match = re.search(
            r'(?:#{1,3}\s*)?CTA(?:\s+LINE)?[:\s]*\n+(.+?)(?:\n\s*(?:---|#\s*SCRIPT|$))',
            section, re.IGNORECASE | re.DOTALL
        )
        if cta_match:
            cta = _clean_markdown(cta_match.group(1)).strip('" ')
            if len(cta) > 10:
                script["cta"] = cta

        # Extract production notes
        prod_match = re.search(r'(PRODUCTION\s*NOTES.*)', section, re.IGNORECASE | re.DOTALL)
        if prod_match:
            script["production_notes"] = _clean_markdown(prod_match.group(1))

        # Deduplicate hooks
        seen = set()
        unique_hooks = []
        for h in script["hooks"]:
            if h not in seen:
                seen.add(h)
                unique_hooks.append(h)
        script["hooks"] = unique_hooks[:4]  # Keep max 4

        # Clean body preamble
        if script["body"]:
            body = script["body"]
            # Remove design notes like "*(Designed to flow...)*"
            body = re.sub(r'\*?\(Designed to flow[^)]*\)\*?\s*', '', body)
            # Remove [SECTION MARKERS]
            body = re.sub(r'\[([A-Z][A-Z\s/]+(?:—[^]]*)?)\]\s*', '', body)
            # Remove repeated hook at start of body
            if script["hooks"] and body.strip().startswith('"'):
                first_quote = re.match(r'"([^"]+)"\s*\n?', body)
                if first_quote and first_quote.group(1) in script["hooks"]:
                    body = body[first_quote.end():]
            # Clean up quoted lines - remove surrounding quotes
            body = re.sub(r'^"(.+)"$', r'\1', body, flags=re.MULTILINE)
            script["body"] = body.strip()

        # Only add if we got meaningful content
        if script["hooks"] or script["body"]:
            scripts.append(script)

    return scripts


if __name__ == "__main__":
    # Test with one Attic Construction concept
    test_concepts = [{
        "concept_name": "What's Living in Your Attic",
        "angle": "Fear/disgust - unknown pests and damage hiding above your ceiling",
        "sub_niche": "San Diego homeowners (existing homes 10+ years old)",
        "format": "AI Ambassador Tells Story",
        "messaging": "Pain",
        "hook_ideas": [
            "Most homeowners have no idea what's actually living in their attic right now."
        ],
        "strategic_suggestion": "Tests whether an AI ambassador delivery of the same pain/problem angle from the winning ad can scale reach while maintaining CPL.",
    }]

    print("Generating script for Attic Construction...")
    scripts, raw = generate_scripts("attic", test_concepts, format_type="ugc")

    print(f"\nGenerated {len(scripts)} script(s)")
    for s in scripts:
        print(f"\nTitle: {s['script_title']}")
        print(f"Hooks: {len(s['hooks'])}")
        print(f"Body length: {len(s['body'])} chars")
        print(f"CTA: {s['cta'][:80]}...")
