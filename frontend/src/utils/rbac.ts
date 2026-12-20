import { RoleCode } from '../types';

export const ROLE_DISPLAY_NAMES: Record<RoleCode, string> = {
  ADMIN: 'Quản trị hệ thống',
  BQT: 'Ban Quản Trị',
  ACCOUNTANT: 'Kế toán viên',
  TREASURER: 'Thủ quỹ',
  RESIDENT: 'Cư dân',
};

export function getRoleDisplayName(code?: string | null): string {
  if (!code) return 'Người dùng';
  return ROLE_DISPLAY_NAMES[code as RoleCode] || code;
}

export function getDefaultRouteForRole(role?: RoleCode | null): string {
  switch (role) {
    case 'ADMIN':
      return '/admin/users';
    case 'BQT':
    case 'ACCOUNTANT':
      return '/dashboard';
    case 'TREASURER':
      return '/cashier';
    case 'RESIDENT':
      return '/portal';
    default:
      return '/login';
  }
}
