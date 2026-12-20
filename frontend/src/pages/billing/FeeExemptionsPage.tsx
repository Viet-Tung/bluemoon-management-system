import React, { useEffect, useState, useCallback, useMemo } from 'react';
import {
  BadgePercent,
  Plus,
  RefreshCw,
  AlertCircle,
  Ban,
  CheckCircle2,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  BillingPeriod,
  DiscountType,
  ExemptionStatus,
  FeeExemption,
  FeeType,
  Household,
} from '../../types';
import { useAuth } from '../../context/useAuth';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { useToast } from '../../context/useToast';

const PAGE_SIZE = 20;

const EXEMPTION_STATUS_META: Record<
  ExemptionStatus,
  { label: string; variant: 'warning' | 'success' | 'neutral' | 'danger' }
> = {
  PENDING: { label: 'Chờ BQT duyệt', variant: 'warning' },
  ACTIVE: { label: 'Đang hiệu lực', variant: 'success' },
  EXPIRED: { label: 'Hết hiệu lực', variant: 'neutral' },
  REVOKED: { label: 'Đã thu hồi', variant: 'danger' },
};

const formatVND = (num?: number | null) => {
  if (num === null || num === undefined) return '0 đ';
  return new Intl.NumberFormat('vi-VN').format(num) + ' đ';
};

