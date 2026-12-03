"""Exact public-record answers; no probabilistic quality or safety claims."""
import unicodedata


def answer_public(passport, question, locale="vi"):
    english = locale == "en"
    q="".join(c for c in unicodedata.normalize("NFD",question.casefold().replace("đ","d")) if not unicodedata.combining(c))
    areas=passport["growingAreas"]
    references=[]
    if "thu hoi" in q or "cach ly" in q or "recall" in q or "quarantin" in q:
        answer=passport["recall"]["message"] if passport["recall"]["active"] else "Tại thời điểm tra cứu, hồ sơ không ghi nhận lô đang bị thu hồi hoặc cách ly."
        if english: answer=("This product is recalled. Stop using it and contact the supplier." if passport["recall"]["status"]=="RECALLED" else "This product is quarantined. Contact the supplier before use.") if passport["recall"]["active"] else "No active recall or quarantine is recorded at the time of this lookup."
        references=[{"id":"recall","type":"Trạng thái hiện tại","value":passport["recall"]}]
    elif "blockchain" in q or "toan ven" in q or "xac minh" in q:
        answer=passport["blockchain"]["label"]+" "+passport["blockchain"]["scope"]
        if english: answer=("The latest event's Blockchain evidence has been verified." if passport["blockchain"]["integrated"] else "The latest event has no verified Blockchain confirmation.")+" Data integrity does not establish product safety or the truth of real-world declarations."
        references=[{"id":"blockchain","type":"Bằng chứng dữ liệu","value":{"status":passport["blockchain"]["status"]}}]
    elif "chung nhan" in q or "certificate" in q:
        certs=[c for c in passport["certificates"] if c["isCurrentlyValid"]]
        answer="; ".join(c["type"]+" · "+c["issuer"]+" · "+c["number"] for c in certs) or "Hồ sơ công khai chưa có chứng nhận còn hiệu lực."
        if english and not certs: answer="The public dossier has no currently valid certificates."
        references=[{"id":"certificates","type":"Chứng nhận công khai","value":certs}]
    elif "kiem dinh" in q or "chat luong" in q or "inspection" in q or "quality" in q:
        decision=passport["qa"]["decision"]
        answer=("Kết quả kiểm định công khai: "+{"APPROVED":"Đạt","REJECTED":"Không đạt"}.get(decision,decision or "chưa có kết quả công khai")+". "+(passport["qa"]["reason"] or ""))
        if passport["recall"]["active"]:answer+=" Hiện tại: "+passport["recall"]["message"]
        if english: answer="Public inspection result: "+{"APPROVED":"Pass","REJECTED":"Fail"}.get(decision,decision or "not published")+"."+(" The product is currently recalled or quarantined." if passport["recall"]["active"] else "")
        references=[{"id":"qa","type":"Kết quả kiểm định","value":passport["qa"]}]
    elif "thu hoach" in q or "harvest" in q:
        nodes=passport["genealogy"]["nodes"]
        answer="Ngày thu hoạch theo các lô nguồn: "+"; ".join(sorted({n["code"]+": "+n["harvestDate"] for n in nodes if n.get("isHarvest")}))
        if english: answer="Source lot harvest dates: "+"; ".join(sorted({n["code"]+": "+n["harvestDate"] for n in nodes if n.get("isHarvest")}))
        references=[{"id":"harvests","type":"Lô thu hoạch gốc","value":[n for n in nodes if n.get("isHarvest")]}]
    elif "cong doan" in q or "hanh trinh" in q or "stage" in q or "journey" in q:
        answer=" → ".join(dict.fromkeys(e["title"] for e in passport["timeline"])) or "Chưa có hành trình được công khai."
        if english:
            titles={"HARVESTED":"Harvest","HANDOVER":"Handover","RECEIVED":"Receiving","PACKAGED":"Packaging","PACKAGING":"Packaging","QA_SUBMITTED":"Submitted to QA","QA_ASSIGNED":"Inspection assignment","QA_APPROVED":"QA approval","QA_REJECTED":"QA rejection","QR_ISSUED":"QR issuance","RECALLED":"Recall","QUARANTINED":"Quarantine","CLASSIFIED":"Grading","SPLIT":"Split","MERGE":"Merge"}
            answer=" → ".join(dict.fromkeys(titles.get(e["type"],e["type"]) for e in passport["timeline"])) or "No public journey records yet."
        references=[{"id":e["id"],"type":e["title"],"value":e["occurredAt"]} for e in passport["timeline"]]
    elif "ai san xuat" in q or "nong ho" in q or "hop tac xa" in q or "produc" in q and "who" in q:
        answer="Đơn vị sản xuất công khai: "+"; ".join(sorted({a["organization"] for a in areas}))+"."
        if english: answer="Public producer organizations: "+"; ".join(sorted({a["organization"] for a in areas}))+"."
        references=[{"id":a["code"],"type":"Vùng trồng","value":{"name":a["name"],"organization":a["organization"]}} for a in areas]
    elif "o dau" in q or "nguon goc" in q or "vung trong" in q or "where" in q or "origin" in q:
        answer="Nguồn gốc được công khai: "+"; ".join(a["name"]+" · "+(a["province"] or "chưa khai báo tỉnh") for a in areas)+"."
        if english: answer="Public origins: "+"; ".join(a["name"]+" · "+(a["province"] or "province not declared") for a in areas)+"."
        references=[{"id":a["code"],"type":"Vùng trồng","value":{"name":a["name"],"province":a["province"]}} for a in areas]
    else:return None
    return {"status":"PUBLIC_RECORD_ANSWER","source":"DATABASE_RETRIEVAL","answer":answer,"references":references,"checkedAt":passport["checkedAt"],"advisoryOnly":True}
