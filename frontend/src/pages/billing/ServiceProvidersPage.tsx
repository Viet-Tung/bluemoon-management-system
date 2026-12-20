import React, { useEffect, useState, useCallback, useMemo, useRef } from 'react';
import {
  Building,
  Plus,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  Handshake,
  Receipt,
  Download,
  FileSpreadsheet,
  Ban,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  ProviderSettlement,
  ServiceProvider,
  ServiceType,
  UtilityPayment,
} from '../../types';
import { useAuth } from '../../context/useAuth';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { useToast } from '../../context/useToast';
import { formatVND, getTodayISO, triggerBlobDownload } from '../../utils/format';

const PAGE_SIZE = 20;

const getCurrentMonthYM = (): string => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
};

const SERVICE_TYPE_LABELS: Record<ServiceType, string> = {
  ELECTRIC: 'Điện lực',
  WATER: 'Cấp nước',
  INTERNET: 'Viễn thông / Internet',
  OTHER: 'Dịch vụ khác',
};

type ServiceProvidersTab = 'providers' | 'utility-payments' | 'settlements';

export const ServiceProvidersPage: React.FC = () => {
  const { hasRole } = useAuth();
  const isBqt = hasRole('BQT');
  const isAccountant = hasRole('ACCOUNTANT');
  const isTreasurer = hasRole('TREASURER');
  const canViewProviders = isBqt || isAccountant;
  const canViewUtilityPayments = isAccountant || isTreasurer;
  const canViewSettlements = isBqt || isAccountant;

  const { success, error: toastError } = useToast();

  const [activeTab, setActiveTab] = useState<ServiceProvidersTab>(() =>
    canViewProviders ? 'providers' : 'utility-payments'
  );

  // Providers state (BQT read-only, ACCOUNTANT read/write; NEVER called by TREASURER)
  const [providers, setProviders] = useState<ServiceProvider[]>([]);
  const [allProviders, setAllProviders] = useState<ServiceProvider[]>([]);
  const [provTotal, setProvTotal] = useState(0);
  const [provPage, setProvPage] = useState(1);
  const [loadingProv, setLoadingProv] = useState(false);
  const [provError, setProvError] = useState<string | null>(null);

  // Create provider modal (ACCOUNTANT only)
  const [addProvOpen, setAddProvOpen] = useState(false);
  const [provName, setProvName] = useState('');
  const [provNameError, setProvNameError] = useState<string | undefined>(undefined);
  const [provType, setProvType] = useState<ServiceType>('ELECTRIC');
  const [provContact, setProvContact] = useState('');
  const [submittingProv, setSubmittingProv] = useState(false);
  const provNameRef = useRef<HTMLInputElement>(null);

  // Utility Payments state (ACCOUNTANT & TREASURER only; NEVER called by BQT)
  const [utilPayments, setUtilPayments] = useState<UtilityPayment[]>([]);
  const [upTotal, setUpTotal] = useState(0);
  const [upPage, setUpPage] = useState(1);
  const [upMonthFilter, setUpMonthFilter] = useState('');
  const [upProvFilter, setUpProvFilter] = useState('');
  const [upStatusFilter, setUpStatusFilter] = useState('ALL');
  const [loadingUp, setLoadingUp] = useState(false);
  const [upError, setUpError] = useState<string | null>(null);
  const [downloadingUpId, setDownloadingUpId] = useState<number | null>(null);

  // Cancel utility payment modal (ACCOUNTANT only)
  const [cancelUpTarget, setCancelUpTarget] = useState<UtilityPayment | null>(null);
  const [cancelUpReason, setCancelUpReason] = useState('');
  const [submittingCancelUp, setSubmittingCancelUp] = useState(false);

  // Settlements state (BQT read-only + export, ACCOUNTANT full; NEVER called by TREASURER)
  const [settlements, setSettlements] = useState<ProviderSettlement[]>([]);
  const [settleTotal, setSettleTotal] = useState(0);
  const [settlePage, setSettlePage] = useState(1);
  const [settleProvFilter, setSettleProvFilter] = useState('');
  const [settleMonthFilter, setSettleMonthFilter] = useState('');
  const [settleStatusFilter, setSettleStatusFilter] = useState('ALL');
  const [loadingSettle, setLoadingSettle] = useState(false);
  const [settleError, setSettleError] = useState<string | null>(null);
  const [exportingSettle, setExportingSettle] = useState<'xlsx' | 'pdf' | null>(null);

  // Create settlement modal (ACCOUNTANT only)
  const [createSettleOpen, setCreateSettleOpen] = useState(false);
  const [newSettleProvId, setNewSettleProvId] = useState<string>('');
  const [newSettleMonth, setNewSettleMonth] = useState(() => getCurrentMonthYM());
  const [submittingCreateSettle, setSubmittingCreateSettle] = useState(false);

  // Reconcile modal (ACCOUNTANT only)
  const [reconcileTarget, setReconcileTarget] = useState<ProviderSettlement | null>(null);
  const [amountRemitted, setAmountRemitted] = useState('');
  const [remittedDate, setRemittedDate] = useState(() => getTodayISO());
  const [reconcileNote, setReconcileNote] = useState('');
  const [submittingReconcile, setSubmittingReconcile] = useState(false);

  const providerMap = useMemo(() => {
    const m = new Map<number, ServiceProvider>();
    allProviders.forEach((p) => m.set(p.id, p));
    return m;
  }, [allProviders]);

  const activeProviders = useMemo(() => allProviders.filter((p) => p.is_active), [allProviders]);

  const loadLookupData = useCallback(async () => {
    if (!canViewProviders) return;
    const provList = await ApiClient.fetchAllPages((p, ps) =>
      ApiClient.getServiceProviders({ page: p, page_size: ps })
    ).catch(() => []);
    setAllProviders(provList);
  }, [canViewProviders]);

  const loadProviders = useCallback(async () => {
    if (!canViewProviders) return;
    setLoadingProv(true);
    setProvError(null);
    try {
      const res = await ApiClient.getServiceProviders({ page: provPage, page_size: PAGE_SIZE });
      setProviders(res.items || []);
      setProvTotal(res.total || 0);
    } catch (err: any) {
      setProvError(err.message || 'Không thể tải danh sách nhà cung cấp.');
    } finally {
      setLoadingProv(false);
    }
  }, [canViewProviders, provPage]);

  const loadUtilityPayments = useCallback(async () => {
    if (!canViewUtilityPayments) return;
    setLoadingUp(true);
    setUpError(null);
    try {
      const res = await ApiClient.getUtilityPayments({
        page: upPage,
        page_size: PAGE_SIZE,
        billing_month: upMonthFilter ? `${upMonthFilter}-01` : undefined,
        provider_id: upProvFilter ? Number(upProvFilter) : undefined,
        status: upStatusFilter !== 'ALL' ? upStatusFilter : undefined,
      });
      setUtilPayments(res.items || []);
      setUpTotal(res.total || 0);
    } catch (err: any) {
      setUpError(err.message || 'Không thể tải danh sách giao dịch thu hộ tiện ích.');
    } finally {
      setLoadingUp(false);
    }
  }, [canViewUtilityPayments, upPage, upMonthFilter, upProvFilter, upStatusFilter]);

  const loadSettlements = useCallback(async () => {
    if (!canViewSettlements) return;
    setLoadingSettle(true);
    setSettleError(null);
    try {
      const params: any = { page: settlePage, page_size: PAGE_SIZE };
      if (settleProvFilter) params.provider_id = Number(settleProvFilter);
      if (settleMonthFilter) params.billing_month = `${settleMonthFilter}-01`;
      if (settleStatusFilter !== 'ALL') params.status = settleStatusFilter;

      const res = await ApiClient.getProviderSettlements(params);
      setSettlements(res.items || []);
      setSettleTotal(res.total || 0);
    } catch (err: any) {
      setSettleError(err.message || 'Không thể tải dữ liệu đối soát thu hộ.');
    } finally {
      setLoadingSettle(false);
    }
  }, [canViewSettlements, settlePage, settleProvFilter, settleMonthFilter, settleStatusFilter]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadLookupData();
    });
    return () => {
      cancelled = true;
    };
  }, [loadLookupData]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (cancelled) return;
      if (activeTab === 'providers' && canViewProviders) {
        void loadProviders();
      } else if (activeTab === 'utility-payments' && canViewUtilityPayments) {
        void loadUtilityPayments();
      } else if (activeTab === 'settlements' && canViewSettlements) {
        void loadSettlements();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [
    activeTab,
    canViewProviders,
    canViewUtilityPayments,
    canViewSettlements,
    loadProviders,
    loadUtilityPayments,
    loadSettlements,
  ]);

  const handleCreateProvider = async (e: React.FormEvent) => {
    e.preventDefault();
    setProvNameError(undefined);
    if (!provName.trim()) {
      const msg = 'Vui lòng nhập tên nhà cung cấp dịch vụ.';
      setProvNameError(msg);
      toastError(msg);
      provNameRef.current?.focus();
      return;
    }
    setSubmittingProv(true);
    try {
      await ApiClient.createServiceProvider({
        name: provName.trim(),
        service_type: provType,
        contact: provContact.trim() || undefined,
      });
      success(`Đã thêm nhà cung cấp "${provName.trim()}".`);
      setAddProvOpen(false);
      setProvName('');
      setProvNameError(undefined);
      setProvType('ELECTRIC');
      setProvContact('');
      loadProviders();
      loadLookupData();
    } catch (err: any) {
      if (err?.code === 'DUPLICATE_PROVIDER') {
        const msg = err.message || 'Nhà cung cấp với tên và loại dịch vụ này đã tồn tại.';
        setProvNameError(msg);
        toastError(msg);
        provNameRef.current?.focus();
      } else {
        toastError(err.message);
      }
    } finally {
      setSubmittingProv(false);
    }
  };

  const handleDownloadUtilityReceipt = async (p: UtilityPayment) => {
    if (p.status === 'CANCELLED') return;
    setDownloadingUpId(p.id);
    try {
      const { blob, filename, printCount } = await ApiClient.downloadUtilityPaymentReceipt(p.id);
      triggerBlobDownload(blob, filename || `bien-lai-thu-ho-${p.receipt_no}.pdf`);
      if (printCount !== undefined) {
        setUtilPayments((prev) =>
          prev.map((item) => (item.id === p.id ? { ...item, print_count: printCount } : item))
        );
      } else {
        loadUtilityPayments();
      }
      success(`Đã tải biên lai thu hộ ${p.receipt_no}.`);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải biên lai PDF thu hộ.');
    } finally {
      setDownloadingUpId(null);
    }
  };

  const handleConfirmCancelUtilityPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cancelUpTarget) return;
    if (!cancelUpReason.trim()) {
      toastError('Vui lòng nhập lý do hủy giao dịch thu hộ.');
      return;
    }
    setSubmittingCancelUp(true);
    try {
      await ApiClient.cancelUtilityPayment(cancelUpTarget.id, cancelUpReason.trim());
      success(`Đã hủy biên lai thu hộ ${cancelUpTarget.receipt_no}.`);
      setCancelUpTarget(null);
      setCancelUpReason('');
      loadUtilityPayments();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingCancelUp(false);
    }
  };

  const handleCreateSettlement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSettleProvId || !newSettleMonth || !/^\d{4}-\d{2}$/.test(newSettleMonth)) {
      toastError('Vui lòng chọn nhà cung cấp và tháng đối soát hợp lệ.');
      return;
    }
    setSubmittingCreateSettle(true);
    try {
      await ApiClient.createProviderSettlement({
        provider_id: Number(newSettleProvId),
        billing_month: `${newSettleMonth}-01`,
      });
      success(`Đã lập bảng đối soát tháng ${newSettleMonth} thành công!`);
      setCreateSettleOpen(false);
      setNewSettleProvId('');
      loadSettlements();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingCreateSettle(false);
    }
  };

  const handleExportSettlements = async (format: 'xlsx' | 'pdf') => {
    setExportingSettle(format);
    try {
      const { blob, filename } = await ApiClient.downloadProviderSettlements({
        format,
        provider_id: settleProvFilter ? Number(settleProvFilter) : undefined,
        billing_month: settleMonthFilter ? `${settleMonthFilter}-01` : undefined,
        status: settleStatusFilter !== 'ALL' ? settleStatusFilter : undefined,
      });
      const fallback = `doi-soat-thu-ho-${settleMonthFilter || 'tat-ca'}.${format}`;
      triggerBlobDownload(blob, filename || fallback);
      success(
        format === 'pdf'
          ? 'Đã tải bảng đối soát thu hộ PDF.'
          : 'Đã tải bảng đối soát thu hộ Excel (.xlsx).'
      );
    } catch (err: any) {
      toastError(err.message || `Không thể xuất báo cáo đối soát ${format.toUpperCase()}.`);
    } finally {
      setExportingSettle(null);
    }
  };

  const handleReconcile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reconcileTarget) return;
    const amt = Number(amountRemitted);
    if (!Number.isInteger(amt) || amt < 0) {
      toastError('Số tiền đã nộp cho nhà cung cấp phải là số nguyên VNĐ không âm.');
      return;
    }
    setSubmittingReconcile(true);
    try {
      await ApiClient.reconcileProviderSettlement(reconcileTarget.id, {
        amount_remitted: amt,
        remitted_date: remittedDate,
        note: reconcileNote.trim() || undefined,
      });
      success('Đã ghi nhận đối soát nộp lại cho nhà cung cấp.');
      setReconcileTarget(null);
      loadSettlements();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingReconcile(false);
    }
  };

  const provTotalPages = Math.max(1, Math.ceil(provTotal / PAGE_SIZE));
  const upTotalPages = Math.max(1, Math.ceil(upTotal / PAGE_SIZE));
  const settleTotalPages = Math.max(1, Math.ceil(settleTotal / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Handshake className="w-6 h-6 text-blue-600" />
            <span>
              {isTreasurer
                ? 'Biên lai Thu hộ Tiện ích (TH...)'
                : 'Nhà cung cấp, Biên lai & Đối soát Thu hộ'}
            </span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {isTreasurer
              ? 'Tra cứu và tải biên lai PDF giao dịch thu hộ tiện ích (Điện / Nước / Internet).'
              : 'Quản lý đơn vị cung cấp dịch vụ thu hộ, biên lai thu hộ TH... và bảng đối soát chuyển trả theo tháng.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              if (activeTab === 'providers') loadProviders();
              else if (activeTab === 'utility-payments') loadUtilityPayments();
              else loadSettlements();
            }}
            isLoading={loadingProv || loadingUp || loadingSettle}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Làm mới
          </Button>
          {isAccountant && activeTab === 'providers' && (
            <Button
              variant="primary"
              size="sm"
              onClick={() => setAddProvOpen(true)}
              icon={<Plus className="w-4 h-4" />}
            >
              Thêm nhà cung cấp
            </Button>
          )}
          {isAccountant && activeTab === 'settlements' && (
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setNewSettleMonth(settleMonthFilter || getCurrentMonthYM());
                setCreateSettleOpen(true);
              }}
              icon={<Plus className="w-4 h-4" />}
            >
              Lập bảng đối soát
            </Button>
          )}
        </div>
      </div>

      {/* Role-scoped Tabs */}
      <div className="flex flex-wrap gap-2 bg-white p-2 rounded-2xl border border-slate-200 w-fit">
        {canViewProviders && (
          <button
            onClick={() => setActiveTab('providers')}
            className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
              activeTab === 'providers'
                ? 'bg-blue-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Building className="w-3.5 h-3.5" />
            <span>Danh sách Nhà cung cấp</span>
          </button>
        )}

        {canViewUtilityPayments && (
          <button
            onClick={() => setActiveTab('utility-payments')}
            className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
              activeTab === 'utility-payments'
                ? 'bg-blue-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Receipt className="w-3.5 h-3.5" />
            <span>Giao dịch Thu hộ (TH...)</span>
          </button>
        )}

        {canViewSettlements && (
          <button
            onClick={() => setActiveTab('settlements')}
            className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
              activeTab === 'settlements'
                ? 'bg-blue-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Handshake className="w-3.5 h-3.5" />
            <span>Đối soát thu hộ theo tháng</span>
          </button>
        )}
      </div>

      {/* TAB 1: SERVICE PROVIDERS */}
      {activeTab === 'providers' && canViewProviders && (
        <div className="space-y-4">
          {provError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{provError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadProviders}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-800">Đơn vị cung cấp dịch vụ thu hộ</h3>
              <span className="text-xs font-mono text-slate-500">Tổng số: {provTotal} đơn vị</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">ID</th>
                    <th className="py-3 px-4">Tên nhà cung cấp</th>
                    <th className="py-3 px-4">Loại dịch vụ</th>
                    <th className="py-3 px-4">Thông tin liên hệ</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {providers.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-slate-400">
                        {loadingProv ? 'Đang tải danh sách nhà cung cấp...' : 'Chưa có nhà cung cấp nào.'}
                      </td>
                    </tr>
                  ) : (
                    providers.map((p) => (
                      <tr key={p.id} className="hover:bg-slate-50">
                        <td className="py-3.5 px-4 font-mono text-slate-500">#{p.id}</td>
                        <td className="py-3.5 px-4 font-semibold text-slate-900">{p.name}</td>
                        <td className="py-3.5 px-4">
                          <Badge variant="info" size="sm">
                            {SERVICE_TYPE_LABELS[p.service_type] || p.service_type}
                          </Badge>
                        </td>
                        <td className="py-3.5 px-4 text-slate-600">{p.contact || '---'}</td>
                        <td className="py-3.5 px-4 text-center">
                          <Badge variant={p.is_active ? 'success' : 'neutral'} dot size="sm">
                            {p.is_active ? 'Đang hợp tác' : 'Ngừng hoạt động'}
                          </Badge>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {provTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {provPage} / {provTotalPages}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={provPage <= 1 || loadingProv}
                    onClick={() => setProvPage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={provPage >= provTotalPages || loadingProv}
                    onClick={() => setProvPage((p) => Math.min(provTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: UTILITY PAYMENTS (TH...) — ACCOUNTANT & TREASURER */}
      {activeTab === 'utility-payments' && canViewUtilityPayments && (
        <div className="space-y-4">
          {upError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{upError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadUtilityPayments}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="bg-white p-3 rounded-2xl border border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <input
                type="month"
                value={upMonthFilter}
                onChange={(e) => {
                  setUpMonthFilter(e.target.value);
                  setUpPage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-mono text-slate-700"
              />
              {upMonthFilter && (
                <button
                  type="button"
                  onClick={() => {
                    setUpMonthFilter('');
                    setUpPage(1);
                  }}
                  className="text-[11px] font-semibold text-slate-500 hover:text-blue-600"
                >
                  Xóa tháng
                </button>
              )}

              {canViewProviders && (
                <select
                  value={upProvFilter}
                  onChange={(e) => {
                    setUpProvFilter(e.target.value);
                    setUpPage(1);
                  }}
                  className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
                >
                  <option value="">Tất cả nhà cung cấp</option>
                  {allProviders.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              )}

              <select
                value={upStatusFilter}
                onChange={(e) => {
                  setUpStatusFilter(e.target.value);
                  setUpPage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả trạng thái</option>
                <option value="VALID">Hợp lệ</option>
                <option value="CANCELLED">Đã hủy</option>
              </select>
            </div>

            <span className="text-xs font-mono text-slate-500">Tổng số: {upTotal} giao dịch</span>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Số biên lai</th>
                    <th className="py-3 px-4">Hộ / Căn hộ</th>
                    <th className="py-3 px-4">Nhà cung cấp / Tháng</th>
                    <th className="py-3 px-4">Thời gian thu</th>
                    <th className="py-3 px-4 text-right">Số tiền</th>
                    <th className="py-3 px-4">Hình thức / Ghi chú</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    <th className="py-3 px-4 text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {utilPayments.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-slate-400">
                        {loadingUp
                          ? 'Đang tải danh sách biên lai thu hộ...'
                          : 'Chưa có giao dịch thu hộ tiện ích nào.'}
                      </td>
                    </tr>
                  ) : (
                    utilPayments.map((up) => (
                      <tr key={up.id} className="hover:bg-slate-50">
                        <td className="py-3.5 px-4 font-mono">
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <span className="font-bold text-indigo-700">{up.receipt_no}</span>
                            {up.print_count > 1 && (
                              <Badge variant="warning" size="sm">
                                Bản sao
                              </Badge>
                            )}
                          </div>
                        </td>
                        <td className="py-3.5 px-4">
                          <span className="font-mono font-bold text-slate-800">
                            {up.household_code || `Hộ #${up.household_id}`}
                          </span>
                          {up.apartment_code && (
                            <span className="ml-1.5 bg-blue-50 text-blue-700 px-1.5 py-0.5 rounded font-mono text-[10px]">
                              {up.apartment_code}
                            </span>
                          )}
                        </td>
                        <td className="py-3.5 px-4">
                          <p className="font-semibold text-slate-900">
                            {up.provider_name ||
                              providerMap.get(up.provider_id)?.name ||
                              `NCC #${up.provider_id}`}
                          </p>
                          {up.billing_month && (
                            <p className="font-mono text-[11px] text-slate-500">
                              Tháng {up.billing_month.slice(0, 7)}
                            </p>
                          )}
                        </td>
                        <td className="py-3.5 px-4 font-mono text-slate-600">
                          {new Date(up.paid_at).toLocaleString('vi-VN')}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                          {formatVND(up.amount)}
                        </td>
                        <td className="py-3.5 px-4 text-slate-600 max-w-xs">
                          <Badge
                            variant={up.method === 'BANK_TRANSFER' ? 'info' : 'neutral'}
                            size="sm"
                          >
                            {up.method === 'BANK_TRANSFER' ? 'Chuyển khoản' : 'Tiền mặt'}
                          </Badge>
                          {up.note && (
                            <p className="text-[11px] text-slate-500 mt-0.5 truncate" title={up.note}>
                              {up.note}
                            </p>
                          )}
                          {up.cancel_reason && (
                            <p className="text-[11px] text-rose-700 mt-0.5">
                              Lý do hủy: {up.cancel_reason}
                            </p>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          <Badge
                            variant={up.status === 'VALID' ? 'success' : 'danger'}
                            dot
                            size="sm"
                          >
                            {up.status === 'VALID' ? 'Hợp lệ' : 'Đã hủy'}
                          </Badge>
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <button
                              type="button"
                              disabled={up.status === 'CANCELLED' || downloadingUpId === up.id}
                              onClick={() => handleDownloadUtilityReceipt(up)}
                              className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-600 hover:text-blue-800 px-2 py-1 rounded hover:bg-blue-50 transition disabled:opacity-40 disabled:cursor-not-allowed"
                              title={
                                up.status === 'CANCELLED'
                                  ? 'Biên lai đã hủy không thể in'
                                  : 'Tải PDF biên lai thu hộ'
                              }
                            >
                              <Download className="w-3.5 h-3.5" />
                              <span>{downloadingUpId === up.id ? '...' : 'PDF'}</span>
                            </button>
                            {isAccountant && up.status === 'VALID' && (
                              <button
                                type="button"
                                onClick={() => {
                                  setCancelUpTarget(up);
                                  setCancelUpReason('');
                                }}
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-600 hover:text-rose-800 px-2 py-1 rounded hover:bg-rose-50 transition"
                                title="Hủy giao dịch thu hộ (Kế toán)"
                              >
                                <Ban className="w-3.5 h-3.5" />
                                <span>Hủy</span>
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {upTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {upPage} / {upTotalPages}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={upPage <= 1 || loadingUp}
                    onClick={() => setUpPage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={upPage >= upTotalPages || loadingUp}
                    onClick={() => setUpPage((p) => Math.min(upTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: SETTLEMENTS — BQT (read-only + export) & ACCOUNTANT (full) */}
      {activeTab === 'settlements' && canViewSettlements && (
        <div className="space-y-4">
          {settleError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{settleError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadSettlements}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="bg-white p-3 rounded-2xl border border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <select
                value={settleProvFilter}
                onChange={(e) => {
                  setSettleProvFilter(e.target.value);
                  setSettlePage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="">Tất cả nhà cung cấp</option>
                {allProviders.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>

              <input
                type="month"
                value={settleMonthFilter}
                onChange={(e) => {
                  setSettleMonthFilter(e.target.value);
                  setSettlePage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-mono text-slate-700"
              />
              {settleMonthFilter && (
                <button
                  type="button"
                  onClick={() => {
                    setSettleMonthFilter('');
                    setSettlePage(1);
                  }}
                  className="text-[11px] font-semibold text-slate-500 hover:text-blue-600"
                >
                  Xóa tháng
                </button>
              )}

              <select
                value={settleStatusFilter}
                onChange={(e) => {
                  setSettleStatusFilter(e.target.value);
                  setSettlePage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả trạng thái</option>
                <option value="PENDING">Chờ đối soát</option>
                <option value="RECONCILED">Đã đối soát</option>
              </select>
            </div>

            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                isLoading={exportingSettle === 'xlsx'}
                disabled={exportingSettle !== null}
                onClick={() => handleExportSettlements('xlsx')}
                icon={<FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />}
              >
                Xuất Excel
              </Button>
              <Button
                variant="outline"
                size="sm"
                isLoading={exportingSettle === 'pdf'}
                disabled={exportingSettle !== null}
                onClick={() => handleExportSettlements('pdf')}
                icon={<Download className="w-3.5 h-3.5 text-rose-600" />}
              >
                Xuất PDF
              </Button>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-800">Bảng đối soát chuyển trả nhà cung cấp</h3>
              <span className="text-xs font-mono text-slate-500">Tổng số: {settleTotal} kỳ đối soát</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Nhà cung cấp</th>
                    <th className="py-3 px-4">Tháng đối soát</th>
                    <th className="py-3 px-4 text-right">Đã thu hộ cư dân</th>
                    <th className="py-3 px-4 text-right">Đã chuyển trả NCC</th>
                    <th className="py-3 px-4 text-right">Còn phải chuyển</th>
                    <th className="py-3 px-4">Ngày chuyển trả</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    {isAccountant && <th className="py-3 px-4 text-right">Thao tác</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {settlements.length === 0 ? (
                    <tr>
                      <td colSpan={isAccountant ? 8 : 7} className="py-8 text-center text-slate-400">
                        {loadingSettle ? 'Đang tải danh sách đối soát...' : 'Chưa có kỳ đối soát thu hộ nào.'}
                      </td>
                    </tr>
                  ) : (
                    settlements.map((s) => {
                      const prov = providerMap.get(s.provider_id);
                      return (
                        <tr key={s.id} className="hover:bg-slate-50">
                          <td className="py-3.5 px-4 font-semibold text-slate-900">
                            {s.provider_name || prov?.name || `Nhà cung cấp #${s.provider_id}`}
                          </td>
                          <td className="py-3.5 px-4 font-mono text-slate-700">
                            {s.billing_month ? `Tháng ${s.billing_month.slice(0, 7)}` : '---'}
                          </td>
                          <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                            {formatVND(s.total_collected)}
                          </td>
                          <td className="py-3.5 px-4 text-right font-mono font-bold text-emerald-700">
                            {formatVND(s.amount_remitted)}
                          </td>
                          <td className="py-3.5 px-4 text-right font-mono font-bold text-amber-700">
                            {formatVND(s.amount_to_remit)}
                          </td>
                          <td className="py-3.5 px-4 font-mono text-slate-600">
                            {s.remitted_date || '---'}
                          </td>
                          <td className="py-3.5 px-4 text-center">
                            <Badge
                              variant={s.status === 'RECONCILED' ? 'success' : 'warning'}
                              dot
                              size="sm"
                            >
                              {s.status === 'RECONCILED' ? 'Đã đối soát' : 'Chờ đối soát'}
                            </Badge>
                          </td>
                          {isAccountant && (
                            <td className="py-3.5 px-4 text-right">
                              {s.status === 'PENDING' && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => {
                                    setReconcileTarget(s);
                                    setAmountRemitted(String(s.amount_to_remit || s.total_collected));
                                    setRemittedDate(getTodayISO());
                                    setReconcileNote(s.note || '');
                                  }}
                                  icon={<CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />}
                                >
                                  Ghi nhận nộp lại
                                </Button>
                              )}
                            </td>
                          )}
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {settleTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {settlePage} / {settleTotalPages}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={settlePage <= 1 || loadingSettle}
                    onClick={() => setSettlePage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={settlePage >= settleTotalPages || loadingSettle}
                    onClick={() => setSettlePage((p) => Math.min(settleTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Modal: Thêm nhà cung cấp (ACCOUNTANT only) */}
      <Modal
        isOpen={addProvOpen}
        onClose={() => {
          setAddProvOpen(false);
          setProvNameError(undefined);
        }}
        title="Thêm nhà cung cấp dịch vụ"
        description="Khai báo đơn vị điện lực, cấp nước hoặc viễn thông phục vụ đối soát thu hộ."
      >
        <form onSubmit={handleCreateProvider} className="space-y-4">
          <Input
            ref={provNameRef}
            label="Tên nhà cung cấp"
            placeholder="Ví dụ: Công ty Điện lực Hà Nội (EVN)"
            maxLength={255}
            value={provName}
            error={provNameError}
            onChange={(e) => {
              setProvName(e.target.value);
              if (provNameError) setProvNameError(undefined);
            }}
            required
          />

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Loại dịch vụ <span className="text-rose-500">*</span>
            </label>
            <select
              value={provType}
              onChange={(e) => {
                setProvType(e.target.value as ServiceType);
                if (provNameError) setProvNameError(undefined);
              }}
              className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              <option value="ELECTRIC">Điện lực</option>
              <option value="WATER">Cấp nước</option>
              <option value="INTERNET">Viễn thông / Internet</option>
              <option value="OTHER">Dịch vụ khác</option>
            </select>
          </div>

          <Input
            label="Thông tin liên hệ (Tùy chọn)"
            placeholder="Số điện thoại, email hoặc đầu mối thanh toán..."
            maxLength={500}
            value={provContact}
            onChange={(e) => setProvContact(e.target.value)}
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button
              variant="outline"
              type="button"
              onClick={() => {
                setAddProvOpen(false);
                setProvNameError(undefined);
              }}
            >
              Hủy
            </Button>
            <Button variant="primary" type="submit" isLoading={submittingProv}>
              Lưu nhà cung cấp
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Lập bảng đối soát thu hộ theo tháng (ACCOUNTANT only) */}
      <Modal
        isOpen={createSettleOpen}
        onClose={() => setCreateSettleOpen(false)}
        title="Lập bảng đối soát thu hộ theo tháng"
        description="Hệ thống tự động tổng hợp tổng số tiền đã thu hộ hợp lệ của nhà cung cấp trong tháng."
      >
        <form onSubmit={handleCreateSettlement} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Nhà cung cấp <span className="text-rose-500">*</span>
            </label>
            <select
              value={newSettleProvId}
              onChange={(e) => setNewSettleProvId(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-xs font-medium text-slate-900"
              required
            >
              <option value="">-- Chọn nhà cung cấp đang hoạt động --</option>
              {activeProviders.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({SERVICE_TYPE_LABELS[p.service_type] || p.service_type})
                </option>
              ))}
            </select>
          </div>

          <Input
            label="Tháng đối soát"
            type="month"
            value={newSettleMonth}
            onChange={(e) => setNewSettleMonth(e.target.value)}
            required
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setCreateSettleOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit" isLoading={submittingCreateSettle}>
              Tạo bảng đối soát
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Đối soát nộp lại nhà cung cấp (ACCOUNTANT only) */}
      {reconcileTarget && (
        <Modal
          isOpen={true}
          onClose={() => setReconcileTarget(null)}
          title="Ghi nhận nộp lại nhà cung cấp"
          description={`Tháng ${reconcileTarget.billing_month.slice(0, 7)} • Đã thu cư dân: ${formatVND(
            reconcileTarget.total_collected
          )} • Còn phải chuyển: ${formatVND(reconcileTarget.amount_to_remit)}`}
        >
          <form onSubmit={handleReconcile} className="space-y-4">
            <Input
              label="Số tiền đã chuyển trả nhà cung cấp (VNĐ)"
              type="number"
              min="0"
              step="1"
              value={amountRemitted}
              onChange={(e) => setAmountRemitted(e.target.value)}
              required
            />
            <Input
              label="Ngày chuyển trả"
              type="date"
              value={remittedDate}
              onChange={(e) => setRemittedDate(e.target.value)}
              required
            />
            <Input
              label="Ghi chú đối soát (Tùy chọn)"
              placeholder="Số ủy nhiệm chi, mã giao dịch ngân hàng..."
              maxLength={1000}
              value={reconcileNote}
              onChange={(e) => setReconcileNote(e.target.value)}
            />

            <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
              <Button variant="outline" type="button" onClick={() => setReconcileTarget(null)}>
                Hủy
              </Button>
              <Button variant="success" type="submit" isLoading={submittingReconcile}>
                Xác nhận đã đối soát
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Modal: Hủy giao dịch thu hộ (ACCOUNTANT only) */}
      {cancelUpTarget && (
        <Modal
          isOpen={true}
          onClose={() => setCancelUpTarget(null)}
          title={`Hủy biên lai thu hộ ${cancelUpTarget.receipt_no}`}
          description={`Hộ ${cancelUpTarget.household_code || `#${cancelUpTarget.household_id}`} • Số tiền: ${formatVND(
            cancelUpTarget.amount
          )}. Lưu ý: không thể hủy nếu kỳ đối soát nhà cung cấp tháng đó đã RECONCILED.`}
        >
          <form onSubmit={handleConfirmCancelUtilityPayment} className="space-y-4">
            <Input
              label="Lý do hủy giao dịch thu hộ"
              placeholder="Ví dụ: Thu nhầm số tiền, sai hộ gia đình..."
              maxLength={1000}
              value={cancelUpReason}
              onChange={(e) => setCancelUpReason(e.target.value)}
              required
            />
            <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
              <Button variant="outline" type="button" onClick={() => setCancelUpTarget(null)}>
                Đóng
              </Button>
              <Button variant="danger" type="submit" isLoading={submittingCancelUp}>
                Xác nhận hủy giao dịch
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
