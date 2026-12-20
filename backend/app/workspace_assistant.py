"""Mầm Mơ reads existing role projections; it never owns a second business ledger."""
from datetime import timedelta
import unicodedata
import re
from urllib.parse import urlencode

from .api_common import role_code, has_role
from .database import utcnow
from .farming import instant


def feed(db, user):
    role = role_code(db, user)
    items = []
    lots = []
    seasons = []

    def add(key, message, page, params=None, *, source="WORKFLOW", evidence=None, urgent=False, code="REMINDER", lot_id=None, method=None, season_id=None):
        items.append({"id": key, "message": message, "href": "/dashboard/" + page + ("?" + urlencode(params) if params else ""), "source": source, "evidence": evidence or [key], "urgent": urgent, "code": code, "lotId": lot_id, "seasonId": season_id, "method": method})

    if role == "FARMER":
        from .api_farmer import workspace
        data = workspace(db, user)
        lots = data["lots"]
        seasons = [{k: season[k] for k in ["id", "status", "areaId", "startDate"]} for season in data["seasons"]]
        for finding in data["insights"]:
            add(finding["id"], finding["message"], "mua-vu", {"season": finding["seasonId"]}, source="RULES", evidence=finding["evidence"], code=finding["code"], method=finding["method"], season_id=finding["seasonId"])
        active = {s["id"] for s in data["seasons"] if s["status"] == "ACTIVE"}
        # Only user-created tasks, never an invented agronomy schedule.
        for task in data["tasks"]:
            if task["status"] == "PLANNED" and task["seasonId"] in active and utcnow() <= instant(task["plannedAt"]) < utcnow() + timedelta(days=1):
                add(task["id"], task["title"], "mua-vu", {"season": task["seasonId"]}, evidence=[task["id"]], code="SCHEDULED_TASK", season_id=task["seasonId"])
        for lot in lots:
            if lot["remainingKg"] > 0 and lot["custodianOrgId"] == user.organization_id and lot["status"] == "CULTIVATING":
                add("handover:" + lot["id"], "Lô thu hoạch còn khối lượng chưa bàn giao.", "lo-nong-san", {"lot": lot["id"]}, evidence=[lot["id"]], lot_id=lot["id"], code="HANDOVER_READY")
    elif has_role(db,user,"PACKER"):
        from .api_packer import workspace
        data = workspace(db, user)
        lots = data["lots"]
        for finding in data["insights"]:
            lot = next((l for l in lots if l["id"] == finding["lotId"]), None)
            page = "dong-goi" if lot and lot["inventoryType"] == "RAW" else "kho-thanh-pham"
            add(finding["id"], finding["message"], page, {"lot": finding["lotId"]}, source="RULES", evidence=finding["evidence"], lot_id=finding["lotId"], code=finding["code"], method=finding["method"])
        for lot in lots:
            status = lot["status"]
            if status == "HANDOVER_PENDING":
                add("receive:" + lot["id"], "Có bàn giao đang chờ tiếp nhận.", "tiep-nhan-dong-goi", {"lot": lot["id"]}, lot_id=lot["id"])
            elif lot["inCustody"] and status == "RECEIVED" and lot["inputQuality"]["status"] != "APPROVED":
                rejected=lot["inputQuality"]["status"]=="REJECTED"
                add("input:"+lot["id"],"Nguyên liệu không đạt kiểm định đầu vào." if rejected else "Nguyên liệu đang chờ kiểm định đầu vào.",
                    "kiem-duyet",{"lot":lot["id"],"stage":"input"},lot_id=lot["id"],urgent=rejected,
                    evidence=[lot["inputQuality"]["inspectionId"] or lot["id"]],code="INPUT_REJECTED" if rejected else "INPUT_PENDING")
            elif lot["inCustody"] and status in {"PACKAGED", "QA_SUPPLEMENT", "REJECTED"}:
                add("qa:" + lot["id"], "Lô thành phẩm cần gửi hoặc bổ sung hồ sơ QA.", "kho-thanh-pham", {"lot": lot["id"]}, lot_id=lot["id"])
        if has_role(db,user,"QA"):
            from .api_quality import workspace as quality_workspace
            quality=quality_workspace(db,user)
            for request in quality["requests"]:
                if request["stage"]=="FINISHED":
                    add("inspection:"+request["id"],"Có hồ sơ kiểm định đang chờ xử lý.","kiem-duyet",{"lot":request["lot"]["id"],"stage":"finished"},evidence=[request["id"]],lot_id=request["lot"]["id"])
    elif has_role(db,user,"QA"):
        from .api_quality import workspace
        data = workspace(db, user)
        lots = data["lots"]
        for alert in data["alerts"]:
            if alert["status"] not in {"RESOLVED", "DISMISSED"}:
                add(alert["id"], alert["reason"], "kiem-duyet", {"lot": alert["lotId"], "tab": "6"}, source="RULES", evidence=alert["evidence"], lot_id=alert["lotId"], code=alert["type"], method=alert["method"])
        for request in data["requests"]:
            if request["status"] in {"QUEUED", "DRAFT"}:
                lot = request["lot"]
                add("inspection:" + request["id"], "Có hồ sơ kiểm định đang chờ xử lý.", "kiem-duyet", {"lot": lot["id"],"stage":request["stage"].lower()}, evidence=[request["id"]], lot_id=lot["id"])
    else:  # The route restricts this branch to Admin.
        from .control_tower import projection
        data = projection(db, user)
        lots = data["lots"]
        for alert in data["alerts"]:
            if alert["status"] not in {"RESOLVED", "DISMISSED"}:
                add(alert["id"], alert["description"], "giam-sat-chuoi", {"lot": alert["lotId"]}, source=alert["source"], evidence=alert["evidence"], lot_id=alert["lotId"], urgent=alert["severity"] in {"HIGH", "CRITICAL"}, code=alert["type"], method=alert["methodVersion"])
        for lot in lots:
            if lot["stalled"]:
                add("stalled:" + lot["id"], "Lô đang chờ xử lý quá ngưỡng thời gian cấu hình.", "giam-sat-chuoi", {"lot": lot["id"]}, lot_id=lot["id"], source="RULES", code="STALLED", method="control-policy-" + str(data["policy"]["version"]))
        failed = [event for event in data["chain"] if event["status"] == "FAILED"]
        if failed:
            add("blockchain:failed", "Có sự kiện ghi nhận Blockchain thất bại cần kiểm tra.", "cai-dat", {"view": "blockchain"}, evidence=[event["eventId"] for event in failed], code="BLOCKCHAIN_FAILED")

    for lot in lots:
        if lot["status"] in {"RECALLED", "QUARANTINED"}:
            page = {"FARMER": "lo-nong-san", "PACKER": "kho-thanh-pham", "QA": "ho-so-qa", "ADMIN": "giam-sat-chuoi"}[role]
            add("hold:" + lot["id"], "Lô đang bị cách ly hoặc thu hồi. Không tiếp tục lưu chuyển.", page, {"lot": lot["id"]}, urgent=True, lot_id=lot["id"], code=lot["status"])
    names = {lot["id"]: lot["code"] for lot in lots}
    for item in items:
        item["subject"] = names.get(item["lotId"], "")
    items.sort(key=lambda item: (not item["urgent"], item["source"] != "RULES"))
    return {"items": items, "lots": [{"id": l["id"], "code": l["code"], "status": l["status"]} for l in lots], "seasons": seasons, "checkedAt": utcnow().isoformat()}


def requested_items(question, items):
    text = "".join(c for c in unicodedata.normalize("NFD", question.casefold().replace("đ", "d")) if unicodedata.category(c) != "Mn")
    if any(word in text for word in ["canh bao", "bat thuong", "rui ro", "risk", "alert", "unusual"]):
        return [item for item in items if item["source"] == "RULES" or item["urgent"]]
    if any(word in text for word in ["can lam", "nhac", "cong viec", "can xu ly"]) or re.search(r"\b(tasks?|reminders?|remind|to do|todo|next steps?)\b", text):
        return items
    return None
