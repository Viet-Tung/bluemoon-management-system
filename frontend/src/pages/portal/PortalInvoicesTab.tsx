import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Eye,
  FileDown,
  Receipt,
  RefreshCw,
  Wallet,
  PiggyBank,
} from 'lucide-react';
import { ApiClient } from '../../api';
import { Invoice, InvoiceDetail, InvoiceStatus } from '../../types';
import { useToast } from '../../context/useToast';
import { Button } from '../../components/common/Button';
import { Badge, BadgeVariant } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { EmptyState } from '../../components/common/EmptyState';
import {
  computeInvoiceCurrentDue,
  computeInvoiceCurrentRemaining,
  formatVND,
  triggerBlobDownload,
} from '../../utils/format';

const PAGE_SIZE = 20;

const INVOICE_STATUS_META: Record<InvoiceStatus, { label: string; variant: BadgeVariant }> = {
  UNPAID: { label: 'Chưa nộp', variant: 'neutral' },
  PARTIAL: { label: 'Nộp một phần', variant: 'warning' },
  OVERDUE: { label: 'Quá hạn', variant: 'danger' },
  PAID: { label: 'Đã nộp đủ', variant: 'success' },
};

export const PortalInvoicesTab: React.FC = () => {
  const { success, error: toastError } = useToast();

  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalDebt, setTotalDebt] = useState(0);
  const [creditBalance, setCreditBalance] = useState(0);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [detailInvoice, setDetailInvoice] = useState<InvoiceDetail | null>(null);
  const [loadingDetailId, setLoadingDetailId] = useState<number | null>(null);
  const [downloadingId, setDownloadingId] = useState<number | null>(null);

  const loadInvoices = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await ApiClient.getPortalInvoices({ page, page_size: PAGE_SIZE });
      setInvoices(res.items || []);
      setTotal(res.total || 0);
      setTotalDebt(res.total_debt ?? 0);
      setCreditBalance(res.credit_balance ?? 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải danh sách giấy báo nộp phí.';
      setErrorMsg(msg);
      toastError(msg);
    } finally {
      setLoading(false);
    }
  }, [page, toastError]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) {
        void loadInvoices();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [loadInvoices]);

  const handleOpenDetail = async (inv: Invoice) => {
    setLoadingDetailId(inv.id);
    try {
      const detail = await ApiClient.getPortalInvoiceDetail(inv.id);
      setDetailInvoice(detail);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải chi tiết giấy báo nộp phí.');
    } finally {
      setLoadingDetailId(null);
    }
  };

  const handleDownloadPdf = async (inv: Invoice) => {
    setDownloadingId(inv.id);
    try {
      const { blob, filename } = await ApiClient.downloadPortalInvoiceNotice(inv.id);
      triggerBlobDownload(blob, filename || `giay-bao-phi-${inv.id}.pdf`, true);
      success(`Đã tải giấy báo nộp phí #${inv.id}.`);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải PDF giấy báo nộp phí.');
    } finally {
      setDownloadingId(null);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="p-5 space-y-5">
      {/* Summary KPI Cards + Refresh */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div
          className={`p-5 rounded-2xl border shadow-xs flex items-center justify-between ${
            totalDebt > 0
              ? 'bg-rose-50/70 border-rose-200'
              : 'bg-emerald-50/70 border-emerald-200'
          }`}
        >
          <div>
            <p
              className={`text-xs font-semibold ${
                totalDebt > 0 ? 'text-rose-700' : 'text-emerald-700'
              }`}
            >
              Tổng công nợ phí quản lý hiện tại
            </p>
            <p
              className={`text-2xl font-bold font-mono mt-1 ${
                totalDebt > 0 ? 'text-rose-700' : 'text-emerald-700'
              }`}
            >
              {loading ? '...' : formatVND(totalDebt)}
            </p>
            <p className="text-[11px] text-slate-600 mt-1">
              {totalDebt > 0
                ? 'Vui lòng thanh toán trước hạn để tránh phát sinh quá hạn.'
                : 'Hộ gia đình đã hoàn thành đầy đủ nghĩa vụ phí bắt buộc.'}
            </p>
          </div>
          <div
            className={`w-11 h-11 rounded-2xl flex items-center justify-center ${
              totalDebt > 0 ? 'bg-rose-100 text-rose-600' : 'bg-emerald-100 text-emerald-600'
            }`}
          >
            <Wallet className="w-5 h-5" />
          </div>
        </div>

        <div className="p-5 rounded-2xl border border-blue-200 bg-blue-50/60 shadow-xs flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-blue-700">Số dư có hiện tại</p>
            <p className="text-2xl font-bold font-mono text-blue-800 mt-1">
              {loading ? '...' : formatVND(creditBalance)}
            </p>
            <p className="text-[11px] text-slate-600 mt-1">
              Số tiền nộp trước sẽ được tự động khấu trừ vào các kỳ thu tiếp theo.
            </p>
          </div>
          <div className="w-11 h-11 rounded-2xl bg-blue-100 text-blue-600 flex items-center justify-center">
            <PiggyBank className="w-5 h-5" />
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-500">
          Hiển thị danh sách giấy báo nộp phí các kỳ của hộ gia đình (tổng {total} giấy báo).
        </p>
        <Button variant="outline" size="sm" onClick={loadInvoices} disabled={loading}>
          <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${loading ? 'animate-spin' : ''}`} />
          Làm mới
        </Button>
      </div>

      {errorMsg && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 text-xs rounded-xl p-3.5 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span>{errorMsg}</span>
          </div>
          <Button variant="outline" size="sm" onClick={loadInvoices}>
            Thử lại
          </Button>
        </div>
      )}

      {!loading && invoices.length === 0 ? (
        <EmptyState
          icon={<Receipt className="w-8 h-8 text-slate-400" />}
          title="Chưa có giấy báo nộp phí"
          description="Khi Ban Quản Trị phát hành kỳ thu mới, giấy báo nộp phí của hộ sẽ xuất hiện tại đây."
        />
      ) : (
        <div className="overflow-x-auto border border-slate-200 rounded-xl">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Giấy báo / Căn hộ</th>
                <th className="py-3 px-4">Hạn nộp</th>
                <th className="py-3 px-4 text-right">Tổng phải nộp</th>
                <th className="py-3 px-4 text-right">Đã nộp kỳ này</th>
                <th className="py-3 px-4 text-right">Còn thiếu kỳ này</th>
                <th className="py-3 px-4 text-center">Trạng thái</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {invoices.map((inv) => {
                const st = INVOICE_STATUS_META[inv.status] || {
                  label: inv.status,
                  variant: 'neutral' as BadgeVariant,
                };
                const currentDue = computeInvoiceCurrentDue(inv);
                const remaining = computeInvoiceCurrentRemaining(inv);
                return (
                  <tr
                    key={inv.id}
                    className={
                      inv.status === 'OVERDUE'
                        ? 'bg-rose-50/40 hover:bg-rose-50/70'
                        : 'hover:bg-slate-50'
                    }
                  >
                    <td className="py-3 px-4">
                      <p className="font-mono font-bold text-slate-900">Giấy báo #{inv.id}</p>
                      <p className="text-[11px] text-slate-500">
                        {inv.apartment_code ? `Căn hộ ${inv.apartment_code}` : inv.household_code} •{' '}
                        {inv.apartment_area} m²
                      </p>
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-700">
                      <p>{inv.due_date || '---'}</p>
                      {inv.days_overdue > 0 && inv.status !== 'PAID' && (
                        <p className="text-[11px] font-semibold text-rose-600">
                          Quá hạn {inv.days_overdue} ngày
                        </p>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-semibold text-slate-900">
                      <p>{formatVND(inv.total_due)}</p>
                      {inv.previous_debt > 0 && (
                        <p className="text-[10px] font-normal text-slate-500">
                          Kỳ này: {formatVND(currentDue)}
                        </p>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right font-mono text-emerald-700">
                      {formatVND(inv.paid_amount)}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-rose-700">
                      {formatVND(remaining)}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <Badge variant={st.variant} dot size="sm">
                        {st.label}
                      </Badge>
                    </td>
                    <td className="py-3 px-4 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <Button
                          variant="outline"
                          size="sm"
                          isLoading={loadingDetailId === inv.id}
                          onClick={() => handleOpenDetail(inv)}
                        >
                          <Eye className="w-3.5 h-3.5 mr-1" />
                          Chi tiết
                        </Button>
                        <Button
                          variant="primary"
                          size="sm"
                          isLoading={downloadingId === inv.id}
                          onClick={() => handleDownloadPdf(inv)}
                        >
                          <FileDown className="w-3.5 h-3.5 mr-1" />
                          PDF
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-between pt-2 text-xs text-slate-600">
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
              Trước
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= totalPages || loading}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Sau
            </Button>
          </div>
        </div>
      )}

      {/* Modal: Invoice Detail with Calculation Breakdown */}
      {detailInvoice && (
        <Modal
          isOpen={true}
          onClose={() => setDetailInvoice(null)}
          size="xl"
          title={`Chi tiết giấy báo nộp phí #${detailInvoice.id}`}
          description={`Hộ ${detailInvoice.household_code}${
            detailInvoice.apartment_code ? ` • Căn hộ ${detailInvoice.apartment_code}` : ''
          } • Diện tích ${detailInvoice.apartment_area} m²`}
        >
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3.5 bg-slate-50 rounded-xl border border-slate-200">
              <div>
                <span className="text-slate-400 block text-[11px]">Mã hộ gia đình</span>
                <span className="font-mono font-bold text-slate-900">
                  {detailInvoice.household_code}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Căn hộ</span>
                <span className="font-semibold text-slate-900">
                  {detailInvoice.apartment_code || '---'}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Diện tích sàn</span>
                <span className="font-mono font-semibold text-slate-900">
                  {detailInvoice.apartment_area} m²
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Hạn thanh toán</span>
                <span className="font-mono font-semibold text-slate-900">
                  {detailInvoice.due_date || '---'}
                </span>
              </div>
            </div>

            <div className="border border-slate-200 rounded-xl overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold text-[11px] uppercase">
                  <tr>
                    <th className="py-2.5 px-3">Khoản thu & Công thức tính</th>
                    <th className="py-2.5 px-3 text-right">SL</th>
                    <th className="py-2.5 px-3 text-right">Đơn giá</th>
                    <th className="py-2.5 px-3 text-right">Thành tiền</th>
                    <th className="py-2.5 px-3 text-right">Miễn giảm</th>
                    <th className="py-2.5 px-3 text-right">Khấu trừ dư</th>
                    <th className="py-2.5 px-3 text-right">Còn phải thu</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {detailInvoice.items.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-4 text-center text-slate-400">
                        Không có dòng chi tiết khoản thu.
                      </td>
                    </tr>
                  ) : (
                    detailInvoice.items.map((item) => {
                      const itemOutstanding = Math.max(
                        0,
                        item.net_amount - item.credit_applied - item.paid_amount
                      );
                      return (
                        <tr key={item.id}>
                          <td className="py-2.5 px-3">
                            <p className="font-semibold text-slate-900">{item.fee_name}</p>
                            {item.description && (
                              <p className="text-[11px] text-slate-500">{item.description}</p>
                            )}
                            {item.exemption_reason && (
                              <p className="text-[11px] text-emerald-700">
                                Miễn giảm: {item.exemption_reason}
                              </p>
                            )}
                          </td>
                          <td className="py-2.5 px-3 text-right font-mono text-slate-700">
                            {item.quantity}
                          </td>
                          <td className="py-2.5 px-3 text-right font-mono text-slate-700">
                            {formatVND(item.unit_price)}
                          </td>
                          <td className="py-2.5 px-3 text-right font-mono text-slate-700">
                            {formatVND(item.gross_amount)}
                          </td>
                          <td className="py-2.5 px-3 text-right font-mono text-emerald-700">
                            {item.discount_amount > 0
                              ? `-${formatVND(item.discount_amount)}`
                              : '0 đ'}
                          </td>
                          <td className="py-2.5 px-3 text-right font-mono text-blue-700">
                            {item.credit_applied > 0
                              ? `-${formatVND(item.credit_applied)}`
                              : '0 đ'}
                          </td>
                          <td className="py-2.5 px-3 text-right font-mono font-bold text-slate-900">
                            {formatVND(itemOutstanding)}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            <div className="flex justify-end">
              <div className="w-full sm:w-80 space-y-1.5 p-4 bg-slate-50 border border-slate-200 rounded-xl">
                <div className="flex justify-between text-slate-600">
                  <span>Tổng phí phát sinh:</span>
                  <span className="font-mono font-semibold">
                    {formatVND(detailInvoice.fee_amount)}
                  </span>
                </div>
                <div className="flex justify-between text-emerald-700">
                  <span>Tổng miễn giảm:</span>
                  <span className="font-mono font-semibold">
                    -{formatVND(detailInvoice.discount_amount)}
                  </span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Nợ kỳ trước chuyển sang:</span>
                  <span className="font-mono">{formatVND(detailInvoice.previous_debt)}</span>
                </div>
                <div className="flex justify-between text-blue-700">
                  <span>Số dư có áp dụng:</span>
                  <span className="font-mono">-{formatVND(detailInvoice.credit_applied)}</span>
                </div>
                <div className="flex justify-between text-sm font-extrabold text-slate-900 pt-2 border-t border-slate-200">
                  <span>Tổng cộng phải nộp:</span>
                  <span className="font-mono text-blue-700">
                    {formatVND(detailInvoice.total_due)}
                  </span>
                </div>
                <div className="flex justify-between text-emerald-700 font-semibold">
                  <span>Đã thanh toán (kỳ này):</span>
                  <span className="font-mono">{formatVND(detailInvoice.paid_amount)}</span>
                </div>
                <div className="flex justify-between text-rose-700 font-bold">
                  <span>Còn phải nộp (kỳ này):</span>
                  <span className="font-mono">
                    {formatVND(computeInvoiceCurrentRemaining(detailInvoice))}
                  </span>
                </div>
                {detailInvoice.previous_debt > 0 && (
                  <p className="text-[10px] text-slate-500 pt-1">
                    Lưu ý: Tiền trả nợ kỳ trước được gạch trực tiếp trên giấy báo các kỳ cũ.
                  </p>
                )}
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <Button variant="outline" size="sm" onClick={() => setDetailInvoice(null)}>
                Đóng
              </Button>
              <Button
                variant="primary"
                size="sm"
                isLoading={downloadingId === detailInvoice.id}
                onClick={() => handleDownloadPdf(detailInvoice)}
              >
                <FileDown className="w-3.5 h-3.5 mr-1.5" />
                Tải giấy báo PDF
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
