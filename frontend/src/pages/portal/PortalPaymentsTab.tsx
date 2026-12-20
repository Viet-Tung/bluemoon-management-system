import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Eye, FileDown, RefreshCw, Wallet } from 'lucide-react';
import { ApiClient } from '../../api';
import { Payment } from '../../types';
import { useToast } from '../../context/useToast';
import { Button } from '../../components/common/Button';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { EmptyState } from '../../components/common/EmptyState';
import { formatDateTimeVN, formatVND, triggerBlobDownload } from '../../utils/format';

const PAGE_SIZE = 20;

export const PortalPaymentsTab: React.FC = () => {
  const { success, error: toastError } = useToast();

  const [payments, setPayments] = useState<Payment[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<number | null>(null);
  const [detailPayment, setDetailPayment] = useState<Payment | null>(null);

  const loadPayments = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await ApiClient.getPortalPayments({ page, page_size: PAGE_SIZE });
      setPayments(res.items || []);
      setTotal(res.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải lịch sử nộp tiền của hộ.';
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
        void loadPayments();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [loadPayments]);

  const handleDownloadReceipt = async (p: Payment) => {
    if (p.status === 'CANCELLED') return;
    setDownloadingId(p.id);
    try {
      const { blob, filename, printCount } = await ApiClient.downloadPortalPaymentReceipt(p.id);
      triggerBlobDownload(blob, filename || `bien-lai-${p.receipt_no}.pdf`, true);
      if (printCount !== undefined) {
        setPayments((prev) =>
          prev.map((item) => (item.id === p.id ? { ...item, print_count: printCount } : item))
        );
        setDetailPayment((curr) =>
          curr && curr.id === p.id ? { ...curr, print_count: printCount } : curr
        );
      } else {
        loadPayments();
      }
      success(`Đã tải biên lai ${p.receipt_no}.`);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải biên lai PDF.');
    } finally {
      setDownloadingId(null);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="p-5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <p className="text-xs text-slate-500">
          Lịch sử các giao dịch thu phí quản lý & dịch vụ bắt buộc của hộ gia đình (tổng {total}{' '}
          biên lai). Biên lai tải từ lần thứ 2 trở đi được đóng dấu Bản sao.
        </p>
        <Button variant="outline" size="sm" onClick={loadPayments} disabled={loading}>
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
          <Button variant="outline" size="sm" onClick={loadPayments}>
            Thử lại
          </Button>
        </div>
      )}

      {!loading && payments.length === 0 ? (
        <EmptyState
          icon={<Wallet className="w-8 h-8 text-slate-400" />}
          title="Chưa có lịch sử nộp tiền"
          description="Các biên lai thanh toán phí quản lý của hộ gia đình sẽ hiển thị tại đây."
        />
      ) : (
        <div className="overflow-x-auto border border-slate-200 rounded-xl">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Số biên lai</th>
                <th className="py-3 px-4">Ngày nộp</th>
                <th className="py-3 px-4 text-right">Số tiền</th>
                <th className="py-3 px-4">Hình thức</th>
                <th className="py-3 px-4">Người thu</th>
                <th className="py-3 px-4 text-center">Trạng thái</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {payments.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50">
                  <td className="py-3 px-4 font-mono font-bold text-blue-700">
                    {p.receipt_no}
                  </td>
                  <td className="py-3 px-4 font-mono text-slate-600 whitespace-nowrap">
                    {formatDateTimeVN(p.paid_at)}
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                    {formatVND(p.amount)}
                  </td>
                  <td className="py-3 px-4 text-slate-700">
                    <p>{p.method === 'CASH' ? 'Tiền mặt' : 'Chuyển khoản'}</p>
                    {p.reference_no && (
                      <p className="text-[11px] font-mono text-slate-400">{p.reference_no}</p>
                    )}
                  </td>
                  <td className="py-3 px-4 text-slate-700">
                    {p.collector_name || `Cán bộ #${p.collected_by}`}
                  </td>
                  <td className="py-3 px-4 text-center">
                    <div className="flex flex-col items-center gap-1">
                      <Badge variant={p.status === 'VALID' ? 'success' : 'danger'} dot size="sm">
                        {p.status === 'VALID' ? 'Hợp lệ' : 'Đã hủy'}
                      </Badge>
                      {p.status === 'VALID' && (
                        <span className="text-[10px] text-slate-500">
                          Đã in: {p.print_count} lần{p.print_count > 1 ? ' (Bản sao)' : ''}
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="py-3 px-4 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1.5">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setDetailPayment(p)}
                      >
                        <Eye className="w-3.5 h-3.5 mr-1" />
                        Chi tiết
                      </Button>
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={p.status === 'CANCELLED'}
                        isLoading={downloadingId === p.id}
                        onClick={() => handleDownloadReceipt(p)}
                        title={
                          p.status === 'CANCELLED'
                            ? 'Biên lai đã hủy, không thể tải PDF'
                            : 'Tải biên lai PDF'
                        }
                      >
                        <FileDown className="w-3.5 h-3.5 mr-1" />
                        Tải PDF
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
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

      {/* Modal: Payment Allocation Details */}
      {detailPayment && (
        <Modal
          isOpen={true}
          onClose={() => setDetailPayment(null)}
          title={`Chi tiết biên lai ${detailPayment.receipt_no}`}
          description={`Ngày nộp: ${formatDateTimeVN(detailPayment.paid_at)}`}
        >
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 p-3.5 bg-slate-50 border border-slate-200 rounded-xl">
              <div>
                <span className="text-slate-400 block text-[11px]">Số tiền nộp</span>
                <span className="font-mono font-bold text-blue-700 text-sm">
                  {formatVND(detailPayment.amount)}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Đã gạch nợ / Chuyển dư có</span>
                <span className="font-mono font-semibold text-slate-900">
                  {formatVND(detailPayment.allocated_amount)}
                  {detailPayment.credit_amount > 0
                    ? ` (+${formatVND(detailPayment.credit_amount)} dư có)`
                    : ''}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Hình thức</span>
                <span className="font-semibold text-slate-900">
                  {detailPayment.method === 'CASH' ? 'Tiền mặt' : 'Chuyển khoản ngân hàng'}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Người thu</span>
                <span className="font-medium text-slate-800">
                  {detailPayment.collector_name || `Cán bộ #${detailPayment.collected_by}`}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Số lần in</span>
                <span className="font-medium text-slate-800">
                  {detailPayment.print_count} lần
                  {detailPayment.print_count > 1 ? ' (Bản sao)' : detailPayment.print_count === 1 ? ' (Bản gốc)' : ''}
                </span>
              </div>
            </div>

            {detailPayment.note && (
              <div className="p-3 bg-blue-50/60 border border-blue-100 rounded-xl text-blue-900">
                <span className="font-bold">Ghi chú:</span> {detailPayment.note}
              </div>
            )}

            {detailPayment.status === 'CANCELLED' && detailPayment.cancel_reason && (
              <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-rose-900">
                <span className="font-bold">Lý do hủy:</span> {detailPayment.cancel_reason}
              </div>
            )}

            {detailPayment.allocations && detailPayment.allocations.length > 0 && (
              <div className="border border-slate-200 rounded-xl overflow-hidden">
                <div className="bg-slate-50 px-3 py-2 border-b border-slate-200 font-bold text-slate-700 text-[11px] uppercase">
                  Phân bổ gạch nợ chi tiết ({detailPayment.allocations.length} khoản)
                </div>
                <div className="divide-y divide-slate-100">
                  {detailPayment.allocations.map((alloc, idx) => (
                    <div
                      key={`${alloc.invoice_item_id}-${idx}`}
                      className="px-3 py-2.5 flex items-center justify-between gap-2"
                    >
                      <span className="font-semibold text-slate-800">
                        Khoản phí #{alloc.invoice_item_id}
                      </span>
                      <span className="font-mono font-bold text-emerald-700">
                        {formatVND(alloc.amount)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <Button variant="outline" size="sm" onClick={() => setDetailPayment(null)}>
                Đóng
              </Button>
              {detailPayment.status === 'VALID' && (
                <Button
                  variant="primary"
                  size="sm"
                  isLoading={downloadingId === detailPayment.id}
                  onClick={() => handleDownloadReceipt(detailPayment)}
                >
                  <FileDown className="w-3.5 h-3.5 mr-1.5" />
                  Tải biên lai PDF
                </Button>
              )}
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
