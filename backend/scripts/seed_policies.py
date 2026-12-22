"""Copy the plan's policies (app/policy_catalog.py) into the policies table.

Run from the backend folder:  python -m scripts.seed_policies

Matched by name. A policy that doesn't exist yet is added, switched on.
One that exists gets its definition reset to the catalog's, so this also
undoes experiments made in the form. Enabled flags are left alone, so a
policy you switched off stays off; the script lists any that are.
"""
from app.database import SessionLocal
from app.models import Policy
from app.policy_catalog import POLICY_CATALOG


def main() -> None:
    added, updated = 0, 0
    with SessionLocal() as db:
        for entry in POLICY_CATALOG:
            policy = db.query(Policy).filter(Policy.name == entry["name"]).first()
            if policy is None:
                db.add(Policy(**entry, enabled=True))
                added += 1
            else:
                for field, value in entry.items():
                    setattr(policy, field, value)
                updated += 1
        db.commit()

        print(f"Policies added: {added}, updated: {updated}")
        catalog_names = {entry["name"] for entry in POLICY_CATALOG}
        for policy in db.query(Policy).order_by(Policy.priority).all():
            notes = []
            if not policy.enabled:
                notes.append("disabled")
            if policy.name not in catalog_names:
                notes.append("not in the catalog")
            if notes:
                print(f"  note: '{policy.name}' (priority {policy.priority}) is {' and '.join(notes)}")


if __name__ == "__main__":
    main()