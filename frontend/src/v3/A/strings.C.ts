import { registerStrings } from "../i18n";

// WORKER C strings (Investigation + AI Connections polish). Keys: a.inv.* (new ones) / a.aic.*. Both locales required.
registerStrings({
  // Investigation
  "a.inv.sum": "{host}: {verdict}. {reason}.", "a.inv.sumNoReason": "{host}: {verdict}.",
  "a.inv.receipt": "Enforcement receipt", "a.inv.receiptHint": "What actually happened to the traffic, as recorded by MIRA.",
  "a.inv.rcpt.FORWARDED": "The request was sent to its destination.",
  "a.inv.rcpt.DELIVERED_TO_CLIENT": "The destination's response was delivered to the client.",
  "a.inv.rcpt.BLOCKED_BEFORE_UPSTREAM": "The request was stopped before it left this computer. Nothing reached the destination.",
  "a.inv.rcpt.WITHHELD_FROM_CLIENT": "The destination replied, but MIRA withheld the response from the client.",
  "a.inv.rcpt.HELD_WARN": "MIRA held this action because of a warning.",
  "a.inv.rcpt.ERROR_FAIL_CLOSED": "MIRA hit an error and failed closed: the action was not allowed.",
  "a.inv.rcpt.PASSTHROUGH_UNSUPPORTED": "This traffic type is not supported, so it passed through without inspection.",
  "a.inv.rcpt.unknown": "No enforcement outcome was recorded for this event.",
  "a.inv.policyHeading": "Decision basis", "a.inv.basisPolicy": "Decided by deterministic policy", "a.inv.basisEvidence": "Decided with verified evidence",
  // AI Connections
  "a.aic.summary": "{p} waiting for a decision · {a} agents · {t} active tasks",
  "a.aic.enforced": "Enforced", "a.aic.informs": "Informs only", "a.aic.notMediated": "Not mediated",
  "a.aic.waiting": "Waiting for you", "a.aic.waitingHint": "These actions are held. Nothing is sent on until a person decides.", "a.aic.nothingWaiting": "Nothing is waiting for a decision.",
  "a.aic.decided": "Decided", "a.aic.decidedCount": "{n} decided",
  "a.aic.lead": "{principal} wants to use {tool} on {scope} → {dest} (data: {cls}).",
  "a.aic.explain": "What each choice does", "a.aic.exApprove": "Approve once: allowed one time, for exactly this action.", "a.aic.exDeny": "Deny: the action is blocked.", "a.aic.exHeld": "Not decided yet: held, nothing is sent on.",
  "a.aic.noToolsHint": "Tool passports appear here once the gateway reviews a tool.", "a.aic.noAgentsHint": "Agents appear after they register with MIRA.", "a.aic.noTasksHint": "Tasks appear when an agent is given a scoped job.",
}, {
  "a.inv.sum": "{host}: {verdict}. {reason}.", "a.inv.sumNoReason": "{host}: {verdict}.",
  "a.inv.receipt": "Biên nhận thực thi", "a.inv.receiptHint": "Điều thực sự đã xảy ra với lưu lượng, theo ghi nhận của MIRA.",
  "a.inv.rcpt.FORWARDED": "Yêu cầu đã được gửi tới đích.",
  "a.inv.rcpt.DELIVERED_TO_CLIENT": "Phản hồi của đích đến đã được chuyển cho máy khách.",
  "a.inv.rcpt.BLOCKED_BEFORE_UPSTREAM": "Yêu cầu đã bị dừng trước khi rời khỏi máy này. Không có gì tới được đích.",
  "a.inv.rcpt.WITHHELD_FROM_CLIENT": "Đích đến đã phản hồi, nhưng MIRA giữ lại phản hồi, không chuyển cho máy khách.",
  "a.inv.rcpt.HELD_WARN": "MIRA tạm giữ hành động này vì có cảnh báo.",
  "a.inv.rcpt.ERROR_FAIL_CLOSED": "MIRA gặp lỗi và chặn an toàn: hành động không được cho phép.",
  "a.inv.rcpt.PASSTHROUGH_UNSUPPORTED": "Loại lưu lượng này chưa được hỗ trợ nên đã đi qua mà không được kiểm tra.",
  "a.inv.rcpt.unknown": "Sự kiện này không có ghi nhận kết quả thực thi.",
  "a.inv.policyHeading": "Cơ sở của quyết định", "a.inv.basisPolicy": "Quyết định bằng chính sách xác định", "a.inv.basisEvidence": "Quyết định có bằng chứng đã xác minh",
  "a.aic.summary": "{p} đang chờ quyết định · {a} tác tử · {t} nhiệm vụ đang hoạt động",
  "a.aic.enforced": "Được thực thi", "a.aic.informs": "Chỉ để tham khảo", "a.aic.notMediated": "Không qua trung gian",
  "a.aic.waiting": "Đang chờ bạn", "a.aic.waitingHint": "Các hành động này đang bị giữ lại. Không gì được gửi đi cho tới khi có người quyết định.", "a.aic.nothingWaiting": "Không có gì đang chờ quyết định.",
  "a.aic.decided": "Đã quyết định", "a.aic.decidedCount": "{n} đã quyết định",
  "a.aic.lead": "{principal} muốn dùng {tool} trên {scope} → {dest} (dữ liệu: {cls}).",
  "a.aic.explain": "Mỗi lựa chọn có tác dụng gì", "a.aic.exApprove": "Duyệt một lần: được phép đúng một lần, cho đúng hành động này.", "a.aic.exDeny": "Từ chối: hành động bị chặn.", "a.aic.exHeld": "Chưa quyết định: đang giữ lại, không gì được gửi đi.",
  "a.aic.noToolsHint": "Hộ chiếu công cụ xuất hiện ở đây khi cổng kết nối đã xem xét một công cụ.", "a.aic.noAgentsHint": "Tác tử xuất hiện sau khi đăng ký với MIRA.", "a.aic.noTasksHint": "Nhiệm vụ xuất hiện khi một tác tử được giao việc có phạm vi.",
});
