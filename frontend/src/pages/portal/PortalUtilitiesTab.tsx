import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Eye,
  FileDown,
  Gauge,
  Receipt,
  RefreshCw,
  RotateCcw,
  Wallet,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  UtilityBill,
  UtilityBillStatus,
  UtilityPayment,
  UtilityReading,
  UtilityTierBreakdown,
} from '../../types';
import { useToast } from '../../context/useToast';
import { Button } from '../../components/common/Button';
import { Badge, BadgeVariant } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { EmptyState } from '../../components/common/EmptyState';
import { formatDateTimeVN, formatVND, triggerBlobDownload } from '../../utils/format';

const PAGE_SIZE = 20;

type UtilitySubTab = 'readings' | 'bills' | 'payments';

const BILL_STATUS_META: Record<UtilityBillStatus, { label: string; variant: BadgeVariant }> = {
  UNPAID: { label: 'Chưa nộp', variant: 'danger' },
  PARTIAL: { label: 'Nộp một phần', variant: 'warning' },
  PAID: { label: 'Đã nộp đủ', variant: 'success' },
};

export const PortalUtilitiesTab: React.FC = () => {
  const { success, error: toastError } = useToast();

  const [subTab, setSubTab] = useState<UtilitySubTab>('readings');
  const [monthFilter, setMonthFilter] = useState(''); // YYYY-MM
  const [billStatusFilter, setBillStatusFilter] = useState<'ALL' | UtilityBillStatus>('ALL');

  // Readings
  const [readings, setReadings] = useState<UtilityReading[]>([]);
  const [readingsTotal, setReadingsTotal] = useState(0);
  const [readingsPage, setReadingsPage] = useState(1);
  const [loadingReadings, setLoadingReadings] = useState(false);
  const [readingsError, setReadingsError] = useState<string | null>(null);

  // Bills
  const [bills, setBills] = useState<UtilityBill[]>([]);
  const [billsTotal, setBillsTotal] = useState(0);
  const [billsPage, setBillsPage] = useState(1);
  const [loadingBills, setLoadingBills] = useState(false);
  const [billsError, setBillsError] = useState<string | null>(null);

  // Payments
  const [payments, setPayments] = useState<UtilityPayment[]>([]);
  const [paymentsTotal, setPaymentsTotal] = useState(0);
  const [paymentsPage, setPaymentsPage] = useState(1);
  const [loadingPayments, setLoadingPayments] = useState(false);
  const [paymentsError, setPaymentsError] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<number | null>(null);

  // Shared Tier Breakdown Modal
  const [tierModal, setTierModal] = useState<{
    title: string;
    subtitle: string;
    totalAmount: number;
    tiers: UtilityTierBreakdown[];
  } | null>(null);

  const billingMonthParam = monthFilter ? `${monthFilter}-01` : undefined;

  const loadReadings = useCallback(async () => {
    setLoadingReadings(true);
    setReadingsError(null);
    try {
      const res = await ApiClient.getPortalUtilityReadings({
        page: readingsPage,
        page_size: PAGE_SIZE,
        billing_month: billingMonthParam,
      });
      setReadings(res.items || []);
      setReadingsTotal(res.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải lịch sử chỉ số điện / nước.';
      setReadingsError(msg);
      toastError(msg);
    } finally {
      setLoadingReadings(false);
    }
  }, [readingsPage, billingMonthParam, toastError]);

  const loadBills = useCallback(async () => {
    setLoadingBills(true);
    setBillsError(null);
    try {
      const res = await ApiClient.getPortalUtilityBills({
        page: billsPage,
        page_size: PAGE_SIZE,
        billing_month: billingMonthParam,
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
  }, [billsPage, billingMonthParam, billStatusFilter, toastError]);

  const loadPayments = useCallback(async () => {
    setLoadingPayments(true);
    setPaymentsError(null);
    try {
      const res = await ApiClient.getPortalUtilityPayments({
        page: paymentsPage,
        page_size: PAGE_SIZE,
        billing_month: billingMonthParam,
      });
      setPayments(res.items || []);
      setPaymentsTotal(res.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải lịch sử biên lai thu hộ tiện ích.';
      setPaymentsError(msg);
      toastError(msg);
    } finally {
      setLoadingPayments(false);
    }
  }, [paymentsPage, billingMonthParam, toastError]);

  useEffect(() => {
    if (subTab !== 'readings') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadReadings();
    });
    return () => {
      cancelled = true;
    };
  }, [subTab, loadReadings]);

  useEffect(() => {
    if (subTab !== 'bills') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadBills();
    });
    return () => {
      cancelled = true;
    };
  }, [subTab, loadBills]);

  useEffect(() => {
    if (subTab !== 'payments') return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadPayments();
    });
    return () => {
      cancelled = true;
    };
  }, [subTab, loadPayments]);

  const handleDownloadUtilityReceipt = async (up: UtilityPayment) => {
    if (up.status === 'CANCELLED') return;
    setDownloadingId(up.id);
    try {
      const { blob, filename, printCount } = await ApiClient.downloadPortalUtilityPaymentReceipt(
        up.id
      );
      triggerBlobDownload(blob, filename || `bien-lai-thu-ho-${up.receipt_no}.pdf`, true);
      if (printCount !== undefined) {
        setPayments((prev) =>
          prev.map((item) => (item.id === up.id ? { ...item, print_count: printCount } : item))
        );
      } else {
        loadPayments();
      }
      success(`Đã tải biên lai thu hộ ${up.receipt_no}.`);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải biên lai PDF thu hộ.');
    } finally {
      setDownloadingId(null);
    }
  };

  const readingsTotalPages = Math.max(1, Math.ceil(readingsTotal / PAGE_SIZE));
  const billsTotalPages = Math.max(1, Math.ceil(billsTotal / PAGE_SIZE));
  const paymentsTotalPages = Math.max(1, Math.ceil(paymentsTotal / PAGE_SIZE));

  return (
    <div className="p-5 space-y-5">
      {/* Sub-navigation + Shared Month Filter */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-3 border-b border-slate-100">
        <div className="inline-flex flex-wrap items-center gap-1.5 bg-slate-100 p-1 rounded-xl">
          <button
            type="button"
            onClick={() => setSubTab('readings')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              subTab === 'readings'
                ? 'bg-white text-blue-700 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Gauge className="w-3.5 h-3.5" />
            <span>Chỉ số điện / nước</span>
          </button>
          <button
            type="button"
            onClick={() => setSubTab('bills')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              subTab === 'bills'
                ? 'bg-white text-blue-700 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Receipt className="w-3.5 h-3.5" />
            <span>Hóa đơn thu hộ</span>
          </button>
          <button
            type="button"
            onClick={() => setSubTab('payments')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              subTab === 'payments'
                ? 'bg-white text-blue-700 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Wallet className="w-3.5 h-3.5" />
            <span>Biên lai thu hộ</span>
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5">
            <label className="text-xs text-slate-500 font-medium">Tháng:</label>
            <input
              type="month"
              value={monthFilter}
              onChange={(e) => {
                setMonthFilter(e.target.value);
                setReadingsPage(1);
                setBillsPage(1);
                setPaymentsPage(1);
              }}
              className="bg-slate-50 border border-slate-300 rounded-xl px-2.5 py-1.5 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
            />
          </div>

          {subTab === 'bills' && (
            <select
              value={billStatusFilter}
              onChange={(e) => {
                setBillStatusFilter(e.target.value as 'ALL' | UtilityBillStatus);
                setBillsPage(1);
              }}
              className="bg-slate-50 border border-slate-300 rounded-xl px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              <option value="ALL">Tất cả trạng thái</option>
              <option value="UNPAID">Chưa nộp</option>
              <option value="PARTIAL">Nộp một phần</option>
              <option value="PAID">Đã nộp đủ</option>
            </select>
          )}

          {(monthFilter || billStatusFilter !== 'ALL') && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setMonthFilter('');
                setBillStatusFilter('ALL');
                setReadingsPage(1);
                setBillsPage(1);
                setPaymentsPage(1);
              }}
            >
              <RotateCcw className="w-3.5 h-3.5 mr-1" />
              Xóa lọc
            </Button>
          )}

          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              if (subTab === 'readings') loadReadings();
              else if (subTab === 'bills') loadBills();
              else loadPayments();
            }}
            disabled={loadingReadings || loadingBills || loadingPayments}
          >
            <RefreshCw
              className={`w-3.5 h-3.5 mr-1 ${
                loadingReadings || loadingBills || loadingPayments ? 'animate-spin' : ''
              }`}
            />
            Làm mới
          </Button>
        </div>
      </div>

      {/* SUB-TAB 1: UTILITY READINGS */}
      {subTab === 'readings' && (
        <div className="space-y-4">
          {readingsError && (
            <div className="bg-rose-50 border border-rose-200 text-rose-800 text-xs rounded-xl p-3 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{readingsError}</span>
            </div>
          )}

          {!loadingReadings && readings.length === 0 ? (
            <EmptyState
              icon={<Gauge className="w-8 h-8 text-slate-400" />}
              title="Chưa có dữ liệu chỉ số công tơ"
              description="Chỉ số tiêu thụ điện và nước của hộ gia đình sẽ được cập nhật theo từng tháng."
            />
          ) : (
            <div className="overflow-x-auto border border-slate-200 rounded-xl">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Tháng</th>
                    <th className="py-3 px-4">Dịch vụ / Nhà cung cấp</th>
                    <th className="py-3 px-4 text-right">Chỉ số cũ</th>
                    <th className="py-3 px-4 text-right">Chỉ số mới</th>
                    <th className="py-3 px-4 text-right">Tiêu thụ</th>
                    <th className="py-3 px-4 text-right">Thành tiền</th>
                    <th className="py-3 px-4 text-right">Chi tiết giá</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {readings.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono font-semibold text-slate-800">
                        {r.billing_month.slice(0, 7)}
                      </td>
                      <td className="py-3 px-4">
                        <p className="font-semibold text-slate-900">
                          {r.fee_name || `Khoản thu #${r.fee_type_id}`}
                        </p>
                        {r.provider_name && (
                          <p className="text-[11px] text-slate-500">{r.provider_name}</p>
                        )}
                      </td>
                      <td className="py-3 px-4 text-right font-mono text-slate-600">
                        {r.previous_index}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-semibold text-slate-900">
                        {r.current_index}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-bold text-blue-700">
                        {r.consumption}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                        {formatVND(r.amount)}
                      </td>
                      <td className="py-3 px-4 text-right">
                        {r.tier_breakdown && r.tier_breakdown.length > 0 ? (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              setTierModal({
                                title: `Chi tiết bậc thang — ${r.fee_name || 'Dịch vụ'}`,
                                subtitle: `Tháng ${r.billing_month.slice(0, 7)} • Sản lượng: ${r.consumption}`,
                                totalAmount: r.amount,
                                tiers: r.tier_breakdown || [],
                              })
                            }
                          >
                            <Eye className="w-3.5 h-3.5 mr-1" />
                            Bậc thang ({r.tier_breakdown.length})
                          </Button>
                        ) : (
                          <span className="font-mono text-slate-500">
                            {r.unit_price !== null && r.unit_price !== undefined
                              ? `${formatVND(r.unit_price)}/đv`
                              : 'Đồng giá'}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {readingsTotalPages > 1 && (
            <div className="flex items-center justify-between text-xs text-slate-600">
              <span>
                Trang {readingsPage} / {readingsTotalPages}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={readingsPage <= 1 || loadingReadings}
                  onClick={() => setReadingsPage((p) => Math.max(1, p - 1))}
                >
                  Trước
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={readingsPage >= readingsTotalPages || loadingReadings}
                  onClick={() => setReadingsPage((p) => Math.min(readingsTotalPages, p + 1))}
                >
                  Sau
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* SUB-TAB 2: UTILITY BILLS */}
      {subTab === 'bills' && (
        <div className="space-y-4">
          {billsError && (
            <div className="bg-rose-50 border border-rose-200 text-rose-800 text-xs rounded-xl p-3 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{billsError}</span>
            </div>
          )}

          {!loadingBills && bills.length === 0 ? (
            <EmptyState
              icon={<Receipt className="w-8 h-8 text-slate-400" />}
              title="Chưa có hóa đơn thu hộ tiện ích"
              description="Các khoản thu hộ điện, nước và gói cước Internet của hộ sẽ hiển thị tại đây."
            />
          ) : (
            <div className="overflow-x-auto border border-slate-200 rounded-xl">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Tháng</th>
                    <th className="py-3 px-4">Nhà cung cấp & Dịch vụ</th>
                    <th className="py-3 px-4">Thông tin sử dụng</th>
                    <th className="py-3 px-4 text-right">Tổng tiền</th>
                    <th className="py-3 px-4 text-right">Đã nộp</th>
                    <th className="py-3 px-4 text-right">Còn nợ</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    <th className="py-3 px-4 text-right">Chi tiết</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {bills.map((b) => {
                    const st = BILL_STATUS_META[b.status] || {
                      label: b.status,
                      variant: 'neutral' as BadgeVariant,
                    };
                    const remaining = Math.max(0, b.amount - b.paid_amount);
                    return (
                      <tr key={b.id} className="hover:bg-slate-50">
                        <td className="py-3 px-4 font-mono font-semibold text-slate-800">
                          <p>{b.billing_month.slice(0, 7)}</p>
                          {b.due_date && (
                            <p className="text-[10px] text-slate-400">Hạn: {b.due_date}</p>
                          )}
                        </td>
                        <td className="py-3 px-4">
                          <p className="font-semibold text-slate-900">
                            {b.provider_name || `Nhà cung cấp #${b.provider_id}`}
                          </p>
                          <p className="text-[11px] text-slate-500">
                            {b.fee_name || `Khoản thu #${b.fee_type_id}`}
                          </p>
                        </td>
                        <td className="py-3 px-4 text-slate-700">
                          {b.package_name ? (
                            <Badge variant="info" size="sm">
                              Gói: {b.package_name}
                            </Badge>
                          ) : b.consumption !== null && b.consumption !== undefined ? (
                            <span className="font-mono">Sản lượng: {b.consumption}</span>
                          ) : (
                            <span className="text-slate-400">Cố định tháng</span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-semibold text-slate-900">
                          {formatVND(b.amount)}
                        </td>
                        <td className="py-3 px-4 text-right font-mono text-emerald-700">
                          {formatVND(b.paid_amount)}
                        </td>
                        <td className="py-3 px-4 text-right font-mono font-bold text-rose-700">
                          {formatVND(remaining)}
                        </td>
                        <td className="py-3 px-4 text-center">
                          <Badge variant={st.variant} dot size="sm">
                            {st.label}
                          </Badge>
                        </td>
                        <td className="py-3 px-4 text-right">
                          {b.tier_breakdown && b.tier_breakdown.length > 0 ? (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() =>
                                setTierModal({
                                  title: `Chi tiết bậc thang — ${b.fee_name || 'Hóa đơn thu hộ'}`,
                                  subtitle: `${b.provider_name || ''} • Tháng ${b.billing_month.slice(0, 7)}`,
                                  totalAmount: b.amount,
                                  tiers: b.tier_breakdown || [],
                                })
                              }
                            >
                              <Eye className="w-3.5 h-3.5 mr-1" />
                              Bậc thang
                            </Button>
                          ) : (
                            <span className="text-slate-400">---</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {billsTotalPages > 1 && (
            <div className="flex items-center justify-between text-xs text-slate-600">
              <span>
                Trang {billsPage} / {billsTotalPages}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={billsPage <= 1 || loadingBills}
                  onClick={() => setBillsPage((p) => Math.max(1, p - 1))}
                >
                  Trước
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={billsPage >= billsTotalPages || loadingBills}
                  onClick={() => setBillsPage((p) => Math.min(billsTotalPages, p + 1))}
                >
                  Sau
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* SUB-TAB 3: UTILITY PAYMENTS */}
      {subTab === 'payments' && (
        <div className="space-y-4">
          {paymentsError && (
            <div className="bg-rose-50 border border-rose-200 text-rose-800 text-xs rounded-xl p-3 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{paymentsError}</span>
            </div>
          )}

          {!loadingPayments && payments.length === 0 ? (
            <EmptyState
              icon={<Wallet className="w-8 h-8 text-slate-400" />}
              title="Chưa có biên lai thu hộ tiện ích"
              description="Biên lai nộp tiền điện, nước, Internet thu hộ của hộ sẽ hiển thị tại đây."
            />
          ) : (
            <div className="overflow-x-auto border border-slate-200 rounded-xl">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Số biên lai</th>
                    <th className="py-3 px-4">Nhà cung cấp / Tháng</th>
                    <th className="py-3 px-4">Ngày nộp</th>
                    <th className="py-3 px-4">Hình thức</th>
                    <th className="py-3 px-4 text-right">Số tiền</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    <th className="py-3 px-4 text-right">Biên lai PDF</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {payments.map((up) => (
                    <tr key={up.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono font-bold text-amber-700">
                        {up.receipt_no}
                      </td>
                      <td className="py-3 px-4">
                        <p className="font-semibold text-slate-900">
                          {up.provider_name || `Nhà cung cấp #${up.provider_id}`}
                        </p>
                        <p className="text-[11px] font-mono text-slate-500">
                          {up.billing_month ? `Kỳ ${up.billing_month.slice(0, 7)}` : '---'}
                        </p>
                      </td>
                      <td className="py-3 px-4 font-mono text-slate-600 whitespace-nowrap">
                        {formatDateTimeVN(up.paid_at)}
                      </td>
                      <td className="py-3 px-4 text-slate-700">
                        <p>{up.method === 'CASH' ? 'Tiền mặt' : 'Chuyển khoản'}</p>
                        {up.reference_no && (
                          <p className="text-[11px] font-mono text-slate-400">{up.reference_no}</p>
                        )}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                        {formatVND(up.amount)}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <div className="flex flex-col items-center gap-1">
                          <Badge
                            variant={up.status === 'VALID' ? 'success' : 'danger'}
                            dot
                            size="sm"
                          >
                            {up.status === 'VALID' ? 'Hợp lệ' : 'Đã hủy'}
                          </Badge>
                          {up.status === 'VALID' && (
                            <span className="text-[10px] text-slate-500">
                              Đã in: {up.print_count} lần{up.print_count > 1 ? ' (Bản sao)' : ''}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-3 px-4 text-right">
                        <Button
                          variant="primary"
                          size="sm"
                          disabled={up.status === 'CANCELLED'}
                          isLoading={downloadingId === up.id}
                          onClick={() => handleDownloadUtilityReceipt(up)}
                          title={
                            up.status === 'CANCELLED'
                              ? 'Biên lai đã hủy, không thể tải PDF'
                              : 'Tải biên lai thu hộ PDF'
                          }
                        >
                          <FileDown className="w-3.5 h-3.5 mr-1" />
                          Tải PDF
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {paymentsTotalPages > 1 && (
            <div className="flex items-center justify-between text-xs text-slate-600">
              <span>
                Trang {paymentsPage} / {paymentsTotalPages}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={paymentsPage <= 1 || loadingPayments}
                  onClick={() => setPaymentsPage((p) => Math.max(1, p - 1))}
                >
                  Trước
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={paymentsPage >= paymentsTotalPages || loadingPayments}
                  onClick={() => setPaymentsPage((p) => Math.min(paymentsTotalPages, p + 1))}
                >
                  Sau
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Modal: Tier Breakdown */}
      {tierModal && (
        <Modal
          isOpen={true}
          onClose={() => setTierModal(null)}
          title={tierModal.title}
          description={tierModal.subtitle}
        >
          <div className="space-y-4 text-xs">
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
                  {tierModal.tiers.map((t) => (
                    <tr key={t.tier_order}>
                      <td className="py-2 px-3 font-mono font-semibold text-slate-700">
                        Bậc {t.tier_order}
                      </td>
                      <td className="py-2 px-3 font-mono text-slate-600">
                        {t.from_qty} – {t.to_qty ?? 'trở lên'}
                      </td>
                      <td className="py-2 px-3 text-right font-mono text-slate-800">
                        {t.quantity}
                      </td>
                      <td className="py-2 px-3 text-right font-mono text-slate-700">
                        {formatVND(t.unit_price)}
                      </td>
                      <td className="py-2 px-3 text-right font-mono font-bold text-slate-900">
                        {formatVND(t.amount)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between p-3 bg-slate-50 border border-slate-200 rounded-xl font-bold text-slate-900">
              <span>Tổng thành tiền:</span>
              <span className="font-mono text-blue-700 text-sm">
                {formatVND(tierModal.totalAmount)}
              </span>
            </div>

            <div className="flex justify-end">
              <Button variant="primary" size="sm" onClick={() => setTierModal(null)}>
                Đóng
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
