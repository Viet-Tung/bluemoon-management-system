import React from 'react';
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AuthContext, AuthContextType } from '../context/useAuth';
import { ToastProvider } from '../context/ToastContext';
import { RoleCode, User } from '../types';
import { vi } from 'vitest';

export function createMockUser(roleCode: RoleCode, mustChangePassword = false): User {
  return {
    id: 1,
    username: roleCode.toLowerCase(),
    full_name: `Mock ${roleCode}`,
    role: { id: 1, code: roleCode, name: roleCode },
    is_active: true,
    must_change_password: mustChangePassword,
  };
}

export function renderWithRole(
  ui: React.ReactElement,
  roleCode: RoleCode,
  options: { initialEntries?: string[]; mustChangePassword?: boolean } = {}
) {
  const user = createMockUser(roleCode, options.mustChangePassword ?? false);
  const authValue: AuthContextType = {
    user,
    role: roleCode,
    isAuthenticated: true,
    isLoading: false,
    login: vi.fn(),
    logout: vi.fn(),
    hasRole: (...roles: RoleCode[]) => roles.includes(roleCode),
    updateUser: vi.fn(),
    refreshUser: vi.fn().mockResolvedValue(undefined),
  };

  return {
    authValue,
    ...render(
      <MemoryRouter initialEntries={options.initialEntries ?? ['/']}>
        <ToastProvider>
          <AuthContext.Provider value={authValue}>{ui}</AuthContext.Provider>
        </ToastProvider>
      </MemoryRouter>
    ),
  };
}
