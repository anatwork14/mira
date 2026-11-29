import type { Locale } from "./types";

type Dict = Record<string, string>;
const EN: Dict = {
  "state.allow": "Allowed", "state.hold": "Held", "state.hold_warn": "Held (warning)", "state.deny": "Blocked", "state.unknown": "Unknown",
  "state.unknown_insufficient": "Unknown (insufficient evidence)", "state.degraded": "Degraded", "state.unsupported": "Not covered", "state.info": "Info", "state.neutral": "Inactive",
  "outcome.FORWARDED": "Sent to destination", "outcome.DELIVERED_TO_CLIENT": "Delivered", "outcome.BLOCKED_BEFORE_UPSTREAM": "Stopped before sending",
  "outcome.WITHHELD_FROM_CLIENT": "Response withheld", "outcome.HELD_WARN": "Held", "outcome.ERROR_FAIL_CLOSED": "Failed closed", "outcome.PASSTHROUGH_UNSUPPORTED": "Passed through, not inspected",
  "coverage.INSPECTED": "Fully inspected", "coverage.PARTIALLY_INSPECTED": "Partial inspection", "coverage.METADATA_ONLY": "Metadata only", "coverage.NOT_INSPECTED": "Not inspected", "coverage.UNSUPPORTED": "Not inspected",
  "trust.HIGH_CONCERN": "High concern", "trust.OVERRIDDEN_MALICIOUS": "Marked malicious", "trust.HIGHER_OBSERVED_TRUST": "Higher observed trust", "trust.REVIEW": "Needs review", "trust.STALE": "Evidence stale", "trust.UNKNOWN": "Unknown",
  "task.ACTIVE": "Active", "task.CREATED": "Created", "task.COMPLETED": "Completed", "task.REVOKED": "Revoked", "task.EXPIRED": "Expired", "task.FAILED": "Failed",
  "approval.PENDING": "Waiting for decision", "approval.APPROVED_ONCE": "Approved once", "approval.APPROVED_ONCE_USED": "Approved once · used", "approval.DENIED": "Denied", "approval.REVOKED": "Revoked", "approval.EXPIRED": "Expired",
  "review.pending-review": "To review", "review.resolved": "Resolved", "review.rejected": "Dismissed (false positive)", "review.unknown": "Unknown",
  "epistemic.OBSERVATION": "Observation", "epistemic.SUSPICION": "Suspicion", "epistemic.POLICY_VIOLATION": "Policy violation", "epistemic.VERIFIED_EVIDENCE": "Verified evidence", "epistemic.CONFIRMED_INCIDENT": "Confirmed incident",
  "model.loaded": "Loaded", "model.not_loaded_lite": "Not loaded (Lite)", "model.not_loaded": "Not loaded",
  "conn.connected": "Connected to MIRA Core", "conn.unreachable": "Cannot reach MIRA Core", "conn.checking": "Checking connection…",
  "dir.request": "Request", "dir.response": "Response",
  "common.retry": "Retry", "common.close": "Close", "common.copy": "Copy", "common.copied": "Copied", "common.loading": "Loading…", "common.none": "None recorded", "common.notReported": "Not reported to the Hub",
  "common.sampleData": "Sample data", "common.search": "Search", "common.cancel": "Cancel", "common.openFullPage": "Open full page", "common.showMore": "Show more", "common.back": "Back",
  "common.error.load": "Could not load this data.", "common.events": "events", "common.event": "event",
  "group.workspace": "Workspace", "group.protection": "Protection", "group.intelligence": "Intelligence", "group.system": "System",
  "nav.overview": "Overview", "nav.activity": "Activity", "nav.inbox": "Security Inbox", "nav.investigation": "Investigation", "nav.ai": "AI Connections", "nav.web": "Web & Software", "nav.policies": "Policies",
  "nav.knowledge": "Knowledge", "nav.runtime": "Runtime", "nav.settings": "Settings", "nav.diagnostics": "Diagnostics",
  "nav.desc.overview": "What MIRA covers and what needs you", "nav.desc.activity": "Every decision MIRA made, newest first", "nav.desc.inbox": "Things MIRA grouped for you to review",
  "nav.desc.ai": "AI tool calls, approvals and agent tasks", "nav.desc.web": "Websites and software MIRA has assessed", "nav.desc.policies": "Rules, simulation and protection surfaces",
  "nav.desc.knowledge": "Evidence, sources and the knowledge graph", "nav.desc.runtime": "Models, profiles and resources", "nav.desc.settings": "Appearance, language and accessibility", "nav.desc.diagnostics": "Logs, metrics and traces",
  "preset.personal": "Personal", "preset.developer": "Developer", "preset.admin": "Admin", "preset.research": "Research", "preset.label": "Workspace",
  "shell.search": "Search", "shell.searchPlaceholder": "Search pages and recent hosts", "shell.skip": "Skip to content", "shell.proto": "Prototype", "shell.language": "Language", "shell.navigation": "Primary navigation",
  "reason.ALLOW_DETERMINISTIC_CLEAN": "No policy rule matched", "reason.DENY_HOST_DENYLISTED": "Destination is on the blocklist", "reason.DENY_SECRET_EXPOSURE_OUTBOUND": "Request contained a secret-like value",
  "reason.DENY_PROMPT_INJECTION_DETECTED": "Content looked like a prompt-injection attempt", "reason.DENY_CONFIRMED_VULNERABLE_VERSION": "Software version has a confirmed vulnerability",
  "reason.WARN_FLAG_DECOMPRESSION_UNAVAILABLE": "Compressed content could not be inspected", "reason.WARN_FLAG_OVERSIZED_PAYLOAD": "Payload was too large to inspect fully",
  "reason.WARN_MODEL_CONTENT_SUSPICIOUS": "The AI model flagged the content as suspicious (advisory only)", "reason.DENY_OUT_OF_SCOPE_DOMAIN": "Destination is outside the task's allowed scope",
};
const VI: Dict = {
  "state.allow": "Cho phép", "state.hold": "Tạm giữ", "state.hold_warn": "Tạm giữ (cảnh báo)", "state.deny": "Đã chặn", "state.unknown": "Chưa rõ",
  "state.unknown_insufficient": "Chưa rõ (chưa đủ bằng chứng)", "state.degraded": "Suy giảm", "state.unsupported": "Ngoài phạm vi", "state.info": "Thông tin", "state.neutral": "Không hoạt động",
  "outcome.FORWARDED": "Đã gửi tới đích", "outcome.DELIVERED_TO_CLIENT": "Đã chuyển cho bạn", "outcome.BLOCKED_BEFORE_UPSTREAM": "Đã dừng trước khi gửi",
  "outcome.WITHHELD_FROM_CLIENT": "Đã giữ lại phản hồi", "outcome.HELD_WARN": "Tạm giữ", "outcome.ERROR_FAIL_CLOSED": "Lỗi, đã chặn an toàn", "outcome.PASSTHROUGH_UNSUPPORTED": "Cho qua, không kiểm tra",
  "coverage.INSPECTED": "Đã kiểm tra đầy đủ", "coverage.PARTIALLY_INSPECTED": "Kiểm tra một phần", "coverage.METADATA_ONLY": "Chỉ siêu dữ liệu", "coverage.NOT_INSPECTED": "Không kiểm tra", "coverage.UNSUPPORTED": "Không kiểm tra",
  "trust.HIGH_CONCERN": "Đáng ngờ cao", "trust.OVERRIDDEN_MALICIOUS": "Đã đánh dấu độc hại", "trust.HIGHER_OBSERVED_TRUST": "Độ tin cậy quan sát cao hơn", "trust.REVIEW": "Cần xem xét", "trust.STALE": "Bằng chứng đã cũ", "trust.UNKNOWN": "Chưa rõ",
  "task.ACTIVE": "Đang hoạt động", "task.CREATED": "Mới tạo", "task.COMPLETED": "Hoàn tất", "task.REVOKED": "Đã thu hồi", "task.EXPIRED": "Đã hết hạn", "task.FAILED": "Thất bại",
  "approval.PENDING": "Đang chờ quyết định", "approval.APPROVED_ONCE": "Đã duyệt một lần", "approval.APPROVED_ONCE_USED": "Đã duyệt một lần · đã dùng", "approval.DENIED": "Đã từ chối", "approval.REVOKED": "Đã thu hồi", "approval.EXPIRED": "Đã hết hạn",
  "review.pending-review": "Cần xem", "review.resolved": "Đã xử lý", "review.rejected": "Đã bỏ qua (báo sai)", "review.unknown": "Chưa rõ",
  "epistemic.OBSERVATION": "Quan sát", "epistemic.SUSPICION": "Nghi ngờ", "epistemic.POLICY_VIOLATION": "Vi phạm chính sách", "epistemic.VERIFIED_EVIDENCE": "Bằng chứng đã xác minh", "epistemic.CONFIRMED_INCIDENT": "Sự cố đã xác nhận",
  "model.loaded": "Đã nạp", "model.not_loaded_lite": "Chưa nạp (Lite)", "model.not_loaded": "Chưa nạp",
  "conn.connected": "Đã kết nối MIRA Core", "conn.unreachable": "Không kết nối được MIRA Core", "conn.checking": "Đang kiểm tra kết nối…",
  "dir.request": "Yêu cầu", "dir.response": "Phản hồi",
  "common.retry": "Thử lại", "common.close": "Đóng", "common.copy": "Sao chép", "common.copied": "Đã sao chép", "common.loading": "Đang tải…", "common.none": "Chưa ghi nhận", "common.notReported": "Hub chưa nhận được thông tin này",
  "common.sampleData": "Dữ liệu mẫu", "common.search": "Tìm kiếm", "common.cancel": "Hủy", "common.openFullPage": "Mở toàn trang", "common.showMore": "Xem thêm", "common.back": "Quay lại",
  "common.error.load": "Không tải được dữ liệu này.", "common.events": "sự kiện", "common.event": "sự kiện",
  "group.workspace": "Không gian làm việc", "group.protection": "Bảo vệ", "group.intelligence": "Tri thức", "group.system": "Hệ thống",
  "nav.overview": "Tổng quan", "nav.activity": "Hoạt động", "nav.inbox": "Hộp thư bảo mật", "nav.investigation": "Điều tra", "nav.ai": "Kết nối AI", "nav.web": "Web & Phần mềm", "nav.policies": "Chính sách",
  "nav.knowledge": "Tri thức", "nav.runtime": "Vận hành", "nav.settings": "Cài đặt", "nav.diagnostics": "Chẩn đoán",
  "nav.desc.overview": "MIRA bảo vệ gì và điều gì cần bạn xử lý", "nav.desc.activity": "Mọi quyết định của MIRA, mới nhất trước", "nav.desc.inbox": "Những việc MIRA gom lại để bạn xem xét",
  "nav.desc.ai": "Lệnh gọi công cụ AI, phê duyệt và nhiệm vụ của tác tử", "nav.desc.web": "Trang web và phần mềm MIRA đã đánh giá", "nav.desc.policies": "Quy tắc, mô phỏng và các bề mặt bảo vệ",
  "nav.desc.knowledge": "Bằng chứng, nguồn và đồ thị tri thức", "nav.desc.runtime": "Mô hình, cấu hình và tài nguyên", "nav.desc.settings": "Giao diện, ngôn ngữ và hỗ trợ tiếp cận", "nav.desc.diagnostics": "Nhật ký, số đo và dấu vết",
  "preset.personal": "Cá nhân", "preset.developer": "Nhà phát triển", "preset.admin": "Quản trị", "preset.research": "Nghiên cứu", "preset.label": "Không gian",
  "shell.search": "Tìm kiếm", "shell.searchPlaceholder": "Tìm trang và máy chủ gần đây", "shell.skip": "Chuyển tới nội dung", "shell.proto": "Bản mẫu", "shell.language": "Ngôn ngữ", "shell.navigation": "Điều hướng chính",
  "reason.ALLOW_DETERMINISTIC_CLEAN": "Không có quy tắc nào khớp", "reason.DENY_HOST_DENYLISTED": "Đích đến nằm trong danh sách chặn", "reason.DENY_SECRET_EXPOSURE_OUTBOUND": "Yêu cầu chứa giá trị giống khóa bí mật",
  "reason.DENY_PROMPT_INJECTION_DETECTED": "Nội dung giống nỗ lực chèn lệnh vào AI", "reason.DENY_CONFIRMED_VULNERABLE_VERSION": "Phiên bản phần mềm có lỗ hổng đã xác nhận",
  "reason.WARN_FLAG_DECOMPRESSION_UNAVAILABLE": "Không thể kiểm tra nội dung nén", "reason.WARN_FLAG_OVERSIZED_PAYLOAD": "Dữ liệu quá lớn để kiểm tra đầy đủ",
  "reason.WARN_MODEL_CONTENT_SUSPICIOUS": "Mô hình AI đánh dấu nội dung đáng ngờ (chỉ để tham khảo)", "reason.DENY_OUT_OF_SCOPE_DOMAIN": "Đích đến nằm ngoài phạm vi nhiệm vụ cho phép",
};
const DICTS: Record<Locale, Dict> = { en: { ...EN }, vi: { ...VI } };

/** Directions/pages add their own strings (both locales) without touching the shared dictionary. */
export function registerStrings(en: Dict, vi: Dict): void { Object.assign(DICTS.en, en); Object.assign(DICTS.vi, vi); }

export function hasKey(locale: Locale, key: string): boolean { return key in DICTS[locale]; }
export function allKeys(locale: Locale): string[] { return Object.keys(DICTS[locale]); }

/** t3("en","x {n}",{n:2}). A missing key returns the key itself (visible in review, never blank). */
export function t3(locale: Locale, key: string, vars?: Record<string, string | number>): string {
  let s = DICTS[locale][key] ?? DICTS.en[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
  return s;
}

/** Plain-language sentence for a reason code; unknown codes fall back to the raw code. */
export function reasonText(locale: Locale, code: string): string {
  const k = `reason.${code}`; return DICTS[locale][k] ?? DICTS.en[k] ?? code;
}
export function outcomeText(locale: Locale, raw?: string | null): string {
  if (!raw) return "—"; const k = `outcome.${raw}`; return DICTS[locale][k] ?? DICTS.en[k] ?? raw;
}
