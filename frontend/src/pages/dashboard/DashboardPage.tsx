import React, { useEffect, useState, useCallback } from 'react';
import {
  Building2,
  Users,
  FileText,
  RefreshCw,
  AlertCircle,
  Car,
  Receipt,
  Wallet,
  HeartHandshake,
  CalendarClock,
  FileCheck2,
  Handshake,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { ApiClient } from '../../api';
import { useAuth } from '../../context/AuthContext';
import { Button } from '../../components/common/Button';

export const DashboardPage: React.FC = () => {
  const { user, hasRole } = useAuth();

  const mustChangePassword = Boolean(user?.must_change_password);
  const isBqt = hasRole('BQT');
  const isAccountant = hasRole('ACCOUNTANT');
  const canViewSummary = isBqt || isAccountant;

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [stats, setStats] = useState({
    totalApartments: 0,
    totalHouseholds: 0,
    activeFeeTypes: 0,
    totalVehicles: 0,
    totalBillingPeriods: 0,
    totalInvoices: 0,
  });

  const fetchDashboardData = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);

    if (mustChangePassword || !canViewSummary) {
      setLoading(false);
      return;
    }

    try {
      const [aptRes, hhRes, feeRes, vehRes, periodRes, invRes] = await Promise.all([
        ApiClient.getApartments({ page: 1, page_size: 1 }),
        ApiClient.getHouseholds({ page: 1, page_size: 1 }),
        ApiClient.getFeeTypes({ page: 1, page_size: 1, status: 'ACTIVE' }),
        ApiClient.getVehicles({ page: 1, page_size: 1, status: 'ACTIVE' }),
        ApiClient.getBillingPeriods({ page: 1, page_size: 1 }),
        ApiClient.getInvoices({ page: 1, page_size: 1 }),
      ]);

      setStats({
        totalApartments: aptRes.total || 0,
        totalHouseholds: hhRes.total || 0,
        activeFeeTypes: feeRes.total || 0,
        totalVehicles: vehRes.total || 0,
        totalBillingPeriods: periodRes.total || 0,
        totalInvoices: invRes.total || 0,
      });
    } catch (err: any) {
      setErrorMessage(
        err.message ||
          'Không thể kết nối đến máy chủ hệ thống. Vui lòng kiểm tra dịch vụ.'
      );
    } finally {
      setLoading(false);
    }
  }, [mustChangePassword, canViewSummary]);

  useEffect(() => {
    fetchDashboardData();
  }, [fetchDashboardData]);

  return (
    <div className="space-y-6">
      {/* Welcome Hero Banner */}
      <div className="bg-gradient-to-r from-blue-900 via-indigo-900 to-slate-900 rounded-3xl p-6 sm:p-8 text-white relative overflow-hidden shadow-xl">
        <div className="relative z-10 max-w-3xl">
          <span className="text-xs font-bold uppercase tracking-wider bg-white/10 px-3 py-1 rounded-full text-blue-200 backdrop-blur-xs">
            Hệ thống Quản lý Chung cư BlueMoon
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight mt-3">
            Xin chào, {user?.full_name || user?.username}!
          </h1>
          <p className="text-xs sm:text-sm text-slate-300 mt-2 leading-relaxed">
            {isAccountant
              ? 'Quản lý danh mục khoản thu, đề xuất miễn giảm, kỳ thu phí, thu hộ tiện ích, đối soát nhà cung cấp và quỹ tự nguyện.'
              : 'Điều hành căn hộ, hộ, nhân khẩu, tạm trú/tạm vắng, phương tiện, xét duyệt đề nghị cư dân và theo dõi tình hình thu phí tòa nhà.'}
          </p>

          {canViewSummary && (
            <div className="flex flex-wrap gap-2.5 mt-6">
              <Link
                to="/apartments"
                className="inline-flex items-center gap-2 bg-blue-500 hover:bg-blue-600 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition shadow-md shadow-blue-500/20"
              >
                <Building2 className="w-4 h-4" />
                <span>Căn hộ & Hộ</span>
              </Link>
              {isBqt && (
                <Link
                  to="/residents"
                  className="inline-flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition backdrop-blur-xs"
                >
                  <Users className="w-4 h-4" />
                  <span>Nhân khẩu & Nhập Excel</span>
                </Link>
              )}
              <Link
                to="/vehicles"
                className="inline-flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition backdrop-blur-xs"
              >
                <Car className="w-4 h-4" />
                <span>Phương tiện</span>
              </Link>
              <Link
                to="/fee-catalog"
                className="inline-flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition backdrop-blur-xs"
              >
                <FileText className="w-4 h-4" />
                <span>Khoản thu & Miễn giảm</span>
              </Link>
              <Link
                to="/billing"
                className="inline-flex items-center gap-2 bg-emerald-500/90 hover:bg-emerald-500 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition shadow-md shadow-emerald-500/20"
              >
                <Receipt className="w-4 h-4" />
                <span>Kỳ thu & Giấy báo phí</span>
              </Link>
              <Link
                to="/service-providers"
                className="inline-flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition backdrop-blur-xs"
              >
                <Handshake className="w-4 h-4" />
                <span>Nhà cung cấp thu hộ</span>
              </Link>
              {isAccountant && (
                <Link
                  to="/cashier"
                  className="inline-flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition backdrop-blur-xs"
                >
                  <Wallet className="w-4 h-4" />
                  <span>Thu ngân & Công nợ</span>
                </Link>
              )}
              <Link
                to="/donations"
                className="inline-flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition backdrop-blur-xs"
              >
                <HeartHandshake className="w-4 h-4" />
                <span>Quỹ đóng góp</span>
              </Link>
              {isBqt && (
                <>
                  <Link
                    to="/temporary-stays"
                    className="inline-flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition backdrop-blur-xs"
                  >
                    <CalendarClock className="w-4 h-4" />
                    <span>Tạm trú / Tạm vắng</span>
                  </Link>
                  <Link
                    to="/change-requests"
                    className="inline-flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-4 py-2.5 rounded-xl transition backdrop-blur-xs"
                  >
                    <FileCheck2 className="w-4 h-4" />
                    <span>Duyệt sửa hồ sơ</span>
                  </Link>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Connection Error Banner */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
            <div>
              <p className="font-bold">Lỗi kết nối máy chủ</p>
              <p className="text-rose-700 mt-0.5">{errorMessage}</p>
            </div>
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={fetchDashboardData}
            isLoading={loading}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Thử lại
          </Button>
        </div>
      )}

      {/* KPI Cards */}
      {canViewSummary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs hover:shadow-md transition">
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <span className="text-xs font-semibold">Tổng số Căn hộ</span>
              <div className="w-8 h-8 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                <Building2 className="w-4 h-4" />
              </div>
            </div>
            <p className="text-2xl font-bold text-slate-900 font-mono">
              {loading ? '...' : stats.totalApartments}
            </p>
            <div className="text-[11px] text-slate-500 mt-1">Căn hộ trong tòa nhà</div>
          </div>

          <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs hover:shadow-md transition">
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <span className="text-xs font-semibold">Tổng số Hộ</span>
              <div className="w-8 h-8 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                <Users className="w-4 h-4" />
              </div>
            </div>
            <p className="text-2xl font-bold text-slate-900 font-mono">
              {loading ? '...' : stats.totalHouseholds}
            </p>
            <div className="text-[11px] text-slate-500 mt-1">Hộ đang quản lý</div>
          </div>

          <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs hover:shadow-md transition">
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <span className="text-xs font-semibold">Phương tiện đang gửi</span>
              <div className="w-8 h-8 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
                <Car className="w-4 h-4" />
              </div>
            </div>
            <p className="text-2xl font-bold text-slate-900 font-mono">
              {loading ? '...' : stats.totalVehicles}
            </p>
            <div className="text-[11px] text-slate-500 mt-1">Xe máy, ô tô, xe đạp</div>
          </div>

          <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs hover:shadow-md transition">
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <span className="text-xs font-semibold">Khoản thu đang dùng</span>
              <div className="w-8 h-8 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
                <FileText className="w-4 h-4" />
              </div>
            </div>
            <p className="text-2xl font-bold text-slate-900 font-mono">
              {loading ? '...' : stats.activeFeeTypes}
            </p>
            <div className="text-[11px] text-emerald-600 mt-1">Biểu phí đang áp dụng</div>
          </div>

          <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs hover:shadow-md transition">
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <span className="text-xs font-semibold">Kỳ thu phí</span>
              <div className="w-8 h-8 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                <Receipt className="w-4 h-4" />
              </div>
            </div>
            <p className="text-2xl font-bold text-slate-900 font-mono">
              {loading ? '...' : stats.totalBillingPeriods}
            </p>
            <div className="text-[11px] text-slate-500 mt-1">
              {loading ? '...' : `${stats.totalInvoices} giấy báo nộp phí`}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
