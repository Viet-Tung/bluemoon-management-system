export function formatVND(amount?: number | null): string {
  if (amount === undefined || amount === null) return '---';
  return `${Math.round(amount).toLocaleString('vi-VN')} đ`;
}

/**
 * Tính tổng tiền phải nộp thuộc **chính kỳ thu hiện tại** (sau miễn giảm và bù trừ số dư có áp dụng cho kỳ này).
 * Theo OpenAPI (AC-17.1), `previous_debt` được bù trừ từ `credit_applied` trước, phần dư mới trừ vào kỳ hiện tại.
 */
export function computeInvoiceCurrentDue(inv: {
  previous_debt: number;
  credit_applied: number;
  total_due: number;
}): number {
  return Math.max(0, inv.total_due - Math.max(0, inv.previous_debt - inv.credit_applied));
}

/**
 * Tính số tiền còn thiếu thuộc **chính kỳ thu hiện tại** của hóa đơn (OpenAPI AC-17.1).
 * `paid_amount` chỉ tính tiền đã gạch vào các `InvoiceItem` của kỳ này; nợ kỳ trước được gạch trực tiếp ở hóa đơn kỳ cũ.
 */
export function computeInvoiceCurrentRemaining(inv: {
  previous_debt: number;
  credit_applied: number;
  total_due: number;
  paid_amount: number;
  status?: string;
  items?: Array<{
    net_amount: number;
    credit_applied: number;
    paid_amount: number;
  }>;
}): number {
  if (inv.status === 'PAID' || inv.total_due <= 0) {
    return 0;
  }
  if (inv.items && inv.items.length > 0) {
    return inv.items.reduce(
      (sum, item) => sum + Math.max(0, item.net_amount - item.credit_applied - item.paid_amount),
      0
    );
  }
  return Math.max(0, computeInvoiceCurrentDue(inv) - inv.paid_amount);
}

export function formatDateTimeVN(iso?: string | null): string {
  if (!iso) return '---';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  return d.toLocaleString('vi-VN');
}

export function getTodayISO(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function calculateAgeFromDob(dobStr?: string | null): number | null {
  if (!dobStr) return null;
  const dob = new Date(dobStr);
  if (isNaN(dob.getTime())) return null;
  const today = new Date();
  let age = today.getFullYear() - dob.getFullYear();
  const m = today.getMonth() - dob.getMonth();
  if (m < 0 || (m === 0 && today.getDate() < dob.getDate())) {
    age--;
  }
  return age;
}

export function generateIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export function triggerBlobDownload(blob: Blob, filename: string, openInNewTab: boolean = true): void {
  const url = URL.createObjectURL(blob);
  if (openInNewTab) {
    const win = window.open(url, '_blank', 'noopener,noreferrer');
    if (!win) {
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
    }
  } else {
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export const CHANGE_REQUEST_TYPE_LABELS: Record<string, string> = {
  UPDATE_RESIDENT: 'Cập nhật thông tin nhân khẩu',
  ADD_RESIDENT: 'Đăng ký bổ sung nhân khẩu',
  UPDATE_HOUSEHOLD: 'Cập nhật thông tin hộ gia đình',
};

export const PROPOSED_FIELD_LABELS: Record<string, string> = {
  full_name: 'Họ và tên',
  date_of_birth: 'Ngày sinh',
  gender: 'Giới tính',
  cccd: 'Số CCCD/CMND',
  no_cccd_reason: 'Lý do chưa có CCCD',
  permanent_address: 'Địa chỉ thường trú',
  phone: 'Số điện thoại',
  email: 'Email',
  relationship_to_head: 'Quan hệ với chủ hộ',
  residence_status: 'Trạng thái cư trú',
  contact_phone: 'SĐT liên hệ hộ',
  contact_email: 'Email liên hệ hộ',
  note: 'Ghi chú',
};

const GENDER_LABELS: Record<string, string> = {
  NAM: 'Nam',
  NU: 'Nữ',
  KHAC: 'Khác',
};

const PROPOSED_CLEAR_LABELS: Record<string, string> = {
  full_name: 'Xóa họ và tên',
  date_of_birth: 'Xóa ngày sinh',
  gender: 'Xóa giới tính',
  cccd: 'Xóa số CCCD/CMND',
  no_cccd_reason: 'Xóa lý do chưa có CCCD',
  permanent_address: 'Xóa địa chỉ thường trú',
  phone: 'Xóa số điện thoại',
  email: 'Xóa email',
  relationship_to_head: 'Xóa quan hệ với chủ hộ',
  residence_status: 'Xóa trạng thái cư trú',
  contact_phone: 'Xóa SĐT liên hệ hộ',
  contact_email: 'Xóa email liên hệ hộ',
  note: 'Xóa ghi chú',
};

export function formatProposedFieldLabel(key: string): string {
  return PROPOSED_FIELD_LABELS[key] || key;
}

export function formatProposedFieldValue(key: string, val: unknown): string {
  if (val === undefined) return '---';
  if (val === null || val === '') return 'Đã xóa / để trống';
  if (key === 'gender') return GENDER_LABELS[String(val)] || String(val);
  return String(val);
}

export function formatProposedSummary(proposedData?: Record<string, unknown> | null): string {
  if (!proposedData || typeof proposedData !== 'object') return '---';
  const entries = Object.entries(proposedData).filter(([, val]) => val !== undefined);
  if (entries.length === 0) return 'Không có dữ liệu chi tiết';
  return entries
    .map(([k, v]) => {
      if (v === null || v === '') {
        return PROPOSED_CLEAR_LABELS[k] || `Xóa ${formatProposedFieldLabel(k).toLowerCase()}`;
      }
      return `${formatProposedFieldLabel(k)}: ${formatProposedFieldValue(k, v)}`;
    })
    .join(' · ');
}

