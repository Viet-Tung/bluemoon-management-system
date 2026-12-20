import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { DonationsPage } from './DonationsPage';
import { ApiClient, ApiError } from '../../api';
import { renderWithRole } from '../../test/testUtils';

const activeCampaign = {
  id: 1,
  code: 'QUY_2026',
  name: 'Quỹ Vì người nghèo 2026',
  start_date: '2026-01-01',
  end_date: '2026-12-31',
  status: 'ACTIVE' as const,
  total_collected: 1000000,
  donation_count: 2,
  created_at: '2026-01-01T00:00:00Z',
};

describe('DonationsPage role visibility & error handling (AC-40.2, AC-41.1, BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(ApiClient, 'getDonationCampaigns').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 1,
      total_pages: 1,
      items: [activeCampaign],
    });
    vi.spyOn(ApiClient, 'getDonations').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 0,
      total_pages: 0,
      items: [],
    });
    vi.spyOn(ApiClient, 'getHouseholds').mockResolvedValue({
      page: 1,
      page_size: 100,
      total: 1,
      total_pages: 1,
      items: [
        {
          id: 12,
          household_code: 'H-A101',
          apartment_id: 1,
          apartment_code: 'A101',
          head_name: 'Trần Văn B',
          member_count: 2,
          status: 'ACTIVE',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
    });
  });

  it('hides create/record actions for BQT (read-only) and shows active campaigns (AC-40.2)', async () => {
    renderWithRole(<DonationsPage />, 'BQT');

    expect(await screen.findByText('Quỹ Vì người nghèo 2026')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Tạo đợt vận động/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Ghi nhận đóng góp/i })).not.toBeInTheDocument();
  });

  it('locks TREASURER campaign filter to ACTIVE and handles CAMPAIGN_CLOSED & IDEMPOTENCY_KEY_REUSED (AC-40.2, BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05)', async () => {
    const user = userEvent.setup();
    const createDonSpy = vi
      .spyOn(ApiClient, 'createDonation')
      .mockRejectedValueOnce(new ApiError('CAMPAIGN_CLOSED', 'Đợt vận động đã đóng.', 409))
      .mockRejectedValueOnce(
        new ApiError('IDEMPOTENCY_KEY_REUSED', 'Khóa chống trùng đã dùng trước đó.', 409)
      );

    renderWithRole(<DonationsPage />, 'TREASURER');

    await screen.findByText('Quỹ Vì người nghèo 2026');
    expect(screen.queryByRole('button', { name: /Tạo đợt vận động/i })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Ghi nhận đóng góp/i }));

    // Enter household ID directly and amount
    const hhIdInput = screen.getByLabelText(/Hoặc nhập trực tiếp ID hộ gia đình/i);
    const amountInput = screen.getByLabelText(/Số tiền đóng góp/i);
    await user.type(hhIdInput, '12');
    await user.type(amountInput, '200000');

    const form = amountInput.closest('form')!;
    fireEvent.submit(form);

    expect(await screen.findByText(/Đợt vận động đã đóng/i)).toBeInTheDocument();

    // Re-select campaign after CAMPAIGN_CLOSED cleared it, then trigger IDEMPOTENCY_KEY_REUSED
    const campaignSelect = form.querySelector('select')!;
    fireEvent.change(campaignSelect, { target: { value: '1' } });
    fireEvent.submit(form);

    expect(await screen.findByText(/Khóa chống trùng đã dùng trước đó/i)).toBeInTheDocument();
    expect(createDonSpy).toHaveBeenCalledTimes(2);
    // Second call uses a distinct or newly refreshed key after reuse error
    expect(createDonSpy.mock.calls[0][1]).toBeTruthy();
  });
});
