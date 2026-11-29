// WP2-owned (after K0). Prefixes: ws.* and reason.*  (reason-code sentences for every code present in the lab data).
export const EN_WS: Record<string, string> = {
  "reason.ALLOW_DETERMINISTIC_CLEAN": "No policy rule matched",
  "reason.DENY_HOST_DENYLISTED": "Destination is on the blocklist",
  "reason.DENY_SECRET_EXPOSURE_OUTBOUND": "Request contained a secret-like value",
  "reason.DENY_PROMPT_INJECTION_DETECTED": "Content looked like a prompt-injection attempt",
  "reason.DENY_CONFIRMED_VULNERABLE_VERSION": "Software version has a confirmed vulnerability",
  "reason.WARN_FLAG_DECOMPRESSION_UNAVAILABLE": "Compressed content could not be inspected",
  "reason.WARN_FLAG_OVERSIZED_PAYLOAD": "Payload was too large to inspect fully",
  "reason.WARN_MODEL_CONTENT_SUSPICIOUS": "The AI model flagged the content as suspicious (advisory only)",
  "reason.DENY_OUT_OF_SCOPE_DOMAIN": "Destination is outside the task's allowed scope",
};

export const VI_WS: Record<string, string> = {
  "reason.ALLOW_DETERMINISTIC_CLEAN": "Không có quy tắc nào khớp",
  "reason.DENY_HOST_DENYLISTED": "Đích đến nằm trong danh sách chặn",
  "reason.DENY_SECRET_EXPOSURE_OUTBOUND": "Yêu cầu chứa giá trị giống khóa bí mật",
  "reason.DENY_PROMPT_INJECTION_DETECTED": "Nội dung giống nỗ lực chèn lệnh vào AI",
  "reason.DENY_CONFIRMED_VULNERABLE_VERSION": "Phiên bản phần mềm có lỗ hổng đã xác nhận",
  "reason.WARN_FLAG_DECOMPRESSION_UNAVAILABLE": "Không thể kiểm tra nội dung nén",
  "reason.WARN_FLAG_OVERSIZED_PAYLOAD": "Dữ liệu quá lớn để kiểm tra đầy đủ",
  "reason.WARN_MODEL_CONTENT_SUSPICIOUS": "Mô hình AI đánh dấu nội dung đáng ngờ (chỉ để tham khảo)",
  "reason.DENY_OUT_OF_SCOPE_DOMAIN": "Đích đến nằm ngoài phạm vi nhiệm vụ cho phép",
};
