"""
Turns a free-form field report (any mix of English/Swahili/Sheng) into
structured data, and describes site photos.
"""
from datetime import date

from .llm import get_llm, image_block, to_json

ISSUE_CATEGORIES = ["delay", "safety", "equipment", "material_shortage", "quality", "weather", "labour", "other"]

EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "site_name": {
            "type": ["string", "null"],
            "description": "Which site the report is about, copied from the known sites list if it matches, else as said. Null if not mentioned.",
        },
        "report_date": {
            "type": ["string", "null"],
            "description": "YYYY-MM-DD if the worker refers to a different day (e.g. 'jana' = yesterday). Null means today.",
        },
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string", "description": "Short English description of the work"},
                    "stage": {"type": ["string", "null"], "description": "Matching stage name from the known stages list, or null"},
                    "status": {"type": "string", "enum": ["done", "in_progress", "blocked"]},
                    "stage_percent_complete": {
                        "type": ["integer", "null"],
                        "description": "Only if the worker states how far the stage is overall (0-100)",
                    },
                },
                "required": ["description", "status"],
            },
        },
        "materials": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Material name, using the known materials list name if it matches"},
                    "quantity": {"type": "number"},
                    "unit": {"type": "string"},
                    "kind": {"type": "string", "enum": ["used", "received"], "description": "used on site, or delivered to site"},
                },
                "required": ["name", "quantity", "kind"],
            },
        },
        "attendance": {
            "type": ["object", "null"],
            "properties": {
                "workers_present": {"type": ["integer", "null"]},
                "workers_absent": {"type": ["integer", "null"]},
                "notes": {"type": "string"},
            },
        },
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "enum": ISSUE_CATEGORIES},
                    "severity": {"type": "string", "enum": ["low", "medium", "high"]},
                    "description": {"type": "string", "description": "English description"},
                },
                "required": ["category", "severity", "description"],
            },
        },
        "summary": {"type": "string", "description": "One-sentence English summary of the report"},
        "confidence": {
            "type": "number",
            "description": "0-1: how confident you are the extraction is complete and correct. Lower it for unclear audio, vague quantities or ambiguous site.",
        },
        "reply_to_worker": {
            "type": "string",
            "description": "Short, friendly confirmation to send back, in the same language the worker used, listing what was recorded. Ask about anything important that is missing or unclear.",
        },
    },
    "required": ["tasks", "materials", "issues", "summary", "confidence", "reply_to_worker"],
}

EXTRACTION_SYSTEM = """You extract structured data from daily construction site reports sent over WhatsApp in Kenya.
Reports may mix English, Swahili and Sheng. Common terms: simiti = cement, mchanga = sand, kokoto/ballast = aggregate,
mawe = stones/blocks, nondo = rebar/steel bars, msingi = foundation, fundi = skilled worker, kibarua/vibarua = casual labourer(s),
mjengo = construction work, jana = yesterday, leo = today, imeharibika = broke down, hakuna = there is none.

Rules:
- Record only what the report says. Never invent quantities, tasks or issues.
- Use names from the known sites/materials/stages lists when they clearly match.
- Anything that stopped or slowed work (breakdown, shortage, rain, absent workers, accident, theft) is an issue.
  Injuries, missing protective gear, unsafe scaffolding or excavation are safety issues and usually high severity.
- A photo description may be included; use it as evidence, and raise a safety issue if it shows missing PPE or hazards.
- If something important is unclear (which site, a quantity without a unit), lower confidence and ask about it in reply_to_worker."""


def build_context(*, today: date, sites, materials, stages) -> str:
    return to_json(
        {
            "today": today.isoformat(),
            "known_sites": sites,
            "known_materials": materials,
            "known_stages_for_this_site": stages,
        }
    )


def extract_report(*, text: str, context: str) -> dict:
    content = f"Context:\n{context}\n\nReport from the site:\n\"\"\"\n{text}\n\"\"\""
    return get_llm().structured(
        system=EXTRACTION_SYSTEM, content=content, tool_name="site_report", schema=EXTRACTION_SCHEMA
    )


PHOTO_SYSTEM = """You review photos sent from Kenyan construction sites. Describe in 2-4 plain English sentences
what work is visible (stage, materials, equipment, number of people). Then note any safety concerns you can actually see:
workers without helmets, reflective vests or boots, unsafe scaffolding, open trenches without support, poor material storage.
Do not guess about things that are not visible."""


def describe_photo(image_bytes: bytes, media_type: str, caption: str = "") -> str:
    content = [image_block(image_bytes, media_type)]
    content.append({"type": "text", "text": f"Caption from the worker: {caption}" if caption else "No caption."})
    return get_llm().text(system=PHOTO_SYSTEM, content=content, max_tokens=400)
