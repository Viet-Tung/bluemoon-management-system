import React, { useMemo, useState } from 'react';
import {
  Zap,
  Banknote,
  CreditCard,
  CheckCircle2,
  FileDown,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  CashierHousehold,
  PaymentMethod,
  UtilityBill,
  UtilityPayment,
} from '../../types';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { useToast } from '../../context/useToast';
import {
  formatVND,
  generateIdempotencyKey,
  triggerBlobDownload,
} from '../../utils/format';

interface UtilityPaymentPanelProps {
  household: CashierHousehold;
  isAccountant: boolean;
  onPaymentRecorded: () => Promise<void> | void;
}

export const UtilityPaymentPanel: React.FC<UtilityPaymentPanelProps> = ({
  household,
  isAccountant,
  onPaymentRecorded,
}) => {
  const { success, error: toastError } = useToast();

  // Group unpaid utility bills by provider_id (BE requires all bills in one payment share same provider_id)
  const providerGroups = useMemo(() => {
    const map = new Map<
      number,
      { providerId: number; providerName: string; bills: UtilityBill[]; total: number }
    >();
    (household.unpaid_utility_bills || []).forEach((b) => {
      if (b.outstanding <= 0) return;
      const existing = map.get(b.provider_id);
      if (existing) {
        existing.bills.push(b);
        existing.total += b.outstanding;
      } else {
        map.set(b.provider_id, {
          providerId: b.provider_id,
          providerName: b.provider_name || `Nhà cung cấp #${b.provider_id}`,
          bills: [b],
          total: b.outstanding,
        });
      }
    });
    return Array.from(map.values());
  }, [household.unpaid_utility_bills]);

  const [selectedProviderId, setSelectedProviderId] = useState<number | null>(null);
  const activeGroup = useMemo(() => {
    if (providerGroups.length === 0) return null;
    if (selectedProviderId) {
      const found = providerGroups.find((g) => g.providerId === selectedProviderId);
      if (found) return found;
    }
    return providerGroups[0];
  }, [providerGroups, selectedProviderId]);

  const [allocMap, setAllocMap] = useState<Record<number, string>>({});
  const [method, setMethod] = useState<PaymentMethod>(() =>
    isAccountant ? 'BANK_TRANSFER' : 'CASH'
  );
  const [referenceNo, setReferenceNo] = useState('');
  const [note, setNote] = useState('');
  const [idempotencyKey, setIdempotencyKey] = useState(() => generateIdempotencyKey());
  const [submitting, setSubmitting] = useState(false);
  const [createdPayment, setCreatedPayment] = useState<UtilityPayment | null>(null);
  const [downloadingId, setDownloadingId] = useState<number | null>(null);

  const effectiveMethod: PaymentMethod = isAccountant ? 'BANK_TRANSFER' : method;
  const isNoteRequired = isAccountant || effectiveMethod === 'BANK_TRANSFER';

  const activeBills = useMemo(() => activeGroup?.bills || [], [activeGroup]);

  // If user has not customized allocations for this group, allow quick "Chọn tất cả" or toggling
  const selectedAllocations = useMemo(() => {
    const out: { utility_bill_id: number; amount: number }[] = [];
    activeBills.forEach((b) => {
      const raw = allocMap[b.id];
      if (raw !== undefined) {
        const val = Number(raw);
        if (Number.isInteger(val) && val > 0) {
          out.push({ utility_bill_id: b.id, amount: val });
        }
      }
    });
    return out;
  }, [activeBills, allocMap]);

  const totalSelectedAmount = useMemo(
    () => selectedAllocations.reduce((s, a) => s + a.amount, 0),
    [selectedAllocations]
  );

  const toggleBill = (bill: UtilityBill) => {
    setAllocMap((prev) => {
      const next = { ...prev };
      if (next[bill.id] !== undefined) {
        delete next[bill.id];
      } else {
        next[bill.id] = String(bill.outstanding);
      }
      return next;
    });
    setIdempotencyKey(generateIdempotencyKey());
  };

  const selectAllBillsInGroup = () => {
    const next: Record<number, string> = {};
    activeBills.forEach((b) => {
      next[b.id] = String(b.outstanding);
    });
    setAllocMap(next);
    setIdempotencyKey(generateIdempotencyKey());
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeGroup) return;

    const checkedIds = activeBills.filter((b) => allocMap[b.id] !== undefined);
    if (checkedIds.length === 0) {
      toastError('Vui lòng chọn ít nhất một hóa đơn thu hộ tiện ích để thanh toán.');
      return;
    }

    const allocations: { utility_bill_id: number; amount: number }[] = [];
    for (const bill of checkedIds) {
      const val = Number(allocMap[bill.id]);
      if (!Number.isInteger(val) || val < 1) {
        toastError(`Số tiền thu cho hóa đơn #${bill.id} phải là số nguyên dương.`);
        return;
      }
      if (val > bill.outstanding) {
        toastError(
          `Số tiền thu cho hóa đơn #${bill.id} vượt quá số còn nợ (${formatVND(bill.outstanding)}).`
        );
        return;
      }
      allocations.push({ utility_bill_id: bill.id, amount: val });
    }

    const totalAmt = allocations.reduce((s, a) => s + a.amount, 0);
    if (effectiveMethod === 'BANK_TRANSFER' && !referenceNo.trim()) {
      toastError('Vui lòng nhập mã giao dịch ngân hàng khi thu hộ bằng chuyển khoản.');
      return;
    }
    if (isNoteRequired && !note.trim()) {
      toastError('Bắt buộc nhập ghi chú khi thu hộ chuyển khoản hoặc do Kế toán ghi nhận.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await ApiClient.createUtilityPayment(
        {
          household_id: household.household_id,
          provider_id: activeGroup.providerId,
          amount: totalAmt,
          method: effectiveMethod,
          reference_no: referenceNo.trim() || undefined,
          note: note.trim() || undefined,
          allocations,
        },
        idempotencyKey
      );
      success(`Đã phát hành biên lai thu hộ ${res.receipt_no} thành công!`);
      setCreatedPayment(res);
      setAllocMap({});
      setReferenceNo('');
      setNote('');
      setIdempotencyKey(generateIdempotencyKey());
      await onPaymentRecorded();
    } catch (err: any) {
      if (err?.code === 'IDEMPOTENCY_KEY_REUSED') {
        setIdempotencyKey(generateIdempotencyKey());
        toastError(
          err.message ||
            'Mã chống trùng giao dịch thu hộ đã được sử dụng với nội dung khác. Hệ thống đã tạo mã mới — vui lòng kiểm tra và xác nhận lại.'
        );
      } else {
        toastError(err.message || 'Không thể ghi nhận thanh toán thu hộ tiện ích.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleDownloadPdf = async (p: UtilityPayment) => {
    setDownloadingId(p.id);
    try {
      const { blob, filename, printCount } = await ApiClient.downloadUtilityPaymentReceipt(p.id);
      triggerBlobDownload(blob, filename || `bien-lai-thu-ho-${p.receipt_no}.pdf`, true);
      if (printCount !== undefined) {
        setCreatedPayment((curr) => (curr && curr.id === p.id ? { ...curr, print_count: printCount } : curr));
      }
      success(`Đã tải biên lai thu hộ ${p.receipt_no}.`);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải biên lai PDF thu hộ.');
    } finally {
      setDownloadingId(null);
    }
  };

  if (providerGroups.length === 0) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-4 text-xs flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-slate-600">
          <Zap className="w-4 h-4 text-amber-500" />
          <span className="font-semibold text-slate-800">Thu hộ Tiện ích (Điện / Nước / Internet):</span>
          <span>Hộ hiện không còn hóa đơn thu hộ nào chưa thanh toán.</span>
        </div>
        <Badge variant="success" size="sm">
          Đã tất toán thu hộ
        </Badge>
      </div>
    );
  }

  return (
    <>
      <form
        onSubmit={handleSubmit}
        className="bg-white rounded-2xl border border-amber-200 shadow-xs p-5 space-y-4 text-xs"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-amber-100">
          <div className="flex items-center gap-2">
            <div className="p-1.5 rounded-lg bg-amber-50 text-amber-600">
              <Zap className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-bold text-slate-900">
                Thu hộ Tiện ích — Biên lai TH... (Tách biệt phí quản lý)
              </h3>
              <p className="text-[11px] text-slate-500">
                Thu đúng theo từng nhà cung cấp và hóa đơn tiện ích; không cộng vào số dư có phí quản lý.
              </p>
            </div>
          </div>
          <div className="px-3 py-1.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-right">
            <span className="text-[10px] block text-amber-700">Tổng nợ thu hộ</span>
            <span className="font-mono font-bold text-sm">
              {formatVND(household.total_utility_debt)}
            </span>
          </div>
        </div>

        {/* Provider Selector Tabs */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-1.5">
            {providerGroups.map((g) => (
              <button
                key={g.providerId}
                type="button"
                onClick={() => {
                  setSelectedProviderId(g.providerId);
                  setAllocMap({});
                  setIdempotencyKey(generateIdempotencyKey());
                }}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                  activeGroup?.providerId === g.providerId
                    ? 'bg-amber-600 text-white border-amber-600'
                    : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                }`}
              >
                {g.providerName} ({formatVND(g.total)})
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={selectAllBillsInGroup}
            className="text-[11px] font-semibold text-blue-600 hover:text-blue-800 px-2 py-1 rounded hover:bg-blue-50"
          >
            Chọn tất cả hóa đơn NCC này
          </button>
        </div>

        {/* Utility Bills Table */}
        <div className="border border-slate-200 rounded-xl overflow-hidden">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[10px]">
              <tr>
                <th className="py-2 px-3 w-8">Chọn</th>
                <th className="py-2 px-3">Tháng</th>
                <th className="py-2 px-3">Dịch vụ / Gói</th>
                <th className="py-2 px-3 text-right">Còn nợ</th>
                <th className="py-2 px-3 text-right w-36">Số tiền thu (VNĐ)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {activeBills.map((bill) => {
                const checked = allocMap[bill.id] !== undefined;
                return (
                  <tr key={bill.id} className="hover:bg-slate-50">
                    <td className="py-2 px-3">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleBill(bill)}
                        className="rounded border-slate-300 text-amber-600 focus:ring-amber-500"
                      />
                    </td>
                    <td className="py-2 px-3 font-mono text-slate-600">
                      {bill.billing_month.slice(0, 7)}
                    </td>
                    <td className="py-2 px-3 font-medium text-slate-900">
                      {bill.fee_name || bill.package_name || bill.service_type}
                      {bill.consumption !== null && bill.consumption !== undefined && (
                        <span className="ml-1 text-[11px] font-mono text-indigo-600">
                          ({bill.consumption})
                        </span>
                      )}
                    </td>
                    <td className="py-2 px-3 text-right font-mono font-bold text-amber-800">
                      {formatVND(bill.outstanding)}
                    </td>
                    <td className="py-2 px-3 text-right">
                      {checked && (
                        <input
                          type="number"
                          min="1"
                          max={bill.outstanding}
                          step="1"
                          value={allocMap[bill.id]}
                          onChange={(e) => {
                            setAllocMap((prev) => ({ ...prev, [bill.id]: e.target.value }));
                            setIdempotencyKey(generateIdempotencyKey());
                          }}
                          className="w-28 text-right font-mono bg-white border border-slate-300 rounded-lg px-2 py-1 text-xs"
                        />
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Method & Note (D-03) */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Hình thức thu hộ <span className="text-rose-500">*</span>
            </label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                disabled={isAccountant}
                onClick={() => {
                  setMethod('CASH');
                  setIdempotencyKey(generateIdempotencyKey());
                }}
                title={
                  isAccountant
                    ? 'Kế toán chỉ được nhập giao dịch chuyển khoản'
                    : 'Thu tiền mặt tại quầy'
                }
                className={`p-2 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition disabled:opacity-40 disabled:cursor-not-allowed ${
                  effectiveMethod === 'CASH'
                    ? 'bg-amber-50 border-amber-500 text-amber-800'
                    : 'bg-white border-slate-300 text-slate-700 hover:bg-slate-50'
                }`}
              >
                <Banknote className="w-3.5 h-3.5" />
                <span>Tiền mặt</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setMethod('BANK_TRANSFER');
                  setIdempotencyKey(generateIdempotencyKey());
                }}
                className={`p-2 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
                  effectiveMethod === 'BANK_TRANSFER'
                    ? 'bg-amber-50 border-amber-500 text-amber-800'
                    : 'bg-white border-slate-300 text-slate-700 hover:bg-slate-50'
                }`}
              >
                <CreditCard className="w-3.5 h-3.5" />
                <span>Chuyển khoản</span>
              </button>
            </div>
            {isAccountant && (
              <p className="text-[11px] text-amber-700 mt-1">
                Kế toán chỉ ghi nhận kênh chuyển khoản ngân hàng kèm ghi chú.
              </p>
            )}
          </div>

          {effectiveMethod === 'BANK_TRANSFER' && (
            <Input
              label="Mã giao dịch ngân hàng"
              placeholder="VD: FT26330987654"
              maxLength={100}
              value={referenceNo}
              onChange={(e) => {
                setReferenceNo(e.target.value);
                setIdempotencyKey(generateIdempotencyKey());
              }}
              required
            />
          )}
        </div>

        <Input
          label={
            isNoteRequired
              ? 'Ghi chú thu hộ (Bắt buộc với chuyển khoản / Kế toán)'
              : 'Ghi chú thu hộ (Tùy chọn)'
          }
          placeholder="Nội dung chuyển khoản hoặc ghi chú thu hộ..."
          maxLength={1000}
          value={note}
          onChange={(e) => {
            setNote(e.target.value);
            setIdempotencyKey(generateIdempotencyKey());
          }}
          required={isNoteRequired}
        />

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
          <div>
            <span className="text-[11px] text-slate-500 block">Tổng tiền thu hộ (khớp 100% hóa đơn chọn)</span>
            <span className="font-mono font-extrabold text-sm text-amber-800">
              {formatVND(totalSelectedAmount)}
            </span>
          </div>
          <Button
            type="submit"
            variant="primary"
            isLoading={submitting}
            disabled={submitting || totalSelectedAmount <= 0}
            icon={<CheckCircle2 className="w-4 h-4" />}
          >
            Xác nhận thu hộ & Xuất biên lai TH
          </Button>
        </div>
      </form>

      {/* Created Utility Payment Success Modal */}
      {createdPayment && (
        <Modal
          isOpen={true}
          onClose={() => setCreatedPayment(null)}
          title={`Thu hộ thành công — ${createdPayment.receipt_no}`}
          description="Biên lai thu hộ tiện ích (TH...) đã được ghi nhận tách biệt với phí quản lý."
        >
          <div className="space-y-4 text-xs">
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-2xl space-y-2">
              <div className="flex justify-between">
                <span className="text-emerald-700">Số biên lai thu hộ:</span>
                <span className="font-mono font-bold text-emerald-900">
                  {createdPayment.receipt_no}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-emerald-700">Nhà cung cấp:</span>
                <span className="font-semibold text-emerald-900">
                  {createdPayment.provider_name || `NCC #${createdPayment.provider_id}`}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-emerald-700">Số tiền thu hộ:</span>
                <span className="font-mono font-bold text-emerald-900">
                  {formatVND(createdPayment.amount)}
                </span>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setCreatedPayment(null)}>
                Đóng
              </Button>
              <Button
                variant="primary"
                isLoading={downloadingId === createdPayment.id}
                onClick={() => handleDownloadPdf(createdPayment)}
                icon={<FileDown className="w-4 h-4" />}
              >
                Tải biên lai PDF (TH)
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </>
  );
};
