import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  HeartHandshake,
  Plus,
  RefreshCw,
  Printer,
  Ban,
  Lock,
  AlertCircle,
  Search,
  Info,
  FileDown,
  FileText,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  Donation,
  DonationCampaign,
  DonationCampaignStatus,
  Household,
  PaymentMethod,
  PaymentStatus,
} from '../../types';
import { useAuth } from '../../context/useAuth';
import { Link } from 'react-router-dom';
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
  getTodayISO,
  triggerBlobDownload,
} from '../../utils/format';
import {
  HouseholdLookupOption,
  lookupHouseholdsByKeyword,
} from '../../utils/householdLookup';

type ActiveTab = 'campaigns' | 'donations';

const PAGE_SIZE = 20;

export const DonationsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const { success, error: toastError } = useToast();

  const isBqt = hasRole('BQT');
  const isAccountant = hasRole('ACCOUNTANT');
  const isTreasurer = hasRole('TREASURER');

  const canManageCampaigns = isAccountant;
  const canViewDonations = isAccountant || isTreasurer;
  const canRecordDonations = isAccountant || isTreasurer;
  const canCancelDonations = isAccountant;
  const canFetchHouseholds = isBqt || isAccountant;
  const canSearchCashier = isTreasurer || isAccountant;

  const [activeTab, setActiveTab] = useState<ActiveTab>('campaigns');

  // Shared reference data
  const [allCampaigns, setAllCampaigns] = useState<DonationCampaign[]>([]);
  const [allCampaignsLoaded, setAllCampaignsLoaded] = useState(false);
  const [loadingRefCampaigns, setLoadingRefCampaigns] = useState(false);
  const [refCampaignsError, setRefCampaignsError] = useState<string | null>(null);
  const [households, setHouseholds] = useState<Household[]>([]);

  // Campaigns tab state (US-40)
  const [campaigns, setCampaigns] = useState<DonationCampaign[]>([]);
  const [campaignTotal, setCampaignTotal] = useState(0);
  const [campaignPage, setCampaignPage] = useState(1);
  const [campaignStatusFilter, setCampaignStatusFilter] = useState<'ALL' | DonationCampaignStatus>(
    'ALL'
  );
  const [loadingCampaigns, setLoadingCampaigns] = useState(false);
  const [campaignsError, setCampaignsError] = useState<string | null>(null);
  const [closingCampaignId, setClosingCampaignId] = useState<number | null>(null);

  // Create campaign modal
  const [createCampaignOpen, setCreateCampaignOpen] = useState(false);
  const [campCode, setCampCode] = useState('');
  const [campName, setCampName] = useState('');
  const [campDescription, setCampDescription] = useState('');
  const [campStartDate, setCampStartDate] = useState(() => getTodayISO());
  const [campEndDate, setCampEndDate] = useState('');
  const [submittingCampaign, setSubmittingCampaign] = useState(false);

  // Donations tab state (US-41)
  const [donations, setDonations] = useState<Donation[]>([]);
  const [donationTotal, setDonationTotal] = useState(0);
  const [donationsLoaded, setDonationsLoaded] = useState(false);
  const [donationPage, setDonationPage] = useState(1);
  const [filterCampaignId, setFilterCampaignId] = useState<string>('');
  const [filterHouseholdId, setFilterHouseholdId] = useState<string>('');
  const [filterHhSearchQuery, setFilterHhSearchQuery] = useState('');
  const [filterHhSearching, setFilterHhSearching] = useState(false);
  const [filterHhSearchResults, setFilterHhResults] = useState<HouseholdLookupOption[]>([]);
  const [filterHhSearchError, setFilterHhSearchError] = useState<string | null>(null);
  const [filterHhSearched, setFilterHhSearched] = useState(false);
  const [filterSelectedHhLabel, setFilterSelectedHhLabel] = useState('');
  const [filterDonationStatus, setFilterDonationStatus] = useState<'ALL' | PaymentStatus>('ALL');
  const [loadingDonations, setLoadingDonations] = useState(false);
  const [donationsError, setDonationsError] = useState<string | null>(null);

  // Create donation modal
  const [createDonationOpen, setCreateDonationOpen] = useState(false);
  const [donCampaignId, setDonCampaignId] = useState<string>('');
  const [donHouseholdId, setDonHouseholdId] = useState<string>('');
  const [donSelectedHouseholdLabel, setDonSelectedHouseholdLabel] = useState('');
  const [donAmount, setDonAmount] = useState('');
  const [donMethod, setDonMethod] = useState<PaymentMethod>(() =>
    isAccountant ? 'BANK_TRANSFER' : 'CASH'
  );
  const [donReferenceNo, setDonReferenceNo] = useState('');
  const [donNote, setDonNote] = useState('');
  const [donIdempotencyKey, setDonIdempotencyKey] = useState(() => generateIdempotencyKey());
  const [submittingDonation, setSubmittingDonation] = useState(false);
  const [downloadingVoucherId, setDownloadingVoucherId] = useState<number | null>(null);

  // Treasurer household search inside Create Donation modal
  const [hhSearchQuery, setHhSearchQuery] = useState('');
  const [hhSearching, setHhSearching] = useState(false);
  const [hhSearchResults, setHhSearchResults] = useState<HouseholdLookupOption[]>([]);
  const [hhSearchError, setHhSearchError] = useState<string | null>(null);
  const [hhSearched, setHhSearched] = useState(false);

  const refCampaignsSeqRef = useRef(0);
  const campaignsSeqRef = useRef(0);
  const donationsSeqRef = useRef(0);
  const filterHhSearchSeqRef = useRef(0);
  const hhSearchSeqRef = useRef(0);

  // Cancel donation modal
  const [cancelModalDonation, setCancelModalDonation] = useState<Donation | null>(null);
  const [cancelReason, setCancelReason] = useState('');
  const [submittingCancel, setSubmittingCancel] = useState(false);

  // Printable QT voucher state (via createPortal into .print-portal-root)
  const [printVoucher, setPrintVoucher] = useState<Donation | null>(null);

  const loadReferenceData = useCallback(async () => {
    const campSeq = ++refCampaignsSeqRef.current;
    setLoadingRefCampaigns(true);
    setRefCampaignsError(null);
    try {
      const items = await ApiClient.fetchAllPages<DonationCampaign>((p, ps) =>
        ApiClient.getDonationCampaigns({ page: p, page_size: ps })
      );
      if (campSeq !== refCampaignsSeqRef.current) return;
      setAllCampaigns(items);
      setAllCampaignsLoaded(true);
    } catch (err: any) {
      if (campSeq !== refCampaignsSeqRef.current) return;
      setRefCampaignsError(err?.message || 'Không thể tải danh sách tổng hợp đợt vận động quỹ.');
    } finally {
      if (campSeq === refCampaignsSeqRef.current) {
        setLoadingRefCampaigns(false);
      }
    }

    if (canFetchHouseholds) {
      try {
        const hhList = await ApiClient.fetchAllPages<Household>((p, ps) =>
          ApiClient.getHouseholds({ page: p, page_size: ps })
        );
        setHouseholds(hhList);
      } catch {
        // Non-blocking fallback to code/ID labels
      }
    }
  }, [canFetchHouseholds]);

  const loadCampaigns = useCallback(async () => {
    const seq = ++campaignsSeqRef.current;
    setLoadingCampaigns(true);
    setCampaignsError(null);
    try {
      const params: { page?: number; page_size?: number; status?: string } = {
        page: campaignPage,
        page_size: PAGE_SIZE,
      };
      if (campaignStatusFilter !== 'ALL') params.status = campaignStatusFilter;
      const res = await ApiClient.getDonationCampaigns(params);
      if (seq !== campaignsSeqRef.current) return;
      setCampaigns(res.items || []);
      setCampaignTotal(res.total || 0);
    } catch (err: any) {
      if (seq !== campaignsSeqRef.current) return;
      setCampaignsError(err.message || 'Không thể tải danh sách đợt vận động quỹ.');
    } finally {
      if (seq === campaignsSeqRef.current) {
        setLoadingCampaigns(false);
      }
    }
  }, [campaignPage, campaignStatusFilter]);

  const loadDonations = useCallback(async () => {
    if (!canViewDonations) return;
    const seq = ++donationsSeqRef.current;
    setLoadingDonations(true);
    setDonationsError(null);
    try {
      const params: {
        page?: number;
        page_size?: number;
        campaign_id?: number;
        household_id?: number;
        status?: string;
      } = {
        page: donationPage,
        page_size: PAGE_SIZE,
      };
      if (filterCampaignId) params.campaign_id = Number(filterCampaignId);
      if (filterHouseholdId) params.household_id = Number(filterHouseholdId);
      if (filterDonationStatus !== 'ALL') params.status = filterDonationStatus;

      const res = await ApiClient.getDonations(params);
      if (seq !== donationsSeqRef.current) return;
      setDonations(res.items || []);
      setDonationTotal(res.total || 0);
      setDonationsLoaded(true);
    } catch (err: any) {
      if (seq !== donationsSeqRef.current) return;
      setDonationsError(err.message || 'Không thể tải lịch sử phiếu thu đóng góp.');
    } finally {
      if (seq === donationsSeqRef.current) {
        setLoadingDonations(false);
      }
    }
  }, [canViewDonations, donationPage, filterCampaignId, filterHouseholdId, filterDonationStatus]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadReferenceData();
    });
    return () => {
      cancelled = true;
    };
  }, [loadReferenceData]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (cancelled) return;
      if (activeTab === 'campaigns') {
        void loadCampaigns();
      } else if (canViewDonations) {
        void loadDonations();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [activeTab, canViewDonations, loadCampaigns, loadDonations]);

  const campaignMap = useMemo(() => {
    const map = new Map<number, DonationCampaign>();
    allCampaigns.forEach((c) => map.set(c.id, c));
    campaigns.forEach((c) => map.set(c.id, c));
    return map;
  }, [allCampaigns, campaigns]);

  const householdMap = useMemo(() => {
    const map = new Map<number, Household>();
    households.forEach((h) => map.set(h.id, h));
    return map;
  }, [households]);

  const activeHouseholds = useMemo(
    () => households.filter((h) => h.status === 'ACTIVE'),
    [households]
  );

  const activeCampaigns = useMemo(
    () => allCampaigns.filter((c) => c.status === 'ACTIVE'),
    [allCampaigns]
  );

  // Household search helper for TREASURER (who lacks GET /households RBAC)
  const handleTreasurerSearchHouseholds = async (queryText: string) => {
    const q = queryText.trim();
    if (!q) {
      hhSearchSeqRef.current += 1;
      setHhSearchResults([]);
      setHhSearchError(null);
      setHhSearched(false);
      setHhSearching(false);
      return;
    }
    const seq = ++hhSearchSeqRef.current;
    setHhSearching(true);
    setHhSearchError(null);
    setHhSearched(false);
    try {
      const res = await lookupHouseholdsByKeyword(q, canSearchCashier);
      if (seq !== hhSearchSeqRef.current) return;
      setHhSearchResults(res.items);
      setHhSearchError(res.error);
      setHhSearched(true);
    } catch (err: any) {
      if (seq !== hhSearchSeqRef.current) return;
      setHhSearchResults([]);
      setHhSearchError(err?.message || 'Không thể tra cứu hộ gia đình.');
      setHhSearched(true);
    } finally {
      if (seq === hhSearchSeqRef.current) {
        setHhSearching(false);
      }
    }
  };

  const handleFilterTreasurerHouseholds = async (queryText: string) => {
    const q = queryText.trim();
    if (!q) {
      filterHhSearchSeqRef.current += 1;
      setFilterHhResults([]);
      setFilterHhSearchError(null);
      setFilterHhSearched(false);
      setFilterHhSearching(false);
      return;
    }
    const seq = ++filterHhSearchSeqRef.current;
    setFilterHhSearching(true);
    setFilterHhSearchError(null);
    setFilterHhSearched(false);
    try {
      const res = await lookupHouseholdsByKeyword(q, canSearchCashier);
      if (seq !== filterHhSearchSeqRef.current) return;
      setFilterHhResults(res.items);
      setFilterHhSearchError(res.error);
      setFilterHhSearched(true);
    } catch (err: any) {
      if (seq !== filterHhSearchSeqRef.current) return;
      setFilterHhResults([]);
      setFilterHhSearchError(err?.message || 'Không thể tra cứu hộ gia đình.');
      setFilterHhSearched(true);
    } finally {
      if (seq === filterHhSearchSeqRef.current) {
        setFilterHhSearching(false);
      }
    }
  };

  const handleCreateCampaign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!campCode.trim() || !campName.trim() || !campStartDate || !campEndDate) {
      toastError('Vui lòng nhập đầy đủ mã đợt, tên đợt vận động, ngày bắt đầu và ngày kết thúc.');
      return;
    }
    if (campEndDate < campStartDate) {
      toastError('Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.');
      return;
    }
    setSubmittingCampaign(true);
    try {
      await ApiClient.createDonationCampaign({
        code: campCode.trim().toUpperCase(),
        name: campName.trim(),
        description: campDescription.trim() || undefined,
        start_date: campStartDate,
        end_date: campEndDate,
      });
      success(`Đã tạo đợt vận động quỹ "${campName.trim()}" thành công!`);
      setCreateCampaignOpen(false);
      setCampCode('');
      setCampName('');
      setCampDescription('');
      setCampStartDate(getTodayISO());
      setCampEndDate('');
      if (activeTab === 'campaigns') {
        loadCampaigns();
      }
      loadReferenceData();
    } catch (err: any) {
      toastError(err.message || 'Không thể tạo đợt vận động quỹ.');
    } finally {
      setSubmittingCampaign(false);
    }
  };

  const handleCloseCampaign = async (campaign: DonationCampaign) => {
    if (closingCampaignId === campaign.id) return;
    if (
      !window.confirm(
        `Bạn có chắc muốn đóng đợt vận động "${campaign.name}"? Sau khi đóng sẽ không thể ghi nhận thêm phiếu đóng góp mới.`
      )
    ) {
      return;
    }
    setClosingCampaignId(campaign.id);
    try {
      await ApiClient.closeDonationCampaign(campaign.id);
      success(`Đã đóng đợt vận động "${campaign.name}".`);
      loadCampaigns();
      loadReferenceData();
    } catch (err: any) {
      toastError(err.message || 'Không thể đóng đợt vận động.');
    } finally {
      setClosingCampaignId(null);
    }
  };

  const openRecordDonationModal = (preselectedCampaignId?: number) => {
    setDonCampaignId(
      preselectedCampaignId
        ? String(preselectedCampaignId)
        : activeCampaigns[0]
          ? String(activeCampaigns[0].id)
          : ''
    );
    setDonHouseholdId('');
    setDonSelectedHouseholdLabel('');
    setDonAmount('');
    setDonMethod(isAccountant ? 'BANK_TRANSFER' : 'CASH');
    setDonReferenceNo('');
    setDonNote('');
    setDonIdempotencyKey(generateIdempotencyKey());
    setHhSearchQuery('');
    setHhSearchResults([]);
    setHhSearchError(null);
    setHhSearched(false);
    setCreateDonationOpen(true);
  };

  const effectiveDonMethod: PaymentMethod = isAccountant ? 'BANK_TRANSFER' : donMethod;
  const isDonNoteRequired = isAccountant || effectiveDonMethod === 'BANK_TRANSFER';

  const handleCreateDonation = async (e: React.FormEvent) => {
    e.preventDefault();
    const cId = Number(donCampaignId);
    const hId = Number(donHouseholdId);
    const amountNum = Number(donAmount);

    if (!cId || Number.isNaN(cId)) {
      toastError('Vui lòng chọn đợt vận động quỹ đang mở.');
      return;
    }
    if (!hId || Number.isNaN(hId) || hId <= 0) {
      toastError('Vui lòng chọn hoặc xác định hộ gia đình đóng góp.');
      return;
    }
    if (!Number.isInteger(amountNum) || amountNum < 1) {
      toastError('Số tiền đóng góp phải là số nguyên dương (tối thiểu 1 đ).');
      return;
    }
    if (effectiveDonMethod === 'BANK_TRANSFER' && !donReferenceNo.trim()) {
      toastError('Vui lòng nhập mã giao dịch ngân hàng khi ghi nhận chuyển khoản.');
      return;
    }
    if (isDonNoteRequired && !donNote.trim()) {
      toastError('Bắt buộc nhập ghi chú khi đóng góp chuyển khoản hoặc do Kế toán ghi nhận.');
      return;
    }

    setSubmittingDonation(true);
    try {
      const created = await ApiClient.createDonation(
        {
          campaign_id: cId,
          household_id: hId,
          amount: amountNum,
          method: effectiveDonMethod,
          reference_no: donReferenceNo.trim() || undefined,
          note: donNote.trim() || undefined,
        },
        donIdempotencyKey
      );
      success(`Đã phát hành phiếu thu tự nguyện ${created.voucher_no} thành công!`);
      setCreateDonationOpen(false);
      setDonIdempotencyKey(generateIdempotencyKey());
      if (activeTab !== 'donations') {
        setDonationPage(1);
        setActiveTab('donations');
      } else if (donationPage !== 1) {
        setDonationPage(1);
      } else {
        loadDonations();
      }
      loadReferenceData();
      setPrintVoucher(created);
    } catch (err: any) {
      if (err?.code === 'CAMPAIGN_CLOSED') {
        toastError(
          err.message ||
            'Đợt vận động quỹ này đã đóng, không thể ghi nhận thêm phiếu thu mới.'
        );
        setDonCampaignId('');
        loadReferenceData();
      } else if (err?.code === 'IDEMPOTENCY_KEY_REUSED') {
        setDonIdempotencyKey(generateIdempotencyKey());
        toastError(
          err.message ||
            'Mã chống trùng giao dịch đã được sử dụng với dữ liệu khác. Hệ thống đã tạo mã mới — vui lòng kiểm tra lại thông tin và gửi lại.'
        );
      } else {
        toastError(err.message || 'Không thể ghi nhận phiếu thu đóng góp.');
      }
    } finally {
      setSubmittingDonation(false);
    }
  };

  const handleDownloadDonationPdf = async (don: Donation) => {
    if (don.status === 'CANCELLED') return;
    setDownloadingVoucherId(don.id);
    try {
      const { blob, filename, printCount } = await ApiClient.downloadDonationReceipt(don.id);
      triggerBlobDownload(blob, filename || `phieu-thu-quy-${don.voucher_no}.pdf`, true);
      if (printCount !== undefined) {
        setDonations((prev) =>
          prev.map((item) => (item.id === don.id ? { ...item, print_count: printCount } : item))
        );
        setPrintVoucher((curr) =>
          curr && curr.id === don.id ? { ...curr, print_count: printCount } : curr
        );
      } else if (activeTab === 'donations') {
        loadDonations();
      }
      success(`Đã tải phiếu thu đóng góp PDF ${don.voucher_no}.`);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải file PDF phiếu đóng góp.');
    } finally {
      setDownloadingVoucherId(null);
    }
  };

  const handleCancelDonation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cancelModalDonation) return;
    if (!cancelReason.trim()) {
      toastError('Vui lòng nhập lý do hủy phiếu thu đóng góp.');
      return;
    }
    setSubmittingCancel(true);
    try {
      await ApiClient.cancelDonation(cancelModalDonation.id, cancelReason.trim());
      success(`Đã hủy phiếu thu ${cancelModalDonation.voucher_no}.`);
      setCancelModalDonation(null);
      setCancelReason('');
      loadDonations();
      loadReferenceData();
    } catch (err: any) {
      toastError(err.message || 'Không thể hủy phiếu thu đóng góp.');
    } finally {
      setSubmittingCancel(false);
    }
  };

  const resolveCampaignName = (d: Donation) => {
    if (d.campaign_name) return d.campaign_name;
    const found = campaignMap.get(d.campaign_id);
    return found ? `${found.name} (${found.code})` : `Đợt #${d.campaign_id}`;
  };

  const resolveHouseholdLabel = (d: Donation) => {
    if (d.apartment_code || d.household_code) {
      return `${d.apartment_code ? `Căn hộ ${d.apartment_code}` : ''}${
        d.apartment_code && d.household_code ? ' · ' : ''
      }${d.household_code || ''}`;
    }
    const hh = householdMap.get(d.household_id);
    if (hh) {
      return `${hh.apartment_code ? `Căn hộ ${hh.apartment_code}` : ''}${
        hh.apartment_code ? ' · ' : ''
      }${hh.household_code}${hh.head_name ? ` (${hh.head_name})` : ''}`;
    }
    return `Mã hộ ${d.household_id}`;
  };

  const renderCampaignStatusBadge = (status: DonationCampaignStatus) => {
    if (status === 'ACTIVE') return <Badge variant="success">Đang vận động</Badge>;
    return <Badge variant="neutral">Đã đóng</Badge>;
  };

  const campaignTotalPages = Math.max(1, Math.ceil(campaignTotal / PAGE_SIZE));
  const donationTotalPages = Math.max(1, Math.ceil(donationTotal / PAGE_SIZE));

  const printPortalNode =
    printVoucher &&
    createPortal(
      <div className="print-portal-root hidden print:block bg-white text-black p-8 max-w-2xl mx-auto">
        <div className="border-b-2 border-slate-800 pb-4 mb-5 flex items-start justify-between">
          <div>
            <h1 className="text-lg font-bold uppercase tracking-wide">
              Ban Quản Trị Chung Cư BlueMoon
            </h1>
            <p className="text-xs text-slate-600">
              Phiếu ghi nhận đóng góp quỹ tự nguyện (Tách biệt công nợ bắt buộc)
            </p>
          </div>
          <div className="text-right">
            <p className="text-xs font-semibold">Mẫu: QT-TN</p>
            <p className="text-xs font-mono font-bold">Số phiếu: {printVoucher.voucher_no}</p>
          </div>
        </div>

        <h2 className="text-center text-xl font-bold uppercase mb-2">
          PHIẾU THU ĐÓNG GÓP TỰ NGUYỆN
        </h2>
        <p className="text-center text-xs italic text-slate-700 mb-6">
          Ngày thu: {formatDateTimeVN(printVoucher.donated_at)}
        </p>

        <div className="space-y-2.5 text-sm border border-slate-300 rounded p-4 mb-5">
          <div className="flex justify-between gap-4">
            <span className="font-semibold">Đợt vận động quỹ:</span>
            <span className="text-right">{resolveCampaignName(printVoucher)}</span>
          </div>
          <div className="flex justify-between gap-4">
            <span className="font-semibold">Hộ gia đình / Căn hộ:</span>
            <span className="text-right">{resolveHouseholdLabel(printVoucher)}</span>
          </div>
          <div className="flex justify-between gap-4">
            <span className="font-semibold">Hình thức đóng góp:</span>
            <span>{printVoucher.method === 'CASH' ? 'Tiền mặt' : 'Chuyển khoản ngân hàng'}</span>
          </div>
          <div className="flex justify-between gap-4 border-t border-slate-200 pt-2.5">
            <span className="font-bold text-base">Số tiền đóng góp:</span>
            <span className="font-bold text-base">{formatVND(printVoucher.amount)}</span>
          </div>
          {printVoucher.note && (
            <div className="flex justify-between gap-4">
              <span className="font-semibold">Ghi chú:</span>
              <span className="text-right">{printVoucher.note}</span>
            </div>
          )}
          <div className="flex justify-between gap-4">
            <span className="font-semibold">Trạng thái phiếu:</span>
            <span>{printVoucher.status === 'VALID' ? 'Hợp lệ' : 'Đã hủy'}</span>
          </div>
        </div>

        <p className="text-xs border border-slate-300 bg-slate-50 p-3 rounded mb-8">
          Lưu ý: Khoản đóng góp này hoàn toàn tự nguyện và được hạch toán riêng, không bù trừ hoặc
          ảnh hưởng đến công nợ phí quản lý và dịch vụ bắt buộc của hộ gia đình.
        </p>

        <div className="grid grid-cols-2 gap-8 text-center text-xs mt-8">
          <div>
            <p className="font-bold uppercase">Đại diện hộ đóng góp</p>
            <p className="text-slate-500 mt-1">(Ký, ghi rõ họ tên)</p>
          </div>
          <div>
            <p className="font-bold uppercase">Người lập phiếu</p>
            <p className="text-slate-600 mt-1">
              {printVoucher.collector_name || `Cán bộ thu (ID ${printVoucher.collected_by})`}
            </p>
            <p className="text-slate-500 mt-8">(Ký, ghi rõ họ tên)</p>
          </div>
        </div>
      </div>,
      document.body
    );

  return (
    <div className="space-y-6">
      {printPortalNode}

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight flex items-center gap-2.5">
            <HeartHandshake className="w-6 h-6 text-rose-600" />
            <span>Quỹ Đóng góp Tự nguyện</span>
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Quản lý các đợt vận động quyên góp và phát hành phiếu thu tự nguyện tách biệt hoàn toàn
            với công nợ bắt buộc.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {(isAccountant || isBqt) && (
            <Link to="/reports?tab=donation-settlements">
              <Button variant="outline" size="sm">
                <FileText className="w-4 h-4 mr-1.5 text-emerald-600" />
                Quyết toán quỹ (mẫu Phường)
              </Button>
            </Link>
          )}
          {canRecordDonations && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => openRecordDonationModal()}
              disabled={activeCampaigns.length === 0}
            >
              <Plus className="w-4 h-4 mr-1.5" />
              Ghi nhận đóng góp
            </Button>
          )}
          {canManageCampaigns && (
            <Button variant="primary" size="sm" onClick={() => setCreateCampaignOpen(true)}>
              <Plus className="w-4 h-4 mr-1.5" />
              Tạo đợt vận động
            </Button>
          )}
        </div>
      </div>

      {/* Privacy & Accounting Banner */}
      <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 flex items-start gap-3 text-xs text-blue-900">
        <Info className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="font-semibold">
            Nguyên tắc minh bạch & bảo mật đóng góp tự nguyện
          </p>
          <p className="text-blue-800">
            Công nợ phí dịch vụ bắt buộc và tiền quyên góp tự nguyện được quản lý trên hai sổ riêng
            biệt. Cổng cư dân chỉ hiển thị tổng số tiền toàn khu đã quyên góp của mỗi đợt để đảm
            bảo quyền riêng tư của từng hộ gia đình.
          </p>
        </div>
      </div>

      {refCampaignsError && activeTab === 'donations' && (
        <div className="bg-red-50 border border-red-200 text-red-700 text-xs rounded-xl p-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span>{refCampaignsError}</span>
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={loadReferenceData}
            disabled={loadingRefCampaigns}
          >
            Thử lại
          </Button>
        </div>
      )}

      {/* Tabs */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs">
        <div className="border-b border-slate-200 px-4 flex items-center gap-6">
          <button
            type="button"
            onClick={() => setActiveTab('campaigns')}
            className={`py-3.5 text-sm font-semibold border-b-2 transition-colors ${
              activeTab === 'campaigns'
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            Đợt vận động quỹ
            {allCampaignsLoaded
              ? ` (${allCampaigns.length})`
              : loadingRefCampaigns
                ? ' (...)'
                : refCampaignsError
                  ? ' (!)'
                  : ''}
          </button>
          {canViewDonations && (
            <button
              type="button"
              onClick={() => setActiveTab('donations')}
              className={`py-3.5 text-sm font-semibold border-b-2 transition-colors ${
                activeTab === 'donations'
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-slate-500 hover:text-slate-700'
              }`}
            >
              Phiếu thu đóng góp
              {donationsLoaded
                ? ` (${donationTotal})`
                : loadingDonations
                  ? ' (...)'
                  : donationsError
                    ? ' (!)'
                    : ''}
            </button>
          )}
        </div>

        {/* TAB 1: CAMPAIGNS */}
        {activeTab === 'campaigns' && (
          <div className="p-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <label className="text-xs font-semibold text-slate-600">Trạng thái:</label>
                <select
                  value={campaignStatusFilter}
                  onChange={(e) => {
                    setCampaignStatusFilter(e.target.value as 'ALL' | DonationCampaignStatus);
                    setCampaignPage(1);
                  }}
                  className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="ALL">Tất cả trạng thái</option>
                  <option value="ACTIVE">Đang vận động</option>
                  <option value="CLOSED">Đã đóng</option>
                </select>
              </div>
              <Button variant="outline" size="sm" onClick={loadCampaigns} disabled={loadingCampaigns}>
                <RefreshCw
                  className={`w-3.5 h-3.5 mr-1.5 ${loadingCampaigns ? 'animate-spin' : ''}`}
                />
                Làm mới
              </Button>
            </div>

            {campaignsError && (
              <div className="bg-red-50 border border-red-200 text-red-700 text-xs rounded-xl p-3 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 flex-shrink-0" />
                  <span>{campaignsError}</span>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    loadCampaigns();
                    if (refCampaignsError) loadReferenceData();
                  }}
                >
                  Thử lại
                </Button>
              </div>
            )}

            {loadingCampaigns && campaigns.length === 0 ? (
              <div className="py-12 text-center text-sm text-slate-500">
                Đang tải danh sách đợt vận động quỹ...
              </div>
            ) : !campaignsError && campaigns.length === 0 ? (
              <EmptyState
                icon={<HeartHandshake className="w-6 h-6" />}
                title="Chưa có đợt vận động quỹ nào"
                description="Tạo đợt vận động quỹ mới để bắt đầu ghi nhận đóng góp tự nguyện từ cư dân."
                actionText={canManageCampaigns ? 'Tạo đợt vận động' : undefined}
                onAction={canManageCampaigns ? () => setCreateCampaignOpen(true) : undefined}
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="py-3 px-4">Mã đợt</th>
                      <th className="py-3 px-4">Tên đợt vận động & Mô tả</th>
                      <th className="py-3 px-4">Thời gian</th>
                      <th className="py-3 px-4 text-right">Lượt đóng góp</th>
                      <th className="py-3 px-4 text-right">Tổng tiền đã thu</th>
                      <th className="py-3 px-4 text-center">Trạng thái</th>
                      <th className="py-3 px-4 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-sm">
                    {campaigns.map((camp) => (
                      <tr key={camp.id} className="hover:bg-slate-50/60">
                        <td className="py-3 px-4 font-mono text-xs font-semibold text-slate-700">
                          {camp.code}
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-semibold text-slate-900">{camp.name}</div>
                          {camp.description && (
                            <div className="text-xs text-slate-500 line-clamp-2 mt-0.5">
                              {camp.description}
                            </div>
                          )}
                        </td>
                        <td className="py-3 px-4 text-xs text-slate-600 whitespace-nowrap">
                          {camp.start_date}
                          {camp.end_date ? ` → ${camp.end_date}` : ' → Không giới hạn'}
                        </td>
                        <td className="py-3 px-4 text-right font-semibold text-slate-700">
                          {camp.donation_count}
                        </td>
                        <td className="py-3 px-4 text-right font-bold text-emerald-700 whitespace-nowrap">
                          {formatVND(camp.total_collected)}
                        </td>
                        <td className="py-3 px-4 text-center">
                          {renderCampaignStatusBadge(camp.status)}
                        </td>
                        <td className="py-3 px-4 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-2">
                            {canRecordDonations && camp.status === 'ACTIVE' && (
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => openRecordDonationModal(camp.id)}
                              >
                                <Plus className="w-3.5 h-3.5 mr-1" />
                                Thu đóng góp
                              </Button>
                            )}
                            {canManageCampaigns && camp.status !== 'CLOSED' && (
                              <Button
                                variant="danger"
                                size="sm"
                                disabled={closingCampaignId === camp.id}
                                onClick={() => handleCloseCampaign(camp)}
                              >
                                <Lock className="w-3.5 h-3.5 mr-1" />
                                {closingCampaignId === camp.id ? 'Đang đóng...' : 'Đóng đợt'}
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {campaignTotalPages > 1 && (
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs text-slate-600">
                <span>
                  Trang {campaignPage} / {campaignTotalPages} (Tổng {campaignTotal} đợt)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={campaignPage <= 1}
                    onClick={() => setCampaignPage((p) => Math.max(1, p - 1))}
                  >
                    Trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={campaignPage >= campaignTotalPages}
                    onClick={() => setCampaignPage((p) => Math.min(campaignTotalPages, p + 1))}
                  >
                    Sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: DONATIONS */}
        {activeTab === 'donations' && canViewDonations && (
          <div className="p-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2.5">
                <select
                  value={filterCampaignId}
                  onChange={(e) => {
                    setFilterCampaignId(e.target.value);
                    setDonationPage(1);
                  }}
                  className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="">Tất cả đợt vận động</option>
                  {allCampaigns.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.code})
                    </option>
                  ))}
                </select>

                {canFetchHouseholds ? (
                  <select
                    value={filterHouseholdId}
                    onChange={(e) => {
                      setFilterHouseholdId(e.target.value);
                      setDonationPage(1);
                    }}
                    className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100 max-w-xs"
                  >
                    <option value="">Tất cả hộ gia đình</option>
                    {households.map((hh) => (
                      <option key={hh.id} value={hh.id}>
                        {hh.apartment_code ? `${hh.apartment_code} - ` : ''}
                        {hh.household_code}
                        {hh.head_name ? ` (${hh.head_name})` : ''}
                      </option>
                    ))}
                  </select>
                ) : (
                  <div className="relative">
                    {filterSelectedHhLabel ? (
                      <div className="inline-flex items-center gap-2 bg-blue-50 border border-blue-200 text-blue-800 rounded-xl px-3 py-1.5 text-xs">
                        <span className="max-w-[200px] truncate font-medium">
                          {filterSelectedHhLabel}
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            filterHhSearchSeqRef.current += 1;
                            setFilterHouseholdId('');
                            setFilterSelectedHhLabel('');
                            setFilterHhSearchQuery('');
                            setFilterHhResults([]);
                            setFilterHhSearchError(null);
                            setFilterHhSearched(false);
                            setDonationPage(1);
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
                          value={filterHhSearchQuery}
                          onChange={(e) => {
                            setFilterHhSearchQuery(e.target.value);
                            setFilterHhSearchError(null);
                            setFilterHhSearched(false);
                          }}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') {
                              e.preventDefault();
                              handleFilterTreasurerHouseholds(filterHhSearchQuery);
                            } else if (e.key === 'Escape') {
                              setFilterHhResults([]);
                              setFilterHhSearchError(null);
                              setFilterHhSearched(false);
                            }
                          }}
                          placeholder="Lọc căn hộ / chủ hộ..."
                          className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs text-slate-700 w-44 focus:outline-none focus:ring-2 focus:ring-blue-100"
                        />
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={filterHhSearching}
                          onClick={() => handleFilterTreasurerHouseholds(filterHhSearchQuery)}
                        >
                          {filterHhSearching ? 'Đang tìm...' : 'Lọc hộ'}
                        </Button>
                      </div>
                    )}
                    {!filterSelectedHhLabel &&
                      (filterHhSearchError ||
                        filterHhSearchResults.length > 0 ||
                        (filterHhSearched && !filterHhSearching)) && (
                        <div className="absolute left-0 mt-1 w-72 max-h-56 overflow-y-auto bg-white border border-slate-200 rounded-xl shadow-lg z-20">
                          {filterHhSearchError ? (
                            <div className="p-2.5 text-xs text-rose-700 bg-rose-50 flex items-center justify-between gap-2">
                              <span>{filterHhSearchError}</span>
                              <button
                                type="button"
                                onClick={() => setFilterHhSearchError(null)}
                                className="font-bold text-rose-500 hover:text-rose-700"
                                title="Đóng"
                              >
                                ×
                              </button>
                            </div>
                          ) : filterHhSearchResults.length === 0 ? (
                            <div className="p-2.5 text-xs text-slate-500 flex items-center justify-between gap-2">
                              <span>Không tìm thấy hộ gia đình phù hợp.</span>
                              <button
                                type="button"
                                onClick={() => setFilterHhSearched(false)}
                                className="font-bold text-slate-400 hover:text-slate-600"
                                title="Đóng"
                              >
                                ×
                              </button>
                            </div>
                          ) : (
                            <div className="divide-y divide-slate-100">
                              {filterHhSearchResults.map((opt) => (
                                <button
                                  key={opt.id}
                                  type="button"
                                  onClick={() => {
                                    setFilterHouseholdId(String(opt.id));
                                    setFilterSelectedHhLabel(opt.label);
                                    setFilterHhResults([]);
                                    setFilterHhSearchError(null);
                                    setFilterHhSearched(false);
                                    setDonationPage(1);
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

                <select
                  value={filterDonationStatus}
                  onChange={(e) => {
                    setFilterDonationStatus(e.target.value as 'ALL' | PaymentStatus);
                    setDonationPage(1);
                  }}
                  className="bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="ALL">Tất cả trạng thái</option>
                  <option value="VALID">Đã thu hợp lệ</option>
                  <option value="CANCELLED">Đã hủy</option>
                </select>
              </div>

              <Button variant="outline" size="sm" onClick={loadDonations} disabled={loadingDonations}>
                <RefreshCw
                  className={`w-3.5 h-3.5 mr-1.5 ${loadingDonations ? 'animate-spin' : ''}`}
                />
                Làm mới
              </Button>
            </div>

            {donationsError && (
              <div className="bg-red-50 border border-red-200 text-red-700 text-xs rounded-xl p-3 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 flex-shrink-0" />
                  <span>{donationsError}</span>
                </div>
                <Button size="sm" variant="outline" onClick={loadDonations}>
                  Thử lại
                </Button>
              </div>
            )}

            {loadingDonations && donations.length === 0 ? (
              <div className="py-12 text-center text-sm text-slate-500">
                Đang tải danh sách phiếu thu đóng góp...
              </div>
            ) : !donationsError && donations.length === 0 ? (
              <EmptyState
                icon={<HeartHandshake className="w-6 h-6" />}
                title="Chưa có phiếu thu đóng góp nào"
                description="Ghi nhận phiếu đóng góp tự nguyện mới từ các hộ gia đình."
                actionText={activeCampaigns.length > 0 ? 'Ghi nhận đóng góp' : undefined}
                onAction={
                  activeCampaigns.length > 0 ? () => openRecordDonationModal() : undefined
                }
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="py-3 px-4">Số phiếu (QT)</th>
                      <th className="py-3 px-4">Đợt vận động</th>
                      <th className="py-3 px-4">Hộ gia đình</th>
                      <th className="py-3 px-4 text-right">Số tiền</th>
                      <th className="py-3 px-4">Hình thức</th>
                      <th className="py-3 px-4">Thời gian thu</th>
                      <th className="py-3 px-4 text-center">Trạng thái</th>
                      <th className="py-3 px-4 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-sm">
                    {donations.map((don) => (
                      <tr key={don.id} className="hover:bg-slate-50/60">
                        <td className="py-3 px-4 font-mono text-xs font-bold text-slate-800 whitespace-nowrap">
                          <div className="flex items-center gap-1.5">
                            <span>{don.voucher_no}</span>
                            {don.print_count > 1 && (
                              <Badge variant="warning" size="sm">
                                Bản sao
                              </Badge>
                            )}
                          </div>
                        </td>
                        <td className="py-3 px-4 font-medium text-slate-800">
                          {resolveCampaignName(don)}
                        </td>
                        <td className="py-3 px-4 text-xs text-slate-700">
                          <div>{resolveHouseholdLabel(don)}</div>
                          {don.note && (
                            <div className="text-[11px] text-slate-500 italic mt-0.5">
                              {don.note}
                            </div>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right font-bold text-emerald-700 whitespace-nowrap">
                          {formatVND(don.amount)}
                        </td>
                        <td className="py-3 px-4 text-xs text-slate-600 whitespace-nowrap">
                          {don.method === 'CASH' ? 'Tiền mặt' : 'Chuyển khoản'}
                        </td>
                        <td className="py-3 px-4 text-xs text-slate-600 whitespace-nowrap">
                          {formatDateTimeVN(don.donated_at)}
                        </td>
                        <td className="py-3 px-4 text-center">
                          {don.status === 'VALID' ? (
                            <Badge variant="success">Hợp lệ</Badge>
                          ) : (
                            <div>
                              <Badge variant="danger">Đã hủy</Badge>
                              {don.cancel_reason && (
                                <p className="text-[11px] text-red-600 mt-0.5 max-w-[160px] mx-auto">
                                  {don.cancel_reason}
                                </p>
                              )}
                            </div>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-1.5">
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={don.status === 'CANCELLED' || downloadingVoucherId === don.id}
                              onClick={() => handleDownloadDonationPdf(don)}
                              title={
                                don.status === 'CANCELLED'
                                  ? 'Phiếu đã hủy không thể tải PDF'
                                  : 'Tải PDF phiếu xác nhận đóng góp'
                              }
                            >
                              <FileDown className="w-3.5 h-3.5 mr-1" />
                              {downloadingVoucherId === don.id ? '...' : 'PDF'}
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => setPrintVoucher(don)}
                            >
                              <Printer className="w-3.5 h-3.5 mr-1" />
                              Xem
                            </Button>
                            {canCancelDonations && don.status === 'VALID' && (
                              <Button
                                variant="danger"
                                size="sm"
                                onClick={() => {
                                  setCancelModalDonation(don);
                                  setCancelReason('');
                                }}
                              >
                                <Ban className="w-3.5 h-3.5 mr-1" />
                                Hủy phiếu
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {donationTotalPages > 1 && (
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs text-slate-600">
                <span>
                  Trang {donationPage} / {donationTotalPages} (Tổng {donationTotal} phiếu thu)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={donationPage <= 1}
                    onClick={() => setDonationPage((p) => Math.max(1, p - 1))}
                  >
                    Trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={donationPage >= donationTotalPages}
                    onClick={() => setDonationPage((p) => Math.min(donationTotalPages, p + 1))}
                  >
                    Sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Modal: Create Campaign */}
      <Modal
        isOpen={createCampaignOpen}
        onClose={() => setCreateCampaignOpen(false)}
        title="Tạo đợt vận động quỹ tự nguyện"
        description="Thiết lập thông tin đợt quyên góp mới cho cư dân chung cư BlueMoon."
        size="md"
      >
        <form onSubmit={handleCreateCampaign} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Mã đợt vận động *"
              placeholder="VD: QUY_TINH_THUONG_2026"
              maxLength={50}
              value={campCode}
              onChange={(e) => setCampCode(e.target.value)}
              required
            />
            <Input
              label="Tên đợt vận động *"
              placeholder="VD: Quỹ Vì người nghèo 2026"
              maxLength={255}
              value={campName}
              onChange={(e) => setCampName(e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Ngày bắt đầu *"
              type="date"
              value={campStartDate}
              onChange={(e) => setCampStartDate(e.target.value)}
              required
            />
            <Input
              label="Ngày kết thúc *"
              type="date"
              min={campStartDate || undefined}
              value={campEndDate}
              onChange={(e) => setCampEndDate(e.target.value)}
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Mô tả / Mục đích vận động
            </label>
            <textarea
              rows={3}
              maxLength={2000}
              value={campDescription}
              onChange={(e) => setCampDescription(e.target.value)}
              placeholder="Mô tả ý nghĩa, đối tượng thụ hưởng của đợt vận động..."
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <div className="flex justify-end gap-2.5 pt-3 border-t border-slate-100">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCreateCampaignOpen(false)}
            >
              Hủy
            </Button>
            <Button type="submit" variant="primary" disabled={submittingCampaign}>
              {submittingCampaign ? 'Đang tạo...' : 'Tạo đợt vận động'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Record Donation (US-41) */}
      <Modal
        isOpen={createDonationOpen}
        onClose={() => setCreateDonationOpen(false)}
        title="Ghi nhận phiếu thu đóng góp tự nguyện"
        description="Phát hành phiếu thu mẫu QT tách biệt hoàn toàn với công nợ bắt buộc."
        size="md"
      >
        <form onSubmit={handleCreateDonation} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Đợt vận động quỹ đang mở *
            </label>
            <select
              value={donCampaignId}
              onChange={(e) => setDonCampaignId(e.target.value)}
              required
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              <option value="">-- Chọn đợt vận động --</option>
              {activeCampaigns.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.code})
                </option>
              ))}
            </select>
          </div>

          {canFetchHouseholds ? (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Hộ gia đình đóng góp *
              </label>
              <select
                value={donHouseholdId}
                onChange={(e) => setDonHouseholdId(e.target.value)}
                required
                className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="">-- Chọn hộ gia đình --</option>
                {activeHouseholds.map((hh) => (
                  <option key={hh.id} value={hh.id}>
                    {hh.apartment_code ? `Căn hộ ${hh.apartment_code} · ` : ''}
                    {hh.household_code}
                    {hh.head_name ? ` (${hh.head_name})` : ''}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div className="space-y-2">
              <label className="block text-xs font-semibold text-slate-700">
                Tìm kiếm hộ gia đình *
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={hhSearchQuery}
                  onChange={(e) => {
                    setHhSearchQuery(e.target.value);
                    setHhSearchError(null);
                    setHhSearched(false);
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      handleTreasurerSearchHouseholds(hhSearchQuery);
                    }
                  }}
                  placeholder="Nhập mã căn hộ (A-101), mã hộ hoặc tên chủ hộ..."
                  className="flex-1 bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => handleTreasurerSearchHouseholds(hhSearchQuery)}
                  disabled={hhSearching}
                >
                  <Search className="w-3.5 h-3.5 mr-1" />
                  {hhSearching ? 'Đang tìm...' : 'Tìm hộ'}
                </Button>
              </div>

              {hhSearchError ? (
                <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-3 py-2">
                  {hhSearchError}
                </div>
              ) : hhSearchResults.length > 0 ? (
                <div className="max-h-36 overflow-y-auto border border-slate-200 rounded-xl divide-y divide-slate-100">
                  {hhSearchResults.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => {
                        setDonHouseholdId(String(opt.id));
                        setDonSelectedHouseholdLabel(opt.label);
                      }}
                      className={`w-full text-left px-3 py-2 text-xs hover:bg-blue-50 transition-colors flex items-center justify-between ${
                        donHouseholdId === String(opt.id)
                          ? 'bg-blue-50 text-blue-700 font-semibold'
                          : 'text-slate-700'
                      }`}
                    >
                      <span>{opt.label}</span>
                      <span className="font-mono text-[11px] text-slate-400">#{opt.id}</span>
                    </button>
                  ))}
                </div>
              ) : (
                hhSearched &&
                !hhSearching && (
                  <div className="text-xs text-slate-500 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2">
                    Không tìm thấy hộ gia đình phù hợp với "{hhSearchQuery.trim()}".
                  </div>
                )
              )}

              {donSelectedHouseholdLabel ? (
                <div className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl px-3 py-2 flex items-center justify-between">
                  <span>Đã chọn: {donSelectedHouseholdLabel}</span>
                  <button
                    type="button"
                    className="text-slate-500 hover:text-slate-700 underline"
                    onClick={() => {
                      setDonHouseholdId('');
                      setDonSelectedHouseholdLabel('');
                      setHhSearchError(null);
                      setHhSearched(false);
                    }}
                  >
                    Đổi hộ
                  </button>
                </div>
              ) : (
                <Input
                  label="Hoặc nhập trực tiếp ID hộ gia đình"
                  type="number"
                  min="1"
                  step="1"
                  value={donHouseholdId}
                  onChange={(e) => setDonHouseholdId(e.target.value)}
                  placeholder="Ví dụ: 12"
                />
              )}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Số tiền đóng góp (VNĐ)"
              type="number"
              min="1"
              step="1"
              placeholder="VD: 500000"
              value={donAmount}
              onChange={(e) => setDonAmount(e.target.value)}
              required
            />
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Hình thức đóng góp *
              </label>
              <select
                value={effectiveDonMethod}
                disabled={isAccountant}
                onChange={(e) => {
                  setDonMethod(e.target.value as PaymentMethod);
                  setDonIdempotencyKey(generateIdempotencyKey());
                }}
                className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100 disabled:bg-slate-100"
              >
                {!isAccountant && <option value="CASH">Tiền mặt</option>}
                <option value="BANK_TRANSFER">Chuyển khoản ngân hàng</option>
              </select>
              {isAccountant && (
                <p className="text-[11px] text-amber-700 mt-1">
                  Kế toán chỉ nhập giao dịch chuyển khoản kèm ghi chú.
                </p>
              )}
            </div>
          </div>

          {effectiveDonMethod === 'BANK_TRANSFER' && (
            <Input
              label="Mã giao dịch ngân hàng *"
              placeholder="VD: FT26330123456"
              maxLength={100}
              value={donReferenceNo}
              onChange={(e) => {
                setDonReferenceNo(e.target.value);
                setDonIdempotencyKey(generateIdempotencyKey());
              }}
              required
            />
          )}

          <Input
            label={
              isDonNoteRequired
                ? 'Ghi chú (Bắt buộc với chuyển khoản / Kế toán) *'
                : 'Ghi chú (tùy chọn)'
            }
            placeholder="VD: Gia đình anh Minh đóng góp trực tiếp"
            maxLength={1000}
            value={donNote}
            onChange={(e) => {
              setDonNote(e.target.value);
              setDonIdempotencyKey(generateIdempotencyKey());
            }}
            required={isDonNoteRequired}
          />

          <div className="flex justify-end gap-2.5 pt-3 border-t border-slate-100">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCreateDonationOpen(false)}
            >
              Hủy
            </Button>
            <Button type="submit" variant="primary" disabled={submittingDonation}>
              {submittingDonation ? 'Đang phát hành...' : 'Xác nhận & Lập phiếu QT'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Cancel Donation */}
      <Modal
        isOpen={!!cancelModalDonation}
        onClose={() => setCancelModalDonation(null)}
        title={`Hủy phiếu thu ${cancelModalDonation?.voucher_no || ''}`}
        description="Hủy phiếu sẽ chuyển trạng thái sang Đã hủy và trừ lại vào tổng quyên góp của đợt vận động."
        size="sm"
      >
        <form onSubmit={handleCancelDonation} className="space-y-4">
          <Input
            label="Lý do hủy phiếu thu *"
            placeholder="VD: Nhập nhầm số tiền hoặc nhầm hộ đóng góp"
            maxLength={1000}
            value={cancelReason}
            onChange={(e) => setCancelReason(e.target.value)}
            required
          />
          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCancelModalDonation(null)}
            >
              Đóng
            </Button>
            <Button type="submit" variant="danger" disabled={submittingCancel}>
              {submittingCancel ? 'Đang hủy...' : 'Xác nhận hủy phiếu'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Preview Voucher before print */}
      <Modal
        isOpen={!!printVoucher}
        onClose={() => setPrintVoucher(null)}
        title={`Phiếu thu đóng góp tự nguyện ${printVoucher?.voucher_no || ''}`}
        description="Bấm In phiếu thu để xuất bản in hoặc lưu PDF cho cư dân."
        size="md"
      >
        {printVoucher && (
          <div className="space-y-4 text-sm">
            <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-2">
              <div className="flex justify-between">
                <span className="text-slate-500">Số phiếu:</span>
                <span className="font-mono font-bold text-slate-900">
                  {printVoucher.voucher_no}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Đợt vận động:</span>
                <span className="font-semibold text-slate-800">
                  {resolveCampaignName(printVoucher)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Hộ gia đình:</span>
                <span className="font-medium text-slate-800">
                  {resolveHouseholdLabel(printVoucher)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Số tiền:</span>
                <span className="font-bold text-emerald-700">
                  {formatVND(printVoucher.amount)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Hình thức:</span>
                <span>{printVoucher.method === 'CASH' ? 'Tiền mặt' : 'Chuyển khoản'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Thời gian thu:</span>
                <span>{formatDateTimeVN(printVoucher.donated_at)}</span>
              </div>
              {printVoucher.note && (
                <div className="flex justify-between">
                  <span className="text-slate-500">Ghi chú:</span>
                  <span>{printVoucher.note}</span>
                </div>
              )}
            </div>

            <div className="flex justify-end gap-2.5 pt-2">
              <Button variant="outline" onClick={() => setPrintVoucher(null)}>
                Đóng
              </Button>
              {printVoucher.status === 'VALID' && (
                <Button
                  variant="secondary"
                  isLoading={downloadingVoucherId === printVoucher.id}
                  onClick={() => handleDownloadDonationPdf(printVoucher)}
                >
                  <FileDown className="w-4 h-4 mr-1.5" />
                  Tải phiếu PDF
                </Button>
              )}
              <Button variant="primary" onClick={() => window.print()}>
                <Printer className="w-4 h-4 mr-1.5" />
                In phiếu thu (Ctrl+P)
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
