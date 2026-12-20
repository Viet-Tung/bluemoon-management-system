import React, { useEffect, useState, useCallback, useMemo, useRef } from 'react';
import {
  Wallet,
  Search,
  Receipt,
  CreditCard,
  Banknote,
  FileDown,
  XCircle,
  Eye,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  Coins,
  Building2,
  Ban,
  FileSpreadsheet,
  Zap,
} from 'lucide-react';
import { useLocation, useSearchParams } from 'react-router-dom';
import { ApiClient } from '../../api';
import {
  BillingPeriod,
  CashierHousehold,
  DebtReport,
  FeeType,
  Household,
  HouseholdCredit,
  Payment,
  PaymentAllocation,
  PaymentMethod,
  UtilityPayment,
} from '../../types';
import { UtilityPaymentPanel } from './UtilityPaymentPanel';
import { useAuth } from '../../context/useAuth';
import { useToast } from '../../context/useToast';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { EmptyState } from '../../components/common/EmptyState';
import {
  formatDateTimeVN,
  formatVND,
  generateIdempotencyKey,
  triggerBlobDownload,
} from '../../utils/format';
import {
  HouseholdLookupOption,
  lookupHouseholdsByKeyword,
} from '../../utils/householdLookup';

const PAGE_SIZE = 20;

type ActiveTab = 'counter' | 'receipts' | 'debts';

const CREDIT_ENTRY_LABELS: Record<string, string> = {
  OVERPAYMENT: 'Nộp thừa chuyển dư có',
  APPLIED: 'Khấu trừ vào hóa đơn',
  REVERSAL: 'Hoàn hủy biên lai',
  ADJUSTMENT: 'Điều chỉnh số dư',
};

