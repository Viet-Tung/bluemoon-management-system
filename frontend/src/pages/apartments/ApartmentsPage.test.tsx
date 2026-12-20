import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApartmentsPage } from './ApartmentsPage';
import { ApiClient, ApiError } from '../../api';
import { renderWithRole } from '../../test/testUtils';

describe('ApartmentsPage validation & confirmation flows (AC-01.1, AC-03.1, BUG_FE_US_01_MISSING_CLIENT_VALIDATION_BOUNDS_03)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(ApiClient, 'getApartments').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 1,
      total_pages: 1,
      items: [
        {
          id: 1,
          code: 'A101',
          address: 'Tầng 1, Tòa A',
          floor: 1,
          area_m2: 75,
          status: 'ACTIVE',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
    });
    vi.spyOn(ApiClient, 'getHouseholds').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 1,
      total_pages: 1,
      items: [
        {
          id: 10,
          household_code: 'H-A101-01',
          apartment_id: 1,
          apartment_code: 'A101',
          head_name: 'Nguyễn Văn A',
          member_count: 3,
          status: 'ACTIVE',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
    });
  });

  it('enforces floor ∈ [0, 32767] and area_m2 ∈ [0.01, 999999.99] client bounds (AC-01.1)', async () => {
    const user = userEvent.setup();
    const createSpy = vi.spyOn(ApiClient, 'createApartment').mockResolvedValue({
      id: 2,
      code: 'A102',
      address: 'Tầng 2',
      floor: 2,
      area_m2: 80,
      status: 'ACTIVE',
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    });

    renderWithRole(<ApartmentsPage />, 'BQT');

    await user.click(await screen.findByRole('button', { name: /Thêm căn hộ/i }));

    const codeInput = screen.getByLabelText(/Mã căn hộ/i);
    const addrInput = screen.getByLabelText(/Địa chỉ căn hộ/i);
    const floorInput = screen.getByLabelText(/Số tầng/i);
    const areaInput = screen.getByLabelText(/Diện tích/i);
    const form = codeInput.closest('form')!;

    expect(floorInput).toHaveAttribute('min', '0');
    expect(floorInput).toHaveAttribute('max', '32767');
    expect(areaInput).toHaveAttribute('min', '0.01');
    expect(areaInput).toHaveAttribute('max', '999999.99');

    await user.type(codeInput, 'A102');
    await user.type(addrInput, 'Tầng 2, Tòa A');

    // Out-of-bounds floor > 32767
    fireEvent.change(floorInput, { target: { value: '40000' } });
    fireEvent.submit(form);
    expect(
      await screen.findByText(/Số tầng phải là số nguyên từ 0 đến 32767/i)
    ).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();

    // Valid floor, out-of-bounds area > 999999.99
    fireEvent.change(floorInput, { target: { value: '10' } });
    fireEvent.change(areaInput, { target: { value: '1000000' } });
    fireEvent.submit(form);
    expect(
      await screen.findByText(/Diện tích sàn phải từ 0.01 đến 999999.99/i)
    ).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();

    // Valid floor & area submits cleanly
    fireEvent.change(areaInput, { target: { value: '85.5' } });
    fireEvent.submit(form);
    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          code: 'A102',
          floor: 10,
          area_m2: 85.5,
        })
      );
    });
  });

  it('displays DEBT_CONFIRMATION_REQUIRED warning and retries with confirm_with_debt (AC-03.1)', async () => {
    const user = userEvent.setup();
    const deactivateSpy = vi
      .spyOn(ApiClient, 'deactivateHousehold')
      .mockRejectedValueOnce(
        new ApiError(
          'DEBT_CONFIRMATION_REQUIRED',
          'Hộ vẫn còn công nợ 500.000 đ chưa thanh toán.',
          409,
          [{ field: 'confirm_with_debt', message: 'Cần xác nhận còn nợ' }]
        )
      )
      .mockResolvedValueOnce({
        id: 10,
        household_code: 'H-A101-01',
        apartment_id: 1,
        member_count: 3,
        status: 'INACTIVE',
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
      });

    renderWithRole(<ApartmentsPage />, 'BQT', { initialEntries: ['/apartments?tab=households'] });

    const deactivateBtn = await screen.findByTitle(/Ngừng quản lý hộ/i);
    await user.click(deactivateBtn);

    const reasonInput = screen.getByLabelText(/Lý do ngừng quản lý/i);
    await user.type(reasonInput, 'Chuyển đi nơi khác');

    const form = reasonInput.closest('form')!;
    fireEvent.submit(form);

    expect(
      (await screen.findAllByText(/Hộ vẫn còn công nợ 500\.000 đ chưa thanh toán/i)).length
    ).toBeGreaterThan(0);

    const debtCheckbox = screen.getByRole('checkbox');
    await user.click(debtCheckbox);
    fireEvent.submit(form);

    await waitFor(() => {
      expect(deactivateSpy).toHaveBeenLastCalledWith(
        10,
        expect.objectContaining({
          reason: 'Chuyển đi nơi khác',
          confirm_with_debt: true,
        })
      );
    });
  });
});
