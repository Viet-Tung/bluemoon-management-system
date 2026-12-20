import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import { ResidentsPage } from './ResidentsPage';
import { ApiClient } from '../../api';
import { renderWithRole } from '../../test/testUtils';

describe('ResidentsPage status display (AC-05.1, DA_QUA_DOI & is_deleted)', () => {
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
    vi.spyOn(ApiClient, 'getHouseholdResidents').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: 2,
      total_pages: 1,
      items: [
        {
          id: 101,
          household_id: 1,
          full_name: 'Cụ Nguyễn Văn B',
          date_of_birth: '1940-05-01',
          gender: 'NAM',
          is_head: false,
          is_deleted: false,
          residence_status: 'DA_QUA_DOI',
          relationship_to_head: 'Ông nội',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
        {
          id: 102,
          household_id: 1,
          full_name: 'Nguyễn Văn Đã Xóa',
          date_of_birth: '1995-03-02',
          gender: 'NAM',
          is_head: false,
          is_deleted: true,
          residence_status: 'THUONG_TRU',
          relationship_to_head: 'Con',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
    });
  });

  it('displays DA_QUA_DOI badge and soft-deleted is_deleted badge while hiding resident events button for deleted rows (AC-05.1)', async () => {
    renderWithRole(<ResidentsPage />, 'BQT', { initialEntries: ['/residents?household_id=1'] });

    expect(await screen.findByText('Cụ Nguyễn Văn B')).toBeInTheDocument();
    expect(screen.getByText('Nguyễn Văn Đã Xóa')).toBeInTheDocument();

    // DA_QUA_DOI badge label rendered properly (not raw enum)
    expect(screen.getAllByText(/Đã qua đời/i).length).toBeGreaterThan(0);
    // Soft-deleted status badge rendered
    expect(screen.getByText('Đã xóa')).toBeInTheDocument();

    // Events button shown only for active (non-deleted) resident, NOT for is_deleted = true
    await waitFor(() => {
      const eventButtons = screen.getAllByTitle('Lịch sử & ghi nhận biến động cư trú');
      expect(eventButtons).toHaveLength(1);
    });
  });
});