export const CashierPage: React.FC = () => {
  const { hasRole } = useAuth();
  const { success, error: toastError } = useToast();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const omniboxSyncId =
    (location.state as { omniboxSyncId?: number } | null)?.omniboxSyncId ?? '';

  const isBqt = hasRole('BQT');
  const isAccountant = hasRole('ACCOUNTANT');
  const isTreasurer = hasRole('TREASURER');

  const canCollectCashier = isTreasurer || isAccountant;
  const canViewReceipts = isTreasurer || isAccountant;
  const canCancelPayments = isAccountant;
  const canViewDebts = isBqt || isAccountant;
  const canLoadAllHouseholds = isBqt || isAccountant;

  const [activeTab, setActiveTab] = useState<ActiveTab>(() =>
    canCollectCashier ? 'counter' : 'debts'
  );

  // Reference data (for BQT / ACCOUNTANT only; TREASURER uses cashierSearch)
  const [households, setHouseholds] = useState<Household[]>([]);
  const [billingPeriods, setBillingPeriods] = useState<BillingPeriod[]>([]);
  const [feeTypes, setFeeTypes] = useState<FeeType[]>([]);

  const householdMap = useMemo(() => {
    const m = new Map<number, Household>();
    households.forEach((h) => m.set(h.id, h));
    return m;
  }, [households]);

  // ==========================================
  // TAB 1: COUNTER (US-18, US-19)
  // ==========================================
  const [searchTerm, setSearchTerm] = useState(() => searchParams.get('q') || '');
  const [debouncedSearch, setDebouncedSearch] = useState(() => (searchParams.get('q') || '').trim());
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchResults, setSearchResults] = useState<CashierHousehold[]>([]);
  const [selectedHousehold, setSelectedHousehold] = useState<CashierHousehold | null>(null);

  const [allocationMode, setAllocationMode] = useState<'auto' | 'manual'>('auto');
  const [selectedAllocMap, setSelectedAllocMap] = useState<Record<number, string>>({});
  const [payAmount, setPayAmount] = useState<string>('');
  const [payMethod, setPayMethod] = useState<PaymentMethod>(() =>
    isAccountant ? 'BANK_TRANSFER' : 'CASH'
  );
  const [referenceNo, setReferenceNo] = useState('');
  const [payNote, setPayNote] = useState('');
  const [idempotencyKey, setIdempotencyKey] = useState(() => generateIdempotencyKey());
  const [submittingPayment, setSubmittingPayment] = useState(false);
  const [lastCreatedPayment, setLastCreatedPayment] = useState<Payment | null>(null);
  const [overpaymentPrompt, setOverpaymentPrompt] = useState<{ message: string } | null>(null);

  // ==========================================
  // TAB 2: RECEIPTS & CANCEL (US-19, US-20, US-22, US-39)
  // ==========================================
  const [receiptSubTab, setReceiptSubTab] = useState<'mandatory' | 'utility'>('mandatory');
  const [payments, setPayments] = useState<Payment[]>([]);
  const [paymentsTotal, setPaymentsTotal] = useState(0);
  const [paymentsPage, setPaymentsPage] = useState(1);
  const [payStatusFilter, setPayStatusFilter] = useState<string>('ALL');
  const [payHhFilter, setPayHhFilter] = useState<string>('');
  const [payHhSearchQuery, setPayHhSearchQuery] = useState('');
  const [payHhSearchResults, setPayHhSearchResults] = useState<HouseholdLookupOption[]>([]);
  const [searchingPayHh, setSearchingPayHh] = useState(false);
  const [payHhSearchError, setPayHhSearchError] = useState<string | null>(null);
  const [payHhSearched, setPayHhSearched] = useState(false);
  const [paySelectedHhLabel, setPaySelectedHhLabel] = useState('');
  const [payFromFilter, setPayFromFilter] = useState('');
  const [payToFilter, setPayToFilter] = useState('');
  const [loadingPayments, setLoadingPayments] = useState(false);
  const [paymentsError, setPaymentsError] = useState<string | null>(null);

  const [paymentDetail, setPaymentDetail] = useState<Payment | null>(null);
  const [downloadingReceiptId, setDownloadingReceiptId] = useState<number | null>(null);

  const [cancelTarget, setCancelTarget] = useState<Payment | null>(null);
  const [cancelReason, setCancelReason] = useState('');
  const [submittingCancel, setSubmittingCancel] = useState(false);

  // Utility Receipts sub-tab (TH...)
  const [utilityPayments, setUtilityPayments] = useState<UtilityPayment[]>([]);
  const [upTotal, setUpTotal] = useState(0);
  const [upPage, setUpPage] = useState(1);
  const [upMonthFilter, setUpMonthFilter] = useState('');
  const [upStatusFilter, setUpStatusFilter] = useState('ALL');
  const [loadingUp, setLoadingUp] = useState(false);
  const [upError, setUpError] = useState<string | null>(null);
  const [downloadingUpId, setDownloadingUpId] = useState<number | null>(null);
  const [cancelUpTarget, setCancelUpTarget] = useState<UtilityPayment | null>(null);
  const [cancelUpReason, setCancelUpReason] = useState('');
  const [submittingCancelUp, setSubmittingCancelUp] = useState(false);

  // Household Credit Ledger Modal
  const [creditModalData, setCreditModalData] = useState<{
    label: string;
    credit: HouseholdCredit;
  } | null>(null);
  const [loadingCredit, setLoadingCredit] = useState(false);

  // ==========================================
  // TAB 3: DEBT MONITORING (US-21)
  // ==========================================
  const [debtPeriodId, setDebtPeriodId] = useState<string>('');
  const [debtFeeTypeId, setDebtFeeTypeId] = useState<string>('');
  const [debtStatusFilter, setDebtStatusFilter] = useState<string>('ALL');
  const [debtOverdueOnly, setDebtOverdueOnly] = useState(false);
  const [debtSearchKw, setDebtSearchKw] = useState('');
  const [debtReport, setDebtReport] = useState<DebtReport | null>(null);
  const [loadingDebts, setLoadingDebts] = useState(false);
  const [debtsError, setDebtsError] = useState<string | null>(null);
  const [exportingDebt, setExportingDebt] = useState<'xlsx' | 'pdf' | null>(null);

  const urlQueryParam = searchParams.get('q');
  const urlHidParam = searchParams.get('hid');
  const parsedUrlHid =
    urlHidParam && !Number.isNaN(Number(urlHidParam)) ? Number(urlHidParam) : null;
  const navSyncKey =
    urlQueryParam !== null
      ? `${location.key}|${omniboxSyncId}|${urlQueryParam}|${urlHidParam || ''}`
      : null;

  const [lastSyncedNavKey, setLastSyncedNavKey] = useState<string | null>(navSyncKey);
  const [preferredHid, setPreferredHid] = useState<number | null>(parsedUrlHid);
  const [searchTriggerSeq, setSearchTriggerSeq] = useState(0);
  const [debtSyncError, setDebtSyncError] = useState<string | null>(null);
  const [reloadingDebt, setReloadingDebt] = useState(false);

  const selectedHouseholdRef = useRef<CashierHousehold | null>(null);
  const preferredHidRef = useRef<number | null>(parsedUrlHid);
  const searchSeqRef = useRef(0);
  const payHhSearchSeqRef = useRef(0);

  if (navSyncKey !== null && navSyncKey !== lastSyncedNavKey && urlQueryParam !== null) {
    setLastSyncedNavKey(navSyncKey);
    if (canCollectCashier) {
      setActiveTab('counter');
    }
    setSearchTerm(urlQueryParam);
    setDebouncedSearch(urlQueryParam.trim());
    setSelectedHousehold(null);
    setDebtSyncError(null);
    setPreferredHid(parsedUrlHid);
    setSearchTriggerSeq((s) => s + 1);
  }

  useEffect(() => {
    selectedHouseholdRef.current = selectedHousehold;
  }, [selectedHousehold]);

  useEffect(() => {
    preferredHidRef.current = preferredHid;
  }, [preferredHid]);

  // Load reference lookups for BQT / ACCOUNTANT
  useEffect(() => {
    if (!canLoadAllHouseholds) return;
    let cancelled = false;
    Promise.all([
      ApiClient.fetchAllPages((p, ps) => ApiClient.getHouseholds({ page: p, page_size: ps })).catch(
        () => []
      ),
      ApiClient.fetchAllPages((p, ps) =>
        ApiClient.getBillingPeriods({ page: p, page_size: ps })
      ).catch(() => []),
      ApiClient.fetchAllPages((p, ps) =>
        ApiClient.getFeeTypes({ page: p, page_size: ps })
      ).catch(() => []),
    ]).then(([hhItems, bpItems, ftItems]) => {
      if (!cancelled) {
        setHouseholds(hhItems);
        setBillingPeriods(bpItems);
        setFeeTypes(ftItems);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [canLoadAllHouseholds]);

  // Debounce search query for US-18
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchTerm.trim());
    }, 250);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  const resetIdempotency = () => {
    setIdempotencyKey(generateIdempotencyKey());
  };

  const selectHouseholdForPayment = useCallback((hh: CashierHousehold) => {
    setSelectedHousehold(hh);
    setDebtSyncError(null);
    setAllocationMode('auto');
    setSelectedAllocMap({});
    setPayAmount(hh.total_debt > 0 ? String(hh.total_debt) : '');
    setReferenceNo('');
    setPayNote('');
    setIdempotencyKey(generateIdempotencyKey());
  }, []);

  const runCashierSearch = useCallback(
    async (kw: string) => {
      if (!canCollectCashier || !kw) {
        searchSeqRef.current += 1;
        setSearchResults([]);
        setSearchError(null);
        setSearching(false);
        return;
      }
      const seq = ++searchSeqRef.current;
      setSearching(true);
      setSearchError(null);
      try {
        const res = await ApiClient.cashierSearch(kw);
        if (seq !== searchSeqRef.current) return;
        const list = res || [];
        setSearchResults(list);
        const targetHid = preferredHidRef.current;
        if (targetHid) {
          const matched = list.find((h) => h.household_id === targetHid);
          if (matched) {
            selectHouseholdForPayment(matched);
            preferredHidRef.current = null;
            setPreferredHid(null);
            return;
          }
        }
        if (selectedHouseholdRef.current) {
          const currSelected = selectedHouseholdRef.current;
          const refreshedSelected = list.find(
            (h) => h.household_id === currSelected.household_id
          );
          if (refreshedSelected) {
            const serverChanged =
              refreshedSelected.total_debt !== currSelected.total_debt ||
              refreshedSelected.credit_balance !== currSelected.credit_balance ||
              refreshedSelected.unpaid_items.length !== currSelected.unpaid_items.length;
            setSelectedHousehold(refreshedSelected);
            setDebtSyncError(null);
            if (serverChanged) {
              setSelectedAllocMap({});
              setPayAmount(
                refreshedSelected.total_debt > 0 ? String(refreshedSelected.total_debt) : ''
              );
              if (refreshedSelected.unpaid_items.length === 0) {
                setAllocationMode('auto');
              }
            }
            return;
          }
        }
        if (list.length === 1 && !selectedHouseholdRef.current) {
          selectHouseholdForPayment(list[0]);
        }
      } catch (err: any) {
        if (seq !== searchSeqRef.current) return;
        setSearchError(err.message || 'Không thể tra cứu hộ gia đình tại quầy.');
        setSearchResults([]);
      } finally {
        if (seq === searchSeqRef.current) {
          setSearching(false);
        }
      }
    },
    [canCollectCashier, selectHouseholdForPayment]
  );

  useEffect(() => {
    if (activeTab === 'counter' && debouncedSearch) {
      void searchTriggerSeq;
      let cancelled = false;
      Promise.resolve().then(() => {
        if (!cancelled) void runCashierSearch(debouncedSearch);
      });
      return () => {
        cancelled = true;
      };
    } else if (!debouncedSearch) {
      searchSeqRef.current += 1;
      let cancelled = false;
      Promise.resolve().then(() => {
        if (!cancelled) {
          setSearchResults([]);
          setSearchError(null);
          setSearching(false);
        }
      });
      return () => {
        cancelled = true;
      };
    }
  }, [activeTab, debouncedSearch, searchTriggerSeq, runCashierSearch]);

  const toggleManualItem = (itemId: number, defaultAmount: number) => {
    setSelectedAllocMap((prev) => {
      const next = { ...prev };
      if (next[itemId] !== undefined) {
        delete next[itemId];
      } else {
        next[itemId] = String(defaultAmount);
      }
      return next;
    });
    resetIdempotency();
  };

  const manualAllocList: PaymentAllocation[] = useMemo(() => {
    if (allocationMode !== 'manual') return [];
    const out: PaymentAllocation[] = [];
    for (const [idStr, valStr] of Object.entries(selectedAllocMap)) {
      const amt = Number(valStr);
      if (Number.isInteger(amt) && amt > 0) {
        out.push({ invoice_item_id: Number(idStr), amount: amt });
      }
    }
    return out;
  }, [allocationMode, selectedAllocMap]);

  const manualAllocTotal = useMemo(
    () => manualAllocList.reduce((sum, a) => sum + a.amount, 0),
    [manualAllocList]
  );

  const parsedPayAmount = Number(payAmount);
  const isPayAmountValid =
    payAmount.trim() !== '' && Number.isInteger(parsedPayAmount) && parsedPayAmount >= 1;

  const estimatedAllocated = useMemo(() => {
    if (!selectedHousehold || !isPayAmountValid) return 0;
    if (allocationMode === 'manual') {
      return Math.min(parsedPayAmount, manualAllocTotal);
    }
    return Math.min(parsedPayAmount, selectedHousehold.total_debt);
  }, [selectedHousehold, isPayAmountValid, parsedPayAmount, allocationMode, manualAllocTotal]);

  const estimatedCredit = useMemo(() => {
    if (!isPayAmountValid) return 0;
    return Math.max(0, parsedPayAmount - estimatedAllocated);
  }, [isPayAmountValid, parsedPayAmount, estimatedAllocated]);

  const effectivePayMethod: PaymentMethod = isAccountant ? 'BANK_TRANSFER' : payMethod;
  const isPayNoteRequired = isAccountant || effectivePayMethod === 'BANK_TRANSFER';

  const submitPaymentRequest = async (confirmOverpayment: boolean) => {
    if (!selectedHousehold) return;
    setSubmittingPayment(true);
    try {
      const created = await ApiClient.createPayment(
        {
          household_id: selectedHousehold.household_id,
          amount: parsedPayAmount,
          method: effectivePayMethod,
          reference_no:
            effectivePayMethod === 'BANK_TRANSFER'
              ? referenceNo.trim()
              : referenceNo.trim() || undefined,
          note: payNote.trim() || undefined,
          allocations:
            allocationMode === 'manual' && selectedHousehold.unpaid_items.length > 0
              ? manualAllocList
              : undefined,
          confirm_overpayment: confirmOverpayment || undefined,
        },
        idempotencyKey
      );
      setOverpaymentPrompt(null);
      success(`Đã lập biên lai ${created.receipt_no} thành công!`);
      setLastCreatedPayment(created);
      setIdempotencyKey(generateIdempotencyKey());
      setPayNote('');
      setReferenceNo('');
      setSelectedAllocMap({});

      // Refresh cashier search results for updated debt & credit
      const fallbackQuery =
        debouncedSearch ||
        selectedHousehold.apartment_code ||
        selectedHousehold.household_code ||
        selectedHousehold.head_name ||
        '';
      let searchOk = false;
      let refreshed: CashierHousehold[] = [];
      if (fallbackQuery) {
        try {
          refreshed = (await ApiClient.cashierSearch(fallbackQuery)) || [];
          searchOk = true;
        } catch {
          refreshed = [];
          searchOk = false;
        }
      }
      if (debouncedSearch && searchOk) {
        setSearchResults(refreshed);
      }

      const updatedHh = refreshed.find((h) => h.household_id === selectedHousehold.household_id);
      if (updatedHh) {
        setSelectedHousehold(updatedHh);
        setDebtSyncError(null);
        setPayAmount(updatedHh.total_debt > 0 ? String(updatedHh.total_debt) : '');
        if (updatedHh.unpaid_items.length === 0) {
          setAllocationMode('auto');
        }
      } else {
        // Nếu cần, thử lấy chi tiết biên lai từ GET /payments/{id} để có đủ allocations (US-19)
        const effectivePayment =
          created.allocated_amount > 0 && (!created.allocations || created.allocations.length === 0)
            ? (await ApiClient.getPayment(created.id).catch(() => null)) || created
            : created;

        const creditResp = await ApiClient.getHouseholdCredit(selectedHousehold.household_id).catch(
          () => null
        );
        const authoritativeCredit =
          creditResp !== null
            ? creditResp.credit_balance
            : selectedHousehold.credit_balance + (effectivePayment.credit_amount || 0);

        const allocs = effectivePayment.allocations || [];
        const allocMap = new Map<number, number>();
        allocs.forEach((a) => {
          allocMap.set(a.invoice_item_id, (allocMap.get(a.invoice_item_id) || 0) + a.amount);
        });

        const itemIds = new Set(selectedHousehold.unpaid_items.map((it) => it.invoice_item_id));
        const allAllocIdsKnown =
          allocMap.size > 0 && Array.from(allocMap.keys()).every((id) => itemIds.has(id));

        let appliedSum = 0;
        const reducedItems = allAllocIdsKnown
          ? selectedHousehold.unpaid_items
              .map((it) => {
                const rawPaid = allocMap.get(it.invoice_item_id) || 0;
                const deducted = Math.min(it.outstanding, rawPaid);
                appliedSum += deducted;
                const rem = Math.max(0, it.outstanding - deducted);
                return {
                  ...it,
                  paid_amount: it.paid_amount + deducted,
                  outstanding: rem,
                };
              })
              .filter((it) => it.outstanding > 0)
          : [];

        const hasExactItemBreakdown =
          effectivePayment.allocated_amount === 0 ||
          (allAllocIdsKnown && appliedSum === effectivePayment.allocated_amount) ||
          (searchOk && effectivePayment.allocated_amount >= selectedHousehold.total_debt);

        if (hasExactItemBreakdown) {
          const nextUnpaid =
            effectivePayment.allocated_amount === 0
              ? selectedHousehold.unpaid_items
              : allAllocIdsKnown && appliedSum === effectivePayment.allocated_amount
                ? reducedItems
                : [];
          const nextDebt = nextUnpaid.reduce((sum, it) => sum + it.outstanding, 0);
          setSelectedHousehold((prev) =>
            prev
              ? {
                  ...prev,
                  total_debt: nextDebt,
                  credit_balance: authoritativeCredit,
                  unpaid_items: nextUnpaid,
                }
              : null
          );
          setDebtSyncError(null);
          setPayAmount(nextDebt > 0 ? String(nextDebt) : '');
          if (nextUnpaid.length === 0) {
            setAllocationMode('auto');
          }
        } else {
          // Không tự suy đoán thứ tự gạch nợ FIFO hoặc hiển thị số tổng/chi tiết mâu thuẫn nhau
          setSelectedHousehold((prev) =>
            prev
              ? {
                  ...prev,
                  credit_balance: authoritativeCredit,
                }
              : null
          );
          setDebtSyncError(
            `Đã lập biên lai ${created.receipt_no}, nhưng chưa đồng bộ được chi tiết từng khoản nợ mới (máy chủ không trả về danh sách phân bổ allocations đầy đủ hoặc tra cứu /cashier/search chưa cập nhật hộ sau thanh toán). Vui lòng bấm "Làm mới công nợ" trước khi thực hiện thu tiếp.`
          );
          setPayAmount('');
        }
      }
    } catch (err: any) {
      if (err?.code === 'OVERPAYMENT_CONFIRMATION_REQUIRED' && !confirmOverpayment) {
        const detailMsg = err?.details?.[0]?.message || err.message;
        setOverpaymentPrompt({
          message:
            detailMsg ||
            'Số tiền nộp vượt quá tổng công nợ hiện tại. Phần thừa sẽ được ghi nhận vào Số dư có của hộ gia đình.',
        });
      } else if (err?.code === 'IDEMPOTENCY_KEY_REUSED') {
        setOverpaymentPrompt(null);
        resetIdempotency();
        toastError(
          err.message ||
            'Mã chống trùng giao dịch đã được sử dụng với nội dung khác. Hệ thống đã tạo mã mới — vui lòng kiểm tra và xác nhận lại.'
        );
      } else {
        setOverpaymentPrompt(null);
        toastError(err.message);
      }
    } finally {
      setSubmittingPayment(false);
    }
  };

  const handleCreatePayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedHousehold) return;
    if (!isPayAmountValid) {
      toastError('Số tiền thu phải là số nguyên VNĐ lớn hơn 0.');
      return;
    }
    if (effectivePayMethod === 'BANK_TRANSFER' && !referenceNo.trim()) {
      toastError('Vui lòng nhập mã giao dịch ngân hàng khi thu bằng chuyển khoản.');
      return;
    }
    if (isPayNoteRequired && !payNote.trim()) {
      toastError(
        'Bắt buộc nhập ghi chú khi thu chuyển khoản hoặc do Kế toán ghi nhận.'
      );
      return;
    }

    if (allocationMode === 'manual' && selectedHousehold.unpaid_items.length > 0) {
      const keys = Object.keys(selectedAllocMap);
      if (keys.length === 0) {
        toastError('Vui lòng chọn ít nhất một khoản phí để gạch nợ hoặc chuyển sang tự động.');
        return;
      }
      for (const idStr of keys) {
        const item = selectedHousehold.unpaid_items.find(
          (it) => it.invoice_item_id === Number(idStr)
        );
        const val = Number(selectedAllocMap[Number(idStr)]);
        if (!Number.isInteger(val) || val < 1) {
          toastError('Số tiền gạch nợ từng khoản phải là số nguyên dương.');
          return;
        }
        if (item && val > item.outstanding) {
          toastError(
            `Số tiền phân bổ cho "${item.fee_name}" vượt quá số còn nợ (${formatVND(
              item.outstanding
            )}).`
          );
          return;
        }
      }
      if (manualAllocTotal > parsedPayAmount) {
        toastError('Tổng tiền gạch nợ các khoản chọn không được lớn hơn tổng tiền khách nộp.');
        return;
      }
    }

    await submitPaymentRequest(false);
  };

  const handleRefreshSelectedHouseholdSilent = useCallback(async () => {
    const activeHh = selectedHouseholdRef.current;
    if (!activeHh || !canCollectCashier) return;
    const refreshKw =
      activeHh.apartment_code ||
      activeHh.household_code ||
      debouncedSearch ||
      activeHh.head_name ||
      '';
    if (!refreshKw) return;
    try {
      const refreshed = (await ApiClient.cashierSearch(refreshKw)) || [];
      if (debouncedSearch && refreshKw === debouncedSearch) {
        setSearchResults(refreshed);
      }
      const matched = refreshed.find((h) => h.household_id === activeHh.household_id);
      if (matched) {
        setSelectedHousehold(matched);
        setDebtSyncError(null);
        if (matched.unpaid_items.length === 0) {
          setAllocationMode('auto');
        }
      }
    } catch {
      // Non-blocking refresh
    }
  }, [canCollectCashier, debouncedSearch]);

  const handleRetryDebtSync = async () => {
    if (!selectedHousehold || reloadingDebt) return;
    const q =
      selectedHousehold.apartment_code ||
      selectedHousehold.household_code ||
      debouncedSearch ||
      selectedHousehold.head_name ||
      '';
    if (!q.trim()) {
      setDebtSyncError('Không có từ khóa tra cứu hộ để làm mới công nợ từ máy chủ.');
      return;
    }
    setReloadingDebt(true);
    try {
      const refreshed = (await ApiClient.cashierSearch(q.trim())) || [];
      if (debouncedSearch) {
        setSearchResults(refreshed);
      }
      const updatedHh = refreshed.find((h) => h.household_id === selectedHousehold.household_id);
      if (updatedHh) {
        setSelectedHousehold(updatedHh);
        setDebtSyncError(null);
        setPayAmount(updatedHh.total_debt > 0 ? String(updatedHh.total_debt) : '');
        if (updatedHh.unpaid_items.length === 0) {
          setAllocationMode('auto');
        }
      } else {
        setDebtSyncError(
          `Máy chủ không trả lại hộ ${selectedHousehold.household_code} trong /cashier/search. Nếu hộ đã tất toán hết nợ, hãy kiểm tra tại tab Lịch sử Biên lai hoặc tìm lại hộ khác.`
        );
      }
    } catch (err: any) {
      setDebtSyncError(err?.message || 'Không thể tải lại thông tin công nợ từ máy chủ.');
    } finally {
      setReloadingDebt(false);
    }
  };

  const handleSearchPayHh = async (kw: string) => {
    const q = kw.trim();
    if (!q) {
      payHhSearchSeqRef.current += 1;
      setPayHhSearchResults([]);
      setPayHhSearchError(null);
      setPayHhSearched(false);
      setSearchingPayHh(false);
      return;
    }
    const seq = ++payHhSearchSeqRef.current;
    setSearchingPayHh(true);
    setPayHhSearchError(null);
    setPayHhSearched(false);
    try {
      const res = await lookupHouseholdsByKeyword(q, canCollectCashier);
      if (seq !== payHhSearchSeqRef.current) return;
      setPayHhSearchResults(res.items);
      setPayHhSearchError(res.error);
      setPayHhSearched(true);
    } catch (err: any) {
      if (seq !== payHhSearchSeqRef.current) return;
      setPayHhSearchResults([]);
      setPayHhSearchError(err?.message || 'Không thể tra cứu hộ gia đình.');
      setPayHhSearched(true);
    } finally {
      if (seq === payHhSearchSeqRef.current) {
        setSearchingPayHh(false);
      }
    }
  };

  // ==========================================
  // RECEIPTS LOAD & ACTIONS
  // ==========================================
  const loadPayments = useCallback(async () => {
    if (!canViewReceipts) return;
    if (payFromFilter && payToFilter && payFromFilter > payToFilter) {
      setPaymentsError('Ngày bắt đầu lọc không được lớn hơn ngày kết thúc.');
      return;
    }
    setLoadingPayments(true);
    setPaymentsError(null);
    try {
      const params: any = { page: paymentsPage, page_size: PAGE_SIZE };
      if (payStatusFilter !== 'ALL') params.status = payStatusFilter;
      if (payHhFilter) params.household_id = Number(payHhFilter);
      if (payFromFilter) params.from = payFromFilter;
      if (payToFilter) params.to = payToFilter;

      const res = await ApiClient.getPayments(params);
      setPayments(res.items || []);
      setPaymentsTotal(res.total || 0);
    } catch (err: any) {
      setPaymentsError(err.message || 'Không thể tải danh sách biên lai.');
    } finally {
      setLoadingPayments(false);
    }
  }, [canViewReceipts, paymentsPage, payStatusFilter, payHhFilter, payFromFilter, payToFilter]);

  const loadUtilityPayments = useCallback(async () => {
    if (!canViewReceipts) return;
    setLoadingUp(true);
    setUpError(null);
    try {
      const res = await ApiClient.getUtilityPayments({
        page: upPage,
        page_size: PAGE_SIZE,
        billing_month: upMonthFilter ? `${upMonthFilter}-01` : undefined,
        status: upStatusFilter !== 'ALL' ? upStatusFilter : undefined,
      });
      setUtilityPayments(res.items || []);
      setUpTotal(res.total || 0);
    } catch (err: any) {
      setUpError(err.message || 'Không thể tải danh sách biên lai thu hộ tiện ích.');
    } finally {
      setLoadingUp(false);
    }
  }, [canViewReceipts, upPage, upMonthFilter, upStatusFilter]);

  useEffect(() => {
    if (activeTab !== 'receipts' || !canViewReceipts) return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (cancelled) return;
      if (receiptSubTab === 'mandatory') {
        void loadPayments();
      } else {
        void loadUtilityPayments();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, canViewReceipts, receiptSubTab, loadPayments, loadUtilityPayments]);

  const handleDownloadUtilityReceipt = async (up: UtilityPayment) => {
    if (up.status === 'CANCELLED') return;
    setDownloadingUpId(up.id);
    try {
      const { blob, filename, printCount } = await ApiClient.downloadUtilityPaymentReceipt(up.id);
      triggerBlobDownload(blob, filename || `bien-lai-thu-ho-${up.receipt_no}.pdf`, true);
      if (printCount !== undefined) {
        setUtilityPayments((prev) =>
          prev.map((item) => (item.id === up.id ? { ...item, print_count: printCount } : item))
        );
      } else {
        loadUtilityPayments();
      }
      success(`Đã tải biên lai thu hộ ${up.receipt_no}.`);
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
    const target = cancelUpTarget;
    setSubmittingCancelUp(true);
    try {
      await ApiClient.cancelUtilityPayment(target.id, cancelUpReason.trim());
      success(`Đã hủy biên lai thu hộ ${target.receipt_no}.`);
      setCancelUpTarget(null);
      setCancelUpReason('');
      loadUtilityPayments();
      const activeHh = selectedHouseholdRef.current;
      if (activeHh && activeHh.household_id === target.household_id) {
        await handleRefreshSelectedHouseholdSilent();
      }
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingCancelUp(false);
    }
  };

  const handleOpenPaymentDetail = async (id: number) => {
    try {
      const detail = await ApiClient.getPayment(id);
      setPaymentDetail(detail);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải chi tiết biên lai.');
    }
  };

  const handleDownloadReceipt = async (payment: Payment) => {
    if (payment.status === 'CANCELLED') return;
    setDownloadingReceiptId(payment.id);
    try {
      const { blob, filename, printCount } = await ApiClient.downloadPaymentReceipt(payment.id);
      triggerBlobDownload(blob, filename || `${payment.receipt_no}.pdf`, true);
      success(`Đã xuất biên lai ${payment.receipt_no}.`);
      if (printCount !== undefined) {
        setPayments((prev) =>
          prev.map((item) => (item.id === payment.id ? { ...item, print_count: printCount } : item))
        );
        setPaymentDetail((curr) =>
          curr && curr.id === payment.id ? { ...curr, print_count: printCount } : curr
        );
        setLastCreatedPayment((curr) =>
          curr && curr.id === payment.id ? { ...curr, print_count: printCount } : curr
        );
      } else {
        if (activeTab === 'receipts') loadPayments();
        if (paymentDetail?.id === payment.id) {
          ApiClient.getPayment(payment.id)
            .then(setPaymentDetail)
            .catch(() => {});
        }
        if (lastCreatedPayment?.id === payment.id) {
          ApiClient.getPayment(payment.id)
            .then(setLastCreatedPayment)
            .catch(() => {});
        }
      }
    } catch (err: any) {
      toastError(err.message || 'Không thể tải file biên lai PDF.');
    } finally {
      setDownloadingReceiptId(null);
    }
  };

  const handleCancelPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cancelTarget) return;
    if (!cancelReason.trim()) {
      toastError('Vui lòng nhập lý do hủy biên lai.');
      return;
    }
    const targetToCancel = cancelTarget;
    setSubmittingCancel(true);
    try {
      await ApiClient.cancelPayment(targetToCancel.id, cancelReason.trim());
      success(`Đã hủy biên lai ${targetToCancel.receipt_no} và hoàn trả công nợ hộ.`);
      setCancelTarget(null);
      setCancelReason('');
      loadPayments();

      const activeHh = selectedHouseholdRef.current;
      if (activeHh && activeHh.household_id === targetToCancel.household_id) {
        const refreshKw =
          activeHh.apartment_code ||
          activeHh.household_code ||
          debouncedSearch ||
          activeHh.head_name ||
          '';
        if (refreshKw) {
          try {
            const refreshed = (await ApiClient.cashierSearch(refreshKw)) || [];
            if (debouncedSearch && refreshKw === debouncedSearch) {
              setSearchResults(refreshed);
            }
            const matched = refreshed.find((h) => h.household_id === activeHh.household_id);
            if (matched) {
              setSelectedHousehold(matched);
              setDebtSyncError(null);
              setSelectedAllocMap({});
              if (matched.unpaid_items.length === 0) {
                setAllocationMode('auto');
              }
              setPayAmount(matched.total_debt > 0 ? String(matched.total_debt) : '');
            } else {
              setDebtSyncError(
                `Đã hủy biên lai ${targetToCancel.receipt_no}, nhưng chưa đồng bộ được công nợ mới của hộ. Vui lòng bấm "Làm mới công nợ".`
              );
            }
          } catch {
            setDebtSyncError(
              `Đã hủy biên lai ${targetToCancel.receipt_no}, nhưng chưa đồng bộ được công nợ mới của hộ. Vui lòng bấm "Làm mới công nợ".`
            );
          }
        }
      }
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingCancel(false);
    }
  };

  const handleViewHouseholdCredit = async (householdId: number, label: string) => {
    setLoadingCredit(true);
    try {
      const credit = await ApiClient.getHouseholdCredit(householdId);
      setCreditModalData({ label, credit });
    } catch (err: any) {
      toastError(err.message || 'Không thể tải sổ dư có của hộ.');
    } finally {
      setLoadingCredit(false);
    }
  };

  // ==========================================
  // DEBT REPORT LOAD (US-21)
  // ==========================================
  const loadDebts = useCallback(async () => {
    if (!canViewDebts) return;
    setLoadingDebts(true);
    setDebtsError(null);
    try {
      const res = await ApiClient.getDebtReport({
        billing_period_id: debtPeriodId ? Number(debtPeriodId) : undefined,
        fee_type_id: debtFeeTypeId ? Number(debtFeeTypeId) : undefined,
        status: debtStatusFilter !== 'ALL' ? debtStatusFilter : undefined,
        overdue_only: debtOverdueOnly || undefined,
      });
      setDebtReport(res);
    } catch (err: any) {
      setDebtsError(err.message || 'Không thể tải danh sách công nợ.');
    } finally {
      setLoadingDebts(false);
    }
  }, [canViewDebts, debtPeriodId, debtFeeTypeId, debtStatusFilter, debtOverdueOnly]);

  const handleExportDebtReport = async (format: 'xlsx' | 'pdf') => {
    setExportingDebt(format);
    try {
      const { blob, filename } = await ApiClient.downloadDebtReport({
        format,
        billing_period_id: debtPeriodId ? Number(debtPeriodId) : undefined,
        fee_type_id: debtFeeTypeId ? Number(debtFeeTypeId) : undefined,
        status: debtStatusFilter !== 'ALL' ? debtStatusFilter : undefined,
        overdue_only: debtOverdueOnly || undefined,
      });
      triggerBlobDownload(blob, filename || `bao-cao-cong-no.${format}`);
      success(
        format === 'pdf'
          ? 'Đã tải báo cáo công nợ PDF.'
          : 'Đã tải báo cáo công nợ Excel (.xlsx).'
      );
    } catch (err: any) {
      toastError(err.message || `Không thể xuất báo cáo công nợ ${format.toUpperCase()}.`);
    } finally {
      setExportingDebt(null);
    }
  };

  useEffect(() => {
    if (activeTab !== 'debts' || !canViewDebts) return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadDebts();
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, canViewDebts, loadDebts]);

  const filteredDebtRows = useMemo(() => {
    const rows = debtReport?.rows || [];
    const kw = debtSearchKw.trim().toLowerCase();
    if (!kw) return rows;
    return rows.filter(
      (r) =>
        r.household_code.toLowerCase().includes(kw) ||
        (r.apartment_code || '').toLowerCase().includes(kw) ||
        (r.head_name || '').toLowerCase().includes(kw) ||
        (r.head_phone || '').toLowerCase().includes(kw)
    );
  }, [debtReport, debtSearchKw]);

  const resolveHouseholdText = (p: Payment) => {
    if (p.household_code) {
      return `${p.household_code}${p.apartment_code ? ` (${p.apartment_code})` : ''}`;
    }
    const hh = householdMap.get(p.household_id);
    if (hh) {
      return `${hh.household_code}${hh.apartment_code ? ` (${hh.apartment_code})` : ''}`;
    }
    return `Hộ #${p.household_id}`;
  };

  const paymentsTotalPages = Math.max(1, Math.ceil(paymentsTotal / PAGE_SIZE));
  const upTotalPages = Math.max(1, Math.ceil(upTotal / PAGE_SIZE));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Wallet className="w-6 h-6 text-blue-600" />
            <span>
              {isBqt ? 'Theo dõi Công nợ & Nợ quá hạn' : 'Quầy thu ngân, Biên lai & Công nợ'}
            </span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {isBqt
              ? 'Giám sát danh sách hộ gia đình còn công nợ, lọc nợ quá hạn và xuất báo cáo Excel / PDF.'
              : 'Tra cứu công nợ hộ gia đình, thu phí bắt buộc (BL...) tách biệt thu hộ tiện ích (TH...), xuất biên lai điện tử và theo dõi nợ đọng.'}
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            if (activeTab === 'counter' && debouncedSearch) runCashierSearch(debouncedSearch);
            else if (activeTab === 'receipts') {
              if (receiptSubTab === 'mandatory') loadPayments();
              else loadUtilityPayments();
            } else if (activeTab === 'debts') loadDebts();
          }}
          isLoading={searching || loadingPayments || loadingUp || loadingDebts}
          icon={<RefreshCw className="w-3.5 h-3.5" />}
        >
          Làm mới
        </Button>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 bg-white p-2 rounded-2xl border border-slate-200 w-fit">
        {canCollectCashier && (
          <button
            onClick={() => setActiveTab('counter')}
            className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
              activeTab === 'counter'
                ? 'bg-blue-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Banknote className="w-3.5 h-3.5" />
            <span>Quầy thu ngân</span>
          </button>
        )}

        {canViewReceipts && (
          <button
            onClick={() => setActiveTab('receipts')}
            className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
              activeTab === 'receipts'
                ? 'bg-blue-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Receipt className="w-3.5 h-3.5" />
            <span>Lịch sử Biên lai</span>
          </button>
        )}

        {canViewDebts && (
          <button
            onClick={() => setActiveTab('debts')}
            className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
              activeTab === 'debts'
                ? 'bg-blue-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <AlertCircle className="w-3.5 h-3.5" />
            <span>Theo dõi Công nợ</span>
          </button>
        )}
      </div>

      {/* TAB 1: COUNTER SPLIT-SCREEN */}
      {activeTab === 'counter' && canCollectCashier && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Panel: Fast Household Search */}
          <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 shadow-xs p-4 space-y-4">
              <Input
                label="Tìm nhanh hộ gia đình cần thu"
                placeholder="Nhập mã căn hộ (VD: B1204) hoặc tên chủ hộ..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setPreferredHid(null);
                }}
                icon={<Search className="w-4 h-4" />}
              />

            {searchError && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs">
                {searchError}
              </div>
            )}

            <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
              {!debouncedSearch ? (
                <p className="text-xs text-slate-400 text-center py-8">
                  Nhập mã căn hộ hoặc tên chủ hộ để hiển thị ngay các khoản cần thu.
                </p>
              ) : searching ? (
                <p className="text-xs text-slate-400 text-center py-8">Đang tìm kiếm...</p>
              ) : searchResults.length === 0 ? (
                <p className="text-xs text-slate-400 text-center py-8">
                  Không tìm thấy hộ gia đình phù hợp với "{debouncedSearch}".
                </p>
              ) : (
                searchResults.map((hh) => {
                  const isSelected = selectedHousehold?.household_id === hh.household_id;
                  const isPendingSync = isSelected && Boolean(debtSyncError);
                  return (
                    <button
                      key={hh.household_id}
                      type="button"
                      onClick={() => {
                        if (!isPendingSync) {
                          selectHouseholdForPayment(hh);
                        }
                      }}
                      className={`w-full text-left p-3.5 rounded-xl border transition space-y-1.5 ${
                        isSelected
                          ? 'bg-blue-50/70 border-blue-500 ring-2 ring-blue-100'
                          : 'bg-white border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-bold text-xs text-blue-700">
                            {hh.apartment_code || hh.household_code}
                          </span>
                          <span className="text-[11px] font-mono text-slate-500">
                            ({hh.household_code})
                          </span>
                        </div>
                        {isPendingSync ? (
                          <Badge variant="warning" size="sm">
                            Chờ đồng bộ
                          </Badge>
                        ) : (
                          <Badge variant={hh.total_debt > 0 ? 'danger' : 'success'} size="sm">
                            {hh.total_debt > 0 ? `Nợ ${formatVND(hh.total_debt)}` : 'Không nợ'}
                          </Badge>
                        )}
                      </div>
                      <p className="text-xs font-semibold text-slate-900">
                        Chủ hộ: {hh.head_name || 'Chưa khai báo'}
                        {hh.head_phone ? ` • ${hh.head_phone}` : ''}
                      </p>
                      <div className="flex items-center justify-between text-[11px] text-slate-500">
                        <span>
                          {isPendingSync
                            ? 'Đang chờ đồng bộ công nợ mới'
                            : `${hh.unpaid_items.length} khoản chưa thanh toán`}
                        </span>
                        {(isPendingSync
                          ? selectedHousehold.credit_balance
                          : hh.credit_balance) > 0 && (
                          <span className="text-emerald-700 font-semibold">
                            Số dư có:{' '}
                            {formatVND(
                              isPendingSync
                                ? selectedHousehold.credit_balance
                                : hh.credit_balance
                            )}
                          </span>
                        )}
                      </div>
                      {hh.total_utility_debt > 0 && (
                        <div className="text-[11px] text-amber-700 font-semibold flex items-center gap-1 pt-0.5">
                          <Zap className="w-3 h-3" />
                          <span>Thu hộ tiện ích còn nợ: {formatVND(hh.total_utility_debt)}</span>
                        </div>
                      )}
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* Right Panel: Debt Breakdown & Payment Form */}
          <div className="lg:col-span-7 space-y-4">
            {!selectedHousehold ? (
              <EmptyState
                icon={<Building2 className="w-6 h-6" />}
                title="Chưa chọn hộ gia đình"
                description="Chọn một hộ gia đình ở danh sách bên trái để xem chi tiết công nợ và lập biên lai thu tiền."
              />
            ) : (
              <form
                onSubmit={handleCreatePayment}
                className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5 space-y-5 text-xs"
              >
                {/* Selected Household Header */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-base font-bold text-slate-900">
                        {selectedHousehold.apartment_code
                          ? `Căn hộ ${selectedHousehold.apartment_code}`
                          : selectedHousehold.household_code}
                      </span>
                      <span className="font-mono text-xs text-slate-500">
                        ({selectedHousehold.household_code})
                      </span>
                    </div>
                    <p className="text-slate-600 mt-0.5">
                      Chủ hộ: <span className="font-semibold">{selectedHousehold.head_name || '---'}</span>
                      {selectedHousehold.head_phone ? ` • ${selectedHousehold.head_phone}` : ''}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {debtSyncError ? (
                      <div className="px-3 py-1.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800">
                        <span className="text-[10px] block text-amber-700">Tổng phải thu</span>
                        <span className="font-semibold text-xs">Chờ đồng bộ từ máy chủ</span>
                      </div>
                    ) : (
                      <div className="px-3 py-1.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800">
                        <span className="text-[10px] block text-rose-600">Tổng phải thu</span>
                        <span className="font-mono font-bold text-sm">
                          {formatVND(selectedHousehold.total_debt)}
                        </span>
                      </div>
                    )}
                    <button
                      type="button"
                      disabled={loadingCredit}
                      onClick={() =>
                        handleViewHouseholdCredit(
                          selectedHousehold.household_id,
                          selectedHousehold.household_code
                        )
                      }
                      className="px-3 py-1.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 hover:bg-emerald-100 transition text-left"
                      title="Xem lịch sử sổ dư có"
                    >
                      <span className="text-[10px] block text-emerald-700">Số dư có hiện tại</span>
                      <span className="font-mono font-bold text-sm">
                        {formatVND(selectedHousehold.credit_balance)}
                      </span>
                    </button>
                  </div>
                </div>

                {debtSyncError ? (
                  <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 space-y-3">
                    <div className="flex items-start gap-2.5">
                      <AlertCircle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
                      <div className="space-y-1">
                        <p className="font-bold text-xs">Chưa đồng bộ được công nợ chi tiết mới nhất</p>
                        <p className="text-xs leading-relaxed text-amber-800">{debtSyncError}</p>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        isLoading={reloadingDebt}
                        onClick={handleRetryDebtSync}
                        icon={<RefreshCw className="w-3.5 h-3.5" />}
                      >
                        Làm mới công nợ
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setSelectedHousehold(null);
                          setDebtSyncError(null);
                        }}
                      >
                        Bỏ chọn hộ
                      </Button>
                    </div>
                  </div>
                ) : (
                  <>
                    {/* Unpaid items & Allocation mode */}
                    <div className="space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="font-bold text-slate-800">
                          Các khoản phí chưa thanh toán ({selectedHousehold.unpaid_items.length})
                        </p>
                        <div className="flex items-center gap-2 bg-slate-100 p-1 rounded-xl">
                          <button
                            type="button"
                            onClick={() => {
                              setAllocationMode('auto');
                              resetIdempotency();
                            }}
                            className={`px-3 py-1 rounded-lg text-[11px] font-semibold transition ${
                              allocationMode === 'auto'
                                ? 'bg-white text-blue-700 shadow-xs'
                                : 'text-slate-600'
                            }`}
                          >
                            Tự động (Kỳ cũ trước)
                          </button>
                          <button
                            type="button"
                            disabled={selectedHousehold.unpaid_items.length === 0}
                            onClick={() => {
                              setAllocationMode('manual');
                              resetIdempotency();
                            }}
                            className={`px-3 py-1 rounded-lg text-[11px] font-semibold transition disabled:opacity-50 ${
                              allocationMode === 'manual'
                                ? 'bg-white text-blue-700 shadow-xs'
                                : 'text-slate-600'
                            }`}
                          >
                            Chọn khoản gạch nợ
                          </button>
                        </div>
                      </div>

                      {selectedHousehold.unpaid_items.length === 0 ? (
                        <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 flex items-center gap-2">
                          <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
                          <span>
                            Hộ gia đình hiện không còn khoản nợ nào. Nếu thu thêm, toàn bộ tiền sẽ được ghi nhận vào số dư có.
                          </span>
                        </div>
                      ) : (
                        <div className="border border-slate-200 rounded-xl overflow-hidden max-h-60 overflow-y-auto">
                          <table className="w-full text-xs text-left">
                            <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[10px]">
                              <tr>
                                {allocationMode === 'manual' && <th className="py-2 px-3 w-8">Chọn</th>}
                                <th className="py-2 px-3">Kỳ thu / Hạn nộp</th>
                                <th className="py-2 px-3">Khoản thu</th>
                                <th className="py-2 px-3 text-right">Còn nợ</th>
                                {allocationMode === 'manual' && (
                                  <th className="py-2 px-3 text-right w-36">Số tiền gạch (VNĐ)</th>
                                )}
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {selectedHousehold.unpaid_items.map((item) => {
                                const checked = selectedAllocMap[item.invoice_item_id] !== undefined;
                                return (
                                  <tr key={item.invoice_item_id} className="hover:bg-slate-50">
                                    {allocationMode === 'manual' && (
                                      <td className="py-2 px-3">
                                        <input
                                          type="checkbox"
                                          checked={checked}
                                          onChange={() =>
                                            toggleManualItem(item.invoice_item_id, item.outstanding)
                                          }
                                          className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                                        />
                                      </td>
                                    )}
                                    <td className="py-2 px-3 font-mono text-slate-600">
                                      <div>{item.period_month.slice(0, 7)}</div>
                                      {item.due_date && (
                                        <div className="text-[10px] text-slate-400">
                                          Hạn: {item.due_date}
                                        </div>
                                      )}
                                      {item.days_overdue > 0 && (
                                        <Badge variant="danger" size="sm">
                                          Quá hạn {item.days_overdue} ngày
                                        </Badge>
                                      )}
                                    </td>
                                    <td className="py-2 px-3 font-medium text-slate-900">
                                      <div>{item.fee_name}</div>
                                      {item.credit_applied > 0 && (
                                        <div className="text-[10px] text-blue-700">
                                          Đã bù trừ dư có: -{formatVND(item.credit_applied)}
                                        </div>
                                      )}
                                    </td>
                                    <td className="py-2 px-3 text-right font-mono font-bold text-rose-700">
                                      {formatVND(item.outstanding)}
                                    </td>
                                    {allocationMode === 'manual' && (
                                      <td className="py-2 px-3 text-right">
                                        {checked && (
                                          <input
                                            type="number"
                                            min="1"
                                            max={item.outstanding}
                                            step="1"
                                            value={selectedAllocMap[item.invoice_item_id]}
                                            onChange={(e) => {
                                              setSelectedAllocMap((prev) => ({
                                                ...prev,
                                                [item.invoice_item_id]: e.target.value,
                                              }));
                                              resetIdempotency();
                                            }}
                                            className="w-28 text-right font-mono bg-white border border-slate-300 rounded-lg px-2 py-1 text-xs focus:outline-none focus:ring-2 focus:ring-blue-100"
                                          />
                                        )}
                                      </td>
                                    )}
                                  </tr>
                                );
                              })}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>

                    {/* Payment Inputs */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-100">
                      <div>
                        <Input
                          label="Tổng số tiền khách nộp (VNĐ)"
                          type="number"
                          min="1"
                          step="1"
                          placeholder="Nhập số tiền chẵn đồng..."
                          value={payAmount}
                          onChange={(e) => {
                            setPayAmount(e.target.value);
                            resetIdempotency();
                          }}
                          required
                          helperText={
                            isPayAmountValid
                              ? `Bằng số: ${formatVND(parsedPayAmount)}`
                              : 'Nhập số nguyên VNĐ (> 0)'
                          }
                        />
                        <div className="flex flex-wrap gap-1.5 mt-2">
                          {selectedHousehold.total_debt > 0 && (
                            <button
                              type="button"
                              onClick={() => {
                                setPayAmount(String(selectedHousehold.total_debt));
                                resetIdempotency();
                              }}
                              className="text-[11px] font-semibold px-2.5 py-1 rounded-lg bg-blue-50 text-blue-700 hover:bg-blue-100 transition"
                            >
                              Nộp đủ nợ ({formatVND(selectedHousehold.total_debt)})
                            </button>
                          )}
                          {allocationMode === 'manual' && manualAllocTotal > 0 && (
                            <button
                              type="button"
                              onClick={() => {
                                setPayAmount(String(manualAllocTotal));
                                resetIdempotency();
                              }}
                              className="text-[11px] font-semibold px-2.5 py-1 rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 transition"
                            >
                              Khớp khoản chọn ({formatVND(manualAllocTotal)})
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="space-y-3">
                        <div>
                          <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                            Hình thức thanh toán <span className="text-rose-500">*</span>
                          </label>
                          <div className="grid grid-cols-2 gap-2">
                            <button
                              type="button"
                              disabled={isAccountant}
                              onClick={() => {
                                setPayMethod('CASH');
                                resetIdempotency();
                              }}
                              title={
                                isAccountant
                                  ? 'Kế toán chỉ được nhập giao dịch chuyển khoản ngân hàng'
                                  : 'Thu tiền mặt tại quầy'
                              }
                              className={`p-2.5 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition disabled:opacity-40 disabled:cursor-not-allowed ${
                                effectivePayMethod === 'CASH'
                                  ? 'bg-blue-50 border-blue-500 text-blue-700'
                                  : 'bg-white border-slate-300 text-slate-700 hover:bg-slate-50'
                              }`}
                            >
                              <Banknote className="w-4 h-4" />
                              <span>Tiền mặt</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setPayMethod('BANK_TRANSFER');
                                resetIdempotency();
                              }}
                              className={`p-2.5 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
                                effectivePayMethod === 'BANK_TRANSFER'
                                  ? 'bg-blue-50 border-blue-500 text-blue-700'
                                  : 'bg-white border-slate-300 text-slate-700 hover:bg-slate-50'
                              }`}
                            >
                              <CreditCard className="w-4 h-4" />
                              <span>Chuyển khoản</span>
                            </button>
                          </div>
                          {isAccountant && (
                            <p className="text-[11px] text-amber-700 mt-1">
                              Kế toán chỉ ghi nhận kênh chuyển khoản ngân hàng kèm ghi chú.
                            </p>
                          )}
                        </div>

                        {effectivePayMethod === 'BANK_TRANSFER' && (
                          <Input
                            label="Mã giao dịch ngân hàng"
                            placeholder="VD: FT26330123456"
                            maxLength={100}
                            value={referenceNo}
                            onChange={(e) => {
                              setReferenceNo(e.target.value);
                              resetIdempotency();
                            }}
                            required
                          />
                        )}
                      </div>
                    </div>

                    <Input
                      label={
                        isPayNoteRequired
                          ? 'Ghi chú thu tiền (Bắt buộc với chuyển khoản / Kế toán)'
                          : 'Ghi chú thu tiền (Tùy chọn)'
                      }
                      placeholder="Ghi chú thêm trên biên lai..."
                      maxLength={1000}
                      value={payNote}
                      onChange={(e) => {
                        setPayNote(e.target.value);
                        resetIdempotency();
                      }}
                      required={isPayNoteRequired}
                    />

                    {/* Real-time Allocation & Overpayment Summary */}
                    <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 grid grid-cols-3 gap-3 text-center">
                      <div>
                        <span className="text-[11px] text-slate-500 block">Khách nộp</span>
                        <span className="font-mono font-bold text-slate-900">
                          {isPayAmountValid ? formatVND(parsedPayAmount) : '0 đ'}
                        </span>
                      </div>
                      <div>
                        <span className="text-[11px] text-slate-500 block">Dự kiến gạch nợ</span>
                        <span className="font-mono font-bold text-blue-700">
                          {formatVND(estimatedAllocated)}
                        </span>
                      </div>
                      <div>
                        <span className="text-[11px] text-slate-500 block">Nộp thừa → Số dư có</span>
                        <span className="font-mono font-bold text-emerald-700">
                          {formatVND(estimatedCredit)}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-3 pt-2">
                      <span className="text-[11px] text-slate-400 font-mono truncate">
                        Mã chống trùng: {idempotencyKey.slice(0, 8)}...
                      </span>
                      <Button
                        type="submit"
                        variant="primary"
                        isLoading={submittingPayment}
                        disabled={submittingPayment || !isPayAmountValid}
                        icon={<CheckCircle2 className="w-4 h-4" />}
                      >
                        Xác nhận thu tiền & Xuất biên lai
                      </Button>
                    </div>
                  </>
                )}
              </form>
            )}

            {/* Separate Pass-Through Utility Payment Panel (Stream 2 — TH...) */}
            {selectedHousehold && !debtSyncError && (
              <UtilityPaymentPanel
                key={selectedHousehold.household_id}
                household={selectedHousehold}
                isAccountant={isAccountant}
                onPaymentRecorded={handleRefreshSelectedHouseholdSilent}
              />
            )}
          </div>
        </div>
      )}

      {/* TAB 2: RECEIPTS LIST & CANCEL (TREASURER & ACCOUNTANT only) */}
      {activeTab === 'receipts' && canViewReceipts && (
        <div className="space-y-4">
          {/* Sub-tab switch between Mandatory BL... and Pass-through Utility TH... */}
          <div className="flex flex-wrap gap-2 bg-slate-100 p-1 rounded-xl w-fit">
            <button
              type="button"
              onClick={() => setReceiptSubTab('mandatory')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
                receiptSubTab === 'mandatory'
                  ? 'bg-white text-blue-700 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Biên lai phí bắt buộc (BL...)
            </button>
            <button
              type="button"
              onClick={() => setReceiptSubTab('utility')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition flex items-center gap-1.5 ${
                receiptSubTab === 'utility'
                  ? 'bg-white text-amber-700 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Zap className="w-3.5 h-3.5" />
              <span>Biên lai thu hộ tiện ích (TH...)</span>
            </button>
          </div>

          {receiptSubTab === 'mandatory' ? (
            <>
          {paymentsError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{paymentsError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadPayments}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="bg-white p-3 rounded-2xl border border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <select
                value={payStatusFilter}
                onChange={(e) => {
                  setPayStatusFilter(e.target.value);
                  setPaymentsPage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="ALL">Tất cả trạng thái</option>
                <option value="VALID">Biên lai hợp lệ</option>
                <option value="CANCELLED">Biên lai đã hủy</option>
              </select>

              {canLoadAllHouseholds ? (
                <select
                  value={payHhFilter}
                  onChange={(e) => {
                    setPayHhFilter(e.target.value);
                    setPaymentsPage(1);
                  }}
                  className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">Tất cả hộ gia đình</option>
                  {households.map((h) => (
                    <option key={h.id} value={h.id}>
                      {h.household_code}
                      {h.apartment_code ? ` (${h.apartment_code})` : ''}
                    </option>
                  ))}
                </select>
              ) : (
                <div className="relative">
                  {paySelectedHhLabel ? (
                    <div className="inline-flex items-center gap-2 bg-blue-50 border border-blue-200 text-blue-800 rounded-xl px-3 py-1.5 text-xs">
                      <span className="max-w-[200px] truncate font-medium">
                        {paySelectedHhLabel}
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          payHhSearchSeqRef.current += 1;
                          setPayHhFilter('');
                          setPaySelectedHhLabel('');
                          setPayHhSearchQuery('');
                          setPayHhSearchResults([]);
                          setPayHhSearchError(null);
                          setPayHhSearched(false);
                          setPaymentsPage(1);
                        }}
                        className="text-blue-600 hover:text-rose-600 font-bold"
                        title="Bỏ lọc theo hộ"
                      >
                        ×
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center gap-1.5">
                      <input
                        type="text"
                        value={payHhSearchQuery}
                        onChange={(e) => {
                          setPayHhSearchQuery(e.target.value);
                          setPayHhSearchError(null);
                          setPayHhSearched(false);
                        }}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') {
                            e.preventDefault();
                            handleSearchPayHh(payHhSearchQuery);
                          } else if (e.key === 'Escape') {
                            setPayHhSearchResults([]);
                            setPayHhSearchError(null);
                            setPayHhSearched(false);
                          }
                        }}
                        placeholder="Lọc căn hộ / chủ hộ..."
                        className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-1.5 text-xs text-slate-700 w-44 focus:outline-none focus:ring-2 focus:ring-blue-100"
                      />
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        isLoading={searchingPayHh}
                        onClick={() => handleSearchPayHh(payHhSearchQuery)}
                      >
                        Lọc hộ
                      </Button>
                    </div>
                  )}
                  {!paySelectedHhLabel &&
                    (payHhSearchError ||
                      payHhSearchResults.length > 0 ||
                      (payHhSearched && !searchingPayHh)) && (
                      <div className="absolute left-0 mt-1 w-72 max-h-56 overflow-y-auto bg-white border border-slate-200 rounded-xl shadow-lg z-20">
                        {payHhSearchError ? (
                          <div className="p-2.5 text-xs text-rose-700 bg-rose-50 flex items-center justify-between gap-2">
                            <span>{payHhSearchError}</span>
                            <button
                              type="button"
                              onClick={() => setPayHhSearchError(null)}
                              className="font-bold text-rose-500 hover:text-rose-700"
                              title="Đóng"
                            >
                              ×
                            </button>
                          </div>
                        ) : payHhSearchResults.length === 0 ? (
                          <div className="p-2.5 text-xs text-slate-500 flex items-center justify-between gap-2">
                            <span>Không tìm thấy hộ gia đình phù hợp.</span>
                            <button
                              type="button"
                              onClick={() => setPayHhSearched(false)}
                              className="font-bold text-slate-400 hover:text-slate-600"
                              title="Đóng"
                            >
                              ×
                            </button>
                          </div>
                        ) : (
                          <div className="divide-y divide-slate-100">
                            {payHhSearchResults.map((opt) => (
                              <button
                                key={opt.id}
                                type="button"
                                onClick={() => {
                                  setPayHhFilter(String(opt.id));
                                  setPaySelectedHhLabel(opt.label);
                                  setPayHhSearchResults([]);
                                  setPayHhSearchError(null);
                                  setPayHhSearched(false);
                                  setPaymentsPage(1);
                                }}
                                className="w-full text-left px-3 py-2 text-xs hover:bg-blue-50 text-slate-700"
                              >
                                {opt.label}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                </div>
              )}

              <input
                type="date"
                max={payToFilter || undefined}
                value={payFromFilter}
                onChange={(e) => {
                  setPayFromFilter(e.target.value);
                  setPaymentsPage(1);
                }}
                title="Từ ngày"
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-1.5 text-xs text-slate-700"
              />
              <span className="text-xs text-slate-400">→</span>
              <input
                type="date"
                min={payFromFilter || undefined}
                value={payToFilter}
                onChange={(e) => {
                  setPayToFilter(e.target.value);
                  setPaymentsPage(1);
                }}
                title="Đến ngày"
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-1.5 text-xs text-slate-700"
              />
            </div>

            <span className="text-xs font-mono text-slate-500">Tổng số: {paymentsTotal} biên lai</span>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Số biên lai</th>
                    <th className="py-3 px-4">Hộ gia đình</th>
                    <th className="py-3 px-4">Thời điểm nộp</th>
                    <th className="py-3 px-4">Hình thức</th>
                    <th className="py-3 px-4 text-right">Tổng nộp</th>
                    <th className="py-3 px-4 text-right">Gạch nợ / Dư có</th>
                    <th className="py-3 px-4 text-center">In & Trạng thái</th>
                    <th className="py-3 px-4 text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {payments.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-slate-400">
                        {loadingPayments ? 'Đang tải danh sách biên lai...' : 'Chưa có biên lai thu tiền nào.'}
                      </td>
                    </tr>
                  ) : (
                    payments.map((p) => (
                      <tr key={p.id} className="hover:bg-slate-50">
                        <td className="py-3.5 px-4 font-mono font-bold text-blue-700">
                          {p.receipt_no}
                        </td>
                        <td className="py-3.5 px-4 font-medium text-slate-800">
                          {resolveHouseholdText(p)}
                        </td>
                        <td className="py-3.5 px-4 font-mono text-slate-600">
                          {formatDateTimeVN(p.paid_at)}
                        </td>
                        <td className="py-3.5 px-4 text-slate-700">
                          <p>{p.method === 'CASH' ? 'Tiền mặt' : 'Chuyển khoản'}</p>
                          {p.reference_no && (
                            <p className="font-mono text-[10px] text-slate-400">{p.reference_no}</p>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                          {formatVND(p.amount)}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono text-slate-700">
                          <p>{formatVND(p.allocated_amount)}</p>
                          {p.credit_amount > 0 && (
                            <p className="text-[10px] text-emerald-700">
                              +{formatVND(p.credit_amount)} dư có
                            </p>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          <div className="flex flex-col items-center gap-1">
                            <Badge
                              variant={p.status === 'VALID' ? 'success' : 'danger'}
                              dot
                              size="sm"
                            >
                              {p.status === 'VALID' ? 'Hợp lệ' : 'Đã hủy'}
                            </Badge>
                            <span className="text-[10px] text-slate-400">
                              Đã in: {p.print_count} lần{p.print_count > 1 ? ' (Bản sao)' : ''}
                            </span>
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <button
                              onClick={() => handleOpenPaymentDetail(p.id)}
                              className="p-1.5 rounded-lg text-slate-600 hover:text-blue-600 hover:bg-blue-50 transition"
                              title="Xem chi tiết biên lai"
                            >
                              <Eye className="w-3.5 h-3.5" />
                            </button>
                            {canCollectCashier && (
                              <button
                                onClick={() => handleDownloadReceipt(p)}
                                disabled={p.status === 'CANCELLED' || downloadingReceiptId === p.id}
                                className="p-1.5 rounded-lg text-indigo-600 hover:bg-indigo-50 transition disabled:opacity-40 disabled:cursor-not-allowed"
                                title={
                                  p.status === 'CANCELLED'
                                    ? 'Biên lai đã hủy không thể xuất PDF'
                                    : 'Xuất / In biên lai PDF'
                                }
                              >
                                <FileDown className="w-3.5 h-3.5" />
                              </button>
                            )}
                            {canCancelPayments && p.status === 'VALID' && (
                              <button
                                onClick={() => {
                                  setCancelTarget(p);
                                  setCancelReason('');
                                }}
                                className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 transition"
                                title="Hủy biên lai thu sai"
                              >
                                <Ban className="w-3.5 h-3.5" />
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

            {paymentsTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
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
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={paymentsPage >= paymentsTotalPages || loadingPayments}
                    onClick={() => setPaymentsPage((p) => Math.min(paymentsTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
            </>
          ) : (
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
                    className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-mono text-slate-700"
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
                <span className="text-xs font-mono text-slate-500">Tổng số: {upTotal} biên lai TH</span>
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                      <tr>
                        <th className="py-3 px-4">Số biên lai TH</th>
                        <th className="py-3 px-4">Hộ gia đình</th>
                        <th className="py-3 px-4">Nhà cung cấp / Tháng</th>
                        <th className="py-3 px-4">Thời điểm thu</th>
                        <th className="py-3 px-4">Hình thức</th>
                        <th className="py-3 px-4 text-right">Số tiền</th>
                        <th className="py-3 px-4 text-center">In & Trạng thái</th>
                        <th className="py-3 px-4 text-right">Thao tác</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {utilityPayments.length === 0 ? (
                        <tr>
                          <td colSpan={8} className="py-8 text-center text-slate-400">
                            {loadingUp
                              ? 'Đang tải danh sách biên lai thu hộ...'
                              : 'Chưa có biên lai thu hộ tiện ích nào.'}
                          </td>
                        </tr>
                      ) : (
                        utilityPayments.map((up) => (
                          <tr key={up.id} className="hover:bg-slate-50">
                            <td className="py-3.5 px-4 font-mono font-bold text-amber-700">
                              {up.receipt_no}
                            </td>
                            <td className="py-3.5 px-4 font-medium text-slate-800">
                              {up.household_code || `Hộ #${up.household_id}`}
                              {up.apartment_code ? ` (${up.apartment_code})` : ''}
                            </td>
                            <td className="py-3.5 px-4">
                              <p className="font-semibold text-slate-800">
                                {up.provider_name || `NCC #${up.provider_id}`}
                              </p>
                              {up.billing_month && (
                                <p className="text-[11px] font-mono text-slate-400">
                                  Tháng {up.billing_month.slice(0, 7)}
                                </p>
                              )}
                            </td>
                            <td className="py-3.5 px-4 font-mono text-slate-600">
                              {formatDateTimeVN(up.paid_at)}
                            </td>
                            <td className="py-3.5 px-4 text-slate-700">
                              <p>{up.method === 'CASH' ? 'Tiền mặt' : 'Chuyển khoản'}</p>
                              {up.reference_no && (
                                <p className="font-mono text-[10px] text-slate-400">
                                  {up.reference_no}
                                </p>
                              )}
                            </td>
                            <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                              {formatVND(up.amount)}
                            </td>
                            <td className="py-3.5 px-4 text-center">
                              <div className="flex flex-col items-center gap-1">
                                <Badge
                                  variant={up.status === 'VALID' ? 'success' : 'danger'}
                                  dot
                                  size="sm"
                                >
                                  {up.status === 'VALID' ? 'Hợp lệ' : 'Đã hủy'}
                                </Badge>
                                <span className="text-[10px] text-slate-400">
                                  Đã in: {up.print_count} lần{up.print_count > 1 ? ' (Bản sao)' : ''}
                                </span>
                              </div>
                            </td>
                            <td className="py-3.5 px-4 text-right">
                              <div className="flex items-center justify-end gap-1.5">
                                <button
                                  type="button"
                                  disabled={up.status === 'CANCELLED' || downloadingUpId === up.id}
                                  onClick={() => handleDownloadUtilityReceipt(up)}
                                  className="p-1.5 rounded-lg text-indigo-600 hover:bg-indigo-50 transition disabled:opacity-40 disabled:cursor-not-allowed"
                                  title={
                                    up.status === 'CANCELLED'
                                      ? 'Biên lai đã hủy không thể xuất PDF'
                                      : 'Xuất / In biên lai thu hộ PDF'
                                  }
                                >
                                  <FileDown className="w-3.5 h-3.5" />
                                </button>
                                {canCancelPayments && up.status === 'VALID' && (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setCancelUpTarget(up);
                                      setCancelUpReason('');
                                    }}
                                    className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 transition"
                                    title="Hủy biên lai thu hộ"
                                  >
                                    <Ban className="w-3.5 h-3.5" />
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
        </div>
      )}

      {/* TAB 3: DEBT MONITORING (US-21) */}
      {activeTab === 'debts' && canViewDebts && (
        <div className="space-y-4">
          {debtsError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{debtsError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadDebts}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="bg-white p-4 rounded-2xl border border-slate-200 space-y-3">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2.5 flex-1">
                <div className="w-full sm:w-56">
                  <Input
                    placeholder="Lọc nhanh mã căn, mã hộ, chủ hộ..."
                    value={debtSearchKw}
                    onChange={(e) => setDebtSearchKw(e.target.value)}
                    icon={<Search className="w-4 h-4" />}
                  />
                </div>

                <select
                  value={debtPeriodId}
                  onChange={(e) => setDebtPeriodId(e.target.value)}
                  className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">Tất cả các kỳ thu nợ</option>
                  {billingPeriods.map((bp) => (
                    <option key={bp.id} value={bp.id}>
                      {bp.name} ({bp.period_month.slice(0, 7)})
                    </option>
                  ))}
                </select>

                <select
                  value={debtFeeTypeId}
                  onChange={(e) => setDebtFeeTypeId(e.target.value)}
                  className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">Tất cả khoản thu</option>
                  {feeTypes
                    .filter((f) => f.is_mandatory && !f.is_pass_through)
                    .map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.code} - {f.name}
                      </option>
                    ))}
                </select>

                <select
                  value={debtStatusFilter}
                  onChange={(e) => setDebtStatusFilter(e.target.value)}
                  className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="ALL">Tất cả trạng thái nợ</option>
                  <option value="OVERDUE">Quá hạn (OVERDUE)</option>
                  <option value="UNPAID">Chưa nộp (UNPAID)</option>
                  <option value="PARTIAL">Nộp một phần (PARTIAL)</option>
                </select>

                <label className="inline-flex items-center gap-1.5 text-xs font-medium text-rose-700 cursor-pointer select-none px-2">
                  <input
                    type="checkbox"
                    checked={debtOverdueOnly}
                    onChange={(e) => setDebtOverdueOnly(e.target.checked)}
                    className="rounded border-slate-300 text-rose-600 focus:ring-rose-500"
                  />
                  <span>Chỉ hộ quá hạn</span>
                </label>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  isLoading={exportingDebt === 'xlsx'}
                  disabled={exportingDebt !== null}
                  onClick={() => handleExportDebtReport('xlsx')}
                  icon={<FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />}
                >
                  Xuất Excel
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  isLoading={exportingDebt === 'pdf'}
                  disabled={exportingDebt !== null}
                  onClick={() => handleExportDebtReport('pdf')}
                  icon={<FileDown className="w-3.5 h-3.5 text-rose-600" />}
                >
                  Xuất PDF
                </Button>
                <div className="px-4 py-1.5 rounded-xl bg-rose-50 border border-rose-200 text-right">
                  <span className="text-[10px] text-rose-600 block">Tổng dư nợ</span>
                  <span className="text-sm font-extrabold font-mono text-rose-800">
                    {formatVND(debtReport?.total_debt || 0)}
                  </span>
                </div>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Mã hộ</th>
                    <th className="py-3 px-4">Căn hộ</th>
                    <th className="py-3 px-4">Chủ hộ / SĐT</th>
                    <th className="py-3 px-4 text-center">Số kỳ nợ</th>
                    <th className="py-3 px-4 text-center">Hạn nộp / Tình trạng</th>
                    <th className="py-3 px-4 text-right">Đã nộp</th>
                    <th className="py-3 px-4 text-right">Tổng công nợ</th>
                    {canCollectCashier && <th className="py-3 px-4 text-right">Thao tác</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredDebtRows.length === 0 ? (
                    <tr>
                      <td colSpan={canCollectCashier ? 8 : 7} className="py-8 text-center text-slate-400">
                        {loadingDebts ? 'Đang tải danh sách công nợ...' : 'Không có hộ nào đang nợ đọng.'}
                      </td>
                    </tr>
                  ) : (
                    filteredDebtRows.map((row) => (
                      <tr
                        key={row.household_id}
                        className={`hover:bg-slate-50 ${row.is_overdue ? 'bg-rose-50/30' : ''}`}
                      >
                        <td className="py-3.5 px-4 font-mono font-bold text-blue-700">
                          {row.household_code}
                        </td>
                        <td className="py-3.5 px-4 font-semibold text-slate-800">
                          {row.apartment_code || '---'}
                        </td>
                        <td className="py-3.5 px-4 text-slate-700">
                          <p className="font-medium">{row.head_name || '---'}</p>
                          {row.head_phone && (
                            <p className="text-[11px] font-mono text-slate-400">{row.head_phone}</p>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          <Badge variant="warning" size="sm">
                            {row.unpaid_periods} kỳ
                          </Badge>
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          <div className="flex flex-col items-center gap-1">
                            {row.is_overdue || row.status === 'OVERDUE' ? (
                              <Badge variant="danger" dot size="sm">
                                {row.days_overdue > 0
                                  ? `Quá hạn ${row.days_overdue} ngày`
                                  : 'Quá hạn'}
                              </Badge>
                            ) : row.status === 'PARTIAL' ? (
                              <Badge variant="partial" dot size="sm">
                                Nộp một phần
                              </Badge>
                            ) : (
                              <Badge variant="unpaid" dot size="sm">
                                Chưa nộp
                              </Badge>
                            )}
                            {row.due_date && (
                              <span className="text-[10px] font-mono text-slate-400">
                                Hạn: {row.due_date}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono text-emerald-700">
                          {formatVND(row.paid_amount)}
                        </td>
                        <td className="py-3.5 px-4 text-right font-mono font-bold text-rose-700">
                          {formatVND(row.total_debt)}
                        </td>
                        {canCollectCashier && (
                          <td className="py-3.5 px-4 text-right">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                const q = row.apartment_code || row.household_code;
                                preferredHidRef.current = row.household_id;
                                setPreferredHid(row.household_id);
                                setSearchTerm(q);
                                setDebouncedSearch(q);
                                setSelectedHousehold(null);
                                setDebtSyncError(null);
                                setSearchTriggerSeq((s) => s + 1);
                                setActiveTab('counter');
                              }}
                            >
                              Thu tiền
                            </Button>
                          </td>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Modal: Biên lai vừa tạo thành công */}
      {lastCreatedPayment && (
        <Modal
          isOpen={true}
          onClose={() => setLastCreatedPayment(null)}
          title={`Thu tiền thành công — ${lastCreatedPayment.receipt_no}`}
          description="Biên lai điện tử đã được ghi nhận vào hệ thống."
        >
          <div className="space-y-4 text-xs">
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-2xl space-y-2">
              <div className="flex justify-between">
                <span className="text-emerald-700">Số biên lai:</span>
                <span className="font-mono font-bold text-emerald-900">
                  {lastCreatedPayment.receipt_no}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-emerald-700">Tổng tiền khách nộp:</span>
                <span className="font-mono font-bold text-emerald-900">
                  {formatVND(lastCreatedPayment.amount)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-emerald-700">Đã gạch vào công nợ:</span>
                <span className="font-mono font-semibold text-emerald-900">
                  {formatVND(lastCreatedPayment.allocated_amount)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-emerald-700">Chuyển vào số dư có:</span>
                <span className="font-mono font-semibold text-emerald-900">
                  {formatVND(lastCreatedPayment.credit_amount)}
                </span>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setLastCreatedPayment(null)}>
                Đóng
              </Button>
              <Button
                variant="primary"
                isLoading={downloadingReceiptId === lastCreatedPayment.id}
                onClick={() => handleDownloadReceipt(lastCreatedPayment)}
                icon={<FileDown className="w-4 h-4" />}
              >
                In / Tải Biên lai PDF
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Modal: Chi tiết biên lai */}
      {paymentDetail && (
        <Modal
          isOpen={true}
          onClose={() => setPaymentDetail(null)}
          size="lg"
          title={`Chi tiết biên lai ${paymentDetail.receipt_no}`}
          description={`${resolveHouseholdText(paymentDetail)} • ${formatDateTimeVN(
            paymentDetail.paid_at
          )}`}
        >
          <div className="space-y-4 text-xs">
            {paymentDetail.status === 'CANCELLED' && (
              <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-900">
                <p className="font-bold flex items-center gap-1.5">
                  <XCircle className="w-4 h-4 text-rose-600" />
                  <span>ĐÃ HỦY GIAO DỊCH</span>
                </p>
                <p className="mt-1">Lý do: {paymentDetail.cancel_reason || '---'}</p>
                {paymentDetail.cancelled_at && (
                  <p className="text-[11px] text-rose-700 mt-0.5">
                    Thời điểm hủy: {formatDateTimeVN(paymentDetail.cancelled_at)}
                  </p>
                )}
              </div>
            )}

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3.5 bg-slate-50 rounded-xl border border-slate-200">
              <div>
                <span className="text-[11px] text-slate-400 block">Tổng thu</span>
                <span className="font-mono font-bold text-slate-900">
                  {formatVND(paymentDetail.amount)}
                </span>
              </div>
              <div>
                <span className="text-[11px] text-slate-400 block">Gạch nợ</span>
                <span className="font-mono font-bold text-blue-700">
                  {formatVND(paymentDetail.allocated_amount)}
                </span>
              </div>
              <div>
                <span className="text-[11px] text-slate-400 block">Nộp thừa → Dư có</span>
                <span className="font-mono font-bold text-emerald-700">
                  {formatVND(paymentDetail.credit_amount)}
                </span>
              </div>
              <div>
                <span className="text-[11px] text-slate-400 block">Số lần in</span>
                <div className="flex flex-wrap items-center gap-1.5 mt-0.5">
                  <span className="font-semibold text-slate-800">
                    {paymentDetail.print_count} lần
                  </span>
                  {paymentDetail.print_count > 1 && (
                    <Badge variant="danger" size="sm">
                      BẢN SAO
                    </Badge>
                  )}
                  {paymentDetail.print_count === 1 && (
                    <span className="text-[10px] text-amber-700 font-medium">
                      (Lần sau: Bản sao)
                    </span>
                  )}
                </div>
              </div>
            </div>

            {paymentDetail.allocations && paymentDetail.allocations.length > 0 && (
              <div className="border border-slate-200 rounded-xl overflow-hidden">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[10px]">
                    <tr>
                      <th className="py-2 px-3">Mã khoản phí trong giấy báo</th>
                      <th className="py-2 px-3 text-right">Số tiền gạch nợ</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {paymentDetail.allocations.map((al) => (
                      <tr key={al.invoice_item_id}>
                        <td className="py-2 px-3 font-mono text-slate-700">
                          Khoản mục #{al.invoice_item_id}
                        </td>
                        <td className="py-2 px-3 text-right font-mono font-bold text-slate-900">
                          {formatVND(al.amount)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="flex flex-wrap justify-between gap-2 pt-2">
              <Button
                variant="outline"
                size="sm"
                isLoading={loadingCredit}
                onClick={() =>
                  handleViewHouseholdCredit(
                    paymentDetail.household_id,
                    resolveHouseholdText(paymentDetail)
                  )
                }
                icon={<Coins className="w-3.5 h-3.5" />}
              >
                Xem sổ dư có của hộ
              </Button>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" onClick={() => setPaymentDetail(null)}>
                  Đóng
                </Button>
                {canCollectCashier && paymentDetail.status === 'VALID' && (
                  <Button
                    variant="primary"
                    size="sm"
                    isLoading={downloadingReceiptId === paymentDetail.id}
                    onClick={() => handleDownloadReceipt(paymentDetail)}
                    icon={<FileDown className="w-3.5 h-3.5" />}
                  >
                    In / Tải PDF
                  </Button>
                )}
              </div>
            </div>
          </div>
        </Modal>
      )}

      {/* Modal: Xác nhận nộp thừa chuyển Số dư có (AC-19.5) */}
      {overpaymentPrompt && selectedHousehold && (
        <Modal
          isOpen={true}
          onClose={() => setOverpaymentPrompt(null)}
          title="Xác nhận thu tiền vượt công nợ (Nộp thừa)"
          description={`Hộ ${selectedHousehold.household_code}${
            selectedHousehold.apartment_code ? ` • Căn hộ ${selectedHousehold.apartment_code}` : ''
          }`}
        >
          <div className="space-y-4 text-xs">
            <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900">
              <p className="font-bold">Yêu cầu xác nhận nộp thừa</p>
              <p className="mt-1">{overpaymentPrompt.message}</p>
            </div>
            <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl space-y-1.5">
              <div className="flex justify-between">
                <span className="text-slate-500">Tổng số tiền khách nộp:</span>
                <span className="font-mono font-bold text-slate-900">
                  {formatVND(parsedPayAmount)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Dự kiến gạch nợ:</span>
                <span className="font-mono font-semibold text-blue-700">
                  {formatVND(estimatedAllocated)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Phần thừa ghi nhận vào Số dư có:</span>
                <span className="font-mono font-bold text-emerald-700">
                  +{formatVND(estimatedCredit)}
                </span>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button
                variant="outline"
                type="button"
                disabled={submittingPayment}
                onClick={() => setOverpaymentPrompt(null)}
              >
                Hủy bỏ
              </Button>
              <Button
                variant="primary"
                type="button"
                isLoading={submittingPayment}
                onClick={() => submitPaymentRequest(true)}
              >
                Xác nhận nộp thừa → Số dư có
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Modal: Hủy biên lai thu hộ tiện ích TH... (ACCOUNTANT only) */}
      {cancelUpTarget && (
        <Modal
          isOpen={true}
          onClose={() => setCancelUpTarget(null)}
          title={`Hủy biên lai thu hộ ${cancelUpTarget.receipt_no}`}
          description={`Hộ ${cancelUpTarget.household_code || `#${cancelUpTarget.household_id}`} • Số tiền: ${formatVND(
            cancelUpTarget.amount
          )}. Lưu ý: không thể hủy nếu kỳ đối soát nhà cung cấp tháng đó đã được đối soát (RECONCILED).`}
        >
          <form onSubmit={handleConfirmCancelUtilityPayment} className="space-y-4">
            <Input
              label="Lý do hủy biên lai thu hộ"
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
                Xác nhận hủy biên lai TH
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Modal: Hủy biên lai (US-22) */}
      {cancelTarget && (
        <Modal
          isOpen={true}
          onClose={() => setCancelTarget(null)}
          title={`Hủy biên lai ${cancelTarget.receipt_no}`}
          description="Thao tác hủy sẽ hoàn trả lại công nợ và cập nhật sổ dư có của hộ gia đình."
        >
          <form onSubmit={handleCancelPayment} className="space-y-4">
            <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-900">
              Số tiền giao dịch: <span className="font-mono font-bold">{formatVND(cancelTarget.amount)}</span>.
              Số biên lai sẽ được giữ nguyên (không xóa vật lý) và ghi nhận vào nhật ký kiểm toán.
            </div>
            <Input
              label="Lý do hủy biên lai"
              placeholder="Ví dụ: Nhập nhầm số tiền, thu nhầm căn hộ..."
              maxLength={1000}
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              required
            />
            <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
              <Button variant="outline" type="button" onClick={() => setCancelTarget(null)}>
                Đóng
              </Button>
              <Button variant="danger" type="submit" isLoading={submittingCancel}>
                Xác nhận hủy biên lai
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Modal: Sổ dư có hộ gia đình */}
      {creditModalData && (
        <Modal
          isOpen={true}
          onClose={() => setCreditModalData(null)}
          size="lg"
          title={`Sổ dư có — ${creditModalData.label}`}
          description={`Số dư có hiện tại: ${formatVND(creditModalData.credit.credit_balance)}`}
        >
          <div className="space-y-4 text-xs">
            <div className="border border-slate-200 rounded-xl overflow-hidden">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[10px]">
                  <tr>
                    <th className="py-2.5 px-3">Thời gian</th>
                    <th className="py-2.5 px-3">Phân loại</th>
                    <th className="py-2.5 px-3 text-right">Biến động</th>
                    <th className="py-2.5 px-3">Ghi chú</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {!creditModalData.credit.entries ||
                  creditModalData.credit.entries.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-slate-400">
                        Chưa có phát sinh ghi nhận số dư có.
                      </td>
                    </tr>
                  ) : (
                    creditModalData.credit.entries.map((entry) => (
                      <tr key={entry.id}>
                        <td className="py-2.5 px-3 font-mono text-slate-600">
                          {formatDateTimeVN(entry.created_at)}
                        </td>
                        <td className="py-2.5 px-3 text-slate-800 font-medium">
                          {CREDIT_ENTRY_LABELS[entry.entry_type] || entry.entry_type}
                        </td>
                        <td
                          className={`py-2.5 px-3 text-right font-mono font-bold ${
                            entry.amount >= 0 ? 'text-emerald-700' : 'text-rose-700'
                          }`}
                        >
                          {entry.amount >= 0 ? '+' : ''}
                          {formatVND(entry.amount)}
                        </td>
                        <td className="py-2.5 px-3 text-slate-600">{entry.note || '---'}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            <div className="flex justify-end">
              <Button variant="outline" size="sm" onClick={() => setCreditModalData(null)}>
                Đóng
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
