import { describe, it, expect } from 'vitest';
import { getDefaultRouteForRole, getRoleDisplayName } from './rbac';

describe('utils/rbac (AC-28.1, AC-33.2, AC-44.2 — 5-role SoD matrix)', () => {
  it('maps each of the 5 roles to its correct default landing route', () => {
    expect(getDefaultRouteForRole('ADMIN')).toBe('/admin/users');
    expect(getDefaultRouteForRole('BQT')).toBe('/dashboard');
    expect(getDefaultRouteForRole('ACCOUNTANT')).toBe('/dashboard');
    expect(getDefaultRouteForRole('TREASURER')).toBe('/cashier');
    expect(getDefaultRouteForRole('RESIDENT')).toBe('/portal');
    expect(getDefaultRouteForRole(null)).toBe('/login');
    expect(getDefaultRouteForRole(undefined)).toBe('/login');
  });

  it('returns Vietnamese display names for all 5 roles and fallback for missing role', () => {
    expect(getRoleDisplayName('ADMIN')).toBe('Quản trị hệ thống');
    expect(getRoleDisplayName('BQT')).toBe('Ban Quản Trị');
    expect(getRoleDisplayName('ACCOUNTANT')).toBe('Kế toán viên');
    expect(getRoleDisplayName('TREASURER')).toBe('Thủ quỹ');
    expect(getRoleDisplayName('RESIDENT')).toBe('Cư dân');
    expect(getRoleDisplayName(null)).toBe('Người dùng');
    expect(getRoleDisplayName('UNKNOWN_ROLE')).toBe('UNKNOWN_ROLE');
  });
});
