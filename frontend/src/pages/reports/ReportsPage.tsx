import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  BarChart3,
  FileSpreadsheet,
  FileText,
  RefreshCw,
  AlertCircle,
  Wallet,
  HeartHandshake,
  Users,
  TrendingUp,
  Building2,
  ArrowRight,
  RotateCcw,
} from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { ApiClient } from '../../api';
import { useAuth } from '../../context/useAuth';
import { useToast } from '../../context/useToast';
import {
  BillingPeriod,
  DebtReport,
  DebtStatus,
  DemographicsReport,
  DonationCampaign,
  DonationSettlementReport,
  FeeGroup,
  FeeType,
  RevenueCategory,
  RevenueGroupBy,
  RevenueReport,
} from '../../types';
import { Button } from '../../components/common/Button';
import { Badge } from '../../components/common/Badge';
import { MonthlyRevenueChart } from '../../components/charts/MonthlyRevenueChart';
import { formatVND, triggerBlobDownload } from '../../utils/format';

type ReportTab = 'revenue' | 'debt' | 'donation-settlements' | 'demographics';

const CATEGORY_META: Record<
  RevenueCategory,
  { label: string; variant: 'info' | 'warning' | 'success' }
> = {
  MANDATORY_FEE: { label: 'Phí quản lý & dịch vụ', variant: 'info' },
  UTILITY_PASS_THROUGH: { label: 'Thu hộ tiện ích', variant: 'warning' },
  VOLUNTARY_DONATION: { label: 'Quỹ tự nguyện', variant: 'success' },
};

const FEE_GROUP_LABELS: Record<FeeGroup, string> = {
  MANAGEMENT: 'Quản lý vận hành',
  PARKING: 'Trông giữ xe',
  UTILITY: 'Tiện ích (Điện/Nước/Internet)',
  OTHER: 'Khoản thu khác',
};

const DEMOGRAPHIC_LABELS: Record<string, string> = {
  NAM: 'Nam',
  NU: 'Nữ',
  KHAC: 'Khác',
  '0-5': '0 – 5 tuổi (Mầm non)',
  '6-17': '6 – 17 tuổi (Học sinh)',
  '18-59': '18 – 59 tuổi (Lao động)',
  '60+': '60+ tuổi (Cao tuổi)',
  THUONG_TRU: 'Thường trú tại căn hộ',
  TAM_VANG: 'Đang tạm vắng có đăng ký',
};

const DEBT_STATUS_META: Record<
  DebtStatus,
  { label: string; variant: 'danger' | 'warning' | 'neutral' }
> = {
  OVERDUE: { label: 'Quá hạn', variant: 'danger' },
  PARTIAL: { label: 'Nộp một phần', variant: 'warning' },
  UNPAID: { label: 'Chưa nộp', variant: 'neutral' },
};

