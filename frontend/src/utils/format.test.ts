import { describe, it, expect, vi, afterEach } from 'vitest';
import {
  formatVND,
  computeInvoiceCurrentDue,
  computeInvoiceCurrentRemaining,
  formatDateTimeVN,
  getTodayISO,
  calculateAgeFromDob,
  generateIdempotencyKey,
  triggerBlobDownload,
  formatProposedFieldLabel,
  formatProposedFieldValue,
  formatProposedSummary,
} from './format';

describe('utils/format (US-17, US-26, US-42)', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  describe('formatVND (AC-17.1, AC-42.1)', () => {
    it('formats zero, positive, negative, and rounded decimal amounts in VNĐ', () => {
      expect(formatVND(0)).toBe('0 đ');
      expect(formatVND(1500000)).toBe(`${(1500000).toLocaleString('vi-VN')} đ`);
      expect(formatVND(-250000)).toBe(`${(-250000).toLocaleString('vi-VN')} đ`);
      expect(formatVND(1234.6)).toBe(`${(1235).toLocaleString('vi-VN')} đ`);
      expect(formatVND(1234.4)).toBe(`${(1234).toLocaleString('vi-VN')} đ`);
    });

    it('returns placeholder for null or undefined', () => {
      expect(formatVND(null)).toBe('---');
      expect(formatVND(undefined)).toBe('---');
    });
  });

  describe('computeInvoiceCurrentDue & computeInvoiceCurrentRemaining (AC-17.1)', () => {
    it('applies credit to previous_debt first before reducing current period due', () => {
      expect(
        computeInvoiceCurrentDue({
          previous_debt: 300000,
          credit_applied: 100000,
          total_due: 700000,
        })
      ).toBe(500000);

      expect(
        computeInvoiceCurrentDue({
          previous_debt: 100000,
          credit_applied: 250000,
          total_due: 400000,
        })
      ).toBe(400000);

      expect(
        computeInvoiceCurrentDue({
          previous_debt: 500000,
          credit_applied: 0,
          total_due: 200000,
        })
      ).toBe(0);
    });

    it('computes remaining amount from PAID status, item breakdown, or fallback totals', () => {
      expect(
        computeInvoiceCurrentRemaining({
          previous_debt: 0,
          credit_applied: 0,
          total_due: 500000,
          paid_amount: 0,
          status: 'PAID',
        })
      ).toBe(0);

      expect(
        computeInvoiceCurrentRemaining({
          previous_debt: 0,
          credit_applied: 0,
          total_due: 0,
          paid_amount: 0,
          status: 'UNPAID',
        })
      ).toBe(0);

      expect(
        computeInvoiceCurrentRemaining({
          previous_debt: 100000,
          credit_applied: 50000,
          total_due: 400000,
          paid_amount: 100000,
          status: 'PARTIAL',
          items: [
            { net_amount: 200000, credit_applied: 50000, paid_amount: 100000 },
            { net_amount: 150000, credit_applied: 0, paid_amount: 200000 },
          ],
        })
      ).toBe(50000);

      expect(
        computeInvoiceCurrentRemaining({
          previous_debt: 200000,
          credit_applied: 50000,
          total_due: 600000,
          paid_amount: 150000,
          status: 'PARTIAL',
        })
      ).toBe(300000);
    });
  });

  describe('date helpers (US-26, AC-04.1)', () => {
    it('formatDateTimeVN handles valid ISO strings, invalid strings, and null/undefined', () => {
      expect(formatDateTimeVN(null)).toBe('---');
      expect(formatDateTimeVN(undefined)).toBe('---');
      expect(formatDateTimeVN('')).toBe('---');
      expect(formatDateTimeVN('not-a-date')).toBe('not-a-date');
      const formatted = formatDateTimeVN('2026-05-15T08:30:00Z');
      expect(formatted).toContain('2026');
    });

    it('getTodayISO returns YYYY-MM-DD for local date', () => {
      vi.useFakeTimers();
      vi.setSystemTime(new Date(2026, 3, 7, 10, 0, 0));
      expect(getTodayISO()).toBe('2026-04-07');
    });

    it('calculateAgeFromDob handles before/after birthday, invalid date, and null', () => {
      vi.useFakeTimers();
      vi.setSystemTime(new Date(2026, 4, 15, 12, 0, 0)); // 2026-05-15
      expect(calculateAgeFromDob(null)).toBeNull();
      expect(calculateAgeFromDob(undefined)).toBeNull();
      expect(calculateAgeFromDob('invalid-date')).toBeNull();
      expect(calculateAgeFromDob('2012-05-14')).toBe(14);
      expect(calculateAgeFromDob('2012-05-15')).toBe(14);
      expect(calculateAgeFromDob('2012-05-16')).toBe(13);
      expect(calculateAgeFromDob('2012-08-01')).toBe(13);
    });
  });

  describe('generateIdempotencyKey (AC-19.7, OpenAPI IdempotencyKey 8..100)', () => {
    it('uses crypto.randomUUID when available and returns 8..100 chars', () => {
      const key = generateIdempotencyKey();
      expect(key.length).toBeGreaterThanOrEqual(8);
      expect(key.length).toBeLessThanOrEqual(100);
    });

    it('falls back to UUID v4 generator when crypto.randomUUID is unavailable', () => {
      const origCrypto = globalThis.crypto;
      Object.defineProperty(globalThis, 'crypto', {
        value: {},
        configurable: true,
      });
      try {
        const key = generateIdempotencyKey();
        expect(key).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
      } finally {
        Object.defineProperty(globalThis, 'crypto', {
          value: origCrypto,
          configurable: true,
        });
      }
    });
  });

  describe('triggerBlobDownload (US-19, US-42)', () => {
    it('opens blob URL in a new tab when allowed and revokes URL after timeout', () => {
      vi.useFakeTimers();
      const createObjectURL = vi.fn().mockReturnValue('blob:mock-url');
      const revokeObjectURL = vi.fn();
      URL.createObjectURL = createObjectURL;
      URL.revokeObjectURL = revokeObjectURL;
      const openSpy = vi.spyOn(window, 'open').mockReturnValue({} as Window);

      const blob = new Blob(['pdf-content'], { type: 'application/pdf' });
      triggerBlobDownload(blob, 'receipt.pdf', true);

      expect(createObjectURL).toHaveBeenCalledWith(blob);
      expect(openSpy).toHaveBeenCalledWith('blob:mock-url', '_blank', 'noopener,noreferrer');

      vi.advanceTimersByTime(60_000);
      expect(revokeObjectURL).toHaveBeenCalledWith('blob:mock-url');
    });

    it('falls back to anchor download when popup is blocked or openInNewTab is false', () => {
      vi.useFakeTimers();
      URL.createObjectURL = vi.fn().mockReturnValue('blob:fallback-url');
      URL.revokeObjectURL = vi.fn();
      vi.spyOn(window, 'open').mockReturnValue(null);
      const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

      triggerBlobDownload(new Blob(['excel']), 'report.xlsx', true);
      expect(clickSpy).toHaveBeenCalledTimes(1);

      triggerBlobDownload(new Blob(['excel']), 'report2.xlsx', false);
      expect(clickSpy).toHaveBeenCalledTimes(2);
    });
  });

  describe('proposed change request formatters (US-34)', () => {
    it('formats labels, values, cleared fields, and summaries accurately', () => {
      expect(formatProposedFieldLabel('email')).toBe('Email');
      expect(formatProposedFieldLabel('custom_field')).toBe('custom_field');

      expect(formatProposedFieldValue('email', undefined)).toBe('---');
      expect(formatProposedFieldValue('email', null)).toBe('Đã xóa / để trống');
      expect(formatProposedFieldValue('email', '')).toBe('Đã xóa / để trống');
      expect(formatProposedFieldValue('gender', 'NAM')).toBe('Nam');
      expect(formatProposedFieldValue('gender', 'UNKNOWN')).toBe('UNKNOWN');
      expect(formatProposedFieldValue('phone', '0901234567')).toBe('0901234567');

      expect(formatProposedSummary(null)).toBe('---');
      expect(formatProposedSummary({})).toBe('Không có dữ liệu chi tiết');
      expect(
        formatProposedSummary({
          phone: '0912345678',
          email: '',
          custom_attr: null,
          ignored: undefined,
        })
      ).toBe('Số điện thoại: 0912345678 · Xóa email · Xóa custom_attr');
    });
  });
});
