"""Explicit identities allowed in the existing, opt-in role picker."""

PRESET_PROFILES = {
    "farmer-demo": ("Nguyễn Minh", "nguyen.minh@farmchain.local", "nongho@farmchain.demo"),
    "packer-demo": ("Trần Hoài An", "tran.hoai.an@farmchain.local", "donggoi@farmchain.demo"),
    "qa-demo": ("Lê Thu Hà", "le.thu.ha@farmchain.local", "qa@farmchain.demo"),
    "admin-demo": ("Phạm Quốc Bảo", "pham.quoc.bao@farmchain.local", "admin@farmchain.demo"),
    "customer-demo": ("Võ Ngọc Linh", "vo.ngoc.linh@farmchain.local", "customer@farmchain.demo"),
}


def matches_preset_identity(user) -> bool:
    profile = PRESET_PROFILES.get(user.user_id)
    return bool(profile and user.email in profile[1:])
