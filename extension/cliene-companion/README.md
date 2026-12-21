# Cliene Companion

Gom mọi tab Cliene mở trong Chrome của bạn vào **một nhóm tab riêng tên “Cliene”** (màu tím).

- Cliene chỉ thao tác các tab chính nó mở. Tab bạn tự kéo vào nhóm vẫn là của bạn, Cliene không đụng tới.
- Quyền duy nhất: `tabGroups`. Extension không đọc nội dung trang, không thấy địa chỉ các tab, không gửi gì ra ngoài,
  không chạy nền: chỉ trang `start.html` chạy một lần khi Cliene mở tab, để đưa chính tab đó vào nhóm.

## Cài (một lần)

1. Mở `chrome://extensions`.
2. Bật **Developer mode** (góc phải trên).
3. Bấm **Load unpacked** và chọn thư mục này (`extension/cliene-companion`).

ID của extension cố định: `bebinibdengiinancdpknolkeikmafnm` (từ khoá công khai trong `manifest.json`); backend
gọi `chrome-extension://bebinibdengiinancdpknolkeikmafnm/start.html` cho mỗi tab mới. Chưa cài thì tab vẫn mở,
chỉ không nằm trong nhóm, và Cliene nhắc cách cài.
