import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { CashierPage } from './CashierPage';
import { ApiClient, ApiError } from '../../api';
import { renderWithRole } from '../../test/testUtils';
import { CashierHousehold } from '../../types';

const mockHousehold: CashierHousehold = {
  household_id: 10,
  household_code: 'H-A101',
  apartment_code: 'A101',
  head_name: 'Nguyễn Văn An',
  total_debt: 300000,
  credit_balance: 0,
  unpaid_items: [
    {
      invoice_item_id: 501,
      invoice_id: 50,
      billing_period_id: 4,
      fee_type_id: 2,
      period_month: '2026-04-01',
      fee_name: 'Phí quản lý',
      net_amount: 300000,
      credit_applied: 0,
      paid_amount: 0,
      outstanding: 300000,
      due_date: '2026-04-15',
      days_overdue: 0,
      status: 'UNPAID',
    },
  ],
  unpaid_utility_bills: [],
  total_utility_debt: 0,
};

describe('CashierPage payment confirmation, idempotency, and date filters (AC-19.5, AC-19.7, BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(ApiClient, 'cashierSearch').mockResolvedValue([mockHousehold]);
    vi.spyOn(ApiClient, 'getPayments').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 0,
      total_pages: 0,
      items: [],
    });
    vi.spyOn(ApiClient, 'getUtilityPayments').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 0,
      total_pages: 0,
      items: [],
    });
  });

  it('handles OVERPAYMENT_CONFIRMATION_REQUIRED modal and retries with confirm_overpayment = true (AC-19.5)', async () => {
    const user = userEvent.setup();
    const createPaySpy = vi
      .spyOn(ApiClient, 'createPayment')
      .mockRejectedValueOnce(
        new ApiError(
          'OVERPAYMENT_CONFIRMATION_REQUIRED',
          'Khách nộp vượt 200.000 đ sẽ ghi nhận vào Số dư có.',
          409
        )
      )
      .mockResolvedValueOnce({
        id: 99,
        receipt_no: 'PT-2026-0099',
        household_id: 10,
        amount: 500000,
        allocated_amount: 300000,
        credit_amount: 200000,
        method: 'CASH',
        paid_at: '2026-04-10T10:00:00Z',
        collected_by: 1,
        status: 'VALID',
        print_count: 0,
        created_at: '2026-04-10T10:00:00Z',
        allocations: [{ invoice_item_id: 501, amount: 300000 }],
      });

    renderWithRole(<CashierPage />, 'TREASURER', { initialEntries: ['/cashier?q=A101'] });

    const amountInput = await screen.findByLabelText(/Tổng số tiền khách nộp/i);
    await user.clear(amountInput);
    await user.type(amountInput, '500000');

    await user.click(screen.getByRole('button', { name: /Xác nhận thu tiền & Xuất biên lai/i }));

    expect(
      await screen.findByText(/Xác nhận thu tiền vượt công nợ \(Nộp thừa\)/i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Xác nhận nộp thừa → Số dư có/i }));

    await waitFor(() => {
      expect(createPaySpy).toHaveBeenCalledTimes(2);
      expect(createPaySpy.mock.calls[0][0].confirm_overpayment).toBeFalsy();
      expect(createPaySpy.mock.calls[1][0].confirm_overpayment).toBe(true);
    });
  });

  it('regenerates Idempotency-Key and notifies user on 409 IDEMPOTENCY_KEY_REUSED (AC-19.7, BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05)', async () => {
    const user = userEvent.setup();
    const createPaySpy = vi.spyOn(ApiClient, 'createPayment').mockRejectedValueOnce(
      new ApiError(
        'IDEMPOTENCY_KEY_REUSED',
        'Idempotency-Key đã được dùng cho payload khác.',
        409
      )
    );

    renderWithRole(<CashierPage />, 'TREASURER', { initialEntries: ['/cashier?q=A101'] });

    await screen.findByLabelText(/Tổng số tiền khách nộp/i);
    const keyBefore = screen.getByText(/Mã chống trùng:/i).textContent;

    await user.click(screen.getByRole('button', { name: /Xác nhận thu tiền & Xuất biên lai/i }));

    expect(
      await screen.findByText(/Idempotency-Key đã được dùng cho payload khác/i)
    ).toBeInTheDocument();
    expect(createPaySpy).toHaveBeenCalledTimes(1);

    await waitFor(() => {
      expect(screen.getByText(/Mã chống trùng:/i).textContent).not.toBe(keyBefore);
    });
  });

  it('blocks receipts fetch when from > to date filter is invalid (BUG_FE_US_01_MISSING_CLIENT_VALIDATION_BOUNDS_03)', async () => {
    const user = userEvent.setup();
    const getPaymentsSpy = vi.spyOn(ApiClient, 'getPayments');

    renderWithRole(<CashierPage />, 'TREASURER');

    await user.click(screen.getByRole('button', { name: /Lịch sử Biên lai/i }));
    await waitFor(() => expect(getPaymentsSpy).toHaveBeenCalledTimes(1));

    const fromInput = screen.getByTitle('Từ ngày');
    const toInput = screen.getByTitle('Đến ngày');
    fireEvent.change(fromInput, { target: { value: '2026-05-20' } });
    fireEvent.change(toInput, { target: { value: '2026-05-01' } });

    expect(
      await screen.findByText(/Ngày bắt đầu lọc không được lớn hơn ngày kết thúc/i)
    ).toBeInTheDocument();
  });
});
