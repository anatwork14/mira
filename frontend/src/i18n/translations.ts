import { LocaleId } from "../theme/themes";

const DICT: Record<LocaleId, Record<string, string>> = {
  en: {
    "app.title": "MIRA Hub 2.1",
    "app.version": "v0.8.0-beta.4",
    "app.jump": "Jump to workspace...",
    "nav.group.monitor": "Monitor",
    "nav.group.investigate": "Investigate",
    "nav.group.intelligence": "Intelligence & Lab",
    "nav.group.govern": "Governance & Settings",
    "nav.overview": "Overview",
    "nav.activity": "Live Activity",
    "nav.investigation": "Investigation",
    "nav.trust": "Trust & Software",
    "nav.graph": "Knowledge Graph",
    "nav.traces": "Temporal & Traces",
    "nav.logs": "Logs & AI Metrics",
    "nav.lab": "Lab & Inbox",
    "nav.admin": "Agents & Admin",
    "nav.platform": "Platform & Surfaces",
    "nav.appearance": "Appearance",
    "preset.personal": "Personal Essential",
    "preset.developer": "Developer Observability",
    "preset.admin": "Admin Security Ops",
    "preset.research": "Intelligence Research",
    "overview.level1": "Protection Coverage & Recommended Actions",
    "overview.level2": "Traffic Trends & Policy Distribution",
    "overview.level3": "Technical Diagnostics & Evidence",
    "overview.customize": "Customize Layout",
    "overview.restore": "Restore Default Layout",
    "overview.boundary": "MIRA inspects explicit HTTP/HTTPS proxy traffic only. Denied flows indicate policy enforcement, not automatically confirmed malware.",
    "appearance.title": "Appearance Studio",
    "appearance.subtitle": "Customize theme, density, accessibility patterns, and language without altering security enforcement.",
    "appearance.reset": "Reset to Default",
    "appearance.export": "Export Preferences",
    "appearance.import": "Import Preferences",
  },
  vi: {
    "app.title": "MIRA Hub 2.1",
    "app.version": "v0.8.0-beta.4",
    "app.jump": "Chuyển nhanh không gian...",
    "nav.group.monitor": "Giám sát",
    "nav.group.investigate": "Điều tra",
    "nav.group.intelligence": "Tri thức & Thử nghiệm",
    "nav.group.govern": "Quản trị & Cài đặt",
    "nav.overview": "Tổng quan",
    "nav.activity": "Hoạt động trực tiếp",
    "nav.investigation": "Không gian điều tra",
    "nav.trust": "Tin cậy & Phần mềm",
    "nav.graph": "Đồ thị tri thức",
    "nav.traces": "Dấu vết & Thời gian",
    "nav.logs": "Nhật ký & Mô hình AI",
    "nav.lab": "Phòng lab & Hộp thư",
    "nav.admin": "Tác tử & Quản trị",
    "nav.platform": "Nền tảng & Bề mặt",
    "nav.appearance": "Giao diện",
    "preset.personal": "Cá nhân thiết yếu",
    "preset.developer": "Quan sát lập trình viên",
    "preset.admin": "Vận hành bảo mật Admin",
    "preset.research": "Nghiên cứu tri thức",
    "overview.level1": "Phạm vi bảo vệ & Khuyến nghị",
    "overview.level2": "Xu hướng lưu lượng & Phân bổ chính sách",
    "overview.level3": "Chẩn đoán kỹ thuật & Bằng chứng",
    "overview.customize": "Tùy chỉnh bố cục",
    "overview.restore": "Khôi phục mặc định",
    "overview.boundary": "MIRA chỉ kiểm tra lưu lượng proxy HTTP/HTTPS tường minh. Lưu lượng bị chặn phản ánh thực thi chính sách, không mặc định là mã độc.",
    "appearance.title": "Xưởng Giao Diện",
    "appearance.subtitle": "Tùy chỉnh chủ đề, mật độ hiển thị, hỗ trợ tiếp cận và ngôn ngữ mà không thay đổi chính sách bảo mật.",
    "appearance.reset": "Khôi phục mặc định",
    "appearance.export": "Xuất cấu hình",
    "appearance.import": "Nhập cấu hình",
  },
};

export function t(locale: LocaleId, key: string): string {
  return DICT[locale]?.[key] ?? DICT.en[key] ?? key;
}

export function formatNumber(locale: LocaleId, n: number): string {
  return new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en-US").format(n);
}

export function formatDurationMs(locale: LocaleId, ms: number): string {
  return `${new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en-US", { maximumFractionDigits: 2 }).format(ms)} ms`;
}
