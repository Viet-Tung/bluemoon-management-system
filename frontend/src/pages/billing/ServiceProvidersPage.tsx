import React, { useEffect, useState, useCallback, useMemo } from 'react';
import {
  Building,
  Plus,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  Handshake,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  BillingPeriod,
  ProviderSettlement,
  ServiceProvider,
  ServiceType,
} from '../../types';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { useToast } from '../../context/ToastContext';
import { formatVND, getTodayISO } from '../../utils/format';

const PAGE_SIZE = 20;

const SERVICE_TYPE_LABELS: Record<ServiceType, string> = {
  ELECTRIC: 'Điện lực',
  WATER: 'Cấp nước',
  INTERNET: 'Viễn thông / Internet',
  OTHER: 'Dịch vụ khác',
};

export const ServiceProvidersPage: React.FC = () => {
  const { success, error: toastError } = useToast();

  const [activeTab, setActiveTab] = useState<'providers' | 'settlements'>('providers');

  // Providers state
  const [providers, setProviders] = useState<ServiceProvider[]>([]);
  const [allProviders, setAllProviders] = useState<ServiceProvider[]>([]);
  const [provTotal, setProvTotal] = useState(0);
  const [provPage, setProvPage] = useState(1);
  const [loadingProv, setLoadingProv] = useState(false);
  const [provError, setProvError] = useState<string | null>(null);

  // Create provider modal
  const [addProvOpen, setAddProvOpen] = useState(false);
  const [provName, setProvName] = useState('');
  const [provType, setProvType] = useState<ServiceType>('ELECTRIC');
  const [provContact, setProvContact] = useState('');
  const [submittingProv, setSubmittingProv] = useState(false);

  // Settlements state
  const [billingPeriods, setBillingPeriods] = useState<BillingPeriod[]>([]);
  const [settlements, setSettlements] = useState<ProviderSettlement[]>([]);
  const [settleTotal, setSettleTotal] = useState(0);
  const [settlePage, setSettlePage] = useState(1);
  const [settleProvFilter, setSettleProvFilter] = useState('');
  const [settlePeriodFilter, setSettlePeriodFilter] = useState('');
  const [settleStatusFilter, setSettleStatusFilter] = useState('ALL');
  const [loadingSettle, setLoadingSettle] = useState(false);
  const [settleError, setSettleError] = useState<string | null>(null);

  // Reconcile modal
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

  const periodMap = useMemo(() => {
    const m = new Map<number, BillingPeriod>();
    billingPeriods.forEach((bp) => m.set(bp.id, bp));
    return m;
  }, [billingPeriods]);

  const loadLookupData = useCallback(async () => {
    const [provList, periodList] = await Promise.all([
      ApiClient.fetchAllPages((p, ps) => ApiClient.getServiceProviders({ page: p, page_size: ps })).catch(
        () => []
      ),
      ApiClient.fetchAllPages((p, ps) => ApiClient.getBillingPeriods({ page: p, page_size: ps })).catch(
        () => []
      ),
    ]);
    setAllProviders(provList);
    setBillingPeriods(periodList);
  }, []);

  const loadProviders = useCallback(async () => {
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
  }, [provPage]);

  const loadSettlements = useCallback(async () => {
    setLoadingSettle(true);
    setSettleError(null);
    try {
      const params: any = { page: settlePage, page_size: PAGE_SIZE };
      if (settleProvFilter) params.provider_id = Number(settleProvFilter);
      if (settlePeriodFilter) params.billing_period_id = Number(settlePeriodFilter);
      if (settleStatusFilter !== 'ALL') params.status = settleStatusFilter;

      const res = await ApiClient.getProviderSettlements(params);
      setSettlements(res.items || []);
      setSettleTotal(res.total || 0);
    } catch (err: any) {
      setSettleError(err.message || 'Không thể tải dữ liệu đối soát thu hộ.');
    } finally {
      setLoadingSettle(false);
    }
  }, [settlePage, settleProvFilter, settlePeriodFilter, settleStatusFilter]);

  useEffect(() => {
    loadLookupData();
  }, [loadLookupData]);

  useEffect(() => {
    if (activeTab === 'providers') {
      loadProviders();
    } else {
      loadSettlements();
    }
  }, [activeTab, loadProviders, loadSettlements]);

  const handleCreateProvider = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!provName.trim()) {
      toastError('Vui lòng nhập tên nhà cung cấp dịch vụ.');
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
      setProvContact('');
      loadProviders();
      loadLookupData();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingProv(false);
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
  const settleTotalPages = Math.max(1, Math.ceil(settleTotal / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Handshake className="w-6 h-6 text-blue-600" />
            <span>Nhà cung cấp & Đối soát thu hộ</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Quản lý đơn vị cung cấp điện, nước, internet và đối soát chuyển trả tiền thu hộ theo từng kỳ thu.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => (activeTab === 'providers' ? loadProviders() : loadSettlements())}
            isLoading={loadingProv || loadingSettle}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Làm mới
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => setAddProvOpen(true)}
            icon={<Plus className="w-4 h-4" />}
          >
            Thêm nhà cung cấp
          </Button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 bg-white p-2 rounded-2xl border border-slate-200 w-fit">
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

        <button
          onClick={() => setActiveTab('settlements')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
            activeTab === 'settlements'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 hover:bg-slate-100'
          }`}
        >
          <Handshake className="w-3.5 h-3.5" />
          <span>Đối soát thu hộ theo kỳ</span>
        </button>
      </div>

      {/* TAB 1: SERVICE PROVIDERS */}
      {activeTab === 'providers' && (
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

      {/* TAB 2: SETTLEMENTS */}
      {activeTab === 'settlements' && (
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

              <select
                value={settlePeriodFilter}
                onChange={(e) => {
                  setSettlePeriodFilter(e.target.value);
                  setSettlePage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700"
              >
                <option value="">Tất cả kỳ thu</option>
                {billingPeriods.map((bp) => (
                  <option key={bp.id} value={bp.id}>
                    {bp.name} ({bp.period_month.slice(0, 7)})
                  </option>
                ))}
              </select>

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

            <span className="text-xs font-mono text-slate-500">Tổng số: {settleTotal} kỳ đối soát</span>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Nhà cung cấp</th>
                    <th className="py-3 px-4">Kỳ thu</th>
                    <th className="py-3 px-4 text-right">Đã thu hộ cư dân</th>
                    <th className="py-3 px-4 text-right">Đã nộp lại NCC</th>
                    <th className="py-3 px-4">Ngày nộp lại</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    <th className="py-3 px-4 text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {settlements.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400">
                        {loadingSettle ? 'Đang tải danh sách đối soát...' : 'Chưa có kỳ đối soát thu hộ nào.'}
                      </td>
                    </tr>
                  ) : (
                    settlements.map((s) => {
                      const prov = providerMap.get(s.provider_id);
                      const period = s.billing_period_id ? periodMap.get(s.billing_period_id) : undefined;
                      return (
                        <tr key={s.id} className="hover:bg-slate-50">
                          <td className="py-3.5 px-4 font-semibold text-slate-900">
                            {s.provider_name || prov?.name || `Nhà cung cấp #${s.provider_id}`}
                          </td>
                          <td className="py-3.5 px-4 text-slate-700">
                            {s.billing_period_name ||
                              (period
                                ? `${period.name} (${period.period_month.slice(0, 7)})`
                                : s.billing_month
                                ? `Tháng ${s.billing_month.slice(0, 7)}`
                                : `Kỳ #${s.billing_period_id ?? '---'}`)}
                          </td>
                          <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                            {formatVND(s.total_collected)}
                          </td>
                          <td className="py-3.5 px-4 text-right font-mono font-bold text-emerald-700">
                            {formatVND(s.amount_remitted)}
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
                          <td className="py-3.5 px-4 text-right">
                            {s.status === 'PENDING' && (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => {
                                  setReconcileTarget(s);
                                  setAmountRemitted(String(s.total_collected));
                                  setRemittedDate(getTodayISO());
                                  setReconcileNote(s.note || '');
                                }}
                                icon={<CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />}
                              >
                                Ghi nhận nộp lại
                              </Button>
                            )}
                          </td>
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

      {/* Modal: Thêm nhà cung cấp */}
      <Modal
        isOpen={addProvOpen}
        onClose={() => setAddProvOpen(false)}
        title="Thêm nhà cung cấp dịch vụ"
        description="Khai báo đơn vị điện lực, cấp nước hoặc viễn thông phục vụ đối soát thu hộ."
      >
        <form onSubmit={handleCreateProvider} className="space-y-4">
          <Input
            label="Tên nhà cung cấp"
            placeholder="Ví dụ: Công ty Điện lực Hà Nội (EVN)"
            value={provName}
            onChange={(e) => setProvName(e.target.value)}
            required
          />

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Loại dịch vụ <span className="text-rose-500">*</span>
            </label>
            <select
              value={provType}
              onChange={(e) => setProvType(e.target.value as ServiceType)}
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
            value={provContact}
            onChange={(e) => setProvContact(e.target.value)}
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setAddProvOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit" isLoading={submittingProv}>
              Lưu nhà cung cấp
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Đối soát nộp lại nhà cung cấp */}
      {reconcileTarget && (
        <Modal
          isOpen={true}
          onClose={() => setReconcileTarget(null)}
          title="Ghi nhận nộp lại nhà cung cấp"
          description={`${
            reconcileTarget.billing_period_name ||
            (reconcileTarget.billing_period_id
              ? periodMap.get(reconcileTarget.billing_period_id)?.name
              : undefined) ||
            (reconcileTarget.billing_month
              ? `Tháng ${reconcileTarget.billing_month.slice(0, 7)}`
              : `Kỳ thu hộ #${reconcileTarget.billing_period_id ?? '---'}`)
          } • Đã thu cư dân: ${formatVND(reconcileTarget.total_collected)}`}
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
    </div>
  );
};