export const FeeExemptionsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const isAccountant = hasRole('ACCOUNTANT');
  const isBqt = hasRole('BQT');
  const { success, error: toastError } = useToast();

  const [exemptions, setExemptions] = useState<FeeExemption[]>([]);
  const [total, setTotal] = useState(0);
  const [totalExemptedAmount, setTotalExemptedAmount] = useState<number | null>(null);
  const [page, setPage] = useState(1);
  const [households, setHouseholds] = useState<Household[]>([]);
  const [feeTypes, setFeeTypes] = useState<FeeType[]>([]);
  const [billingPeriods, setBillingPeriods] = useState<BillingPeriod[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Filters
  const [householdFilter, setHouseholdFilter] = useState('ALL');
  const [feeTypeFilter, setFeeTypeFilter] = useState('ALL');
  const [billingPeriodFilter, setBillingPeriodFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');

  // Create Modal (ACCOUNTANT only)
  const [addOpen, setAddOpen] = useState(false);
  const [householdId, setHouseholdId] = useState<number | ''>('');
  const [feeTypeId, setFeeTypeId] = useState<number | ''>('');
  const [discountType, setDiscountType] = useState<DiscountType>('PERCENT');
  const [discountValue, setDiscountValue] = useState('');
  const [validFrom, setValidFrom] = useState(() => new Date().toISOString().split('T')[0]);
  const [validTo, setValidTo] = useState('');
  const [decisionNo, setDecisionNo] = useState('');
  const [reason, setReason] = useState('');

  // Approve / Revoke state (BQT only)
  const [approvingId, setApprovingId] = useState<number | null>(null);
  const [revokeTarget, setRevokeTarget] = useState<FeeExemption | null>(null);
  const [revokeReason, setRevokeReason] = useState('');
  const [submittingRevoke, setSubmittingRevoke] = useState(false);

  const loadRefs = useCallback(async () => {
    try {
      const [hhItems, feeItems, bpItems] = await Promise.all([
        ApiClient.fetchAllPages((page, pageSize) =>
          ApiClient.getHouseholds({ page, page_size: pageSize })
        ),
        ApiClient.fetchAllPages((page, pageSize) =>
          ApiClient.getFeeTypes({ page, page_size: pageSize })
        ),
        ApiClient.fetchAllPages((page, pageSize) =>
          ApiClient.getBillingPeriods({ page, page_size: pageSize })
        ),
      ]);
      setHouseholds(hhItems);
      setFeeTypes(feeItems);
      setBillingPeriods(bpItems);
    } catch {
      // Main list error handler covers connectivity
    }
  }, []);

  const loadExemptions = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const res = await ApiClient.getFeeExemptions({
        page,
        page_size: PAGE_SIZE,
        household_id: householdFilter !== 'ALL' ? Number(householdFilter) : undefined,
        fee_type_id: feeTypeFilter !== 'ALL' ? Number(feeTypeFilter) : undefined,
        billing_period_id: billingPeriodFilter !== 'ALL' ? Number(billingPeriodFilter) : undefined,
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
      });
      setExemptions(res.items || []);
      setTotal(res.total || 0);
      setTotalExemptedAmount(
        res.total_exempted_amount !== undefined ? res.total_exempted_amount : null
      );
    } catch (err: any) {
      const msg = err.message || 'Không thể tải danh sách chính sách miễn giảm.';
      setErrorMessage(msg);
      toastError(msg);
    } finally {
      setLoading(false);
    }
  }, [page, householdFilter, feeTypeFilter, billingPeriodFilter, statusFilter, toastError]);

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
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadExemptions();
    });
    return () => {
      cancelled = true;
    };
  }, [loadExemptions]);

  const householdMap = useMemo(() => {
    const map = new Map<number, Household>();
    households.forEach((h) => map.set(h.id, h));
    return map;
  }, [households]);

  const feeTypeMap = useMemo(() => {
    const map = new Map<number, FeeType>();
    feeTypes.forEach((f) => map.set(f.id, f));
    return map;
  }, [feeTypes]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!householdId || !feeTypeId) {
      toastError('Vui lòng chọn hộ gia đình và khoản thu.');
      return;
    }

    const val = Number(discountValue);
    if (isNaN(val) || val < 0.01) {
      toastError(
        discountType === 'PERCENT'
          ? 'Mức miễn giảm (%) phải từ 0.01 đến 100.'
          : 'Số tiền miễn giảm (VNĐ) phải là số nguyên dương lớn hơn hoặc bằng 1.'
      );
      return;
    }
    if (discountType === 'AMOUNT' && (!Number.isInteger(val) || val < 1)) {
      toastError('Số tiền miễn giảm (VNĐ) phải là số nguyên lớn hơn hoặc bằng 1.');
      return;
    }
    if (discountType === 'PERCENT' && val > 100) {
      toastError('Mức miễn giảm theo phần trăm không được vượt quá 100%.');
      return;
    }
    if (validTo && validTo < validFrom) {
      toastError('Ngày kết thúc hiệu lực không được nhỏ hơn ngày bắt đầu.');
      return;
    }
    if (!decisionNo.trim()) {
      toastError('Số quyết định / văn bản miễn giảm là bắt buộc.');
      return;
    }
    if (!reason.trim()) {
      toastError('Vui lòng nhập lý do miễn giảm.');
      return;
    }

    try {
      await ApiClient.createFeeExemption({
        household_id: Number(householdId),
        fee_type_id: Number(feeTypeId),
        discount_type: discountType,
        discount_value: val,
        reason: reason.trim(),
        decision_no: decisionNo.trim(),
        valid_from: validFrom,
        valid_to: validTo || undefined,
      });
      success('Đã gửi đề xuất miễn giảm phí (trạng thái Chờ BQT phê duyệt)!');
      setAddOpen(false);
      setHouseholdId('');
      setFeeTypeId('');
      setDiscountType('PERCENT');
      setDiscountValue('');
      setValidFrom(new Date().toISOString().split('T')[0]);
      setValidTo('');
      setDecisionNo('');
      setReason('');
      loadExemptions();
    } catch (err: any) {
      toastError(err.message);
    }
  };

  const handleApprove = async (ex: FeeExemption) => {
    const hh = householdMap.get(ex.household_id);
    const fee = feeTypeMap.get(ex.fee_type_id);
    if (
      !window.confirm(
        `Phê duyệt chính sách miễn giảm ${formatDiscount(ex)} cho hộ ${
          hh?.household_code || ex.household_code || `#${ex.household_id}`
        } đối với khoản "${fee?.name || ex.fee_name || `#${ex.fee_type_id}`}"?`
      )
    ) {
      return;
    }
    setApprovingId(ex.id);
    try {
      await ApiClient.approveFeeExemption(ex.id);
      success('Đã phê duyệt chính sách miễn giảm thành công.');
      loadExemptions();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setApprovingId(null);
    }
  };

  const handleConfirmRevoke = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!revokeTarget) return;
    if (!revokeReason.trim()) {
      toastError('Vui lòng nhập lý do thu hồi chính sách miễn giảm.');
      return;
    }
    setSubmittingRevoke(true);
    try {
      await ApiClient.revokeFeeExemption(revokeTarget.id, revokeReason.trim());
      success('Đã thu hồi chính sách miễn giảm.');
      setRevokeTarget(null);
      setRevokeReason('');
      loadExemptions();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingRevoke(false);
    }
  };

  const formatDiscount = (ex: FeeExemption) => {
    if (ex.discount_type === 'PERCENT') {
      return `${ex.discount_value}%`;
    }
    return new Intl.NumberFormat('vi-VN').format(ex.discount_value) + ' đ';
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <BadgePercent className="w-6 h-6 text-blue-600" />
            <span>Chính sách Miễn giảm phí</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Quản lý các quyết định miễn giảm theo phần trăm hoặc số tiền cố định cho từng hộ gia đình.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={loadExemptions}
            isLoading={loading}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Làm mới
          </Button>
          {isAccountant && (
            <Button
              variant="primary"
              size="sm"
              onClick={() => setAddOpen(true)}
              icon={<Plus className="w-3.5 h-3.5" />}
            >
              Đề xuất miễn giảm
            </Button>
          )}
        </div>
      </div>

      {/* Error Banner */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
            <div>
              <p className="font-bold">Không thể tải dữ liệu miễn giảm</p>
              <p className="text-rose-700 mt-0.5">{errorMessage}</p>
            </div>
          </div>
          <Button size="sm" variant="outline" onClick={loadExemptions}>
            Thử lại
          </Button>
        </div>
      )}

      {/* Filters */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 bg-white p-3 rounded-2xl border border-slate-200">
        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Hộ gia đình</label>
          <select
            value={householdFilter}
            onChange={(e) => {
              setHouseholdFilter(e.target.value);
              setPage(1);
            }}
            className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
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

        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Khoản thu áp dụng</label>
          <select
            value={feeTypeFilter}
            onChange={(e) => {
              setFeeTypeFilter(e.target.value);
              setPage(1);
            }}
            className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
          >
            <option value="ALL">Tất cả khoản thu</option>
            {feeTypes.map((f) => (
              <option key={f.id} value={String(f.id)}>
                {f.code} - {f.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Kỳ thu (Thống kê tiền giảm)</label>
          <select
            value={billingPeriodFilter}
            onChange={(e) => {
              setBillingPeriodFilter(e.target.value);
              setPage(1);
            }}
            className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
          >
            <option value="ALL">Tất cả kỳ thu</option>
            {billingPeriods.map((bp) => (
              <option key={bp.id} value={String(bp.id)}>
                {bp.name} ({bp.period_month})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Trạng thái</label>
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
          >
            <option value="ALL">Tất cả trạng thái</option>
            <option value="PENDING">Chờ BQT duyệt</option>
            <option value="ACTIVE">Đang hiệu lực</option>
            <option value="EXPIRED">Hết hiệu lực</option>
            <option value="REVOKED">Đã thu hồi</option>
          </select>
        </div>
      </div>

      {totalExemptedAmount !== null && (
        <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 flex items-center justify-between text-xs text-emerald-900">
          <span className="font-semibold">
            Tổng số tiền miễn giảm thực tế đã áp dụng trong kỳ thu đã chọn:
          </span>
          <span className="font-mono font-extrabold text-sm text-emerald-700">
            {formatVND(totalExemptedAmount)}
          </span>
        </div>
      )}

      {/* Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-800">Danh sách miễn giảm phí</h3>
          <span className="text-xs text-slate-500 font-mono">Tổng số: {total} chính sách</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Hộ gia đình</th>
                <th className="py-3 px-4">Khoản thu</th>
                <th className="py-3 px-4">Mức giảm</th>
                <th className="py-3 px-4">Hiệu lực</th>
                <th className="py-3 px-4">Số QĐ & Lý do</th>
                <th className="py-3 px-4 text-center">Trạng thái</th>
                {isBqt && <th className="py-3 px-4 text-right">Phê duyệt / Thu hồi</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {exemptions.length === 0 ? (
                <tr>
                  <td colSpan={isBqt ? 7 : 6} className="py-8 text-center text-slate-400">
                    {loading ? 'Đang tải danh sách miễn giảm...' : 'Chưa có chính sách miễn giảm nào.'}
                  </td>
                </tr>
              ) : (
                exemptions.map((ex) => {
                  const hh = householdMap.get(ex.household_id);
                  const fee = feeTypeMap.get(ex.fee_type_id);
                  const statusMeta = EXEMPTION_STATUS_META[ex.status] || {
                    label: ex.status,
                    variant: 'neutral' as const,
                  };
                  return (
                    <tr key={ex.id} className="hover:bg-slate-50">
                      <td className="py-3.5 px-4">
                        {hh ? (
                          <div>
                            <span className="font-mono font-bold text-blue-700">
                              {hh.household_code}
                            </span>
                            {hh.apartment_code && (
                              <span className="ml-1.5 text-[11px] bg-blue-50 text-blue-700 px-1.5 py-0.5 rounded font-mono">
                                {hh.apartment_code}
                              </span>
                            )}
                            {hh.head_name && (
                              <p className="text-[11px] text-slate-500">{hh.head_name}</p>
                            )}
                          </div>
                        ) : (
                          <span className="font-mono">Hộ #{ex.household_id}</span>
                        )}
                      </td>
                      <td className="py-3.5 px-4">
                        {fee ? (
                          <div>
                            <span className="font-semibold text-slate-900">{fee.name}</span>
                            <p className="font-mono text-[11px] text-slate-400">{fee.code}</p>
                          </div>
                        ) : (
                          <span className="font-mono">Phí #{ex.fee_type_id}</span>
                        )}
                      </td>
                      <td className="py-3.5 px-4 font-mono font-bold text-emerald-700">
                        {formatDiscount(ex)}
                        <p className="text-[10px] font-sans font-normal text-slate-400">
                          {ex.discount_type === 'PERCENT' ? 'Theo tỷ lệ %' : 'Số tiền cố định'}
                        </p>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-slate-600">
                        <p>Từ: {ex.valid_from}</p>
                        <p className="text-[11px] text-slate-400">
                          Đến: {ex.valid_to || 'Không thời hạn'}
                        </p>
                      </td>
                      <td className="py-3.5 px-4 text-slate-700 max-w-xs">
                        {ex.decision_no && (
                          <span className="inline-block font-mono text-[10px] bg-slate-100 text-slate-700 px-1.5 py-0.5 rounded mb-0.5">
                            QĐ: {ex.decision_no}
                          </span>
                        )}
                        <p className="truncate" title={ex.reason}>
                          {ex.reason}
                        </p>
                        {ex.approved_at && (
                          <p className="text-[10px] text-emerald-700 mt-0.5">
                            Duyệt lúc: {new Date(ex.approved_at).toLocaleString('vi-VN')}
                          </p>
                        )}
                        {ex.revoke_reason && (
                          <p className="text-[10px] text-rose-700 mt-0.5">
                            Lý do thu hồi: {ex.revoke_reason}
                          </p>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <Badge variant={statusMeta.variant} dot size="sm">
                          {statusMeta.label}
                        </Badge>
                      </td>
                      {isBqt && (
                        <td className="py-3.5 px-4 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            {ex.status === 'PENDING' && (
                              <button
                                type="button"
                                disabled={approvingId === ex.id}
                                onClick={() => handleApprove(ex)}
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700 hover:text-emerald-900 px-2.5 py-1 rounded-lg hover:bg-emerald-50 transition disabled:opacity-50"
                                title="Phê duyệt đề xuất miễn giảm"
                              >
                                <CheckCircle2 className="w-3.5 h-3.5" />
                                <span>{approvingId === ex.id ? 'Đang duyệt...' : 'Phê duyệt'}</span>
                              </button>
                            )}
                            {ex.status === 'ACTIVE' && (
                              <button
                                type="button"
                                onClick={() => {
                                  setRevokeTarget(ex);
                                  setRevokeReason('');
                                }}
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-600 hover:text-rose-800 px-2 py-1 rounded hover:bg-rose-50 transition"
                                title="Thu hồi chính sách miễn giảm"
                              >
                                <Ban className="w-3.5 h-3.5" />
                                <span>Thu hồi</span>
                              </button>
                            )}
                          </div>
                        </td>
                      )}
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
          <span>
            Trang {page} / {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1 || loading}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Trang trước
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= totalPages || loading}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Trang sau
            </Button>
          </div>
        </div>
      </div>

      {/* Modal: Tạo đề xuất chính sách miễn giảm (ACCOUNTANT only) */}
      <Modal
        isOpen={addOpen}
        onClose={() => setAddOpen(false)}
        title="Đề xuất chính sách miễn giảm phí"
        description="Đề xuất mới sẽ có trạng thái Chờ BQT phê duyệt trước khi áp dụng vào kỳ tính phí."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Hộ gia đình <span className="text-rose-500">*</span>
            </label>
            <select
              value={householdId}
              onChange={(e) => setHouseholdId(e.target.value ? Number(e.target.value) : '')}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              required
            >
              <option value="">-- Chọn hộ gia đình --</option>
              {households
                .filter((h) => h.status === 'ACTIVE')
                .map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.household_code} {h.apartment_code ? `(${h.apartment_code})` : ''} -{' '}
                    {h.head_name || 'Chưa rõ chủ hộ'}
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Khoản thu áp dụng <span className="text-rose-500">*</span>
            </label>
            <select
              value={feeTypeId}
              onChange={(e) => setFeeTypeId(e.target.value ? Number(e.target.value) : '')}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              required
            >
              <option value="">-- Chọn khoản thu --</option>
              {feeTypes
                .filter((f) => f.status === 'ACTIVE')
                .map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.code} - {f.name}
                  </option>
                ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Hình thức giảm <span className="text-rose-500">*</span>
              </label>
              <select
                value={discountType}
                onChange={(e) => {
                  const nextType = e.target.value as DiscountType;
                  setDiscountType(nextType);
                  if (nextType === 'AMOUNT' && /[.,]/.test(discountValue)) {
                    setDiscountValue('');
                  }
                }}
                className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="PERCENT">Theo phần trăm (%)</option>
                <option value="AMOUNT">Số tiền cố định (VNĐ)</option>
              </select>
            </div>

            <Input
              label={discountType === 'PERCENT' ? 'Mức giảm (%)' : 'Số tiền giảm (VNĐ)'}
              type="number"
              step={discountType === 'AMOUNT' ? '1' : 'any'}
              min={discountType === 'AMOUNT' ? '1' : '0.01'}
              max={discountType === 'PERCENT' ? '100' : undefined}
              placeholder={discountType === 'PERCENT' ? 'Ví dụ: 50' : 'Ví dụ: 100000'}
              value={discountValue}
              onChange={(e) => setDiscountValue(e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Hiệu lực từ ngày"
              type="date"
              value={validFrom}
              onChange={(e) => setValidFrom(e.target.value)}
              required
            />
            <Input
              label="Hiệu lực đến ngày (Tùy chọn)"
              type="date"
              min={validFrom}
              value={validTo}
              onChange={(e) => setValidTo(e.target.value)}
            />
          </div>

          <Input
            label="Số quyết định / Văn bản"
            placeholder="Ví dụ: QĐ-01/2026-BQL"
            maxLength={100}
            value={decisionNo}
            onChange={(e) => setDecisionNo(e.target.value)}
            required
          />

          <Input
            label="Lý do miễn giảm"
            placeholder="Ví dụ: Gia đình chính sách, hộ có công..."
            maxLength={1000}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            required
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setAddOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit">
              Gửi đề xuất chờ duyệt
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: BQT thu hồi chính sách miễn giảm (AC-16.4) */}
      {revokeTarget && (
        <Modal
          isOpen={true}
          onClose={() => setRevokeTarget(null)}
          title="Thu hồi chính sách miễn giảm"
          description={`Hộ ${
            householdMap.get(revokeTarget.household_id)?.household_code ||
            revokeTarget.household_code ||
            `#${revokeTarget.household_id}`
          } — ${
            feeTypeMap.get(revokeTarget.fee_type_id)?.name ||
            revokeTarget.fee_name ||
            `Phí #${revokeTarget.fee_type_id}`
          }`}
        >
          <form onSubmit={handleConfirmRevoke} className="space-y-4">
            <Input
              label="Lý do thu hồi"
              placeholder="Ví dụ: Hết điều kiện hưởng chính sách, điều chỉnh theo nghị quyết BQT..."
              value={revokeReason}
              onChange={(e) => setRevokeReason(e.target.value)}
              required
            />
            <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
              <Button variant="outline" type="button" onClick={() => setRevokeTarget(null)}>
                Hủy
              </Button>
              <Button variant="danger" type="submit" isLoading={submittingRevoke}>
                Xác nhận thu hồi
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
