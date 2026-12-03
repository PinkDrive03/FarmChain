"""Bounded SSE with the same authenticated database source as all dashboards."""

import asyncio
import hashlib
import json
import time
from datetime import timezone
from typing import Annotated
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool
from .api_common import current_user, as_iso
from .database import SessionLocal, utcnow
from .models import Notification, AuthSession, UserAccount
from .settings import settings
from .http_security import consume_limit

router = APIRouter()


@router.get("/api/notifications/stream")
async def notification_stream(
    request: Request,
    user: Annotated[UserAccount, Depends(current_user)],
    seconds: int = Query(25, ge=1, le=25),
):
    await run_in_threadpool(consume_limit, user.user_id, "notification_stream", 6)
    digest = hashlib.sha256(
        request.cookies[settings.session_cookie].encode()
    ).hexdigest()

    def snapshot(seen):
        with SessionLocal() as db:
            db.info["session_digest"] = digest
            session = db.get(AuthSession, digest)
            account = db.get(UserAccount, user.user_id)
            if (
                not session
                or session.expires_at.replace(
                    tzinfo=session.expires_at.tzinfo or timezone.utc
                )
                <= utcnow()
                or not account
                or account.status != "ACTIVE"
            ):
                return None
            query = (
                db.query(Notification)
                .filter_by(recipient_user_id=user.user_id)
                .order_by(Notification.created_at.desc())
                .limit(100)
            )
            return [
                {
                    "id": r.notification_id,
                    "type": r.notification_type,
                    "entityId": r.entity_id,
                    "deepLink": r.deep_link,
                    "createdAt": as_iso(r.created_at),
                }
                for r in query
                if r.notification_id not in seen
            ]

    async def events():
        seen = set()
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and not await request.is_disconnected():
            rows = await run_in_threadpool(snapshot, seen)
            if rows is None:
                yield "event: auth-expired\ndata: {}\n\n"
                return
            for row in reversed(rows):
                seen.add(row["id"])
                yield f"id: {row['id']}\nevent: notification\ndata: {json.dumps(row, ensure_ascii=False)}\n\n"
            yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
