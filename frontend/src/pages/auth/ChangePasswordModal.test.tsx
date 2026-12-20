import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ChangePasswordModal } from './ChangePasswordModal';
import { AuthContext, AuthContextType } from '../../context/useAuth';
import { ToastProvider } from '../../context/ToastContext';
import { ApiClient, ApiError } from '../../api';

function renderModal(
  props: { isOpen?: boolean; isFirstLogin?: boolean; onClose?: () => void } = {},
  authOverrides: Partial<AuthContextType> = {}
) {
  const onClose = props.onClose ?? vi.fn();
  const authValue: AuthContextType = {
    user: {
      id: 1,
      username: 'bqt',
      full_name: 'BQT User',
      role: { id: 2, code: 'BQT', name: 'BQT' },
      is_active: true,
      must_change_password: Boolean(props.isFirstLogin),
    },
    role: 'BQT',
    isAuthenticated: true,
    isLoading: false,
    login: vi.fn(),
    logout: vi.fn(),
    hasRole: () => true,
    updateUser: vi.fn(),
    refreshUser: vi.fn().mockResolvedValue(undefined),
    ...authOverrides,
  };

  render(
    <ToastProvider>
      <AuthContext.Provider value={authValue}>
        <ChangePasswordModal
          isOpen={props.isOpen ?? true}
          onClose={onClose}
          isFirstLogin={props.isFirstLogin ?? false}
        />
      </AuthContext.Provider>
    </ToastProvider>
  );

  return { onClose, authValue };
}

describe('ChangePasswordModal (AC-29.1..29.3, BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('validates empty old_password, < 8 chars, missing upper/lower/digit, same as old, and mismatch (AC-29.2)', async () => {
    const user = userEvent.setup();
    const apiSpy = vi.spyOn(ApiClient, 'changePassword');
    renderModal();

    const oldInput = screen.getByLabelText(/Mật khẩu hiện tại/i);
    const newInput = screen.getByLabelText(/^Mật khẩu mới/i);
    const confirmInput = screen.getByLabelText(/Xác nhận mật khẩu mới/i);
    const submitBtn = screen.getByRole('button', { name: /Cập nhật mật khẩu/i });

    // 1. Missing old password
    await user.click(submitBtn);
    expect(screen.getAllByText(/Vui lòng nhập mật khẩu hiện tại/i).length).toBeGreaterThan(0);

    // 2. Short new password (< 8)
    await user.type(oldInput, 'OldPass1');
    await user.type(newInput, 'Ab1');
    await user.type(confirmInput, 'Ab1');
    await user.click(submitBtn);
    expect(screen.getAllByText(/tối thiểu 8 ký tự/i).length).toBeGreaterThan(0);

    // 3. Missing uppercase / lowercase / digit
    await user.clear(newInput);
    await user.clear(confirmInput);
    await user.type(newInput, 'alllowercase1');
    await user.type(confirmInput, 'alllowercase1');
    await user.click(submitBtn);
    expect(
      screen.getAllByText(/ít nhất 1 chữ hoa, 1 chữ thường và 1 chữ số/i).length
    ).toBeGreaterThan(0);

    // 4. Same as old password
    await user.clear(newInput);
    await user.clear(confirmInput);
    await user.type(newInput, 'OldPass1');
    await user.type(confirmInput, 'OldPass1');
    await user.click(submitBtn);
    expect(
      screen.getAllByText(/Mật khẩu mới không được trùng với mật khẩu hiện tại/i).length
    ).toBeGreaterThan(0);

    // 5. Confirm mismatch
    await user.clear(newInput);
    await user.clear(confirmInput);
    await user.type(newInput, 'NewPass123');
    await user.type(confirmInput, 'DiffPass123');
    await user.click(submitBtn);
    expect(screen.getByText(/Mật khẩu xác nhận không khớp/i)).toBeInTheDocument();

    expect(apiSpy).not.toHaveBeenCalled();
  });

  it('prevents closing and calls refreshUser() after success when isFirstLogin = true (AC-29.1)', async () => {
    const user = userEvent.setup();
    vi.spyOn(ApiClient, 'changePassword').mockResolvedValue(undefined);
    const { onClose, authValue } = renderModal({ isFirstLogin: true });

    // Escape should NOT close modal when preventClose is active
    await user.keyboard('{Escape}');
    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: /Đăng xuất/i })).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Mật khẩu tạm thời đã cấp/i), 'TempPass1');
    await user.type(screen.getByLabelText(/^Mật khẩu mới/i), 'StrongPass1');
    await user.type(screen.getByLabelText(/Xác nhận mật khẩu mới/i), 'StrongPass1');
    await user.click(screen.getByRole('button', { name: /Kích hoạt tài khoản/i }));

    await waitFor(() => {
      expect(ApiClient.changePassword).toHaveBeenCalledWith('TempPass1', 'StrongPass1');
      expect(authValue.refreshUser).toHaveBeenCalledTimes(1);
      expect(onClose).toHaveBeenCalledTimes(1);
    });
  });

  it('maps 400 WRONG_OLD_PASSWORD and 400 SAME_AS_OLD_PASSWORD to inline field error & focus (AC-29.3, BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05)', async () => {
    const user = userEvent.setup();
    const changeSpy = vi
      .spyOn(ApiClient, 'changePassword')
      .mockRejectedValueOnce(new ApiError('WRONG_OLD_PASSWORD', 'Mật khẩu cũ không đúng.', 400))
      .mockRejectedValueOnce(
        new ApiError('SAME_AS_OLD_PASSWORD', 'Trùng mật khẩu cũ từ BE.', 400)
      );

    renderModal();

    const oldInput = screen.getByLabelText(/Mật khẩu hiện tại/i);
    const newInput = screen.getByLabelText(/^Mật khẩu mới/i);
    const confirmInput = screen.getByLabelText(/Xác nhận mật khẩu mới/i);
    const submitBtn = screen.getByRole('button', { name: /Cập nhật mật khẩu/i });

    await user.type(oldInput, 'WrongOld1');
    await user.type(newInput, 'NewStrong1');
    await user.type(confirmInput, 'NewStrong1');
    await user.click(submitBtn);

    await waitFor(() => {
      expect(screen.getAllByText('Mật khẩu cũ không đúng.').length).toBeGreaterThan(0);
      expect(document.activeElement).toBe(oldInput);
    });

    await user.click(submitBtn);
    await waitFor(() => {
      expect(screen.getAllByText('Trùng mật khẩu cũ từ BE.').length).toBeGreaterThan(0);
      expect(document.activeElement).toBe(newInput);
    });

    expect(changeSpy).toHaveBeenCalledTimes(2);
  });
});