export const ReportsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const { success, error: toastError } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const isBqt = hasRole('BQT');

  const resolveValidTab = useCallback(
    (raw: string | null): ReportTab => {
      if (raw === 'debt') return 'debt';
      if (raw === 'donation-settlements') return 'donation-settlements';
      if (raw === 'demographics' && isBqt) return 'demographics';
      return 'revenue';
    },
    [isBqt]
  );

  const activeTab = resolveValidTab(searchParams.get('tab'));

  const handleSelectTab = (tab: ReportTab) => {
    if (tab === 'demographics' && !isBqt) return;
    setSearchParams({ tab }, { replace: true });
  };

  // Shared reference lists
  const [periods, setPeriods] = useState<BillingPeriod[]>([]);
  const [feeTypes, setFeeTypes] = useState<FeeType[]>([]);
  const [campaigns, setCampaigns] = useState<DonationCampaign[]>([]);

  const loadRefs = useCallback(async () => {
    try {
      const [pList, fList, cList] = await Promise.all([
        ApiClient.fetchAllPages<BillingPeriod>((p, ps) =>
          ApiClient.getBillingPeriods({ page: p, page_size: ps })
        ),
        ApiClient.fetchAllPages<FeeType>((p, ps) =>
          ApiClient.getFeeTypes({ page: p, page_size: ps })
        ),
        ApiClient.fetchAllPages<DonationCampaign>((p, ps) =>
          ApiClient.getDonationCampaigns({ page: p, page_size: ps })
        ),
      ]);
      setPeriods(pList);
      setFeeTypes(fList);
      setCampaigns(cList);
    } catch {
      // Non-blocking: tab loaders display connection errors directly
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadRefs();
    });
    return () => {
      cancelled = true;
    };
  }, [loadRefs]);

  // ==========================================
  // TAB 1: REVENUE 3-STREAM & PERIOD PROGRESS
  // ==========================================
  const [revFrom, setRevFrom] = useState('');
  const [revTo, setRevTo] = useState('');
  const [revGroupBy, setRevGroupBy] = useState<RevenueGroupBy>('month');
  const [revPeriodId, setRevPeriodId] = useState('');
  const [revReport, setRevReport] = useState<RevenueReport | null>(null);
  const [loadingRev, setLoadingRev] = useState(false);
  const [revError, setRevError] = useState<string | null>(null);
  const [exportingRev, setExportingRev] = useState<'xlsx' | 'pdf' | null>(null);

  const loadRevenue = useCallback(async () => {
    if (revFrom && revTo && revFrom > revTo) {
      setRevError('Ngày bắt đầu không được lớn hơn ngày kết thúc.');
      return;
    }
    setLoadingRev(true);
    setRevError(null);
    try {
      const data = await ApiClient.getRevenueReport({
        from: revFrom || undefined,
        to: revTo || undefined,
        group_by: revGroupBy,
        billing_period_id: revPeriodId ? Number(revPeriodId) : undefined,
      });
      setRevReport(data);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải báo cáo tổng thu.';
      setRevError(msg);
      toastError(msg);
    } finally {
      setLoadingRev(false);
    }
  }, [revFrom, revTo, revGroupBy, revPeriodId, toastError]);

  const handleExportRevenue = async (format: 'xlsx' | 'pdf') => {
    if (revFrom && revTo && revFrom > revTo) {
      toastError('Ngày bắt đầu không được lớn hơn ngày kết thúc.');
      return;
    }
    setExportingRev(format);
    try {
      const { blob, filename } = await ApiClient.downloadRevenueReport({
        format,
        from: revFrom || undefined,
        to: revTo || undefined,
        group_by: revGroupBy,
        billing_period_id: revPeriodId ? Number(revPeriodId) : undefined,
      });
      triggerBlobDownload(blob, filename || `bao-cao-tong-thu.${format}`);
      success(
        format === 'xlsx'
          ? 'Đã xuất báo cáo tổng thu Excel (.xlsx).'
          : 'Đã xuất báo cáo tổng thu PDF (.pdf).'
      );
    } catch (err: any) {
      toastError(err.message || `Không thể xuất báo cáo tổng thu ${format.toUpperCase()}.`);
    } finally {
      setExportingRev(null);
    }
  };

  useEffect(() => {
    if (activeTab !== 'revenue') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadRevenue();
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, loadRevenue]);

  // ==========================================
  // TAB 2: DEBT REPORT
  // ==========================================
  const [debtPeriodId, setDebtPeriodId] = useState('');
  const [debtFeeTypeId, setDebtFeeTypeId] = useState('');
  const [debtStatus, setDebtStatus] = useState<'ALL' | DebtStatus>('ALL');
  const [debtOverdueOnly, setDebtOverdueOnly] = useState(false);
  const [debtReport, setDebtReport] = useState<DebtReport | null>(null);
  const [loadingDebt, setLoadingDebt] = useState(false);
  const [debtError, setDebtError] = useState<string | null>(null);
  const [exportingDebt, setExportingDebt] = useState<'xlsx' | 'pdf' | null>(null);

  const loadDebt = useCallback(async () => {
    setLoadingDebt(true);
    setDebtError(null);
    try {
      const data = await ApiClient.getDebtReport({
        billing_period_id: debtPeriodId ? Number(debtPeriodId) : undefined,
        fee_type_id: debtFeeTypeId ? Number(debtFeeTypeId) : undefined,
        status: debtStatus !== 'ALL' ? debtStatus : undefined,
        overdue_only: debtOverdueOnly || undefined,
      });
      setDebtReport(data);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải báo cáo công nợ.';
      setDebtError(msg);
      toastError(msg);
    } finally {
      setLoadingDebt(false);
    }
  }, [debtPeriodId, debtFeeTypeId, debtStatus, debtOverdueOnly, toastError]);

  const handleExportDebt = async (format: 'xlsx' | 'pdf') => {
    setExportingDebt(format);
    try {
      const { blob, filename } = await ApiClient.downloadDebtReport({
        format,
        billing_period_id: debtPeriodId ? Number(debtPeriodId) : undefined,
        fee_type_id: debtFeeTypeId ? Number(debtFeeTypeId) : undefined,
        status: debtStatus !== 'ALL' ? debtStatus : undefined,
        overdue_only: debtOverdueOnly || undefined,
      });
      triggerBlobDownload(blob, filename || `bao-cao-cong-no.${format}`);
      success(
        format === 'xlsx'
          ? 'Đã xuất báo cáo công nợ Excel (.xlsx).'
          : 'Đã xuất báo cáo công nợ PDF (.pdf).'
      );
    } catch (err: any) {
      toastError(err.message || `Không thể xuất báo cáo công nợ ${format.toUpperCase()}.`);
    } finally {
      setExportingDebt(null);
    }
  };

  useEffect(() => {
    if (activeTab !== 'debt') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadDebt();
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, loadDebt]);

  // ==========================================
  // TAB 3: DONATION SETTLEMENTS (WARD FORM)
  // ==========================================
  const [settleCampaignId, setSettleCampaignId] = useState('');
  const [settleClosedOnly, setSettleClosedOnly] = useState(false);
  const [settleFrom, setSettleFrom] = useState('');
  const [settleTo, setSettleTo] = useState('');
  const [settleReport, setSettleReport] = useState<DonationSettlementReport | null>(null);
  const [loadingSettle, setLoadingSettle] = useState(false);
  const [settleError, setSettleError] = useState<string | null>(null);
  const [exportingSettle, setExportingSettle] = useState<'xlsx' | 'pdf' | null>(null);

  const loadSettlements = useCallback(async () => {
    if (settleFrom && settleTo && settleFrom > settleTo) {
      setSettleError('Ngày bắt đầu không được lớn hơn ngày kết thúc.');
      return;
    }
    setLoadingSettle(true);
    setSettleError(null);
    try {
      const data = await ApiClient.getDonationSettlements({
        campaign_id: settleCampaignId ? Number(settleCampaignId) : undefined,
        from: settleFrom || undefined,
        to: settleTo || undefined,
      });
      setSettleReport(data);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải báo cáo quyết toán quỹ tự nguyện.';
      setSettleError(msg);
      toastError(msg);
    } finally {
      setLoadingSettle(false);
    }
  }, [settleCampaignId, settleFrom, settleTo, toastError]);

  const handleExportSettlements = async (format: 'xlsx' | 'pdf') => {
    if (settleFrom && settleTo && settleFrom > settleTo) {
      toastError('Ngày bắt đầu không được lớn hơn ngày kết thúc.');
      return;
    }
    setExportingSettle(format);
    try {
      const { blob, filename } = await ApiClient.downloadDonationSettlements({
        format,
        campaign_id: settleCampaignId ? Number(settleCampaignId) : undefined,
        from: settleFrom || undefined,
        to: settleTo || undefined,
      });
      triggerBlobDownload(blob, filename || `quyet-toan-quy-tu-nguyen.${format}`);
      success(
        format === 'xlsx'
          ? 'Đã xuất biểu mẫu quyết toán quỹ Excel (.xlsx).'
          : 'Đã xuất biểu mẫu quyết toán quỹ PDF (.pdf).'
      );
    } catch (err: any) {
      toastError(err.message || `Không thể xuất báo cáo quyết toán ${format.toUpperCase()}.`);
    } finally {
      setExportingSettle(null);
    }
  };

  useEffect(() => {
    if (activeTab !== 'donation-settlements') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadSettlements();
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, loadSettlements]);

  const displayedSettlementRows = useMemo(() => {
    const rows = settleReport?.rows || [];
    return settleClosedOnly ? rows.filter((r) => r.status === 'CLOSED') : rows;
  }, [settleReport, settleClosedOnly]);

  const displayedSettlementGrandTotal = useMemo(
    () => displayedSettlementRows.reduce((acc, r) => acc + (Number(r.total_collected) || 0), 0),
    [displayedSettlementRows]
  );

  // ==========================================
  // TAB 4: DEMOGRAPHICS (BQT ONLY)
  // ==========================================
  const [demoReport, setDemoReport] = useState<DemographicsReport | null>(null);
  const [loadingDemo, setLoadingDemo] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [exportingDemo, setExportingDemo] = useState<'xlsx' | 'pdf' | null>(null);

  const loadDemographics = useCallback(async () => {
    if (!isBqt) return;
    setLoadingDemo(true);
    setDemoError(null);
    try {
      const data = await ApiClient.getDemographicsReport();
      setDemoReport(data);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải báo cáo cơ cấu nhân khẩu.';
      setDemoError(msg);
      toastError(msg);
    } finally {
      setLoadingDemo(false);
    }
  }, [isBqt, toastError]);

  const handleExportDemographics = async (format: 'xlsx' | 'pdf') => {
    if (!isBqt) return;
    setExportingDemo(format);
    try {
      const { blob, filename } = await ApiClient.downloadDemographicsReport(format);
      triggerBlobDownload(blob, filename || `bao-cao-co-cau-nhan-khau.${format}`);
      success(
        format === 'xlsx'
          ? 'Đã xuất báo cáo cơ cấu nhân khẩu Excel (.xlsx).'
          : 'Đã xuất báo cáo cơ cấu nhân khẩu PDF (.pdf).'
      );
    } catch (err: any) {
      toastError(err.message || `Không thể xuất báo cáo nhân khẩu ${format.toUpperCase()}.`);
    } finally {
      setExportingDemo(null);
    }
  };

  useEffect(() => {
    if (activeTab !== 'demographics' || !isBqt) return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadDemographics();
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, isBqt, loadDemographics]);

  const debtOverdueCount = useMemo(
    () => (debtReport?.rows || []).filter((r) => r.is_overdue || r.status === 'OVERDUE').length,
    [debtReport]
  );

  const renderDistributionCard = (
    title: string,
    buckets: Array<{ key: string; count: number }>,
    totalResidents: number,
    barColorClass: string
  ) => (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5 space-y-4">
      <h3 className="text-sm font-bold text-slate-900">{title}</h3>
      <div className="space-y-3">
        {buckets.map((b) => {
          const pct = totalResidents > 0 ? (b.count / totalResidents) * 100 : 0;
          return (
            <div key={b.key} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-slate-700">
                  {DEMOGRAPHIC_LABELS[b.key] || b.key}
                </span>
                <span className="font-mono font-semibold text-slate-900">
                  {b.count} người{' '}
                  <span className="text-slate-400 font-normal">({pct.toFixed(1)}%)</span>
                </span>
              </div>
              <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${barColorClass}`}
                  style={{ width: `${Math.min(100, pct)}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-blue-600" />
            <span>Báo cáo & Thống kê Điều hành</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Tổng hợp doanh thu 3 luồng thu độc lập, công nợ đọng, quyết toán quỹ tự nguyện
            {isBqt ? ' và cơ cấu nhân khẩu thường trú' : ''} kèm xuất biểu mẫu Excel / PDF.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            if (activeTab === 'revenue') loadRevenue();
            else if (activeTab === 'debt') loadDebt();
            else if (activeTab === 'donation-settlements') loadSettlements();
            else if (activeTab === 'demographics' && isBqt) loadDemographics();
          }}
          isLoading={loadingRev || loadingDebt || loadingSettle || loadingDemo}
          icon={<RefreshCw className="w-3.5 h-3.5" />}
        >
          Làm mới dữ liệu
        </Button>
      </div>

      {/* Tabs Navigation */}
      <div className="flex flex-wrap gap-2 bg-white p-2 rounded-2xl border border-slate-200 shadow-xs">
        <button
          type="button"
          onClick={() => handleSelectTab('revenue')}
          className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
            activeTab === 'revenue'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 hover:bg-slate-100'
          }`}
        >
          <TrendingUp className="w-4 h-4" />
          <span>Tổng thu 3 luồng & Tiến độ kỳ</span>
        </button>

        <button
          type="button"
          onClick={() => handleSelectTab('debt')}
          className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
            activeTab === 'debt'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 hover:bg-slate-100'
          }`}
        >
          <Wallet className="w-4 h-4" />
          <span>Báo cáo công nợ</span>
        </button>

        <button
          type="button"
          onClick={() => handleSelectTab('donation-settlements')}
          className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
            activeTab === 'donation-settlements'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 hover:bg-slate-100'
          }`}
        >
          <HeartHandshake className="w-4 h-4" />
          <span>Quyết toán quỹ tự nguyện</span>
        </button>

        {isBqt && (
          <button
            type="button"
            onClick={() => handleSelectTab('demographics')}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
              activeTab === 'demographics'
                ? 'bg-blue-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Users className="w-4 h-4" />
            <span>Cơ cấu nhân khẩu</span>
          </button>
        )}
      </div>

      {/* ============================================================ */}
      {/* TAB 1: REVENUE REPORT (3 STREAMS & PERIOD PROGRESS)          */}
      {/* ============================================================ */}
      {activeTab === 'revenue' && (
        <div className="space-y-5">
          {/* Filter Bar */}
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Từ ngày
                </label>
                <input
                  type="date"
                  max={revTo || undefined}
                  value={revFrom}
                  onChange={(e) => setRevFrom(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Đến ngày
                </label>
                <input
                  type="date"
                  min={revFrom || undefined}
                  value={revTo}
                  onChange={(e) => setRevTo(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Tiêu chí gom nhóm
                </label>
                <select
                  value={revGroupBy}
                  onChange={(e) => setRevGroupBy(e.target.value as RevenueGroupBy)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="month">Theo tháng & luồng thu</option>
                  <option value="revenue_category">Theo 3 luồng thu</option>
                  <option value="fee_group">Theo nhóm khoản thu</option>
                  <option value="fee_type">Theo từng khoản thu / quỹ</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Kỳ thu thống kê tiến độ (tùy chọn)
                </label>
                <select
                  value={revPeriodId}
                  onChange={(e) => setRevPeriodId(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">-- Không chọn kỳ cụ thể --</option>
                  {periods.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.period_month.slice(0, 7)})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setRevFrom('');
                  setRevTo('');
                  setRevGroupBy('month');
                  setRevPeriodId('');
                }}
                icon={<RotateCcw className="w-3.5 h-3.5" />}
              >
                Đặt lại bộ lọc
              </Button>

              <div className="flex flex-wrap items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleExportRevenue('xlsx')}
                  isLoading={exportingRev === 'xlsx'}
                  icon={<FileSpreadsheet className="w-3.5 h-3.5 text-emerald-600" />}
                >
                  Xuất Excel (.xlsx)
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => handleExportRevenue('pdf')}
                  isLoading={exportingRev === 'pdf'}
                  icon={<FileText className="w-3.5 h-3.5" />}
                >
                  Xuất PDF (.pdf)
                </Button>
              </div>
            </div>
          </div>

          {revError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center gap-2.5">
              <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
              <span>{revError}</span>
            </div>
          )}

          {/* 3-Stream KPI Cards + Grand Total */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white p-5 rounded-2xl border border-blue-200/80 shadow-xs">
              <span className="text-xs font-semibold text-blue-700">Phí quản lý & dịch vụ</span>
              <p className="text-xl font-bold text-slate-900 font-mono mt-2">
                {loadingRev ? '...' : formatVND(revReport?.management_collected ?? 0)}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">Luồng thu bắt buộc hợp lệ</p>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-amber-200/80 shadow-xs">
              <span className="text-xs font-semibold text-amber-700">Thu hộ tiện ích</span>
              <p className="text-xl font-bold text-slate-900 font-mono mt-2">
                {loadingRev ? '...' : formatVND(revReport?.utility_collected ?? 0)}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">Điện, nước, Internet chuyển nhà cung cấp</p>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-emerald-200/80 shadow-xs">
              <span className="text-xs font-semibold text-emerald-700">Quỹ tự nguyện</span>
              <p className="text-xl font-bold text-slate-900 font-mono mt-2">
                {loadingRev ? '...' : formatVND(revReport?.donation_collected ?? 0)}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">Hạch toán riêng, không cộng nợ bắt buộc</p>
            </div>

            <div className="bg-slate-900 text-white p-5 rounded-2xl shadow-xs">
              <span className="text-xs font-semibold text-blue-200">Tổng thực thu hợp lệ</span>
              <p className="text-xl font-bold font-mono mt-2">
                {loadingRev ? '...' : formatVND(revReport?.total_collected ?? 0)}
              </p>
              <p className="text-[11px] text-slate-300 mt-1">
                Phải thu phát sinh: {formatVND(revReport?.total_receivable ?? 0)}
              </p>
            </div>
          </div>

          {/* Period Collection Progress Block (when billing_period_id selected) */}
          {revPeriodId &&
            revReport &&
            revReport.collection_rate_pct !== null &&
            revReport.collection_rate_pct !== undefined && (
              <div className="bg-white p-5 rounded-2xl border border-indigo-200 shadow-xs space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      Thống kê tiến độ thu phí theo kỳ đã chọn
                    </h3>
                    <p className="text-xs text-slate-500">
                      Tỷ lệ hoàn thành tính theo số tiền thực thu + số dư có áp dụng trên tổng phải thu kỳ.
                    </p>
                  </div>
                  <Badge variant="info" size="sm">
                    Hoàn thành {Number(revReport.collection_rate_pct).toFixed(1)}%
                  </Badge>
                </div>

                <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                  <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200">
                    <p className="text-emerald-700 font-medium">Hộ đã nộp đủ</p>
                    <p className="text-lg font-bold font-mono text-emerald-900 mt-1">
                      {revReport.paid_households_count ?? 0} hộ
                    </p>
                  </div>
                  <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200">
                    <p className="text-amber-700 font-medium">Hộ nộp một phần</p>
                    <p className="text-lg font-bold font-mono text-amber-900 mt-1">
                      {revReport.partial_households_count ?? 0} hộ
                    </p>
                  </div>
                  <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200">
                    <p className="text-rose-700 font-medium">Hộ chưa nộp</p>
                    <p className="text-lg font-bold font-mono text-rose-900 mt-1">
                      {revReport.unpaid_households_count ?? 0} hộ
                    </p>
                  </div>
                  <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                    <p className="text-slate-600 font-medium">Tổng nợ còn lại của kỳ</p>
                    <p className="text-lg font-bold font-mono text-slate-900 mt-1">
                      {formatVND(revReport.total_debt ?? 0)}
                    </p>
                  </div>
                </div>

                <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-blue-600 to-emerald-500 rounded-full transition-all duration-500"
                    style={{
                      width: `${Math.min(100, Math.max(0, Number(revReport.collection_rate_pct)))}%`,
                    }}
                  />
                </div>
              </div>
            )}

          {/* Monthly Chart (when group_by = month) */}
          {revGroupBy === 'month' && (
            <MonthlyRevenueChart rows={revReport?.rows || []} maxMonths={12} />
          )}

          {/* Detailed Breakdown Table */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex items-center justify-between text-xs">
              <h3 className="text-sm font-bold text-slate-800">Bảng chi tiết tổng hợp thu</h3>
              <span className="font-mono text-slate-500">
                {revReport?.rows.length || 0} dòng tổng hợp
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Tháng</th>
                    <th className="py-3 px-4">Luồng thu</th>
                    <th className="py-3 px-4">Chi tiết khoản thu / nhóm / quỹ</th>
                    <th className="py-3 px-4 text-right">Phải thu</th>
                    <th className="py-3 px-4 text-right">Thực thu hợp lệ</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {!revReport || revReport.rows.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-slate-400">
                        {loadingRev
                          ? 'Đang tổng hợp báo cáo thu...'
                          : 'Không có dữ liệu giao dịch phù hợp với bộ lọc.'}
                      </td>
                    </tr>
                  ) : (
                    revReport.rows.map((r, idx) => {
                      const cat = CATEGORY_META[r.revenue_category] || {
                        label: r.revenue_category,
                        variant: 'info' as const,
                      };
                      const detailLabel = r.fee_name
                        ? r.fee_code
                          ? `${r.fee_name} (${r.fee_code})`
                          : r.fee_name
                        : r.campaign_name
                          ? r.campaign_name
                          : r.fee_group
                            ? FEE_GROUP_LABELS[r.fee_group] || r.fee_group
                            : cat.label;
                      return (
                        <tr
                          key={`${r.period_month || 'all'}-${r.revenue_category}-${r.fee_type_id || r.campaign_id || idx}`}
                          className="hover:bg-slate-50"
                        >
                          <td className="py-3 px-4 font-mono text-slate-700">
                            {r.period_month ? r.period_month.slice(0, 7) : 'Toàn kỳ lọc'}
                          </td>
                          <td className="py-3 px-4">
                            <Badge variant={cat.variant} size="sm">
                              {cat.label}
                            </Badge>
                          </td>
                          <td className="py-3 px-4 font-medium text-slate-900">{detailLabel}</td>
                          <td className="py-3 px-4 text-right font-mono text-slate-600">
                            {r.receivable !== null && r.receivable !== undefined
                              ? formatVND(r.receivable)
                              : '---'}
                          </td>
                          <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                            {formatVND(r.collected)}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* TAB 2: DEBT REPORT                                           */}
      {/* ============================================================ */}
      {activeTab === 'debt' && (
        <div className="space-y-5">
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Kỳ thu phí
                </label>
                <select
                  value={debtPeriodId}
                  onChange={(e) => setDebtPeriodId(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">Tất cả các kỳ thu</option>
                  {periods.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.period_month.slice(0, 7)})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Khoản thu
                </label>
                <select
                  value={debtFeeTypeId}
                  onChange={(e) => setDebtFeeTypeId(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">Tất cả khoản thu bắt buộc</option>
                  {feeTypes
                    .filter((f) => f.is_mandatory && !f.is_pass_through)
                    .map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.name} ({f.code})
                      </option>
                    ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Trạng thái nợ
                </label>
                <select
                  value={debtStatus}
                  onChange={(e) => setDebtStatus(e.target.value as 'ALL' | DebtStatus)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="ALL">Tất cả trạng thái</option>
                  <option value="OVERDUE">Quá hạn</option>
                  <option value="UNPAID">Chưa nộp</option>
                  <option value="PARTIAL">Nộp một phần</option>
                </select>
              </div>

              <div className="flex items-end pb-1">
                <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={debtOverdueOnly}
                    onChange={(e) => setDebtOverdueOnly(e.target.checked)}
                    className="w-4 h-4 rounded border-slate-300 text-rose-600 focus:ring-rose-500"
                  />
                  <span>Chỉ hiển thị hộ quá hạn nộp</span>
                </label>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
              <Link
                to="/cashier"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:text-blue-800"
              >
                <span>Mở Quầy thu ngân & Gạch nợ</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>

              <div className="flex flex-wrap items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleExportDebt('xlsx')}
                  isLoading={exportingDebt === 'xlsx'}
                  icon={<FileSpreadsheet className="w-3.5 h-3.5 text-emerald-600" />}
                >
                  Xuất Excel (.xlsx)
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => handleExportDebt('pdf')}
                  isLoading={exportingDebt === 'pdf'}
                  icon={<FileText className="w-3.5 h-3.5" />}
                >
                  Xuất PDF (.pdf)
                </Button>
              </div>
            </div>
          </div>

          {debtError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center gap-2.5">
              <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
              <span>{debtError}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-white p-5 rounded-2xl border border-rose-200 shadow-xs">
              <span className="text-xs font-semibold text-rose-700">Tổng công nợ đọng</span>
              <p className="text-2xl font-bold text-rose-700 font-mono mt-1.5">
                {loadingDebt ? '...' : formatVND(debtReport?.total_debt ?? 0)}
              </p>
            </div>
            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs">
              <span className="text-xs font-semibold text-slate-600">Số hộ đang còn nợ</span>
              <p className="text-2xl font-bold text-slate-900 font-mono mt-1.5">
                {loadingDebt ? '...' : `${debtReport?.rows.length ?? 0} hộ`}
              </p>
            </div>
            <div className="bg-white p-5 rounded-2xl border border-amber-200 shadow-xs">
              <span className="text-xs font-semibold text-amber-700">Số hộ đã quá hạn</span>
              <p className="text-2xl font-bold text-amber-700 font-mono mt-1.5">
                {loadingDebt ? '...' : `${debtOverdueCount} hộ`}
              </p>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Hộ / Căn hộ</th>
                    <th className="py-3 px-4">Chủ hộ & Liên hệ</th>
                    <th className="py-3 px-4 text-center">Số kỳ nợ</th>
                    <th className="py-3 px-4">Hạn nộp sớm nhất</th>
                    <th className="py-3 px-4 text-right">Đã nộp</th>
                    <th className="py-3 px-4 text-right">Còn nợ</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {!debtReport || debtReport.rows.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400">
                        {loadingDebt
                          ? 'Đang tải danh sách công nợ...'
                          : 'Không có hộ gia đình nào còn công nợ theo bộ lọc hiện tại.'}
                      </td>
                    </tr>
                  ) : (
                    debtReport.rows.map((row) => {
                      const st = DEBT_STATUS_META[row.status] || {
                        label: row.status,
                        variant: 'neutral' as const,
                      };
                      return (
                        <tr
                          key={row.household_id}
                          className={
                            row.is_overdue
                              ? 'bg-rose-50/40 hover:bg-rose-50/70'
                              : 'hover:bg-slate-50'
                          }
                        >
                          <td className="py-3 px-4">
                            <p className="font-mono font-bold text-blue-700">
                              {row.household_code}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              {row.apartment_code ? `Căn hộ ${row.apartment_code}` : 'Chưa gán căn'}
                            </p>
                          </td>
                          <td className="py-3 px-4">
                            <p className="font-semibold text-slate-900">
                              {row.head_name || '---'}
                            </p>
                            <p className="text-[11px] font-mono text-slate-500">
                              {row.head_phone || '---'}
                            </p>
                          </td>
                          <td className="py-3 px-4 text-center font-mono font-semibold text-slate-800">
                            {row.unpaid_periods}
                          </td>
                          <td className="py-3 px-4 font-mono text-slate-700">
                            <p>{row.due_date || '---'}</p>
                            {row.is_overdue && row.days_overdue > 0 && (
                              <p className="text-[11px] text-rose-600 font-semibold">
                                Quá hạn {row.days_overdue} ngày
                              </p>
                            )}
                          </td>
                          <td className="py-3 px-4 text-right font-mono text-emerald-700">
                            {formatVND(row.paid_amount)}
                          </td>
                          <td className="py-3 px-4 text-right font-mono font-bold text-rose-700">
                            {formatVND(row.total_debt)}
                          </td>
                          <td className="py-3 px-4 text-center">
                            <Badge variant={st.variant} dot size="sm">
                              {st.label}
                            </Badge>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* TAB 3: DONATION SETTLEMENTS (WARD / MTTQ FORM)               */}
      {/* ============================================================ */}
      {activeTab === 'donation-settlements' && (
        <div className="space-y-5">
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Đợt vận động quỹ
                </label>
                <select
                  value={settleCampaignId}
                  onChange={(e) => setSettleCampaignId(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">Tất cả các đợt vận động</option>
                  {campaigns.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.code}) — {c.status === 'CLOSED' ? 'Đã đóng' : 'Đang mở'}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Từ ngày đóng góp
                </label>
                <input
                  type="date"
                  max={settleTo || undefined}
                  value={settleFrom}
                  onChange={(e) => setSettleFrom(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Đến ngày đóng góp
                </label>
                <input
                  type="date"
                  min={settleFrom || undefined}
                  value={settleTo}
                  onChange={(e) => setSettleTo(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </div>

              <div className="flex items-end pb-1">
                <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={settleClosedOnly}
                    onChange={(e) => setSettleClosedOnly(e.target.checked)}
                    className="w-4 h-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                  />
                  <span>Chỉ xem đợt đã kết thúc</span>
                </label>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
              <div className="flex items-center gap-3">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setSettleCampaignId('');
                    setSettleClosedOnly(false);
                    setSettleFrom('');
                    setSettleTo('');
                  }}
                  icon={<RotateCcw className="w-3.5 h-3.5" />}
                >
                  Đặt lại
                </Button>
                <Link
                  to="/donations"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800"
                >
                  <span>Quản lý đợt vận động</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleExportSettlements('xlsx')}
                  isLoading={exportingSettle === 'xlsx'}
                  icon={<FileSpreadsheet className="w-3.5 h-3.5 text-emerald-600" />}
                >
                  Xuất Excel mẫu Phường
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => handleExportSettlements('pdf')}
                  isLoading={exportingSettle === 'pdf'}
                  icon={<FileText className="w-3.5 h-3.5" />}
                >
                  Xuất PDF mẫu Phường
                </Button>
              </div>
            </div>
          </div>

          {settleError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center gap-2.5">
              <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
              <span>{settleError}</span>
            </div>
          )}

          {/* Summary Card */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-emerald-900 text-white p-5 rounded-2xl shadow-xs">
              <span className="text-xs font-semibold text-emerald-200">
                Tổng tiền quyên góp hợp lệ toàn kỳ
              </span>
              <p className="text-2xl font-bold font-mono mt-1.5">
                {loadingSettle ? '...' : formatVND(displayedSettlementGrandTotal)}
              </p>
              <p className="text-[11px] text-emerald-200/90 mt-1">
                Chỉ tính phiếu hợp lệ chưa hủy
              </p>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs">
              <span className="text-xs font-semibold text-slate-600">Số đợt vận động</span>
              <p className="text-2xl font-bold text-slate-900 font-mono mt-1.5">
                {loadingSettle ? '...' : `${displayedSettlementRows.length} đợt`}
              </p>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs">
              <span className="text-xs font-semibold text-slate-600">Tổng số phiếu hợp lệ</span>
              <p className="text-2xl font-bold text-slate-900 font-mono mt-1.5">
                {loadingSettle
                  ? '...'
                  : `${displayedSettlementRows.reduce((s, r) => s + r.valid_voucher_count, 0)} phiếu`}
              </p>
            </div>
          </div>

          {/* Settlements Table */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex items-center justify-between text-xs">
              <h3 className="text-sm font-bold text-slate-800">
                Bảng tổng hợp quyết toán quỹ vận động tự nguyện (mẫu Phường / MTTQ)
              </h3>
              <span className="font-mono text-slate-500">
                {displayedSettlementRows.length} đợt vận động
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Mã đợt</th>
                    <th className="py-3 px-4">Tên quỹ vận động</th>
                    <th className="py-3 px-4">Thời gian thực hiện</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    <th className="py-3 px-4 text-right">Số hộ đóng góp</th>
                    <th className="py-3 px-4 text-right">Số phiếu hợp lệ</th>
                    <th className="py-3 px-4 text-right">Tổng thu hợp lệ</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {displayedSettlementRows.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400">
                        {loadingSettle
                          ? 'Đang tải bảng quyết toán quỹ...'
                          : 'Không có đợt vận động nào phù hợp với điều kiện lọc.'}
                      </td>
                    </tr>
                  ) : (
                    displayedSettlementRows.map((row) => (
                      <tr key={row.campaign_id} className="hover:bg-slate-50">
                        <td className="py-3 px-4 font-mono font-bold text-blue-700">
                          {row.campaign_code}
                        </td>
                        <td className="py-3 px-4 font-semibold text-slate-900">
                          {row.campaign_name}
                        </td>
                        <td className="py-3 px-4 font-mono text-slate-600 whitespace-nowrap">
                          {row.start_date || '---'} → {row.end_date || '---'}
                        </td>
                        <td className="py-3 px-4 text-center">
                          <Badge
                            variant={row.status === 'ACTIVE' ? 'success' : 'neutral'}
                            dot
                            size="sm"
                          >
                            {row.status === 'ACTIVE' ? 'Đang mở' : 'Đã đóng'}
                          </Badge>
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-semibold text-slate-800">
                          {row.contributing_households}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-slate-700">
                          {row.valid_voucher_count}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">
                          {formatVND(row.total_collected)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ============================================================ */}
      {/* TAB 4: DEMOGRAPHICS REPORT (BQT ONLY)                        */}
      {/* ============================================================ */}
      {activeTab === 'demographics' && isBqt && (
        <div className="space-y-5">
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="text-xs text-slate-600">
              <p className="font-semibold text-slate-900">
                Thống kê cơ cấu nhân khẩu thường trú hiện tại
              </p>
              <p className="mt-0.5">
                Chỉ tính nhân khẩu thường trú và tạm vắng hiện tại; tự động loại trừ nhân khẩu đã
                chuyển đi, đã qua đời, đã xóa mềm và khách tạm trú.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 flex-shrink-0">
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleExportDemographics('xlsx')}
                isLoading={exportingDemo === 'xlsx'}
                icon={<FileSpreadsheet className="w-3.5 h-3.5 text-emerald-600" />}
              >
                Xuất Excel (.xlsx)
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => handleExportDemographics('pdf')}
                isLoading={exportingDemo === 'pdf'}
                icon={<FileText className="w-3.5 h-3.5" />}
              >
                Xuất PDF (.pdf)
              </Button>
            </div>
          </div>

          {demoError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center gap-2.5">
              <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
              <span>{demoError}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-slate-500">Tổng hộ gia đình đang cư trú</p>
                <p className="text-3xl font-bold font-mono text-slate-900 mt-1">
                  {loadingDemo ? '...' : demoReport?.total_households ?? 0}
                </p>
              </div>
              <div className="w-11 h-11 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center">
                <Building2 className="w-5 h-5" />
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-slate-500">Tổng nhân khẩu thường trú</p>
                <p className="text-3xl font-bold font-mono text-indigo-700 mt-1">
                  {loadingDemo ? '...' : demoReport?.total_residents ?? 0}
                </p>
              </div>
              <div className="w-11 h-11 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                <Users className="w-5 h-5" />
              </div>
            </div>
          </div>

          {demoReport && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
              {renderDistributionCard(
                'Phân bổ theo Giới tính',
                demoReport.by_gender,
                demoReport.total_residents,
                'bg-blue-600'
              )}
              {renderDistributionCard(
                'Phân bổ theo 4 Nhóm tuổi',
                demoReport.by_age_group,
                demoReport.total_residents,
                'bg-indigo-600'
              )}
              {renderDistributionCard(
                'Phân bổ theo Trạng thái cư trú',
                demoReport.by_residence_status,
                demoReport.total_residents,
                'bg-emerald-600'
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
