# Neko Music Library — đóng góp / contribution guide

Thư viện chỉ đọc cho Neko Auto Music. App/web đọc danh mục tĩnh, không đăng nhập hay ghi vào cơ sở dữ liệu.

## Đăng hoặc sửa bài
1. Fork repository. Dùng ID số của tài khoản GitHub (không phải tên đăng nhập), xem trong hồ sơ API chính thức: https://api.github.com/users/<username>.
2. Thêm file UTF-8 JSON do trình soạn nhạc xuất vào `songs/<github-id>/<slug>.nekomusic`. Tên file dùng chữ thường ASCII, số và dấu gạch ngang; ID bài là cặp thư mục/tên file. Dùng cùng đường dẫn khi cập nhật.
3. Tạo Pull Request; chỉ sửa file trong thư mục của chính bạn. Không thay đổi workflow, mã nguồn, danh mục hoặc file của người khác.
4. Bạn phải có quyền đăng và cho phép người khác nghe/tải file nhạc. Ghi rõ nguồn gốc, tác giả và giấy phép/quyền phân phối trong PR. Không đăng nhạc không có quyền.
5. Mỗi PR tối đa 5 bài mới/10 thay đổi; mỗi tài khoản tối đa 100 bài. File tối đa 256 KiB, 50.000 sự kiện, 60 phút. Chỉ định dạng Neko 8 phím đơn nốt được hỗ trợ. Tên bài phải duy nhất trong tài khoản; nội dung nốt trùng đã chuẩn hóa bị từ chối.
6. Maintainer kiểm tra **diff thật**, ID người gửi, quyền phân phối và kết quả kiểm tra trước khi merge. Không tự động merge. PR đụng workflow/script hoặc file ngoài thư mục của tác giả không được merge; quy trình sửa công cụ chỉ dành cho maintainer. Không chạy mã hoặc nội dung của PR với token có quyền ghi.

## App và web
Endpoint: `https://darkanhmasa123-commits.github.io/neko-music-library/index.json`.
Chỉ dùng sau khi Pages deploy thành công. JSON có `schema_version: 1` và mảng `songs`. Các mục gồm `id`, `owner_id` (ID GitHub dạng chuỗi), `author` (hiển thị ID), `title`, `note_count`, `duration_ms`, `file` (đường dẫn tương đối), `size_bytes`, `sha256` (hash byte file).
Thư viện chứa dữ liệu do cộng đồng cấp quyền, không tự áp dụng giấy phép phần mềm lên bài nhạc. App/web phải kiểm tra schema, hash, kích thước và từ chối đường dẫn bất hợp lệ; cache bản hợp lệ cuối để dùng offline.

## Maintainer
`python3 -I catalog.py --out /tmp/neko-catalog` tạo site từ commit HEAD. Build Pages chỉ xuất index và file hợp lệ. Nhánh main cần yêu cầu review và check validate; không cấp quyền ghi trực tiếp cho người đóng góp. Chính sách repo không thay thế kiểm duyệt bản quyền; kiểm tra và xử lý yêu cầu gỡ bài. Lịch sử Git có thể giữ bản đã xóa, không đưa dữ liệu riêng tư lên Git.
