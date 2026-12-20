import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { FeeExemptionsPage } from './FeeExemptionsPage';
import { ApiClient } from '../../api';
import { renderWithRole } from '../../test/testUtils';

describe('FeeExemptionsPage validation bounds (AC-16.1, AC-16.2, BUG_FE_US_01_MISSING_CLIENT_VALIDATION_BOUNDS_03)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(ApiClient, 'getHouseholds').mockResolvedValue({
      page: 1,
      page_size: 100,
      total: 1,
      total_pages: 1,
      items: [
        {
          id: 1,
          household_code: 'H-A101',
          apartment_id: 1,
          apartment_code: 'A101',
          head_name: 'Nguyễn Văn A',
          member_count: 2,
          status: 'ACTIVE',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
    });
    vi.spyOn(ApiClient, 'getFeeTypes').mockResolvedValue({
      page: 1,
      page_size: 100,
      total: 1,
      total_pages: 1,
      items: [
        {
          id: 2,
          code: 'PQL',
          name: 'Phí quản lý',
          fee_group: 'MANAGEMENT',
          calc_method: 'PER_M2',
          unit_label: 'm2',
          is_mandatory: true,
          is_pass_through: false,
          cycle: 'MONTHLY',
          status: 'ACTIVE',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
    });
    vi.spyOn(ApiClient, 'getBillingPeriods').mockResolvedValue({
      page: 1,
      page_size: 100,
      total: 0,
      total_pages: 0,
      items: [],
    });
    vi.spyOn(ApiClient, 'getFeeExemptions').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 0,
      total_pages: 0,
      items: [],
    });
  });

  it('rejects discount_value < 0.01, PERCENT > 100, and validTo < validFrom on client before calling API (AC-16.1)', async () => {
    const user = userEvent.setup();
    const createSpy = vi.spyOn(ApiClient, 'createFeeExemption').mockResolvedValue({
      id: 100,
      household_id: 1,
      fee_type_id: 2,
      discount_type: 'PERCENT',
      discount_value: 50,
      valid_from: '2026-04-01',
      decision_no: 'QD-01',
      reason: 'Chính sách',
      status: 'PENDING',
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    });

    renderWithRole(<FeeExemptionsPage />, 'ACCOUNTANT');

    await user.click(await screen.findByRole('button', { name: /Đề xuất miễn giảm/i }));

    const form = screen.getByLabelText(/Số quyết định/i).closest('form')!;
    const selects = form.querySelectorAll('select');
    // selects[0] = household, selects[1] = feeType, selects[2] = discountType
    fireEvent.change(selects[0], { target: { value: '1' } });
    fireEvent.change(selects[1], { target: { value: '2' } });

    const valueInput = screen.getByLabelText(/Mức giảm \(%\)/i);
    const validFromInput = screen.getByLabelText(/Hiệu lực từ ngày/i);
    const validToInput = screen.getByLabelText(/Hiệu lực đến ngày/i);
    const decisionInput = screen.getByLabelText(/Số quyết định/i);
    const reasonInput = screen.getByLabelText(/Lý do miễn giảm/i);

    await user.type(decisionInput, 'QĐ-01/2026');
    await user.type(reasonInput, 'Hộ chính sách');

    // 1. discount_value < 0.01
    fireEvent.change(valueInput, { target: { value: '0.005' } });
    fireEvent.submit(form);
    expect(await screen.findByText(/phải từ 0\.01 đến 100/i)).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();

    // 2. PERCENT > 100
    fireEvent.change(valueInput, { target: { value: '120' } });
    fireEvent.submit(form);
    expect(await screen.findByText(/không được vượt quá 100%/i)).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();

    // 3. validTo < validFrom
    fireEvent.change(valueInput, { target: { value: '50' } });
    fireEvent.change(validFromInput, { target: { value: '2026-05-10' } });
    fireEvent.change(validToInput, { target: { value: '2026-05-01' } });
    fireEvent.submit(form);
    expect(
      await screen.findByText(/Ngày kết thúc hiệu lực không được nhỏ hơn ngày bắt đầu/i)
    ).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();

    // 4. Valid submission succeeds
    fireEvent.change(validToInput, { target: { value: '2026-12-31' } });
    fireEvent.submit(form);
    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          household_id: 1,
          fee_type_id: 2,
          discount_type: 'PERCENT',
          discount_value: 50,
          decision_no: 'QĐ-01/2026',
        })
      );
    });
  });
});
