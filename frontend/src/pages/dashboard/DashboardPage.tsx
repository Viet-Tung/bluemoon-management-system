import React, { useEffect, useState, useCallback } from 'react';
import {
  Building2,
  Users,
  FileText,
  RefreshCw,
  AlertCircle,
  Receipt,
  Wallet,
  HeartHandshake,
  CalendarClock,
  FileCheck2,
  Handshake,
  TrendingUp,
  CheckCircle2,
  AlertTriangle,
  Gauge,
  ArrowRight,
  BarChart3,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { ApiClient } from '../../api';
import { useAuth } from '../../context/useAuth';
import { BillingPeriod, Dashboard } from '../../types';
import { Button } from '../../components/common/Button';
import { Badge } from '../../components/common/Badge';
import { MonthlyRevenueChart } from '../../components/charts/MonthlyRevenueChart';
import { formatVND } from '../../utils/format';

export const DashboardPage: React.FC = () => {
  const { user, hasRole } = useAuth();

  const mustChangePassword = Boolean(user?.must_change_password);
  const isBqt = hasRole('BQT');
  const isAccountant = hasRole('ACCOUNTANT');
  const canViewSummary = isBqt || isAccountant;

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [periods, setPeriods] = useState<BillingPeriod[]>([]);
  const [selectedPeriodId, setSelectedPeriodId] = useState<string>('');
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);

  const loadPeriods = useCallback(async () => {
    if (mustChangePassword || !canViewSummary) return;
    try {
      const items = await ApiClient.fetchAllPages<BillingPeriod>((page, pageSize) =>
        ApiClient.getBillingPeriods({ page, page_size: pageSize })
      );
      setPeriods(items);
    } catch {
      // Non-blocking: Dashboard vẫn tải được theo kỳ mặc định của máy chủ
    }
  }, [mustChangePassword, canViewSummary]);

  const fetchDashboardData = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);

    if (mustChangePassword || !canViewSummary) {
      setLoading(false);
      return;
    }

    try {
      const periodIdNum = selectedPeriodId ? Number(selectedPeriodId) : undefined;
      const data = await ApiClient.getDashboard(periodIdNum);
      setDashboard(data);
    } catch (err: any) {
      setErrorMessage(
        err.message ||
          'Không thể kết nối đến máy chủ hệ thống. Vui lòng kiểm tra dịch vụ.'
      );
    } finally {
      setLoading(false);
    }
  }, [mustChangePassword, canViewSummary, selectedPeriodId]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadPeriods();
    });
    return () => {
      cancelled = true;
    };
  }, [loadPeriods]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void fetchDashboardData();
    });
    return () => {
      cancelled = true;
    };
  }, [fetchDashboardData]);

  const collectionRate = Math.min(100, Math.max(0, Number(dashboard?.collection_rate_pct ?? 0)));
  const expiringStays = isBqt ? dashboard?.expiring_stays || [] : [];
  const overdueCount = expiringStays.filter((item) => item.is_overdue || item.days_left < 0).length;

  return (
    <div className="space-y-6">
      {/* Welcome Hero Banner & Period Selector */}
      <div className="bg-gradient-to-r from-blue-900 via-indigo-900 to-slate-900 rounded-3xl p-6 sm:p-8 text-white relative overflow-hidden shadow-xl">
        <div className="relative z-10 flex flex-col lg:flex-row lg:items-start lg:justify-between gap-5">
          <div className="max-w-2xl">
            <span className="text-xs font-bold uppercase tracking-wider bg-white/10 px-3 py-1 rounded-full text-blue-200 backdrop-blur-xs">
              Hệ thống Quản lý Chung cư BlueMoon
            </span>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight mt-3">
              Xin chào, {user?.full_name || user?.username}!
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 mt-2 leading-relaxed">
              {isAccountant
                ? 'Theo dõi tình hình thu phí, công nợ, doanh thu 3 luồng thu và quản lý các nghiệp vụ kế toán tòa nhà.'
                : 'Điều hành tổng quan tình hình thu phí, công nợ, biến động cư dân, cảnh báo tạm trú/tạm vắng và xét duyệt hồ sơ.'}
            </p>
          </div>

          {canViewSummary && (
            <div className="flex flex-col sm:flex-row items-stretch sm:items-end gap-2.5 bg-white/10 backdrop-blur-xs border border-white/15 rounded-2xl p-3.5 min-w-[260px]">
              <div className="flex-1">
                <label className="block text-[11px] font-semibold text-blue-200 mb-1">
                  Kỳ thu phí hiển thị
                </label>
                <select
                  value={selectedPeriodId}
                  onChange={(e) => setSelectedPeriodId(e.target.value)}
                  className="w-full bg-slate-900/80 border border-white/20 rounded-xl px-3 py-2 text-xs font-medium text-white focus:outline-none focus:ring-2 focus:ring-blue-400"
                >
                  <option value="">
                    {dashboard?.current_period
                      ? `Kỳ mới nhất (${dashboard.current_period.name})`
                      : 'Kỳ thu mới nhất'}
                  </option>
                  {periods.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.period_month.slice(0, 7)})
                    </option>
                  ))}
                </select>
              </div>
              <Button
                size="sm"
                variant="outline"
                onClick={fetchDashboardData}
                isLoading={loading}
                icon={<RefreshCw className="w-3.5 h-3.5" />}
                className="bg-white/10 border-white/20 text-white hover:bg-white/20"
              >
                Làm mới
              </Button>
            </div>
          )}
        </div>

        {/* Quick Navigation */}
        {canViewSummary && (
          <div className="relative z-10 flex flex-wrap gap-2 mt-6 pt-5 border-t border-white/10">
            <Link
              to="/reports"
              className="inline-flex items-center gap-1.5 bg-blue-500/90 hover:bg-blue-500 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition shadow-xs"
            >
              <BarChart3 className="w-3.5 h-3.5" />
              <span>Báo cáo & Thống kê</span>
            </Link>
            <Link
              to="/apartments"
              className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>Căn hộ & Hộ</span>
            </Link>
            {isBqt && (
              <Link
                to="/residents"
                className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
              >
                <Users className="w-3.5 h-3.5" />
                <span>Nhân khẩu</span>
              </Link>
            )}
            <Link
              to="/fee-catalog"
              className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>Khoản thu</span>
            </Link>
            <Link
              to="/billing"
              className="inline-flex items-center gap-1.5 bg-emerald-500/90 hover:bg-emerald-500 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition shadow-xs"
            >
              <Receipt className="w-3.5 h-3.5" />
              <span>Kỳ thu & Giấy báo</span>
            </Link>
            <Link
              to="/utilities"
              className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
            >
              <Gauge className="w-3.5 h-3.5" />
              <span>Thu hộ tiện ích</span>
            </Link>
            <Link
              to="/service-providers"
              className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
            >
              <Handshake className="w-3.5 h-3.5" />
              <span>Đối soát nhà cung cấp</span>
            </Link>
            <Link
              to="/cashier"
              className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
            >
              <Wallet className="w-3.5 h-3.5" />
              <span>{isAccountant ? 'Thu ngân & Công nợ' : 'Theo dõi công nợ'}</span>
            </Link>
            <Link
              to="/donations"
              className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
            >
              <HeartHandshake className="w-3.5 h-3.5" />
              <span>Quỹ đóng góp</span>
            </Link>
            {isBqt && (
              <>
                <Link
                  to="/temporary-stays"
                  className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
                >
                  <CalendarClock className="w-3.5 h-3.5" />
                  <span>Tạm trú / Tạm vắng</span>
                </Link>
                <Link
                  to="/change-requests"
                  className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold px-3.5 py-2 rounded-xl transition"
                >
                  <FileCheck2 className="w-3.5 h-3.5" />
                  <span>Duyệt sửa hồ sơ</span>
                </Link>
              </>
            )}
          </div>
        )}
      </div>

      {/* Connection Error Banner */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
            <div>
              <p className="font-bold">Không thể tải dữ liệu điều hành</p>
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

      {/* SECTION 1: FINANCIAL KPIs (BQT & ACCOUNTANT) */}
      {canViewSummary && (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Chỉ số tài chính & tiến độ thu phí</h2>
              <p className="text-xs text-slate-500">
                {dashboard?.current_period
                  ? `Đang xem kỳ: ${dashboard.current_period.name} • Hạn nộp: ${dashboard.current_period.due_date}`
                  : 'Chưa có kỳ thu phí nào được tạo trong hệ thống.'}
              </p>
            </div>
            {dashboard?.current_period && (
              <Badge
                variant={
                  dashboard.current_period.status === 'OPEN'
                    ? 'success'
                    : dashboard.current_period.status === 'CLOSED'
                      ? 'neutral'
                      : 'warning'
                }
                dot
              >
                {dashboard.current_period.status === 'OPEN'
                  ? 'Đang thu phí'
                  : dashboard.current_period.status === 'CLOSED'
                    ? 'Đã chốt kỳ'
                    : 'Chưa tính phí'}
              </Badge>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold">Phải thu kỳ hiện tại</span>
                <div className="w-8 h-8 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                  <Receipt className="w-4 h-4" />
                </div>
              </div>
              <p className="text-xl font-bold text-slate-900 font-mono">
                {loading ? '...' : formatVND(dashboard?.receivable_current_period ?? 0)}
              </p>
              <div className="text-[11px] text-slate-500 mt-1">
                Tổng tiền phát sinh trên giấy báo phí kỳ chọn
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold">Đã thu kỳ hiện tại</span>
                <div className="w-8 h-8 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
                  <CheckCircle2 className="w-4 h-4" />
                </div>
              </div>
              <p className="text-xl font-bold text-emerald-700 font-mono">
                {loading ? '...' : formatVND(dashboard?.collected_current_period ?? 0)}
              </p>
              <div className="text-[11px] text-emerald-600 mt-1">
                Bao gồm tiền đã thu và số dư có đã khấu trừ
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold">Tỷ lệ hoàn thành thu</span>
                <div className="w-8 h-8 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                  <TrendingUp className="w-4 h-4" />
                </div>
              </div>
              <p className="text-xl font-bold text-indigo-700 font-mono">
                {loading ? '...' : `${collectionRate.toFixed(1)}%`}
              </p>
              <div className="mt-2 h-2 w-full bg-slate-100 rounded-full overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-blue-600 to-emerald-500 rounded-full transition-all duration-500"
                  style={{ width: `${collectionRate}%` }}
                />
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold">Tổng công nợ toàn tòa</span>
                <div className="w-8 h-8 rounded-xl bg-rose-50 text-rose-600 flex items-center justify-center">
                  <Wallet className="w-4 h-4" />
                </div>
              </div>
              <p className="text-xl font-bold text-rose-700 font-mono">
                {loading ? '...' : formatVND(dashboard?.total_debt ?? 0)}
              </p>
              <Link
                to="/cashier"
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-600 hover:text-blue-800 mt-1"
              >
                <span>Xem chi tiết công nợ</span>
                <ArrowRight className="w-3 h-3" />
              </Link>
            </div>
          </div>

          {/* Monthly 3-stream Revenue Chart */}
          <MonthlyRevenueChart rows={dashboard?.monthly_revenue || []} />
        </div>
      )}

      {/* SECTION 2: RESIDENCY & EXPIRING ALERTS (BQT ONLY — HIDDEN FOR ACCOUNTANT) */}
      {isBqt && (
        <div className="space-y-4">
          <div>
            <h2 className="text-sm font-bold text-slate-900">Cư trú & Cảnh báo điều hành</h2>
            <p className="text-xs text-slate-500">
              Thống kê hộ gia đình, nhân khẩu thường trú, đề nghị chỉnh sửa chờ duyệt và lịch tạm trú/tạm vắng cần xử lý.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Link
              to="/apartments?tab=households"
              className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs hover:shadow-md hover:border-blue-200 transition block"
            >
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold">Tổng số hộ đang cư trú</span>
                <div className="w-8 h-8 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                  <Building2 className="w-4 h-4" />
                </div>
              </div>
              <p className="text-2xl font-bold text-slate-900 font-mono">
                {loading ? '...' : dashboard?.total_households ?? 0}
              </p>
              <div className="text-[11px] text-slate-500 mt-1">Hộ gia đình đang hoạt động</div>
            </Link>

            <Link
              to="/residents"
              className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs hover:shadow-md hover:border-indigo-200 transition block"
            >
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold">Tổng nhân khẩu thường trú</span>
                <div className="w-8 h-8 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                  <Users className="w-4 h-4" />
                </div>
              </div>
              <p className="text-2xl font-bold text-slate-900 font-mono">
                {loading ? '...' : dashboard?.total_residents ?? 0}
              </p>
              <div className="text-[11px] text-slate-500 mt-1">
                Tính nhân khẩu thường trú & tạm vắng hiện tại
              </div>
            </Link>

            <Link
              to="/change-requests"
              className={`p-5 rounded-2xl border shadow-xs hover:shadow-md transition block ${
                (dashboard?.pending_change_requests ?? 0) > 0
                  ? 'bg-amber-50/70 border-amber-200 hover:border-amber-300'
                  : 'bg-white border-slate-200/80 hover:border-emerald-200'
              }`}
            >
              <div className="flex items-center justify-between text-slate-600 mb-2">
                <span className="text-xs font-semibold">Đề nghị sửa hồ sơ chờ duyệt</span>
                <div
                  className={`w-8 h-8 rounded-xl flex items-center justify-center ${
                    (dashboard?.pending_change_requests ?? 0) > 0
                      ? 'bg-amber-100 text-amber-700'
                      : 'bg-emerald-50 text-emerald-600'
                  }`}
                >
                  <FileCheck2 className="w-4 h-4" />
                </div>
              </div>
              <p className="text-2xl font-bold text-slate-900 font-mono">
                {loading ? '...' : dashboard?.pending_change_requests ?? 0}
              </p>
              <div className="text-[11px] text-slate-600 mt-1">
                {(dashboard?.pending_change_requests ?? 0) > 0
                  ? 'Nhấn để mở màn hình phê duyệt hồ sơ cư dân'
                  : 'Không có yêu cầu tồn đọng'}
              </div>
            </Link>
          </div>

          {/* Expiring / Overdue Stays & Absences Alert Table */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <AlertTriangle
                  className={`w-4 h-4 ${
                    overdueCount > 0 ? 'text-rose-600' : 'text-amber-600'
                  }`}
                />
                <h3 className="text-sm font-bold text-slate-900">
                  Cảnh báo tạm trú / tạm vắng sắp hết hạn (≤ 15 ngày) & quá hạn
                </h3>
                <Badge variant={overdueCount > 0 ? 'danger' : expiringStays.length > 0 ? 'warning' : 'success'} size="sm">
                  {dashboard?.expiring_stays_count ?? expiringStays.length} hồ sơ
                </Badge>
              </div>
              <Link
                to="/temporary-stays"
                className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800"
              >
                <span>Mở quản lý Tạm trú / Tạm vắng</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {expiringStays.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-400">
                {loading
                  ? 'Đang kiểm tra lịch tạm trú / tạm vắng...'
                  : 'Hiện không có hồ sơ tạm trú hoặc tạm vắng nào sắp hết hạn hay quá hạn.'}
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
                    <tr>
                      <th className="py-3 px-4">Loại hồ sơ</th>
                      <th className="py-3 px-4">Họ và tên</th>
                      <th className="py-3 px-4">Hộ gia đình</th>
                      <th className="py-3 px-4">Ngày hết hạn</th>
                      <th className="py-3 px-4 text-center">Tình trạng</th>
                      <th className="py-3 px-4 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {expiringStays.map((item) => {
                      const isOverdue = Boolean(item.is_overdue) || item.days_left < 0;
                      const overdueDays =
                        item.days_overdue > 0 ? item.days_overdue : Math.abs(item.days_left);
                      return (
                        <tr
                          key={`${item.stay_type}-${item.record_id}`}
                          className={isOverdue ? 'bg-rose-50/40 hover:bg-rose-50/70' : 'hover:bg-slate-50'}
                        >
                          <td className="py-3 px-4">
                            <Badge variant={item.stay_type === 'TAM_TRU' ? 'info' : 'purple'} size="sm">
                              {item.stay_type === 'TAM_TRU' ? 'Tạm trú' : 'Tạm vắng'}
                            </Badge>
                          </td>
                          <td className="py-3 px-4 font-semibold text-slate-900">{item.full_name}</td>
                          <td className="py-3 px-4 font-mono text-slate-700">
                            {item.household_code || `Hộ #${item.household_id}`}
                          </td>
                          <td className="py-3 px-4 font-mono text-slate-700">{item.end_date}</td>
                          <td className="py-3 px-4 text-center">
                            {isOverdue ? (
                              <Badge variant="danger" dot size="sm">
                                Quá hạn {overdueDays} ngày
                              </Badge>
                            ) : (
                              <Badge variant="warning" dot size="sm">
                                Còn {item.days_left} ngày
                              </Badge>
                            )}
                          </td>
                          <td className="py-3 px-4 text-right">
                            <Link
                              to="/temporary-stays"
                              className="text-xs font-semibold text-blue-600 hover:text-blue-800 hover:underline"
                            >
                              Gia hạn / Xử lý
                            </Link>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
