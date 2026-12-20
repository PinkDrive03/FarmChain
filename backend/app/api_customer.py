"""Consumer feedback: secret receipts, scoped QA intake and immutable public replies."""
import hashlib
import secrets
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .database import Base, get_db, utcnow
from .models import ConsumerFeedback, QRCode, HarvestLot, UserAccount, Role, Notification
from .api_common import require_roles, current_user, role_code, uid, as_iso, audit, has_role
from .settings import settings

router=APIRouter(tags=["Consumer feedback"])
DB=Annotated[Session,Depends(get_db)]
Staff=Annotated[UserAccount,Depends(require_roles("QA","ADMIN"))]


def optional_user(db,request):
    token=request.cookies.get(settings.session_cookie)
    if not token:return None
    try:return current_user(db,token)
    except HTTPException:return None


def register_feedback(db,feedback,request):
    token=secrets.token_urlsafe(32)
    feedback.tracking_digest=hashlib.sha256(token.encode()).hexdigest()
    user=optional_user(db,request)
    if db.bind.dialect.name=="postgresql":
        from sqlalchemy import text
        db.execute(text("SELECT set_config('farmchain.feedback_new_id', :id, true)"),{"id":feedback.feedback_id})
    feedback.submitted_by=user.user_id if user else None
    feedback.updated_at=utcnow()
    qr=db.get(QRCode,feedback.qr_id);lot=db.get(HarvestLot,qr.lot_id)
    feedback.assigned_org_id=lot.qa_org_id
    for recipient in db.query(UserAccount).join(Role,Role.role_id==UserAccount.role_id).filter(UserAccount.status=="ACTIVE"):
        role=db.get(Role,recipient.role_id).role_code
        if role=="ADMIN" or (has_role(db,recipient,"QA") and recipient.organization_id==lot.qa_org_id):
            db.add(Notification(notification_id=uid("notify"),recipient_user_id=recipient.user_id,feedback_id=feedback.feedback_id,
                notification_type="CONSUMER_FEEDBACK",title="Phản hồi sản phẩm cần tiếp nhận",message=lot.lot_code,
                entity_id=feedback.feedback_id,deep_link="/dashboard/chat-luong-thu-hoi" if role=="ADMIN" else "/dashboard/cach-ly-thu-hoi",created_at=utcnow()))
    return token


def public_receipt(db,row):
    qr=db.get(QRCode,row.qr_id)
    return {"id":row.feedback_id,"code":qr.batch_code,"type":row.feedback_type,"status":row.status,
        "description":row.description,"response":row.public_response,"createdAt":as_iso(row.created_at),"updatedAt":as_iso(row.updated_at)}


class ReceiptBody(BaseModel):
    tracking_code:str=Field(min_length=32,max_length=96)


@router.post("/api/public/feedback/status")
def feedback_status(body:ReceiptBody,db:DB):
    digest=hashlib.sha256(body.tracking_code.encode()).hexdigest()
    if db.bind.dialect.name=="postgresql":
        from sqlalchemy import text
        db.execute(text("SELECT set_config('farmchain.feedback_digest', :digest, true)"),{"digest":digest})
    row=db.query(ConsumerFeedback).filter_by(tracking_digest=digest).first()
    if not row:raise HTTPException(404,"Không tìm thấy phản hồi với mã tra cứu này.")
    return public_receipt(db,row)


@router.get("/api/customer/feedback")
def own_feedback(db:DB,user:Annotated[UserAccount,Depends(current_user)]):
    return {"items":[public_receipt(db,r) for r in db.query(ConsumerFeedback).filter_by(submitted_by=user.user_id).order_by(ConsumerFeedback.created_at.desc())]}


@router.get("/api/feedback/inbox")
def inbox(db:DB,user:Staff):
    query=db.query(ConsumerFeedback)
    if role_code(db,user)!="ADMIN":query=query.filter_by(assigned_org_id=user.organization_id)
    return {"items":[{**public_receipt(db,r),"version":r.record_version,"assignedOrgId":r.assigned_org_id} for r in query.order_by(ConsumerFeedback.created_at.desc())]}


class ReplyBody(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    status:Literal["REVIEWING","NEEDS_INFORMATION","RESOLVED","CLOSED"]
    public_response:str=Field(min_length=5,max_length=2000)
    reason:str=Field(min_length=5,max_length=2000)
    expected_version:int=Field(ge=1)


@router.patch("/api/feedback/{feedback_id}")
def reply(feedback_id:str,body:ReplyBody,db:DB,user:Staff):
    row=db.query(ConsumerFeedback).filter_by(feedback_id=feedback_id).with_for_update().first()
    if not row or (role_code(db,user)!="ADMIN" and row.assigned_org_id!=user.organization_id):raise HTTPException(404,"Không có phản hồi thuộc phạm vi xử lý.")
    if row.record_version!=body.expected_version:raise HTTPException(409,"Phản hồi đã thay đổi; tải lại trước khi xử lý.")
    if row.status=="CLOSED":raise HTTPException(409,"Phản hồi đã đóng.")
    old=row.status
    t=Base.metadata.tables["consumer_feedback"]
    result=db.execute(update(t).where(t.c.feedback_id==feedback_id,t.c.record_version==body.expected_version).values(status=body.status,public_response=body.public_response,updated_at=utcnow(),record_version=body.expected_version+1))
    if result.rowcount!=1:raise HTTPException(409,"Phản hồi đã thay đổi đồng thời.")
    db.execute(Base.metadata.tables["feedback_status_change"].insert().values(change_id=uid("reply"),feedback_id=feedback_id,actor_id=user.user_id,status=body.status,public_response=body.public_response,reason=body.reason,created_at=utcnow()))
    audit(db,user,"CONSUMER_FEEDBACK_UPDATED","CONSUMER_FEEDBACK",feedback_id,body.reason,old_value={"status":old},new_value={"status":body.status,"publicResponse":body.public_response})
    db.commit();return {"id":feedback_id,"status":body.status,"version":body.expected_version+1}
