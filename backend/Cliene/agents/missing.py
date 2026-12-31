"""What this page still lacks and only the owner can supply (Creative only), said before anything is built.

Cliene draws interfaces. It does not know the shop's return policy, has no photo of its shoes, no customer's words,
no domain and no place to send orders. Those gaps used to show only after the build, as sample text on a page that
looked finished. Here they are one list, in everyday words, shown at B7 before approval, written in PRODUCT.md and
repeated at B12: what stands there meanwhile, and what to send.
"""

from __future__ import annotations

from Cliene.agents import concept, story_subject
from Cliene.developer.real_content import RealContent
from Cliene.state_machine.pipeline_state import BuildMode, Domain, PipelineState

SELLS = (Domain.ECOMMERCE, Domain.BOOKING)


def gaps(p: PipelineState) -> list[tuple[str, str]]:
    """(what is missing, what the page does until then). Nothing here is ever invented on the page."""
    from Cliene.developer import atelier, story_stage  # local: the developer side reads the agents
    from Cliene.developer.uploads import own_files
    if p.mode is BuildMode.CLONE:
        return []
    from Cliene.developer.creative_copy import named_brand, site_name
    real = RealContent.model_validate(p.real_content or {})
    shop, out = p.domain is Domain.ECOMMERCE, []
    if not ((p.brief or {}).get("brand") or (p.real_content or {}).get("brand") or named_brand(p.raw_prompt or "")):
        out.append(("Tên thương hiệu", f"đang để tạm “{site_name(p)}”"))
    if not real.items:
        out.append(("Danh sách sản phẩm và giá" if shop else "Danh sách dịch vụ và giá", "đang dùng danh sách mẫu"))
    pictures = bool(own_files(p, "product-image")) or any(i.image for i in real.items) or any(a.get("kind") == "image" for a in p.attachments)
    idea = concept.active(p)
    if idea and concept.footwear(p) and not story_stage.own_models(p):
        out.append(("File 3D (.glb) của từng đôi giày", "đang dùng một mẫu giày 3D có sẵn, đổi màu cho từng đôi, nên chưa phải giày của bạn"))
        if not (p.real_content or {}).get("sizes"):
            out.append(("Các size đang bán", "đang để tạm 36 đến 43"))
    elif idea and (what := story_subject.made(p)) and not story_stage.own_models(p):
        out.append(("Ảnh hoặc file 3D (.glb) thật" if what != "planet" else "File 3D (.glb) chi tiết hơn, nếu có", "vật thể 3D trên trang do Cliene vẽ minh họa, không phải đồ thật của bạn"))
        if story_subject.action(p) == "read":
            out.append(("Nội dung đầy đủ của từng bài", "trang mới có tên bài, chưa có bài để mở ra đọc"))
    elif not pictures and atelier.models(p.raw_prompt or ""):
        out.append(("Ảnh chụp thật của sản phẩm", "hình sản phẩm trên trang là mô hình 3D do Cliene vẽ minh họa, không có logo hãng"))
    elif not pictures and p.domain is not Domain.SAAS:
        out.append(("Ảnh thật của sản phẩm" if shop else "Ảnh thật của nơi làm việc", "đang dùng ảnh mẫu, đổi được sau khi dựng"))
    if not real.contact:
        out.append(("Số điện thoại, Zalo hoặc email để khách liên hệ", "trang chưa hiện liên hệ nào"))
    if p.domain in SELLS and not real.policy:
        out.append(("Chính sách giao hàng, đổi trả" if shop else "Chính sách đặt và hủy lịch", "trang không nêu cam kết nào"))
    if not real.reviews:
        out.append(("Lời khách thật", "không hiện phần đánh giá" if idea or real.given() else "lời khách trên trang là chữ mẫu"))
    if shop and not real.bank:
        out.append(("Tài khoản nhận chuyển khoản", "chưa hiện mã chuyển khoản"))
    return out


OWNER_ONLY = [("Nơi nhận đơn", "đơn được lưu trên máy chủ; muốn báo về Telegram hoặc Google Sheets thì bạn điền theo HUONG_DAN.md"),
              ("Tên miền và nơi đặt trang", "bạn mua và đăng nhập, Cliene chỉ đưa mã nguồn lên")]


def lines(p: PipelineState) -> list[str]:
    return [f"{what}: {now}" for what, now in gaps(p)]


def product_md(p: PipelineState) -> list[str]:
    """PRODUCT.md, section 3."""
    if p.mode is BuildMode.CLONE:
        return []
    rows = gaps(p)
    return ["", "### Còn thiếu, chỉ bạn cung cấp được", "",
            *([f"- [ ] **{what}** ({now})" for what, now in rows] or ["- Đã đủ nội dung cho trang này."]),
            "", "Việc nằm ngoài phần giao diện:", "", *[f"- {what}: {now}." for what, now in OWNER_ONLY]]


def approval_text(p: PipelineState, base: str) -> str:
    """The B7 question, with the gaps under it."""
    rows = lines(p)
    if not rows:
        return base
    return (base + "\n\nTrang còn thiếu những thứ chỉ bạn có. Cliene vẫn dựng được, bạn gửi thêm lúc nào cũng được:\n"
            + "\n".join(f"• {r}" for r in rows))

