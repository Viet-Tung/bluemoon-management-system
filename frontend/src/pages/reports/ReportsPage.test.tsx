import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, fireEvent } from '@testing-library/react';
import { ReportsPage } from './ReportsPage';
import { ApiClient } from '../../api';
import { renderWithRole } from '../../test/testUtils';

describe('ReportsPage role tabs & date range validation (AC-42.1, BUG_FE_US_01_MISSING_CLIENT_VALIDATION_BOUNDS_03)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(ApiClient, 'getBillingPeriods').mockResolvedValue({
      page: 1,
      page_size: 100,
      total: 0,
      total_pages: 0,
      items: [],
    });
    vi.spyOn(ApiClient, 'getFeeTypes').mockResolvedValue({
      page: 1,
      page_size: 100,
      total: 0,
      total_pages: 0,
      items: [],
    });
    vi.spyOn(ApiClient, 'getDonationCampaigns').mockResolvedValue({
      page: 1,
      page_size: 100,
      total: 0,
      total_pages: 0,
      items: [],
    });
    vi.spyOn(ApiClient, 'getRevenueReport').mockResolvedValue({
      rows: [],
      total_receivable: 1500000,
      total_collected: 1500000,
      management_collected: 1000000,
      utility_collected: 300000,
      donation_collected: 200000,
    });
  });

  it('shows Demographics tab for BQT and hides it for ACCOUNTANT (AC-42.1)', async () => {
    const { unmount } = renderWithRole(<ReportsPage />, 'BQT');
    expect(await screen.findByRole('button', { name: /Cơ cấu nhân khẩu/i })).toBeInTheDocument();
    unmount();

    renderWithRole(<ReportsPage />, 'ACCOUNTANT');
    await waitFor(() => expect(ApiClient.getRevenueReport).toHaveBeenCalled());
    expect(screen.queryByRole('button', { name: /Cơ cấu nhân khẩu/i })).not.toBeInTheDocument();
  });

  it('blocks Revenue API fetch and displays error when from > to (AC-42.1)', async () => {
    const revSpy = vi.spyOn(ApiClient, 'getRevenueReport');
    const { container } = renderWithRole(<ReportsPage />, 'ACCOUNTANT');

    await waitFor(() => expect(revSpy).toHaveBeenCalledTimes(1));

    const dateInputs = container.querySelectorAll('input[type="date"]');
    expect(dateInputs.length).toBeGreaterThanOrEqual(2);

    fireEvent.change(dateInputs[0], { target: { value: '2026-06-15' } });
    fireEvent.change(dateInputs[1], { target: { value: '2026-06-01' } });

    expect(
      await screen.findByText(/Ngày bắt đầu không được lớn hơn ngày kết thúc/i)
    ).toBeInTheDocument();
  });
});
