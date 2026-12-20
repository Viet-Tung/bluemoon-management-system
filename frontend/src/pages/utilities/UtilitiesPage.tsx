import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Gauge,
  Wifi,
  FileSpreadsheet,
  Plus,
  RefreshCw,
  AlertCircle,
  Pencil,
  Ban,
  Eye,
  Play,
  CheckCircle2,
  Layers,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  FeeType,
  Household,
  ServiceProvider,
  ServiceType,
  UtilityBill,
  UtilityBillGenerateResult,
  UtilityReading,
  UtilitySubscription,
} from '../../types';
import { useAuth } from '../../context/useAuth';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { useToast } from '../../context/useToast';
import { formatVND, getTodayISO } from '../../utils/format';

const PAGE_SIZE = 20;

const getCurrentMonthYM = (): string => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
};

const SERVICE_TYPE_LABELS: Record<ServiceType, string> = {
  ELECTRIC: 'Điện lực',
  WATER: 'Cấp nước',
  INTERNET: 'Internet / Viễn thông',
  OTHER: 'Dịch vụ khác',
};

type UtilitiesTab = 'readings' | 'subscriptions' | 'bills';

export const UtilitiesPage: React.FC = () => {
  const { hasRole } = useAuth();
  const isAccountant = hasRole('ACCOUNTANT');
  const { success, error: toastError } = useToast();

  const [activeTab, setActiveTab] = useState<UtilitiesTab>('readings');
  const [selectedMonth, setSelectedMonth] = useState<string>(() => getCurrentMonthYM());

  // Reference lists
  const [households, setHouseholds] = useState<Household[]>([]);
  const [providers, setProviders] = useState<ServiceProvider[]>([]);
  const [feeTypes, setFeeTypes] = useState<FeeType[]>([]);

  // TAB 1: Utility Readings
  const [readings, setReadings] = useState<UtilityReading[]>([]);
  const [readingsTotal, setReadingsTotal] = useState(0);
  const [readingsPage, setReadingsPage] = useState(1);
  const [readProvFilter, setReadProvFilter] = useState('ALL');
  const [readFeeFilter, setReadFeeFilter] = useState('ALL');
  const [readHhFilter, setReadHhFilter] = useState('ALL');
  const [loadingReadings, setLoadingReadings] = useState(false);
  const [readingsError, setReadingsError] = useState<string | null>(null);

  // Add / Edit Reading Modals
  const [addReadingOpen, setAddReadingOpen] = useState(false);
  const [newReadMonth, setNewReadMonth] = useState(() => getCurrentMonthYM());
  const [newReadHhId, setNewReadHhId] = useState<number | ''>('');
  const [newReadFeeId, setNewReadFeeId] = useState<number | ''>('');
  const [newPrevIndex, setNewPrevIndex] = useState('0');
  const [newCurrIndex, setNewCurrIndex] = useState('');
  const [newReadUnitPrice, setNewReadUnitPrice] = useState('');
  const [submittingReading, setSubmittingReading] = useState(false);

  const [editReadingTarget, setEditReadingTarget] = useState<UtilityReading | null>(null);
  const [editPrevIndex, setEditPrevIndex] = useState('');
  const [editCurrIndex, setEditCurrIndex] = useState('');
  const [editUnitPrice, setEditUnitPrice] = useState('');
  const [submittingEditReading, setSubmittingEditReading] = useState(false);

  // Tier breakdown detail modal (for reading or bill)
  const [breakdownModal, setBreakdownModal] = useState<{
    title: string;
    subtitle: string;
    total: number;
    tiers: NonNullable<UtilityReading['tier_breakdown']>;
  } | null>(null);

  // TAB 2: Utility Subscriptions
  const [subs, setSubs] = useState<UtilitySubscription[]>([]);
  const [subsTotal, setSubsTotal] = useState(0);
  const [subsPage, setSubsPage] = useState(1);
  const [subHhFilter, setSubHhFilter] = useState('ALL');
  const [subProvFilter, setSubProvFilter] = useState('ALL');
  const [subStatusFilter, setSubStatusFilter] = useState('ALL');
  const [loadingSubs, setLoadingSubs] = useState(false);
  const [subsError, setSubsError] = useState<string | null>(null);
  const [deactivatingSubId, setDeactivatingSubId] = useState<number | null>(null);

  // Add Subscription Modal
  const [addSubOpen, setAddSubOpen] = useState(false);
  const [newSubHhId, setNewSubHhId] = useState<number | ''>('');
  const [newSubProvId, setNewSubProvId] = useState<number | ''>('');
  const [newSubFeeId, setNewSubFeeId] = useState<number | ''>('');
  const [newSubPackageName, setNewSubPackageName] = useState('');
  const [newSubMonthlyFee, setNewSubMonthlyFee] = useState('');
  const [newSubEffectiveFrom, setNewSubEffectiveFrom] = useState(() => getTodayISO());
  const [submittingSub, setSubmittingSub] = useState(false);

  // TAB 3: Utility Bills
  const [bills, setBills] = useState<UtilityBill[]>([]);
  const [billsTotal, setBillsTotal] = useState(0);
  const [billsPage, setBillsPage] = useState(1);
  const [billProvFilter, setBillProvFilter] = useState('ALL');
  const [billHhFilter, setBillHhFilter] = useState('ALL');
  const [billStatusFilter, setBillStatusFilter] = useState('ALL');
  const [loadingBills, setLoadingBills] = useState(false);
  const [billsError, setBillsError] = useState<string | null>(null);

  // Generate Bills Modal
  const [genOpen, setGenOpen] = useState(false);
  const [genMonth, setGenMonth] = useState(() => getCurrentMonthYM());
  const [genProvId, setGenProvId] = useState<string>('');
  const [genDueDate, setGenDueDate] = useState('');
  const [submittingGen, setSubmittingGen] = useState(false);
  const [genResult, setGenResult] = useState<UtilityBillGenerateResult | null>(null);

  // Bill Detail Modal
  const [billDetail, setBillDetail] = useState<UtilityBill | null>(null);
  const [loadingBillDetail, setLoadingBillDetail] = useState(false);

  const loadRefs = useCallback(async () => {
    try {
      const [hhList, provList, feeList] = await Promise.all([
        ApiClient.fetchAllPages((p, ps) => ApiClient.getHouseholds({ page: p, page_size: ps })),
        ApiClient.fetchAllPages((p, ps) =>
          ApiClient.getServiceProviders({ page: p, page_size: ps })
        ),
        ApiClient.fetchAllPages((p, ps) => ApiClient.getFeeTypes({ page: p, page_size: ps })),
      ]);
      setHouseholds(hhList);
      setProviders(provList);
      setFeeTypes(feeList);
    } catch {
      // Tab loaders show errors visibly
    }
  }, []);

  const billingMonthParam = selectedMonth ? `${selectedMonth}-01` : undefined;

  const loadReadings = useCallback(async () => {
    setLoadingReadings(true);
    setReadingsError(null);
    try {
      const res = await ApiClient.getUtilityReadings({
        page: readingsPage,
        page_size: PAGE_SIZE,
        billing_month: billingMonthParam,
        provider_id: readProvFilter !== 'ALL' ? Number(readProvFilter) : undefined,
        fee_type_id: readFeeFilter !== 'ALL' ? Number(readFeeFilter) : undefined,
        household_id: readHhFilter !== 'ALL' ? Number(readHhFilter) : undefined,
      });
      setReadings(res.items || []);
      setReadingsTotal(res.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải danh sách chỉ số điện/nước.';
      setReadingsError(msg);
      toastError(msg);
    } finally {
      setLoadingReadings(false);
    }
  }, [readingsPage, billingMonthParam, readProvFilter, readFeeFilter, readHhFilter, toastError]);

  const loadSubs = useCallback(async () => {
    setLoadingSubs(true);
    setSubsError(null);
    try {
      const res = await ApiClient.getUtilitySubscriptions({
        page: subsPage,
        page_size: PAGE_SIZE,
        household_id: subHhFilter !== 'ALL' ? Number(subHhFilter) : undefined,
        provider_id: subProvFilter !== 'ALL' ? Number(subProvFilter) : undefined,
        status: subStatusFilter !== 'ALL' ? subStatusFilter : undefined,
      });
      setSubs(res.items || []);
      setSubsTotal(res.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải danh sách gói cước cố định.';
      setSubsError(msg);
      toastError(msg);
    } finally {
      setLoadingSubs(false);
    }
  }, [subsPage, subHhFilter, subProvFilter, subStatusFilter, toastError]);

  const loadBills = useCallback(async () => {
    setLoadingBills(true);
    setBillsError(null);
    try {
      const res = await ApiClient.getUtilityBills({
        page: billsPage,
        page_size: PAGE_SIZE,
        billing_month: billingMonthParam,
        provider_id: billProvFilter !== 'ALL' ? Number(billProvFilter) : undefined,
        household_id: billHhFilter !== 'ALL' ? Number(billHhFilter) : undefined,
        status: billStatusFilter !== 'ALL' ? billStatusFilter : undefined,
      });
      setBills(res.items || []);
      setBillsTotal(res.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải danh sách hóa đơn thu hộ tiện ích.';
      setBillsError(msg);
      toastError(msg);
    } finally {
      setLoadingBills(false);
    }
  }, [billsPage, billingMonthParam, billProvFilter, billHhFilter, billStatusFilter, toastError]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadRefs();
    });
    return () => {
      cancelled = true;
    };
  }, [loadRefs]);

  useEffect(() => {
    if (activeTab !== 'readings') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadReadings();
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, loadReadings]);

  useEffect(() => {
    if (activeTab !== 'subscriptions') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadSubs();
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, loadSubs]);

  useEffect(() => {
    if (activeTab !== 'bills') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadBills();
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, loadBills]);

  const activeHouseholds = useMemo(
    () => households.filter((h) => h.status === 'ACTIVE'),
    [households]
  );

  const activeProviders = useMemo(() => providers.filter((p) => p.is_active), [providers]);

  const meteredPassThroughFees = useMemo(
    () =>
      feeTypes.filter(
        (f) =>
          f.status === 'ACTIVE' &&
          f.calc_method === 'METERED' &&
          f.is_pass_through &&
          f.is_mandatory
      ),
    [feeTypes]
  );

  const passThroughFees = useMemo(
    () =>
      feeTypes.filter(
        (f) => f.status === 'ACTIVE' && f.is_pass_through && f.is_mandatory
      ),
    [feeTypes]
  );

  const feeMap = useMemo(() => {
    const m = new Map<number, FeeType>();
    feeTypes.forEach((f) => m.set(f.id, f));
    return m;
  }, [feeTypes]);

  const providerMap = useMemo(() => {
    const m = new Map<number, ServiceProvider>();
    providers.forEach((p) => m.set(p.id, p));
    return m;
  }, [providers]);

  const previewConsumption = useMemo(() => {
    const p = Number(newPrevIndex);
    const c = Number(newCurrIndex);
    if (newCurrIndex === '' || isNaN(p) || isNaN(c)) return null;
    return c - p;
  }, [newPrevIndex, newCurrIndex]);

  // Handlers: Readings
  const handleAddReading = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newReadMonth || !/^\d{4}-\d{2}$/.test(newReadMonth)) {
      toastError('Vui lòng chọn tháng ghi chỉ số hợp lệ.');
      return;
    }
    if (!newReadHhId || !newReadFeeId) {
      toastError('Vui lòng chọn hộ gia đình và khoản thu theo công tơ.');
      return;
    }
    const prevVal = Number(newPrevIndex);
    const currVal = Number(newCurrIndex);
    if (isNaN(prevVal) || prevVal < 0 || isNaN(currVal) || currVal < prevVal) {
      toastError('Chỉ số mới phải lớn hơn hoặc bằng chỉ số cũ (>= 0).');
      return;
    }
    let priceVal: number | undefined;
    if (newReadUnitPrice.trim() !== '') {
      priceVal = Number(newReadUnitPrice);
      if (isNaN(priceVal) || !Number.isInteger(priceVal) || priceVal < 0) {
        toastError('Đơn giá áp dụng riêng phải là số nguyên không âm.');
        return;
      }
    }

    setSubmittingReading(true);
    try {
      await ApiClient.createUtilityReading({
        household_id: Number(newReadHhId),
        fee_type_id: Number(newReadFeeId),
        billing_month: `${newReadMonth}-01`,
        previous_index: prevVal,
        current_index: currVal,
        unit_price: priceVal,
      });
      success('Đã lưu chỉ số điện/nước thành công!');
      setAddReadingOpen(false);
      setNewReadHhId('');
      setNewReadFeeId('');
      setNewPrevIndex('0');
      setNewCurrIndex('');
      setNewReadUnitPrice('');
      loadReadings();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingReading(false);
    }
  };

  const handleEditReading = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editReadingTarget) return;
    const prevVal = Number(editPrevIndex);
    const currVal = Number(editCurrIndex);
    if (isNaN(prevVal) || prevVal < 0 || isNaN(currVal) || currVal < prevVal) {
      toastError('Chỉ số mới phải lớn hơn hoặc bằng chỉ số cũ (>= 0).');
      return;
    }
    let priceVal: number | null | undefined;
    if (editUnitPrice.trim() !== '') {
      priceVal = Number(editUnitPrice);
      if (isNaN(priceVal) || !Number.isInteger(priceVal) || priceVal < 0) {
        toastError('Đơn giá phải là số nguyên không âm.');
        return;
      }
    }
    setSubmittingEditReading(true);
    try {
      await ApiClient.updateUtilityReading(editReadingTarget.id, {
        previous_index: prevVal,
        current_index: currVal,
        unit_price: priceVal,
      });
      success('Đã cập nhật chỉ số công tơ thành công!');
      setEditReadingTarget(null);
      loadReadings();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingEditReading(false);
    }
  };

  // Handlers: Subscriptions
  const handleAddSub = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSubHhId || !newSubProvId || !newSubFeeId) {
      toastError('Vui lòng chọn đầy đủ hộ gia đình, nhà cung cấp và khoản thu hộ.');
      return;
    }
    let feeVal: number | undefined;
    if (newSubMonthlyFee.trim() !== '') {
      feeVal = Number(newSubMonthlyFee);
      if (isNaN(feeVal) || !Number.isInteger(feeVal) || feeVal < 0) {
        toastError('Cước tháng phải là số nguyên VNĐ không âm.');
        return;
      }
    }
    setSubmittingSub(true);
    try {
      await ApiClient.createUtilitySubscription({
        household_id: Number(newSubHhId),
        provider_id: Number(newSubProvId),
        fee_type_id: Number(newSubFeeId),
        package_name: newSubPackageName.trim() || undefined,
        monthly_fee: feeVal,
        effective_from: newSubEffectiveFrom,
      });
      success('Đã đăng ký gói cước dịch vụ cố định thành công!');
      setAddSubOpen(false);
      setNewSubHhId('');
      setNewSubProvId('');
      setNewSubFeeId('');
      setNewSubPackageName('');
      setNewSubMonthlyFee('');
      setNewSubEffectiveFrom(getTodayISO());
      loadSubs();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingSub(false);
    }
  };

  const handleDeactivateSub = async (sub: UtilitySubscription) => {
    if (
      !window.confirm(
        `Ngừng gói cước "${sub.package_name || `#${sub.id}`}" của hộ ${
          sub.household_code || `#${sub.household_id}`
        }?`
      )
    ) {
      return;
    }
    setDeactivatingSubId(sub.id);
    try {
      await ApiClient.deactivateUtilitySubscription(sub.id);
      success('Đã ngừng gói cước cố định thành công.');
      loadSubs();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setDeactivatingSubId(null);
    }
  };

  // Handlers: Bills
  const handleGenerateBills = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!genMonth || !/^\d{4}-\d{2}$/.test(genMonth)) {
      toastError('Vui lòng chọn tháng tổng hợp hóa đơn hợp lệ.');
      return;
    }
    setSubmittingGen(true);
    try {
      const res = await ApiClient.generateUtilityBills({
        billing_month: `${genMonth}-01`,
        provider_id: genProvId ? Number(genProvId) : undefined,
        due_date: genDueDate || undefined,
      });
      setGenResult(res);
      success(
        `Đã tổng hợp ${res.bills_created} hóa đơn thu hộ (${formatVND(res.total_amount)}).`
      );
      setGenOpen(false);
      setSelectedMonth(genMonth);
      setBillsPage(1);
      loadBills();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingGen(false);
    }
  };

  const handleOpenBillDetail = async (id: number) => {
    setLoadingBillDetail(true);
    try {
      const detail = await ApiClient.getUtilityBill(id);
      setBillDetail(detail);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải chi tiết hóa đơn thu hộ.');
    } finally {
      setLoadingBillDetail(false);
    }
  };

  const getBillStatusBadge = (status: UtilityBill['status']) => {
    switch (status) {
      case 'PAID':
        return <Badge variant="paid" dot size="sm">Đã thanh toán</Badge>;
      case 'PARTIAL':
        return <Badge variant="partial" dot size="sm">Thu một phần</Badge>;
      default:
        return <Badge variant="unpaid" dot size="sm">Chưa thanh toán</Badge>;
    }
  };

  const readingsTotalPages = Math.max(1, Math.ceil(readingsTotal / PAGE_SIZE));
  const subsTotalPages = Math.max(1, Math.ceil(subsTotal / PAGE_SIZE));
  const billsTotalPages = Math.max(1, Math.ceil(billsTotal / PAGE_SIZE));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <Gauge className="w-6 h-6 text-blue-600" />
            <span>Thu hộ Tiện ích (Điện / Nước / Internet)</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Luồng thu hộ tách biệt kỳ thu phí bắt buộc: ghi chỉ số công tơ (hỗ trợ biểu giá bậc thang), quản lý gói cước cố định và tổng hợp hóa đơn thu hộ theo tháng.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              loadRefs();
              if (activeTab === 'readings') loadReadings();
              else if (activeTab === 'subscriptions') loadSubs();
              else loadBills();
            }}
            isLoading={loadingReadings || loadingSubs || loadingBills}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Làm mới
          </Button>
          {isAccountant && activeTab === 'readings' && (
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setNewReadMonth(selectedMonth || getCurrentMonthYM());
                setAddReadingOpen(true);
              }}
              icon={<Plus className="w-3.5 h-3.5" />}
            >
              Nhập chỉ số mới
            </Button>
          )}
          {isAccountant && activeTab === 'subscriptions' && (
            <Button
              variant="primary"
              size="sm"
              onClick={() => setAddSubOpen(true)}
              icon={<Plus className="w-3.5 h-3.5" />}
            >
              Đăng ký gói cước
            </Button>
          )}
          {isAccountant && activeTab === 'bills' && (
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setGenMonth(selectedMonth || getCurrentMonthYM());
                setGenProvId('');
                setGenDueDate('');
                setGenOpen(true);
              }}
              icon={<Play className="w-3.5 h-3.5" />}
            >
              Tổng hợp hóa đơn tháng
            </Button>
          )}
        </div>
      </div>

      {/* Tabs + Shared Month Filter */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-200 pb-2">
        <div className="flex overflow-x-auto gap-1">
          <button
            onClick={() => setActiveTab('readings')}
            className={`flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition whitespace-nowrap ${
              activeTab === 'readings'
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <Gauge className="w-4 h-4" />
            <span>Chỉ số Điện / Nước</span>
          </button>

          <button
            onClick={() => setActiveTab('subscriptions')}
            className={`flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition whitespace-nowrap ${
              activeTab === 'subscriptions'
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <Wifi className="w-4 h-4" />
            <span>Gói cước cố định</span>
          </button>

          <button
            onClick={() => setActiveTab('bills')}
            className={`flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition whitespace-nowrap ${
              activeTab === 'bills'
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <FileSpreadsheet className="w-4 h-4" />
            <span>Hóa đơn thu hộ</span>
          </button>
        </div>

        {activeTab !== 'subscriptions' && (
          <div className="flex items-center gap-2">
            <label className="text-xs font-semibold text-slate-600 whitespace-nowrap">
              Tháng thu hộ:
            </label>
            <input
              type="month"
              value={selectedMonth}
              onChange={(e) => {
                setSelectedMonth(e.target.value);
                setReadingsPage(1);
                setBillsPage(1);
              }}
              className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-mono font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
            />
            {selectedMonth && (
              <button
                type="button"
                onClick={() => {
                  setSelectedMonth('');
                  setReadingsPage(1);
                  setBillsPage(1);
                }}
                className="text-[11px] font-semibold text-slate-500 hover:text-blue-600 px-2 py-1"
              >
                Tất cả tháng
              </button>
            )}
          </div>
        )}
      </div>

      {/* TAB 1: UTILITY READINGS */}
      {activeTab === 'readings' && (
        <div className="space-y-4">
          {meteredPassThroughFees.length === 0 && (
            <div className="p-3.5 bg-amber-50 border border-amber-200 rounded-2xl text-xs text-amber-900">
              Chưa có khoản thu hộ dạng <strong>Theo chỉ số công tơ (METERED + Thu hộ)</strong> đang hoạt động. Vui lòng tạo tại Danh mục khoản thu trước khi nhập chỉ số.
            </div>
          )}

          {readingsError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{readingsError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadReadings}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-white p-3 rounded-2xl border border-slate-200">
            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Nhà cung cấp
              </label>
              <select
                value={readProvFilter}
                onChange={(e) => {
                  setReadProvFilter(e.target.value);
                  setReadingsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả nhà cung cấp</option>
                {providers.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name} ({SERVICE_TYPE_LABELS[p.service_type] || p.service_type})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Khoản thu công tơ
              </label>
              <select
                value={readFeeFilter}
                onChange={(e) => {
                  setReadFeeFilter(e.target.value);
                  setReadingsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả khoản thu</option>
                {meteredPassThroughFees.map((f) => (
                  <option key={f.id} value={String(f.id)}>
                    {f.code} - {f.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Hộ gia đình
              </label>
              <select
                value={readHhFilter}
                onChange={(e) => {
                  setReadHhFilter(e.target.value);
                  setReadingsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả hộ gia đình</option>
                {households.map((h) => (
                  <option key={h.id} value={String(h.id)}>
                    {h.household_code} {h.apartment_code ? `(${h.apartment_code})` : ''} -{' '}
                    {h.head_name || 'Chưa rõ chủ hộ'}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Tháng</th>
                    <th className="py-3 px-4">Hộ gia đình</th>
                    <th className="py-3 px-4">Dịch vụ / NCC</th>
                    <th className="py-3 px-4 text-right">Chỉ số cũ</th>
                    <th className="py-3 px-4 text-right">Chỉ số mới</th>
                    <th className="py-3 px-4 text-right">Tiêu thụ</th>
                    <th className="py-3 px-4 text-right">Đơn giá / Bậc thang</th>
                    <th className="py-3 px-4 text-right">Thành tiền</th>
                    {isAccountant && <th className="py-3 px-4 text-right">Thao tác</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {readings.length === 0 ? (
                    <tr>
                      <td colSpan={isAccountant ? 9 : 8} className="py-8 text-center text-slate-400">
                        {loadingReadings
                          ? 'Đang tải danh sách chỉ số...'
                          : 'Chưa có chỉ số điện/nước nào trong khoảng đã chọn.'}
                      </td>
                    </tr>
                  ) : (
                    readings.map((r) => (
                      <tr key={r.id} className="hover:bg-slate-50">
                        <td className="py-3.5 px-4 font-mono font-semibold text-slate-700">
                          {r.billing_month ? r.billing_month.slice(0, 7) : '---'}
                        </td>
                        <td className="py-3.5 px-4 font-mono font-bold text-blue-700">
                          {r.household_code || `Hộ #${r.household_id}`}
                        </td>
                        <td className="py-3.5 px-4">
                          <p className="font-semibold text-slate-900">
                            {r.fee_name || feeMap.get(r.fee_type_id)?.name || `Phí #${r.fee_type_id}`}
                          </p>
                          {(r.provider_name || (r.provider_id && providerMap.get(r.provider_id))) && (
                            <p className="text-[11px] text-slate-500">
                              {r.provider_name || providerMap.get(r.provider_id!)?.name}
                            </p>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono text-slate-600">
                          {r.previous_index}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-semibold text-slate-900">
                          {r.current_index}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-bold text-indigo-700">
                          {r.consumption}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono text-slate-700">
                          {r.tier_breakdown && r.tier_breakdown.length > 0 ? (
                            <button
                              type="button"
                              onClick={() =>
                                setBreakdownModal({
                                  title: `Chi tiết bậc thang — Hộ ${r.household_code || `#${r.household_id}`}`,
                                  subtitle: `${r.fee_name || ''} • Tháng ${r.billing_month.slice(0, 7)} • Tiêu thụ: ${r.consumption}`,
                                  total: r.amount,
                                  tiers: r.tier_breakdown!,
                                })
                              }
                              className="inline-flex items-center gap-1 text-[11px] font-sans font-semibold text-indigo-600 hover:text-indigo-800 px-2 py-0.5 rounded bg-indigo-50 hover:bg-indigo-100 transition"
                            >
                              <Layers className="w-3 h-3" />
                              <span>{r.tier_breakdown.length} bậc</span>
                            </button>
                          ) : r.unit_price !== null && r.unit_price !== undefined ? (
                            formatVND(r.unit_price)
                          ) : (
                            '---'
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                          {formatVND(r.amount)}
                        </td>
                        {isAccountant && (
                          <td className="py-3.5 px-4 text-right">
                            <button
                              type="button"
                              onClick={() => {
                                setEditReadingTarget(r);
                                setEditPrevIndex(String(r.previous_index));
                                setEditCurrIndex(String(r.current_index));
                                setEditUnitPrice(
                                  r.unit_price !== null && r.unit_price !== undefined
                                    ? String(r.unit_price)
                                    : ''
                                );
                              }}
                              className="p-1.5 rounded-lg text-slate-600 hover:text-blue-600 hover:bg-blue-50 transition"
                              title="Cập nhật chỉ số"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                          </td>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {readingsTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {readingsPage} / {readingsTotalPages} (Tổng {readingsTotal} bản ghi)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={readingsPage <= 1 || loadingReadings}
                    onClick={() => setReadingsPage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={readingsPage >= readingsTotalPages || loadingReadings}
                    onClick={() => setReadingsPage((p) => Math.min(readingsTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: UTILITY SUBSCRIPTIONS */}
      {activeTab === 'subscriptions' && (
        <div className="space-y-4">
          {subsError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{subsError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadSubs}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-white p-3 rounded-2xl border border-slate-200">
            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Hộ gia đình
              </label>
              <select
                value={subHhFilter}
                onChange={(e) => {
                  setSubHhFilter(e.target.value);
                  setSubsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả hộ gia đình</option>
                {households.map((h) => (
                  <option key={h.id} value={String(h.id)}>
                    {h.household_code} {h.apartment_code ? `(${h.apartment_code})` : ''}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Nhà cung cấp
              </label>
              <select
                value={subProvFilter}
                onChange={(e) => {
                  setSubProvFilter(e.target.value);
                  setSubsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả nhà cung cấp</option>
                {providers.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Trạng thái
              </label>
              <select
                value={subStatusFilter}
                onChange={(e) => {
                  setSubStatusFilter(e.target.value);
                  setSubsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả trạng thái</option>
                <option value="ACTIVE">Đang sử dụng</option>
                <option value="INACTIVE">Đã ngừng</option>
              </select>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Hộ gia đình</th>
                    <th className="py-3 px-4">Nhà cung cấp</th>
                    <th className="py-3 px-4">Khoản thu / Gói cước</th>
                    <th className="py-3 px-4 text-right">Cước hàng tháng</th>
                    <th className="py-3 px-4">Hiệu lực từ</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    {isAccountant && <th className="py-3 px-4 text-right">Thao tác</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {subs.length === 0 ? (
                    <tr>
                      <td colSpan={isAccountant ? 7 : 6} className="py-8 text-center text-slate-400">
                        {loadingSubs
                          ? 'Đang tải danh sách gói cước...'
                          : 'Chưa có hộ gia đình nào đăng ký gói cước cố định.'}
                      </td>
                    </tr>
                  ) : (
                    subs.map((sub) => (
                      <tr key={sub.id} className="hover:bg-slate-50">
                        <td className="py-3.5 px-4 font-mono font-bold text-blue-700">
                          {sub.household_code || `Hộ #${sub.household_id}`}
                        </td>
                        <td className="py-3.5 px-4 font-semibold text-slate-800">
                          {sub.provider_name ||
                            providerMap.get(sub.provider_id)?.name ||
                            `NCC #${sub.provider_id}`}
                        </td>
                        <td className="py-3.5 px-4">
                          <p className="font-semibold text-slate-900">
                            {sub.package_name ||
                              feeMap.get(sub.fee_type_id)?.name ||
                              `Phí #${sub.fee_type_id}`}
                          </p>
                          <p className="text-[11px] text-slate-400">
                            {feeMap.get(sub.fee_type_id)?.name || `Mã phí #${sub.fee_type_id}`}
                          </p>
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                          {formatVND(sub.monthly_fee)}
                        </td>
                        <td className="py-3.5 px-4 font-mono text-slate-600">
                          {sub.effective_from}
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          <Badge
                            variant={sub.status === 'ACTIVE' ? 'success' : 'neutral'}
                            dot
                            size="sm"
                          >
                            {sub.status === 'ACTIVE' ? 'Đang sử dụng' : 'Đã ngừng'}
                          </Badge>
                        </td>
                        {isAccountant && (
                          <td className="py-3.5 px-4 text-right">
                            {sub.status === 'ACTIVE' && (
                              <button
                                type="button"
                                disabled={deactivatingSubId === sub.id}
                                onClick={() => handleDeactivateSub(sub)}
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-600 hover:text-rose-800 px-2 py-1 rounded hover:bg-rose-50 transition disabled:opacity-50"
                              >
                                <Ban className="w-3.5 h-3.5" />
                                <span>{deactivatingSubId === sub.id ? '...' : 'Ngừng gói'}</span>
                              </button>
                            )}
                          </td>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {subsTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {subsPage} / {subsTotalPages} (Tổng {subsTotal} gói)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={subsPage <= 1 || loadingSubs}
                    onClick={() => setSubsPage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={subsPage >= subsTotalPages || loadingSubs}
                    onClick={() => setSubsPage((p) => Math.min(subsTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: UTILITY BILLS */}
      {activeTab === 'bills' && (
        <div className="space-y-4">
          {genResult && (
            <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
                <span>
                  Đã tổng hợp xong <strong>{genResult.bills_created}</strong> hóa đơn thu hộ tiện ích — Tổng tiền:{' '}
                  <strong className="font-mono">{formatVND(genResult.total_amount)}</strong>.
                </span>
              </div>
              <button
                type="button"
                onClick={() => setGenResult(null)}
                className="text-emerald-700 hover:underline font-semibold"
              >
                Ẩn
              </button>
            </div>
          )}

          {billsError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{billsError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadBills}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-white p-3 rounded-2xl border border-slate-200">
            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Nhà cung cấp
              </label>
              <select
                value={billProvFilter}
                onChange={(e) => {
                  setBillProvFilter(e.target.value);
                  setBillsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả nhà cung cấp</option>
                {providers.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Hộ gia đình
              </label>
              <select
                value={billHhFilter}
                onChange={(e) => {
                  setBillHhFilter(e.target.value);
                  setBillsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả hộ gia đình</option>
                {households.map((h) => (
                  <option key={h.id} value={String(h.id)}>
                    {h.household_code} {h.apartment_code ? `(${h.apartment_code})` : ''}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Trạng thái thu
              </label>
              <select
                value={billStatusFilter}
                onChange={(e) => {
                  setBillStatusFilter(e.target.value);
                  setBillsPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="ALL">Tất cả trạng thái</option>
                <option value="UNPAID">Chưa thanh toán</option>
                <option value="PARTIAL">Thu một phần</option>
                <option value="PAID">Đã thanh toán</option>
              </select>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Tháng</th>
                    <th className="py-3 px-4">Hộ / Căn hộ</th>
                    <th className="py-3 px-4">Nhà cung cấp / Dịch vụ</th>
                    <th className="py-3 px-4">Sản lượng / Gói</th>
                    <th className="py-3 px-4 text-right">Tổng tiền</th>
                    <th className="py-3 px-4 text-right">Đã thu</th>
                    <th className="py-3 px-4 text-right">Còn nợ</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    <th className="py-3 px-4 text-right">Chi tiết</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {bills.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="py-8 text-center text-slate-400">
                        {loadingBills
                          ? 'Đang tải danh sách hóa đơn thu hộ...'
                          : 'Chưa có hóa đơn thu hộ nào trong tháng đã chọn.'}
                      </td>
                    </tr>
                  ) : (
                    bills.map((b) => (
                      <tr key={b.id} className="hover:bg-slate-50">
                        <td className="py-3.5 px-4 font-mono text-slate-700">
                          <span className="font-semibold">{b.billing_month.slice(0, 7)}</span>
                          {b.due_date && (
                            <p className="text-[10px] text-slate-400">Hạn: {b.due_date}</p>
                          )}
                        </td>
                        <td className="py-3.5 px-4">
                          <span className="font-mono font-bold text-blue-700">
                            {b.household_code || `Hộ #${b.household_id}`}
                          </span>
                          {b.apartment_code && (
                            <span className="ml-1.5 bg-blue-50 text-blue-700 px-1.5 py-0.5 rounded font-mono text-[10px]">
                              {b.apartment_code}
                            </span>
                          )}
                        </td>
                        <td className="py-3.5 px-4">
                          <p className="font-semibold text-slate-900">
                            {b.provider_name ||
                              providerMap.get(b.provider_id)?.name ||
                              `NCC #${b.provider_id}`}
                          </p>
                          <p className="text-[11px] text-slate-500">
                            {b.fee_name || SERVICE_TYPE_LABELS[b.service_type] || b.service_type}
                          </p>
                        </td>
                        <td className="py-3.5 px-4 text-slate-600">
                          {b.consumption !== null && b.consumption !== undefined ? (
                            <span className="font-mono font-semibold text-indigo-700">
                              {b.consumption} {feeMap.get(b.fee_type_id)?.unit_label || ''}
                            </span>
                          ) : b.package_name ? (
                            <span>{b.package_name}</span>
                          ) : (
                            '---'
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                          {formatVND(b.amount)}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono text-emerald-700">
                          {formatVND(b.paid_amount)}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-bold text-rose-700">
                          {formatVND(b.outstanding)}
                        </td>
                        <td className="py-3.5 px-4 text-center">{getBillStatusBadge(b.status)}</td>
                        <td className="py-3.5 px-4 text-right">
                          <button
                            type="button"
                            disabled={loadingBillDetail}
                            onClick={() => handleOpenBillDetail(b.id)}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800 px-2 py-1 rounded hover:bg-blue-50 transition"
                          >
                            <Eye className="w-3.5 h-3.5" />
                            <span>Xem</span>
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {billsTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {billsPage} / {billsTotalPages} (Tổng {billsTotal} hóa đơn)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={billsPage <= 1 || loadingBills}
                    onClick={() => setBillsPage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={billsPage >= billsTotalPages || loadingBills}
                    onClick={() => setBillsPage((p) => Math.min(billsTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Modal: Nhập chỉ số công tơ */}
      <Modal
        isOpen={addReadingOpen}
        onClose={() => setAddReadingOpen(false)}
        title="Nhập chỉ số Điện / Nước thu hộ"
        description="Hệ thống tự động tính sản lượng và áp dụng biểu giá đồng giá hoặc bậc thang hiện hành."
      >
        <form onSubmit={handleAddReading} className="space-y-4">
          <Input
            label="Tháng ghi chỉ số"
            type="month"
            value={newReadMonth}
            onChange={(e) => setNewReadMonth(e.target.value)}
            required
          />

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Hộ gia đình <span className="text-rose-500">*</span>
            </label>
            <select
              value={newReadHhId}
              onChange={(e) => setNewReadHhId(e.target.value ? Number(e.target.value) : '')}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              required
            >
              <option value="">-- Chọn hộ gia đình --</option>
              {activeHouseholds.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.household_code} {h.apartment_code ? `(${h.apartment_code})` : ''} -{' '}
                  {h.head_name || 'Chưa rõ chủ hộ'}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Khoản thu hộ theo công tơ <span className="text-rose-500">*</span>
            </label>
            <select
              value={newReadFeeId}
              onChange={(e) => setNewReadFeeId(e.target.value ? Number(e.target.value) : '')}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              required
            >
              <option value="">-- Chọn khoản thu công tơ --</option>
              {meteredPassThroughFees.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.code} - {f.name} ({f.unit_label})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Chỉ số cũ"
              type="number"
              step="any"
              min="0"
              value={newPrevIndex}
              onChange={(e) => setNewPrevIndex(e.target.value)}
              required
            />
            <Input
              label="Chỉ số mới"
              type="number"
              step="any"
              min={newPrevIndex || '0'}
              value={newCurrIndex}
              onChange={(e) => setNewCurrIndex(e.target.value)}
              required
            />
          </div>

          {previewConsumption !== null && (
            <div className="p-2.5 bg-blue-50 border border-blue-100 rounded-xl text-xs text-blue-900 flex justify-between">
              <span>Sản lượng tiêu thụ dự kiến:</span>
              <span className="font-mono font-bold">{previewConsumption}</span>
            </div>
          )}

          <Input
            label="Đơn giá áp dụng riêng (VNĐ - Tùy chọn)"
            type="number"
            min="0"
            step="1"
            placeholder="Để trống để tự tính theo biểu giá đồng giá / bậc thang hiện hành"
            value={newReadUnitPrice}
            onChange={(e) => setNewReadUnitPrice(e.target.value)}
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setAddReadingOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit" isLoading={submittingReading}>
              Lưu chỉ số
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Sửa chỉ số công tơ */}
      {editReadingTarget && (
        <Modal
          isOpen={true}
          onClose={() => setEditReadingTarget(null)}
          title={`Cập nhật chỉ số — Hộ ${editReadingTarget.household_code || `#${editReadingTarget.household_id}`}`}
          description={`${editReadingTarget.fee_name || ''} • Tháng ${editReadingTarget.billing_month.slice(0, 7)}`}
        >
          <form onSubmit={handleEditReading} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <Input
                label="Chỉ số cũ"
                type="number"
                step="any"
                min="0"
                value={editPrevIndex}
                onChange={(e) => setEditPrevIndex(e.target.value)}
                required
              />
              <Input
                label="Chỉ số mới"
                type="number"
                step="any"
                min={editPrevIndex || '0'}
                value={editCurrIndex}
                onChange={(e) => setEditCurrIndex(e.target.value)}
                required
              />
            </div>
            <Input
              label="Đơn giá riêng (Tùy chọn — bỏ trống nếu áp dụng biểu bậc thang)"
              type="number"
              min="0"
              step="1"
              value={editUnitPrice}
              onChange={(e) => setEditUnitPrice(e.target.value)}
            />
            <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
              <Button variant="outline" type="button" onClick={() => setEditReadingTarget(null)}>
                Hủy
              </Button>
              <Button variant="primary" type="submit" isLoading={submittingEditReading}>
                Lưu thay đổi
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Modal: Đăng ký gói cước cố định */}
      <Modal
        isOpen={addSubOpen}
        onClose={() => setAddSubOpen(false)}
        title="Đăng ký gói cước dịch vụ cố định"
        description="Gắn gói Internet / truyền hình cáp / dịch vụ thu hộ cố định hàng tháng cho hộ gia đình."
      >
        <form onSubmit={handleAddSub} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Hộ gia đình <span className="text-rose-500">*</span>
            </label>
            <select
              value={newSubHhId}
              onChange={(e) => setNewSubHhId(e.target.value ? Number(e.target.value) : '')}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              required
            >
              <option value="">-- Chọn hộ gia đình --</option>
              {activeHouseholds.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.household_code} {h.apartment_code ? `(${h.apartment_code})` : ''} -{' '}
                  {h.head_name || 'Chưa rõ chủ hộ'}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Nhà cung cấp <span className="text-rose-500">*</span>
            </label>
            <select
              value={newSubProvId}
              onChange={(e) => setNewSubProvId(e.target.value ? Number(e.target.value) : '')}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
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

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Khoản thu hộ <span className="text-rose-500">*</span>
            </label>
            <select
              value={newSubFeeId}
              onChange={(e) => setNewSubFeeId(e.target.value ? Number(e.target.value) : '')}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              required
            >
              <option value="">-- Chọn khoản thu hộ --</option>
              {passThroughFees.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.code} - {f.name}
                </option>
              ))}
            </select>
          </div>

          <Input
            label="Tên gói cước (Tùy chọn)"
            placeholder="Ví dụ: Gói Fiber Home 150Mbps"
            value={newSubPackageName}
            onChange={(e) => setNewSubPackageName(e.target.value)}
          />

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Cước hàng tháng (VNĐ - Tùy chọn)"
              type="number"
              min="0"
              step="1"
              placeholder="Để trống nếu lấy theo biểu phí"
              value={newSubMonthlyFee}
              onChange={(e) => setNewSubMonthlyFee(e.target.value)}
            />
            <Input
              label="Hiệu lực từ ngày"
              type="date"
              value={newSubEffectiveFrom}
              onChange={(e) => setNewSubEffectiveFrom(e.target.value)}
              required
            />
          </div>

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setAddSubOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit" isLoading={submittingSub}>
              Đăng ký gói cước
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Tổng hợp hóa đơn thu hộ tháng */}
      <Modal
        isOpen={genOpen}
        onClose={() => setGenOpen(false)}
        title="Tổng hợp hóa đơn thu hộ tiện ích"
        description="Tự động sinh hóa đơn thu hộ từ chỉ số điện/nước và các gói cước cố định đang hiệu lực trong tháng."
      >
        <form onSubmit={handleGenerateBills} className="space-y-4">
          <Input
            label="Tháng thu hộ"
            type="month"
            value={genMonth}
            onChange={(e) => setGenMonth(e.target.value)}
            required
          />

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Nhà cung cấp (Tùy chọn — để trống để tổng hợp tất cả)
            </label>
            <select
              value={genProvId}
              onChange={(e) => setGenProvId(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
            >
              <option value="">Tất cả nhà cung cấp</option>
              {activeProviders.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({SERVICE_TYPE_LABELS[p.service_type] || p.service_type})
                </option>
              ))}
            </select>
          </div>

          <Input
            label="Hạn thanh toán (Tùy chọn)"
            type="date"
            min={genMonth ? `${genMonth}-01` : undefined}
            value={genDueDate}
            onChange={(e) => setGenDueDate(e.target.value)}
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setGenOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit" isLoading={submittingGen}>
              Chạy tổng hợp hóa đơn
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Chi tiết bậc thang */}
      {breakdownModal && (
        <Modal
          isOpen={true}
          onClose={() => setBreakdownModal(null)}
          title={breakdownModal.title}
          description={breakdownModal.subtitle}
        >
          <div className="space-y-4 text-xs">
            <div className="border border-slate-200 rounded-xl overflow-hidden">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-2.5 px-3">Bậc</th>
                    <th className="py-2.5 px-3">Khoảng SL</th>
                    <th className="py-2.5 px-3 text-right">SL áp dụng</th>
                    <th className="py-2.5 px-3 text-right">Đơn giá</th>
                    <th className="py-2.5 px-3 text-right">Thành tiền</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {breakdownModal.tiers.map((t) => (
                    <tr key={t.tier_order}>
                      <td className="py-2.5 px-3 font-semibold text-slate-800">
                        Bậc {t.tier_order}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-600">
                        {t.to_qty !== null && t.to_qty !== undefined
                          ? `${t.from_qty} – ${t.to_qty}`
                          : `Từ ${t.from_qty} trở lên`}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono text-indigo-700 font-semibold">
                        {t.quantity}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono text-slate-700">
                        {formatVND(t.unit_price)}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono font-bold text-slate-900">
                        {formatVND(t.amount)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-between p-3 bg-slate-50 border border-slate-200 rounded-xl font-bold">
              <span>Tổng thành tiền:</span>
              <span className="font-mono text-blue-700 text-sm">
                {formatVND(breakdownModal.total)}
              </span>
            </div>
            <div className="flex justify-end">
              <Button variant="primary" size="sm" onClick={() => setBreakdownModal(null)}>
                Đóng
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Modal: Chi tiết hóa đơn thu hộ */}
      {billDetail && (
        <Modal
          isOpen={true}
          onClose={() => setBillDetail(null)}
          size="lg"
          title={`Chi tiết hóa đơn thu hộ #${billDetail.id}`}
          description={`Hộ ${billDetail.household_code || `#${billDetail.household_id}`}${
            billDetail.apartment_code ? ` • Căn hộ ${billDetail.apartment_code}` : ''
          } • Tháng ${billDetail.billing_month.slice(0, 7)}`}
        >
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 p-4 bg-slate-50 border border-slate-200 rounded-2xl">
              <div>
                <span className="text-slate-400 block">Nhà cung cấp</span>
                <span className="font-bold text-slate-900">
                  {billDetail.provider_name || `NCC #${billDetail.provider_id}`}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Dịch vụ / Khoản thu</span>
                <span className="font-semibold text-slate-800">
                  {billDetail.fee_name ||
                    SERVICE_TYPE_LABELS[billDetail.service_type] ||
                    billDetail.service_type}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Trạng thái</span>
                <div className="mt-0.5">{getBillStatusBadge(billDetail.status)}</div>
              </div>
              <div>
                <span className="text-slate-400 block">Tổng phải thu</span>
                <span className="font-mono font-bold text-slate-900">
                  {formatVND(billDetail.amount)}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Đã thu</span>
                <span className="font-mono font-semibold text-emerald-700">
                  {formatVND(billDetail.paid_amount)}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Còn nợ</span>
                <span className="font-mono font-bold text-rose-700">
                  {formatVND(billDetail.outstanding)}
                </span>
              </div>
              {billDetail.package_name && (
                <div className="col-span-2 sm:col-span-3">
                  <span className="text-slate-400 block">Gói cước cố định</span>
                  <span className="font-semibold text-slate-800">{billDetail.package_name}</span>
                </div>
              )}
              {billDetail.consumption !== null && billDetail.consumption !== undefined && (
                <div>
                  <span className="text-slate-400 block">Sản lượng tiêu thụ</span>
                  <span className="font-mono font-bold text-indigo-700">
                    {billDetail.consumption}
                  </span>
                </div>
              )}
              {billDetail.due_date && (
                <div>
                  <span className="text-slate-400 block">Hạn thanh toán</span>
                  <span className="font-mono text-slate-800">{billDetail.due_date}</span>
                </div>
              )}
            </div>

            {billDetail.tier_breakdown && billDetail.tier_breakdown.length > 0 && (
              <div>
                <h4 className="font-bold text-slate-800 mb-2">Chi tiết tính tiền bậc thang</h4>
                <div className="border border-slate-200 rounded-xl overflow-hidden">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                      <tr>
                        <th className="py-2 px-3">Bậc</th>
                        <th className="py-2 px-3">Khoảng SL</th>
                        <th className="py-2 px-3 text-right">SL</th>
                        <th className="py-2 px-3 text-right">Đơn giá</th>
                        <th className="py-2 px-3 text-right">Thành tiền</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {billDetail.tier_breakdown.map((t) => (
                        <tr key={t.tier_order}>
                          <td className="py-2 px-3 font-semibold">Bậc {t.tier_order}</td>
                          <td className="py-2 px-3 font-mono text-slate-600">
                            {t.to_qty !== null && t.to_qty !== undefined
                              ? `${t.from_qty} – ${t.to_qty}`
                              : `Từ ${t.from_qty} trở lên`}
                          </td>
                          <td className="py-2 px-3 text-right font-mono">{t.quantity}</td>
                          <td className="py-2 px-3 text-right font-mono">
                            {formatVND(t.unit_price)}
                          </td>
                          <td className="py-2 px-3 text-right font-mono font-bold">
                            {formatVND(t.amount)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="flex justify-end">
              <Button variant="primary" size="sm" onClick={() => setBillDetail(null)}>
                Đóng
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
