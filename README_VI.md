<a name="readme-top"></a>

[简体中文](./README.md) · [English](./README_EN.md) · [繁體中文](./README_ZH_HANT.md) · [日本語](./README_JA.md) · [한국어](./README_KO.md) · **Tiếng Việt**

<div align="center">

<img src="./docs/assets/readme/hero-en-light.svg" alt="Horosa Skill — 122 phương pháp thật, mọi AI đều gọi được ngay trên máy của bạn" width="100%" />

### 地表最强全能玄学术数Skill
### Máy chủ MCP đưa 122 phương pháp chiêm tinh và huyền học phương Đông của Horosa (星闕) cho mọi AI, chạy ngay trên máy của bạn.

</div>

> Đây là bản tóm tắt. Danh sách đầy đủ các phương pháp, hướng dẫn chi tiết và cách xử lý sự cố có trong bản đầy đủ [English](./README_EN.md) hoặc [简体中文](./README.md).

## Đây là gì

Horosa Skill là máy chủ MCP kiêm công cụ dòng lệnh, ưu tiên chạy cục bộ. Nó không viết lại một bộ tính giản lược, mà đóng gói nguyên bộ máy tính của bản desktop Horosa cho AI dùng.

- **122 phương pháp thật**: chiêm tinh phương Tây (lá số, dự báo, horary, chọn ngày), Bát Tự (Tứ Trụ), Tử Vi Đẩu Số, Đại Lục Nhâm, Kỳ Môn Độn Giáp, Thái Ất, Kim Khẩu Quyết, Tam Thức hợp nhất, Lục Hào, Hà Lạc Lý Số, đủ 14 loại Thần Số, Tarot…
- **Kết quả giống hệt bản desktop**: từng giá trị khớp với bản desktop Horosa, được kiểm bằng hơn 8.000 bài kiểm thử ngoại tuyến.
- **Chạy cục bộ, miễn phí**: bộ máy chạy trên máy bạn, dữ liệu ngày sinh không gửi đến dịch vụ bên ngoài nào.
- **AI không được tự tính**: AI chỉ luận giải dựa trên lá số do bộ máy tính ra. Khi thiếu giờ sinh, nơi sinh hay trường phái, công cụ buộc AI hỏi bạn trước.
- **Kiểm chứng được**: mỗi kết quả kèm thẻ nguồn gốc phương pháp, trích dẫn cổ thư có xuất xứ, lời luận có thể đối chiếu từng câu với dữ kiện trên lá số.
- **Tự lưu và xuất báo cáo**: mọi lần phân tích được lưu thành bản ghi cục bộ có thể tìm lại, xuất được báo cáo DOCX / PDF và hình lá số theo đúng kiểu của Horosa.

Kết quả xuất ra bằng tiếng Trung (mặc định giản thể, có thể chọn phồn thể). Phần giải thích bằng tiếng Việt do AI đọc kết quả này đảm nhận.

## Cài đặt

**Dạng plugin cho Claude Code:**

```
/plugin marketplace add Horace-Maxwell/horosa-skill
/plugin install horosa@horosa-skill
```

**Chỉ cài skill cho agent (dùng chung cho nhiều agent):**

```bash
npx skills add Horace-Maxwell/horosa-skill
```

Skill chỉ dạy AI cách gọi công cụ; bản thân các phương pháp vẫn cần cài bằng plugin ở trên hoặc lệnh setup bên dưới.

**Các client khác**: cài [uv](https://docs.astral.sh/uv/) rồi cấu hình bằng một lệnh (tải runtime ngoại tuyến khoảng 730 MB, hỗ trợ macOS arm64 và Windows x64):

```bash
uvx horosa-skill setup --client claude-desktop   # hoặc cursor / codex / vscode / gemini / windsurf / cline / zed …
```

**Không muốn cài gì**: dùng bản lưu trữ sẵn trong ChatGPT, [plugin Horosa 星闕](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b), miễn phí, không cần đăng ký (23 công cụ thông dụng). Client nào hỗ trợ MCP từ xa (Streamable HTTP) cũng dùng được cùng dịch vụ này: điền `https://mcp.horosa.org/mcp` làm địa chỉ máy chủ, không cần cài gì.

## Lối vào cho AI

- Chính sách gọi công cụ cho AI: [`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md)
- Mục lục cho mô hình ngôn ngữ: [`llms.txt`](./llms.txt)
- Chưa biết dùng phương pháp nào: gọi `horosa_agent_guidance` hoặc `horosa_dispatch`; muốn đối chiếu một câu hỏi bằng nhiều phương pháp: `horosa_hecan`

## Giấy phép

Kho mã phát hành theo `GNU AGPL-3.0-only` ([LICENSE](./LICENSE)). Ba bộ máy `ken` của bên thứ ba đi kèm được dùng theo giấy phép MIT riêng của từng bộ.
