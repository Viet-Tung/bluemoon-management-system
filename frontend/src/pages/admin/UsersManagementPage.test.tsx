import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import { UsersManagementPage } from './UsersManagementPage';
import { ApiClient } from '../../api';
import { renderWithRole } from '../../test/testUtils';
import { Role, User } from '../../types';

const mockRoles: Role[] = [
  { id: 1, code: 'ADMIN', name: 'Quản trị hệ thống' },
  { id: 2, code: 'BQT', name: 'Ban Quản Trị' },
  { id: 3, code: 'ACCOUNTANT', name: 'Kế toán viên' },
  { id: 4, code: 'TREASURER', name: 'Thủ quỹ' },
  { id: 5, code: 'RESIDENT', name: 'Cư dân' },
];

const mockUsers: User[] = mockRoles.map((role, idx) => ({
  id: idx + 10,
  username: `user_${role.code.toLowerCase()}`,
  full_name: `Người dùng ${role.code}`,
  role,
  is_active: true,
}));

describe('UsersManagementPage role badges (BUG_FE_US_30_USERS_ROLE_BADGE_UNIFORM_02)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(ApiClient, 'getRoles').mockResolvedValue(mockRoles);
    vi.spyOn(ApiClient, 'getUsers').mockResolvedValue({
      page: 1,
      page_size: 20,
      total: mockUsers.length,
      total_pages: 1,
      items: mockUsers,
    });
  });

  it('renders distinct Badge colors for each of the 5 role codes', async () => {
    renderWithRole(<UsersManagementPage />, 'ADMIN');

    await waitFor(() => {
      expect(screen.getByText('user_admin')).toBeInTheDocument();
    });

    const expectedClasses: Array<{ username: string; roleName: string; bgClass: string }> = [
      { username: 'user_admin', roleName: 'Quản trị hệ thống', bgClass: 'bg-purple-50' },
      { username: 'user_bqt', roleName: 'Ban Quản Trị', bgClass: 'bg-sky-50' },
      { username: 'user_accountant', roleName: 'Kế toán viên', bgClass: 'bg-emerald-50' },
      { username: 'user_treasurer', roleName: 'Thủ quỹ', bgClass: 'bg-amber-50' },
      { username: 'user_resident', roleName: 'Cư dân', bgClass: 'bg-slate-100' },
    ];

    for (const item of expectedClasses) {
      const row = screen.getByText(item.username).closest('tr');
      expect(row).not.toBeNull();
      const badge = within(row as HTMLElement).getByText(item.roleName);
      expect(badge.className).toContain(item.bgClass);
    }
  });
});
