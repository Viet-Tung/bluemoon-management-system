import { describe, it, expect, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { Sidebar } from './Sidebar';
import { renderWithRole } from '../../test/testUtils';

describe('Sidebar role-aware labels (BUG_FE_US_31_BQT_CASHIER_SIDEBAR_MISLEADING_01)', () => {
  it('shows BQT supervision group title and debt tracking label instead of cashier', () => {
    renderWithRole(<Sidebar collapsed={false} onToggle={vi.fn()} />, 'BQT');

    expect(screen.getByText('Giám sát Thu phí & Phê duyệt')).toBeInTheDocument();
    expect(screen.getByText('Theo dõi Công nợ')).toBeInTheDocument();
    expect(screen.queryByText('Quản lý Khoản thu & Hóa đơn')).not.toBeInTheDocument();
    expect(screen.queryByText('Quầy thu ngân & Công nợ')).not.toBeInTheDocument();
  });

  it('keeps cashier and billing management labels for ACCOUNTANT and TREASURER', () => {
    renderWithRole(<Sidebar collapsed={false} onToggle={vi.fn()} />, 'ACCOUNTANT');
    expect(screen.getByText('Quản lý Khoản thu & Hóa đơn')).toBeInTheDocument();
    expect(screen.getByText('Quầy thu ngân & Công nợ')).toBeInTheDocument();

    renderWithRole(<Sidebar collapsed={false} onToggle={vi.fn()} />, 'TREASURER');
    expect(screen.getAllByText('Quản lý Khoản thu & Hóa đơn').length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('Quầy thu ngân & Công nợ').length).toBeGreaterThanOrEqual(2);
  });
});
