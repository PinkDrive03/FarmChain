from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from .database import get_db
from .api_common import require_roles, get_scoped_lot, as_iso, audit
from .models import AIAlert, AIAnalysisRun, QRCode
from .ai import assist, detect_risks, private_safe_context
from .passport import build_passport
from .record_labels import original_trace_code

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    locale: Literal["vi", "en"] = "vi"


class WorkspaceQuestion(Question):
    lot_id: str | None = Field(default=None, max_length=96)


Staff = Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))]


@router.get("/api/assistant/workspace")
def workspace_reminders(db: DB, user: Staff):
    from .workspace_assistant import feed
    return feed(db, user)


@router.post("/api/assistant/workspace")
async def workspace_question(body: WorkspaceQuestion, db: DB, user: Staff):
    from .workspace_assistant import feed, requested_items
    from .http_security import consume_limit
    consume_limit(user.user_id, "workspace_assistant", 12)
    lot = get_scoped_lot(db, user, body.lot_id) if body.lot_id else None
    data = feed(db, user)
    items = [i for i in data["items"] if not lot or i["lotId"] == lot.lot_id or (i["seasonId"] and i["seasonId"] == lot.season_id)]
    selected = requested_items(body.question, items)
    if selected is not None:
        return {"status": "RETRIEVED", "source": "DATABASE_RETRIEVAL", "answer": None, "items": selected, "references": [{"id": i["id"], "href": i["href"]} for i in selected], "checkedAt": data["checkedAt"]}
    # External models see only codes/statuses/counts, never internal notes or task titles.
    context = private_safe_context(db, lot) if lot else {"lots": data["lots"][:30], "seasons": data["seasons"][:30], "references": [{"id": user.organization_id, "type": "organization_scope"}]}
    context["openItems"] = [{k: i[k] for k in ["id", "source", "code", "method"]} for i in items[:30]]
    result = await assist(db, body.question, context, user.user_id)
    # No fabricated response when a model is unavailable. The live reminder feed stays usable.
    return {**result, "items": [], "checkedAt": data["checkedAt"]}


class AlertReview(BaseModel):
    status: Literal["CONFIRMED", "DISMISSED", "RESOLVED", "VERIFY_REQUESTED"]
    note: str = Field(min_length=5, max_length=2000)


@router.post("/api/lots/{lot_id}/risk-analysis")
def risks(
    lot_id: str,
    db: DB,
    user: Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))],
):
    from .http_security import consume_limit

    consume_limit(user.user_id, "risk_analysis", 10)
    return detect_risks(db, get_scoped_lot(db, user, lot_id), user)


@router.get("/api/lots/{lot_id}/alerts")
def alerts(
    lot_id: str,
    db: DB,
    user: Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))],
):
    get_scoped_lot(db, user, lot_id)
    rows = (
        db.query(AIAlert)
        .join(AIAnalysisRun, AIAnalysisRun.run_id == AIAlert.run_id)
        .filter(AIAnalysisRun.lot_id == lot_id)
        .order_by(AIAlert.created_at.desc())
        .limit(200)
    )
    return {
        "items": [
            {
                "id": a.alert_id,
                "type": a.alert_type,
                "source": "DETERMINISTIC_RULES",
                "score": a.risk_score,
                "reason": a.description,
                "evidence": a.evidence_json,
                "action": a.recommended_action,
                "status": a.status,
                "methodVersion": a.method_version,
                "createdAt": as_iso(a.created_at),
            }
            for a in rows
        ]
    }


@router.patch("/api/alerts/{alert_id}")
def review_alert(
    alert_id: str,
    body: AlertReview,
    db: DB,
    user: Annotated[object, Depends(require_roles("QA", "ADMIN"))],
):
    row = db.query(AIAlert).filter_by(alert_id=alert_id).with_for_update().first()
    if not row:
        raise HTTPException(404, "Không tìm thấy cảnh báo.")
    run = db.get(AIAnalysisRun, row.run_id)
    lot = get_scoped_lot(db, user, run.lot_id)
    from .database import utcnow
    from .api_common import add_event

    row.reviewed_at = utcnow()
    row.status, row.reviewed_by, row.review_note = body.status, user.user_id, body.note
    add_event(
        db,
        lot,
        user,
        "QA_ALERT_REVIEWED",
        "",
        body.note,
        facts={"alertId": alert_id, "status": body.status},
    )
    audit(db, user, "AI_ALERT_REVIEWED", "AI_ALERT", alert_id, body.note)
    db.commit()
    return {"id": alert_id, "status": row.status}


@router.post("/api/lots/{lot_id}/assistant")
async def staff_assistant(
    lot_id: str,
    body: Question,
    db: DB,
    user: Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))],
):
    lot = get_scoped_lot(db, user, lot_id)
    return await assist(db, body.question, private_safe_context(db, lot), user.user_id)


@router.post("/api/public/trace/{code}/assistant")
async def consumer_assistant(code: str, body: Question, request: Request, db: DB):
    qr = db.query(QRCode).filter(func.upper(QRCode.batch_code) == original_trace_code(code)).first()
    if not qr:
        raise HTTPException(404, "Mã truy xuất không tồn tại.")
    passport = build_passport(db, qr)
    from .customer_answers import answer_public
    answer = answer_public(passport, body.question, body.locale)
    if answer:
        return answer
    # Exclude descriptions and organization/person names from external free-tier APIs.
    context = {
        k: passport[k]
        for k in ("code", "crop", "status", "harvestDate", "certificates", "recall")
    }
    context["blockchain"] = {
        "status": passport["blockchain"]["status"],
        "integrated": passport["blockchain"]["integrated"],
    }
    context["growingAreas"] = [
        {"code": a["code"], "provinceCode": a["provinceCode"]}
        for a in passport["growingAreas"]
    ]
    context["timeline"] = [
        {"id": e["id"], "type": e["type"], "occurredAt": e["occurredAt"]}
        for e in passport["timeline"]
    ]
    context["references"] = [
        {"id": e["id"], "type": e["type"], "occurredAt": e["occurredAt"]}
        for e in passport["timeline"]
    ] or [{"id": qr.qr_id, "type": "public_passport"}]
    import hashlib

    identity = hashlib.sha256(
        (request.client.host if request.client else "unknown").encode()
    ).hexdigest()
    return await assist(db, body.question, context, identity)
