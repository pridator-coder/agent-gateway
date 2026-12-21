"""Copy the tool catalog (app/tool_catalog.py) into the tools table.

Run from the backend folder:  python -m scripts.seed_tools

Safe to run any number of times: new tools are added, existing ones
get their description, schema and risk level refreshed. A tool's
enabled flag is left alone, so switching one off survives a re-seed.
"""
from app.database import SessionLocal
from app.models import Tool
from app.tool_catalog import TOOL_CATALOG


def main() -> None:
    added, updated = 0, 0
    with SessionLocal() as db:
        for entry in TOOL_CATALOG:
            tool = db.query(Tool).filter(Tool.name == entry["name"]).one_or_none()
            if tool is None:
                db.add(Tool(**entry))
                added += 1
            else:
                tool.description = entry["description"]
                tool.args_schema = entry["args_schema"]
                tool.risk_level = entry["risk_level"]
                updated += 1
        db.commit()
    print(f"Tools added: {added}, updated: {updated}")


if __name__ == "__main__":
    main()