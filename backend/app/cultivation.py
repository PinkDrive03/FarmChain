from sqlalchemy import select
from .database import SCHEMA_TABLES
from .models import CultivationLogVersion


def effective_detail(db, activity):
    requests = SCHEMA_TABLES["log_correction_request"]
    approved = set(
        db.execute(
            select(requests.c.resulting_version_id).where(
                requests.c.log_id == activity.log_id, requests.c.status == "APPROVED"
            )
        ).scalars()
    )
    for version in (
        db.query(CultivationLogVersion)
        .filter_by(log_id=activity.log_id)
        .order_by(CultivationLogVersion.version_no.desc())
    ):
        snapshot = version.snapshot_json
        if snapshot.get("activityId") == activity.activity_id and (
            version.version_id in approved
            or snapshot.get("status") == "RECORDED_CORRECTION"
        ):
            return snapshot["proposedActivityDetail"]
    return activity.activity_detail
