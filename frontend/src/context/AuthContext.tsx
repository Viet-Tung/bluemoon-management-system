import React, { useState, useEffect, useCallback } from 'react';
import { User, RoleCode } from '../types';
import { ApiClient } from '../api';
import { AuthContext } from './useAuth';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Validate session on initial load or page refresh
  const refreshUser = useCallback(async () => {
    const token = ApiClient.getToken();
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }

    try {
      const currentUser = await ApiClient.getMe();
      setUser(currentUser);
    } catch {
      // Token is invalid, expired, or backend rejected
      ApiClient.setToken(null);
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    ApiClient.setOnUnauthorized(() => {
      setUser(null);
    });
    ApiClient.setOnPasswordChangeRequired(() => {
      setUser((prev) => (prev ? { ...prev, must_change_password: true } : prev));
    });
    Promise.resolve().then(() => {
      if (!cancelled) {
        void refreshUser();
      }
    });
    return () => {
      cancelled = true;
      ApiClient.setOnUnauthorized(null);
      ApiClient.setOnPasswordChangeRequired(null);
    };
  }, [refreshUser]);

  const login = async (username: string, password: string): Promise<User> => {
    setIsLoading(true);
    try {
      const result = await ApiClient.login(username, password);
      setUser(result.user);
      return result.user;
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    setIsLoading(true);
    try {
      await ApiClient.logout();
    } catch {
      // Swallowed: if server offline, still clear local token
    } finally {
      ApiClient.setToken(null);
      setUser(null);
      setIsLoading(false);
    }
  };

  const hasRole = (...roles: RoleCode[]) => {
    if (!user || !user.role) return false;
    return roles.includes(user.role.code);
  };

  const updateUser = (updated: User) => {
    setUser(updated);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        role: user?.role?.code || null,
        isAuthenticated: !!user,
        isLoading,
        login,
        logout,
        hasRole,
        updateUser,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};
