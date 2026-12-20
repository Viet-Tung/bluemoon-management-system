import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { LoginPage } from './LoginPage';
import { AuthProvider } from '../../context/AuthContext';
import { ToastProvider } from '../../context/ToastContext';
import { ApiClient, ApiError } from '../../api';
import { RoleCode } from '../../types';

function renderLogin() {
  return render(
    <MemoryRouter initialEntries={['/login']}>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/admin/users" element={<div>Admin Users Page</div>} />
            <Route path="/dashboard" element={<div>Dashboard Page</div>} />
            <Route path="/cashier" element={<div>Cashier Page</div>} />
            <Route path="/portal" element={<div>Portal Page</div>} />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>
  );
}

describe('LoginPage (AC-28.1..28.5, BUG_FE_US_28_STALE_ACCOUNT_DISABLED_02)', () => {
  beforeEach(() => {
    localStorage.clear();
    ApiClient.setToken(null);
    vi.restoreAllMocks();
  });

  it('shows client validation error when username or password is empty (AC-28.2)', async () => {
    const loginSpy = vi.spyOn(ApiClient, 'login');
    const { container } = renderLogin();

    const form = container.querySelector('form')!;
    fireEvent.submit(form);

    expect(
      await screen.findByText(/Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu/i)
    ).toBeInTheDocument();
    expect(loginSpy).not.toHaveBeenCalled();
  });

  it('renders error alert on 401 INVALID_CREDENTIALS (AC-28.2)', async () => {
    const user = userEvent.setup();
    vi.spyOn(ApiClient, 'login').mockRejectedValue(
      new ApiError('INVALID_CREDENTIALS', 'Tên đăng nhập hoặc mật khẩu không đúng.', 401)
    );
    renderLogin();

    await user.type(screen.getByLabelText(/Tên đăng nhập/i), 'bqt_user');
    await user.type(screen.getByLabelText(/Mật khẩu/i), 'WrongPass1');
    await user.click(screen.getByRole('button', { name: /Đăng nhập hệ thống/i }));

    expect(
      (await screen.findAllByText(/Tên đăng nhập hoặc mật khẩu không đúng/i)).length
    ).toBeGreaterThan(0);
  });

  it('displays locked state on 423 ACCOUNT_LOCKED (AC-28.3)', async () => {
    const user = userEvent.setup();
    vi.spyOn(ApiClient, 'login').mockRejectedValue(
      new ApiError('ACCOUNT_LOCKED', 'Tài khoản bị khóa tạm 15 phút.', 423)
    );
    renderLogin();

    await user.type(screen.getByLabelText(/Tên đăng nhập/i), 'locked_user');
    await user.type(screen.getByLabelText(/Mật khẩu/i), 'Pass1234');
    await user.click(screen.getByRole('button', { name: /Đăng nhập hệ thống/i }));

    expect(
      (await screen.findAllByText(/Tài khoản bị khóa tạm 15 phút/i)).length
    ).toBeGreaterThan(0);
    expect(screen.getByText(/Tài khoản đang bị tạm khóa/i)).toBeInTheDocument();
  });

  it('displays disabled state on 403 ADMIN_LOCKED (AC-28.4, BUG_FE_US_28_STALE_ACCOUNT_DISABLED_02)', async () => {
    const user = userEvent.setup();
    vi.spyOn(ApiClient, 'login').mockRejectedValue(
      new ApiError('ADMIN_LOCKED', 'Tài khoản đã bị Admin vô hiệu hóa.', 403)
    );
    renderLogin();

    await user.type(screen.getByLabelText(/Tên đăng nhập/i), 'disabled_user');
    await user.type(screen.getByLabelText(/Mật khẩu/i), 'Pass1234');
    await user.click(screen.getByRole('button', { name: /Đăng nhập hệ thống/i }));

    expect(
      (await screen.findAllByText(/Tài khoản đã bị Admin vô hiệu hóa/i)).length
    ).toBeGreaterThan(0);
    expect(screen.getByText(/Tài khoản đã bị vô hiệu hóa/i)).toBeInTheDocument();
  });

  it('handles offline backend error gracefully (503 BACKEND_OFFLINE)', async () => {
    const user = userEvent.setup();
    vi.spyOn(ApiClient, 'login').mockRejectedValue(
      new ApiError('BACKEND_OFFLINE', 'Không thể kết nối máy chủ.', 503)
    );
    renderLogin();

    await user.type(screen.getByLabelText(/Tên đăng nhập/i), 'admin');
    await user.type(screen.getByLabelText(/Mật khẩu/i), 'Pass1234');
    await user.click(screen.getByRole('button', { name: /Đăng nhập hệ thống/i }));

    expect(
      (await screen.findAllByText(/Không thể kết nối máy chủ/i)).length
    ).toBeGreaterThan(0);
    expect(screen.getByText(/Đăng nhập không thành công/i)).toBeInTheDocument();
  });

  const loginRedirectMatrix: Array<{ role: RoleCode; targetText: string }> = [
    { role: 'ADMIN', targetText: 'Admin Users Page' },
    { role: 'BQT', targetText: 'Dashboard Page' },
    { role: 'ACCOUNTANT', targetText: 'Dashboard Page' },
    { role: 'TREASURER', targetText: 'Cashier Page' },
    { role: 'RESIDENT', targetText: 'Portal Page' },
  ];

  it.each(loginRedirectMatrix)(
    'redirects $role to its default page after successful login (AC-28.1)',
    async ({ role, targetText }) => {
      const user = userEvent.setup();
      vi.spyOn(ApiClient, 'login').mockResolvedValue({
        token: 'tok-ok',
        user: {
          id: 9,
          username: role.toLowerCase(),
          full_name: `Test ${role}`,
          role: { id: 1, code: role, name: role },
          is_active: true,
          must_change_password: false,
        },
      });

      renderLogin();
      await user.type(screen.getByLabelText(/Tên đăng nhập/i), role.toLowerCase());
      await user.type(screen.getByLabelText(/Mật khẩu/i), 'ValidPass1');
      await user.click(screen.getByRole('button', { name: /Đăng nhập hệ thống/i }));

      await waitFor(() => {
        expect(screen.getByText(targetText)).toBeInTheDocument();
      });
    }
  );
});
