import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ServiceProvidersPage } from './ServiceProvidersPage';
import { ApiClient, ApiError } from '../../api';
import { renderWithRole } from '../../test/testUtils';

describe('ServiceProvidersPage role visibility & DUPLICATE_PROVIDER UX (AC-39.1, BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(ApiClient, 'getServiceProviders').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 1,
      total_pages: 1,
      items: [
        {
          id: 1,
          name: 'EVN Hà Nội',
          service_type: 'ELECTRIC',
          contact: '19001288',
          is_active: true,
        },
      ],
    });
    vi.spyOn(ApiClient, 'getUtilityPayments').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 0,
      total_pages: 0,
      items: [],
    });
    vi.spyOn(ApiClient, 'getProviderSettlements').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 0,
      total_pages: 0,
      items: [],
    });
  });

  it('renders BQT in read-only mode (no add provider button, no utility-payments tab) (AC-39.1)', async () => {
    renderWithRole(<ServiceProvidersPage />, 'BQT');

    expect(await screen.findByText('EVN Hà Nội')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Thêm nhà cung cấp/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Biên lai thu hộ/i })).not.toBeInTheDocument();
  });

  it('restricts TREASURER to utility-payments tab without calling /service-providers or /provider-settlements (AC-39.1)', async () => {
    const provSpy = vi.spyOn(ApiClient, 'getServiceProviders');
    const settleSpy = vi.spyOn(ApiClient, 'getProviderSettlements');
    const upSpy = vi.spyOn(ApiClient, 'getUtilityPayments');

    renderWithRole(<ServiceProvidersPage />, 'TREASURER');

    await waitFor(() => expect(upSpy).toHaveBeenCalled());
    expect(provSpy).not.toHaveBeenCalled();
    expect(settleSpy).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: /Thêm nhà cung cấp/i })).not.toBeInTheDocument();
  });

  it('allows ACCOUNTANT to create provider and focuses name input on 409 DUPLICATE_PROVIDER (AC-39.1, BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05)', async () => {
    const user = userEvent.setup();
    vi.spyOn(ApiClient, 'createServiceProvider').mockRejectedValueOnce(
      new ApiError('DUPLICATE_PROVIDER', 'Nhà cung cấp EVN Hà Nội đã tồn tại.', 409)
    );

    renderWithRole(<ServiceProvidersPage />, 'ACCOUNTANT');

    await user.click(await screen.findByRole('button', { name: /Thêm nhà cung cấp/i }));
    const nameInput = screen.getByLabelText(/Tên nhà cung cấp/i);
    await user.type(nameInput, 'EVN Hà Nội');
    await user.click(screen.getByRole('button', { name: /Lưu nhà cung cấp/i }));

    await waitFor(() => {
      expect(screen.getAllByText('Nhà cung cấp EVN Hà Nội đã tồn tại.').length).toBeGreaterThan(0);
      expect(document.activeElement).toBe(nameInput);
    });
  });
});
