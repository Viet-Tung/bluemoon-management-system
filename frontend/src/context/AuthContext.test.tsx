import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { AuthProvider } from './AuthContext';
import { useAuth } from './useAuth';
import { ToastProvider } from './ToastContext';
import { AppContent } from '../App';
import { ApiClient, ApiError } from '../api';
import { RoleCode, User } from '../types';

function makeUser(roleCode: RoleCode, mustChangePassword = false): User {
  return {
    id: 1,
    username: roleCode.toLowerCase(),
    full_name: `User ${roleCode}`,
    role: { id: 1, code: roleCode, name: roleCode },
    is_active: true,
    must_change_password: mustChangePassword,
  };
}

const LocationDisplay: React.FC = () => {
  const loc = useLocation();
  return <div data-testid="current-path">{loc.pathname}</div>;
};

describe('AuthContext & 5-role App routing (AC-28.1, AC-29.1, AC-33.2, AC-44.2)', () => {
  beforeEach(() => {
    localStorage.clear();
    ApiClient.setToken(null);
    vi.restoreAllMocks();
  });

  it('throws when useAuth is called outside AuthProvider', () => {
    const Consumer = () => {
      useAuth();
      return null;
    };
    expect(() => render(<Consumer />)).toThrow('useAuth must be used within AuthProvider');
  });

  it('handles login, updateUser, logout (even if API logout fails), and 401/PASSWORD_CHANGE_REQUIRED callbacks (AC-29.1, AC-44.2)', async () => {
    const user = userEvent.setup();
    const bqtUser = makeUser('BQT', false);
    vi.spyOn(ApiClient, 'login').mockResolvedValue({ token: 'tok-bqt', user: bqtUser });
    vi.spyOn(ApiClient, 'logout').mockRejectedValue(new Error('offline'));

    const Harness = () => {
      const auth = useAuth();
      return (
        <div>
          <span data-testid="auth-state">
            {auth.isAuthenticated ? `${auth.role}:${auth.user?.must_change_password}` : 'ANON'}
          </span>
          <span data-testid="has-bqt">{String(auth.hasRole('BQT'))}</span>
          <button onClick={() => auth.login('bqt', 'Pass1234')}>do-login</button>
          <button onClick={() => auth.updateUser({ ...bqtUser, full_name: 'Updated' })}>
            do-update
          </button>
          <button onClick={() => auth.logout()}>do-logout</button>
        </div>
      );
    };

    render(
      <AuthProvider>
        <Harness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('ANON');
    });
    expect(screen.getByTestId('has-bqt')).toHaveTextContent('false');

    await user.click(screen.getByText('do-login'));
    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('BQT:false');
    });
    expect(screen.getByTestId('has-bqt')).toHaveTextContent('true');

    await user.click(screen.getByText('do-update'));

    // Simulate 403 PASSWORD_CHANGE_REQUIRED callback from ApiClient
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ code: 'PASSWORD_CHANGE_REQUIRED', message: 'Phải đổi mật khẩu' }),
          { status: 403, headers: { 'Content-Type': 'application/json' } }
        )
      )
    );
    await act(async () => {
      await expect(ApiClient.getDashboard()).rejects.toBeInstanceOf(ApiError);
    });
    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('BQT:true');
    });

    await user.click(screen.getByText('do-logout'));
    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('ANON');
    });
    vi.unstubAllGlobals();
  });

  it('clears invalid token when refreshUser fails on mount (AC-44.2)', async () => {
    ApiClient.setToken('expired-tok');
    vi.spyOn(ApiClient, 'getMe').mockRejectedValue(new ApiError('UNAUTHENTICATED', 'Expired', 401));

    const Harness = () => {
      const { isAuthenticated, isLoading } = useAuth();
      return <div data-testid="status">{isLoading ? 'LOADING' : isAuthenticated ? 'IN' : 'OUT'}</div>;
    };

    render(
      <AuthProvider>
        <Harness />
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('OUT');
    });
    expect(ApiClient.getToken()).toBeNull();
  });

  const redirectCases: Array<{ role: RoleCode; initialPath: string; expectedPath: string }> = [
    { role: 'ADMIN', initialPath: '/', expectedPath: '/admin/users' },
    { role: 'BQT', initialPath: '/', expectedPath: '/dashboard' },
    { role: 'ACCOUNTANT', initialPath: '/', expectedPath: '/dashboard' },
    { role: 'TREASURER', initialPath: '/', expectedPath: '/cashier' },
    { role: 'RESIDENT', initialPath: '/', expectedPath: '/portal' },
    // Cross-role blocks (SoD matrix)
    { role: 'ACCOUNTANT', initialPath: '/residents', expectedPath: '/dashboard' },
    { role: 'ACCOUNTANT', initialPath: '/temporary-stays', expectedPath: '/dashboard' },
    { role: 'ACCOUNTANT', initialPath: '/police-report', expectedPath: '/dashboard' },
    { role: 'ACCOUNTANT', initialPath: '/change-requests', expectedPath: '/dashboard' },
    { role: 'RESIDENT', initialPath: '/cashier', expectedPath: '/portal' },
    { role: 'BQT', initialPath: '/admin/users', expectedPath: '/dashboard' },
    { role: 'TREASURER', initialPath: '/admin/audit-logs', expectedPath: '/cashier' },
  ];

  it.each(redirectCases)(
    'redirects $role from $initialPath to $expectedPath (AC-28.1, AC-33.2, AC-44.2)',
    async ({ role, initialPath, expectedPath }) => {
      ApiClient.setToken('valid-tok');
      vi.spyOn(ApiClient, 'getMe').mockResolvedValue(makeUser(role, false));
      vi.stubGlobal(
        'fetch',
        vi.fn().mockImplementation((url: string) => {
          if (url.includes('/portal/household')) {
            return Promise.resolve(
              new Response(
                JSON.stringify({
                  household: {
                    id: 1,
                    household_code: 'H-A101',
                    apartment_id: 1,
                    apartment_code: 'A101',
                    status: 'ACTIVE',
                  },
                  residents: [],
                  vehicles: [],
                }),
                { status: 200, headers: { 'Content-Type': 'application/json' } }
              )
            );
          }
          return Promise.resolve(
            new Response(
              JSON.stringify({ items: [], total: 0, page: 1, page_size: 20, total_pages: 0 }),
              { status: 200, headers: { 'Content-Type': 'application/json' } }
            )
          );
        })
      );

      render(
        <MemoryRouter initialEntries={[initialPath]}>
          <ToastProvider>
            <AuthProvider>
              <AppContent />
              <LocationDisplay />
            </AuthProvider>
          </ToastProvider>
        </MemoryRouter>
      );

      await waitFor(() => {
        expect(screen.getByTestId('current-path')).toHaveTextContent(expectedPath);
      });
      vi.unstubAllGlobals();
    }
  );

  it('blocks background page API calls and forces ChangePasswordModal when must_change_password = true (AC-29.1)', async () => {
    ApiClient.setToken('first-login-tok');
    vi.spyOn(ApiClient, 'getMe').mockResolvedValue(makeUser('BQT', true));
    const dashboardSpy = vi.spyOn(ApiClient, 'getDashboard');
    const periodsSpy = vi.spyOn(ApiClient, 'getBillingPeriods');

    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <ToastProvider>
          <AuthProvider>
            <AppContent />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Bắt buộc đổi mật khẩu lần đầu')).toBeInTheDocument();
    });
    expect(screen.getByText('Yêu cầu đổi mật khẩu lần đầu')).toBeInTheDocument();
    expect(dashboardSpy).not.toHaveBeenCalled();
    expect(periodsSpy).not.toHaveBeenCalled();
  });
});
