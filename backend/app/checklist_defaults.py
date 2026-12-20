"""Internal dossier checks only: no laboratory limits or third-party certification."""

NAME = "Đối chiếu hồ sơ truy xuất nội bộ"
SOURCE = "Quy trình đối chiếu hồ sơ nội bộ FarmChain v1: kiểm tra nguồn gốc, nhật ký canh tác, thu hoạch, giao nhận và sự cố đã ghi nhận. Áp dụng đánh giá hồ sơ, không phải chứng nhận an toàn thực phẩm."
CRITERIA = [
    {"text": "Đối chiếu vùng trồng, mùa vụ và nhật ký canh tác của lô", "kind": "DOCUMENT", "method": "Đối chiếu hồ sơ nguồn gốc và nhật ký liên kết với lô đang kiểm định.", "reference": "Quy trình đối chiếu hồ sơ nội bộ FarmChain v1 – Nguồn gốc", "required": True},
    {"text": "Đối chiếu khối lượng giao nhận và giải trình chênh lệch", "kind": "DOCUMENT", "method": "Đối chiếu số lượng thu hoạch, bàn giao, thực nhận và ghi nhận hao hụt; hồ sơ đóng gói nếu đã có.", "reference": "Quy trình đối chiếu hồ sơ nội bộ FarmChain v1 – Giao nhận", "required": True},
    {"text": "Rà soát sự cố chất lượng, cách ly và thu hồi đã ghi nhận", "kind": "DOCUMENT", "method": "Đối chiếu hồ sơ sự cố, trạng thái cách ly/thu hồi và các minh chứng liên quan; ghi rõ thông tin cần bổ sung.", "reference": "Quy trình đối chiếu hồ sơ nội bộ FarmChain v1 – Sự cố", "required": True},
]


def internal_checklist(crop_type_id):
    return {"crop_type_id": crop_type_id, "name": NAME, "source": SOURCE,
            "criteria": [dict(criterion) for criterion in CRITERIA]}
