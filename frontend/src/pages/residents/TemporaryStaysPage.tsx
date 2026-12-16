import React, { useEffect, useState, useCallback, useMemo, useRef } from 'react';
import {
  UserCheck,
  PlaneTakeoff,
  AlertTriangle,
  Plus,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  Clock,
  CalendarClock,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  ExpiringStay,
  Household,
  Resident,
  TemporaryAbsence,
  TemporaryStay,
} from '../../types';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { EmptyState } from '../../components/common/EmptyState';
import { useToast } from '../../context/ToastContext';
import { getTodayISO } from '../../utils/format';

const PAGE_SIZE = 20;

type ActiveTab = 'expiring' | 'stays' | 'absences';

const STAY_STATUS_META: Record<
  TemporaryStay['status'],
  { label: string; variant: 'success' | 'warning' | 'neutral' }
> = {
  ACTIVE: { label: 'Đang tạm trú', variant: 'success' },
  EXPIRED: { label: 'Đã hết hạn', variant: 'warning' },
  ENDED: { label: 'Đã kết thúc', variant: 'neutral' },
};

const ABSENCE_STATUS_META: Record<
  TemporaryAbsence['status'],
  { label: string; variant: 'info' | 'warning' | 'neutral' | 'success' }
> = {
  ACTIVE: { label: 'Đang tạm vắng', variant: 'info' },
  EXPIRED: { label: 'Đã hết hạn', variant: 'warning' },
  RETURNED: { label: 'Đã trở về', variant: 'success' },
  ENDED: { label: 'Đã kết thúc', variant: 'neutral' },
};

export const TemporaryStaysPage: React.FC = () => {
  const { success, error: toastError } = useToast();

  const [activeTab, setActiveTab] = useState<ActiveTab>('expiring');
  const [households, setHouseholds] = useState<Household[]>([]);

  // Expiring alerts (US-09)
  const [expiringList, setExpiringList] = useState<ExpiringStay[]>([]);
  const [loadingExpiring, setLoadingExpiring] = useState(false);
  const [expiringError, setExpiringError] = useState<string | null>(null);

  // Temporary stays (US-08)
  const [stays, setStays] = useState<TemporaryStay[]>([]);
  const [staysTotal, setStaysTotal] = useState(0);
  const [staysPage, setStaysPage] = useState(1);
  const [staysStatusFilter, setStaysStatusFilter] = useState<string>('ALL');
  const [staysHhFilter, setStaysHhFilter] = useState<string>('');
  const [loadingStays, setLoadingStays] = useState(false);
  const [staysError, setStaysError] = useState<string | null>(null);

  // Temporary absences (US-10)
  const [absences, setAbsences] = useState<TemporaryAbsence[]>([]);
  const [mergedHhAbsences, setMergedHhAbsences] = useState<TemporaryAbsence[] | null>(null);
  const [absTotal, setAbsTotal] = useState(0);
  const [absPage, setAbsPage] = useState(1);
  const [absStatusFilter, setAbsStatusFilter] = useState<string>('ALL');
  const [absFilterHhId, setAbsFilterHhId] = useState<string>('');
  const [absFilterResidents, setAbsFilterResidents] = useState<Resident[]>([]);
  const [absFilterResidentsHhId, setAbsFilterResidentsHhId] = useState<string>('');
  const [absFilterResidentsError, setAbsFilterResidentsError] = useState<string | null>(null);
  const [absResRefreshSeq, setAbsResRefreshSeq] = useState(0);
  const [loadingAbsFilterResidents, setLoadingAbsFilterResidents] = useState(false);
  const [absResidentFilter, setAbsResidentFilter] = useState<string>('');
  const [loadingAbs, setLoadingAbs] = useState(false);
  const [absError, setAbsError] = useState<string | null>(null);
  const [endingStayId, setEndingStayId] = useState<number | null>(null);
  const absRequestSeqRef = useRef(0);

  // Create Temporary Stay Modal (US-08)
  const [createStayOpen, setCreateStayOpen] = useState(false);
  const [submittingStay, setSubmittingStay] = useState(false);
  const [stayHouseholdId, setStayHouseholdId] = useState<string>('');
  const [stayFullName, setStayFullName] = useState('');
  const [stayDob, setStayDob] = useState('');
  const [stayGender, setStayGender] = useState('NAM');
  const [stayCccd, setStayCccd] = useState('');
  const [stayPhone, setStayPhone] = useState('');
  const [stayPermanentAddr, setStayPermanentAddr] = useState('');
  const [stayStartDate, setStayStartDate] = useState(() => getTodayISO());
  const [stayEndDate, setStayEndDate] = useState('');
  const [stayNote, setStayNote] = useState('');

  // Create Temporary Absence Modal (US-10)
  const [createAbsOpen, setCreateAbsOpen] = useState(false);
  const [submittingAbs, setSubmittingAbs] = useState(false);
  const [absModalHhId, setAbsModalHhId] = useState<string>('');
  const [absModalResidents, setAbsModalResidents] = useState<Resident[]>([]);
  const [loadingModalResidents, setLoadingModalResidents] = useState(false);
  const [absResidentId, setAbsResidentId] = useState<string>('');
  const [absStartDate, setAbsStartDate] = useState(() => getTodayISO());
  const [absEndDate, setAbsEndDate] = useState('');
  const [absDestination, setAbsDestination] = useState('');
  const [absReason, setAbsReason] = useState('');

  // Return Temporary Absence Modal (US-10)
  const [returnTarget, setReturnTarget] = useState<TemporaryAbsence | null>(null);
  const [returnedDate, setReturnedDate] = useState(() => getTodayISO());
  const [submittingReturn, setSubmittingReturn] = useState(false);

  const householdMap = useMemo(() => {
    const m = new Map<number, Household>();
    households.forEach((h) => m.set(h.id, h));
    return m;
  }, [households]);

  const loadHouseholds = useCallback(async () => {
    try {
      const items = await ApiClient.fetchAllPages((pageIdx, pageSize) =>
        ApiClient.getHouseholds({ page: pageIdx, page_size: pageSize })
      );
      setHouseholds(items);
    } catch {
      // Reference lookup non-blocking
    }
  }, []);

  const loadExpiring = useCallback(async () => {
    setLoadingExpiring(true);
    setExpiringError(null);
    try {
      const data = await ApiClient.getExpiringStays();
      setExpiringList(data || []);
    } catch (err: any) {
      setExpiringError(err.message || 'Không thể tải danh sách cảnh báo hết hạn.');
    } finally {
      setLoadingExpiring(false);
    }
  }, []);

  const loadStays = useCallback(async () => {
    setLoadingStays(true);
    setStaysError(null);
    try {
      const params: any = { page: staysPage, page_size: PAGE_SIZE };
      if (staysStatusFilter !== 'ALL') params.status = staysStatusFilter;
      if (staysHhFilter) params.household_id = Number(staysHhFilter);
      const res = await ApiClient.getTemporaryStays(params);
      setStays(res.items || []);
      setStaysTotal(res.total || 0);
    } catch (err: any) {
      setStaysError(err.message || 'Không thể tải danh sách tạm trú.');
    } finally {
      setLoadingStays(false);
    }
  }, [staysPage, staysStatusFilter, staysHhFilter]);

  const isMultiResidentHhMode = Boolean(
    absFilterHhId &&
      !absResidentFilter &&
      absFilterResidentsHhId === absFilterHhId &&
      !absFilterResidentsError &&
      absFilterResidents.length > 1
  );
  // Khi đang lọc hộ > 1 nhân khẩu (phân trang client-side), giữ serverAbsPage = 1 để đổi absPage không re-trigger effect
  const serverAbsPage = isMultiResidentHhMode ? 1 : absPage;

  // Tải & gộp tạm vắng cho hộ có > 1 nhân khẩu (tách khỏi absPage để đổi trang không gọi lại API)
  const loadMergedHhAbsences = useCallback(async () => {
    if (
      !absFilterHhId ||
      absResidentFilter ||
      absFilterResidentsHhId !== absFilterHhId ||
      absFilterResidentsError ||
      absFilterResidents.length <= 1
    ) {
      return;
    }

    const reqId = ++absRequestSeqRef.current;
    setLoadingAbs(true);
    setAbsError(null);
    try {
      const resMap = new Map<number, Resident>();
      absFilterResidents.forEach((r) => resMap.set(r.id, r));
      const perResident = await Promise.all(
        absFilterResidents.map((r) =>
          ApiClient.fetchAllPages<TemporaryAbsence>((pageIdx, pageSize) => {
            const p: any = { page: pageIdx, page_size: pageSize, resident_id: r.id };
            if (absStatusFilter !== 'ALL') p.status = absStatusFilter;
            return ApiClient.getTemporaryAbsences(p);
          })
        )
      );
      if (reqId !== absRequestSeqRef.current) return;

      const dedup = new Map<number, TemporaryAbsence>();
      perResident.flat().forEach((item) => {
        const resObj = resMap.get(item.resident_id);
        dedup.set(item.id, {
          ...item,
          resident_name: item.resident_name || resObj?.full_name || null,
        });
      });
      const merged = Array.from(dedup.values()).sort(
        (a, b) => b.start_date.localeCompare(a.start_date) || b.id - a.id
      );
      setMergedHhAbsences(merged);
    } catch (err: any) {
      if (reqId !== absRequestSeqRef.current) return;
      setMergedHhAbsences(null);
      setAbsError(err.message || 'Không thể tải danh sách tạm vắng.');
    } finally {
      if (reqId === absRequestSeqRef.current) {
        setLoadingAbs(false);
      }
    }
  }, [
    absFilterHhId,
    absResidentFilter,
    absFilterResidentsHhId,
    absFilterResidentsError,
    absFilterResidents,
    absStatusFilter,
  ]);

  // Tải tạm vắng phân trang server cho các trường hợp còn lại (toàn khu, 1 nhân khẩu cụ thể, hoặc lỗi/rỗng)
  const loadServerAbsences = useCallback(async () => {
    if (isMultiResidentHhMode) return;

    if (absFilterHhId && !absResidentFilter) {
      if (loadingAbsFilterResidents || absFilterResidentsHhId !== absFilterHhId) {
        return;
      }
      if (absFilterResidentsError) {
        absRequestSeqRef.current += 1;
        setMergedHhAbsences(null);
        setAbsences([]);
        setAbsTotal(0);
        setAbsError(absFilterResidentsError);
        setLoadingAbs(false);
        return;
      }
      if (absFilterResidents.length === 0) {
        absRequestSeqRef.current += 1;
        setMergedHhAbsences(null);
        setAbsences([]);
        setAbsTotal(0);
        setAbsError(null);
        setLoadingAbs(false);
        return;
      }
    }

    const reqId = ++absRequestSeqRef.current;
    setMergedHhAbsences(null);
    setLoadingAbs(true);
    setAbsError(null);
    try {
      if (absFilterHhId && !absResidentFilter && absFilterResidents.length === 1) {
        const singleParams: any = {
          page: serverAbsPage,
          page_size: PAGE_SIZE,
          resident_id: absFilterResidents[0].id,
        };
        if (absStatusFilter !== 'ALL') singleParams.status = absStatusFilter;
        const res = await ApiClient.getTemporaryAbsences(singleParams);
        if (reqId !== absRequestSeqRef.current) return;

        setAbsences(
          (res.items || []).map((item) => ({
            ...item,
            resident_name: item.resident_name || absFilterResidents[0].full_name,
          }))
        );
        setAbsTotal(res.total || 0);
        return;
      }

      const params: any = { page: serverAbsPage, page_size: PAGE_SIZE };
      if (absStatusFilter !== 'ALL') params.status = absStatusFilter;
      if (absResidentFilter) params.resident_id = Number(absResidentFilter);
      const res = await ApiClient.getTemporaryAbsences(params);
      if (reqId !== absRequestSeqRef.current) return;

      setAbsences(res.items || []);
      setAbsTotal(res.total || 0);
    } catch (err: any) {
      if (reqId !== absRequestSeqRef.current) return;
      setAbsError(err.message || 'Không thể tải danh sách tạm vắng.');
    } finally {
      if (reqId === absRequestSeqRef.current) {
        setLoadingAbs(false);
      }
    }
  }, [
    isMultiResidentHhMode,
    serverAbsPage,
    absStatusFilter,
    absFilterHhId,
    absResidentFilter,
    absFilterResidents,
    absFilterResidentsHhId,
    absFilterResidentsError,
    loadingAbsFilterResidents,
  ]);

  const reloadAbsences = useCallback(() => {
    if (absFilterHhId && !absResidentFilter && absFilterResidentsError) {
      setAbsFilterResidentsError(null);
      setAbsError(null);
      setAbsFilterResidentsHhId('');
      setAbsResRefreshSeq((s) => s + 1);
      return;
    }
    if (isMultiResidentHhMode) {
      loadMergedHhAbsences();
    } else {
      loadServerAbsences();
    }
  }, [
    absFilterHhId,
    absResidentFilter,
    absFilterResidentsError,
    isMultiResidentHhMode,
    loadMergedHhAbsences,
    loadServerAbsences,
  ]);

  useEffect(() => {
    loadHouseholds();
  }, [loadHouseholds]);

  useEffect(() => {
    if (activeTab === 'expiring') {
      loadExpiring();
    } else if (activeTab === 'stays') {
      loadStays();
    } else if (isMultiResidentHhMode) {
      loadMergedHhAbsences();
    } else {
      loadServerAbsences();
    }
  }, [
    activeTab,
    loadExpiring,
    loadStays,
    isMultiResidentHhMode,
    loadMergedHhAbsences,
    loadServerAbsences,
  ]);

  // Load residents when filtering absences by household
  useEffect(() => {
    if (!absFilterHhId) {
      setAbsFilterResidents([]);
      setAbsFilterResidentsHhId('');
      setAbsFilterResidentsError(null);
      setAbsResidentFilter('');
      setLoadingAbsFilterResidents(false);
      return;
    }
    let cancelled = false;
    setLoadingAbsFilterResidents(true);
    setAbsFilterResidentsError(null);
    ApiClient.fetchAllPages((pageIdx, pageSize) =>
      ApiClient.getHouseholdResidents(Number(absFilterHhId), {
        page: pageIdx,
        page_size: pageSize,
      })
    )
      .then((items) => {
        if (!cancelled) {
          setAbsFilterResidents(items);
          setAbsFilterResidentsHhId(absFilterHhId);
          setAbsFilterResidentsError(null);
        }
      })
      .catch((err: any) => {
        if (!cancelled) {
          setAbsFilterResidents([]);
          setAbsFilterResidentsHhId(absFilterHhId);
          setAbsFilterResidentsError(
            err?.message || 'Không thể tải danh sách nhân khẩu của hộ gia đình đã chọn.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingAbsFilterResidents(false);
      });
    return () => {
      cancelled = true;
    };
  }, [absFilterHhId, absResRefreshSeq]);

  // Load residents when picking household in Create Temporary Absence modal
  useEffect(() => {
    if (!absModalHhId) {
      setAbsModalResidents([]);
      setAbsResidentId('');
      return;
    }
    let cancelled = false;
    setLoadingModalResidents(true);
    ApiClient.fetchAllPages((pageIdx, pageSize) =>
      ApiClient.getHouseholdResidents(Number(absModalHhId), {
        page: pageIdx,
        page_size: pageSize,
        residence_status: 'THUONG_TRU',
      })
    )
      .then((items) => {
        if (!cancelled) {
          setAbsModalResidents(items);
          setAbsResidentId(items.length > 0 ? String(items[0].id) : '');
        }
      })
      .catch(() => {
        if (!cancelled) setAbsModalResidents([]);
      })
      .finally(() => {
        if (!cancelled) setLoadingModalResidents(false);
      });
    return () => {
      cancelled = true;
    };
  }, [absModalHhId]);

  const activeHouseholds = useMemo(
    () => households.filter((h) => h.status === 'ACTIVE'),
    [households]
  );

  const staysWithApartments = useMemo(
    () => activeHouseholds.filter((h) => Boolean(h.apartment_id)),
    [activeHouseholds]
  );

  const selectedStayHousehold = stayHouseholdId
    ? householdMap.get(Number(stayHouseholdId)) || null
    : null;

  const handleCreateStay = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedStayHousehold || !selectedStayHousehold.apartment_id) {
      toastError('Vui lòng chọn hộ gia đình đang gắn căn hộ.');
      return;
    }
    if (!stayFullName.trim()) {
      toastError('Vui lòng nhập họ và tên người tạm trú.');
      return;
    }
    if (!/^[0-9]{9,12}$/.test(stayCccd.trim())) {
      toastError('Số CCCD/CMND người tạm trú bắt buộc gồm 9–12 chữ số.');
      return;
    }
    if (!stayPermanentAddr.trim()) {
      toastError('Vui lòng nhập địa chỉ thường trú gốc.');
      return;
    }
    if (!stayStartDate || !stayEndDate || stayEndDate <= stayStartDate) {
      toastError('Ngày kết thúc tạm trú phải lớn hơn ngày bắt đầu.');
      return;
    }

    setSubmittingStay(true);
    try {
      await ApiClient.createTemporaryStay({
        household_id: selectedStayHousehold.id,
        apartment_id: selectedStayHousehold.apartment_id,
        full_name: stayFullName.trim(),
        date_of_birth: stayDob || undefined,
        gender: stayGender || undefined,
        cccd: stayCccd.trim(),
        phone: stayPhone.trim() || undefined,
        permanent_address: stayPermanentAddr.trim(),
        start_date: stayStartDate,
        end_date: stayEndDate,
        note: stayNote.trim() || undefined,
      });
      success(`Đã đăng ký tạm trú cho ${stayFullName.trim()}.`);
      setCreateStayOpen(false);
      setStayFullName('');
      setStayDob('');
      setStayCccd('');
      setStayPhone('');
      setStayPermanentAddr('');
      setStayEndDate('');
      setStayNote('');
      loadStays();
      loadExpiring();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingStay(false);
    }
  };

  const handleEndStay = async (stay: TemporaryStay) => {
    if (endingStayId === stay.id) return;
    if (!window.confirm(`Xác nhận kết thúc tạm trú cho "${stay.full_name}"?`)) {
      return;
    }
    setEndingStayId(stay.id);
    try {
      await ApiClient.endTemporaryStay(stay.id);
      success(`Đã kết thúc hồ sơ tạm trú của ${stay.full_name}.`);
      loadStays();
      loadExpiring();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setEndingStayId(null);
    }
  };

  const handleCreateAbsence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!absResidentId) {
      toastError('Vui lòng chọn nhân khẩu thường trú cần đăng ký tạm vắng.');
      return;
    }
    if (!absStartDate || !absEndDate || absEndDate < absStartDate) {
      toastError('Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.');
      return;
    }

    setSubmittingAbs(true);
    try {
      await ApiClient.createTemporaryAbsence({
        resident_id: Number(absResidentId),
        start_date: absStartDate,
        end_date: absEndDate,
        destination: absDestination.trim() || undefined,
        reason: absReason.trim() || undefined,
      });
      success('Đã đăng ký tạm vắng thành công.');
      setCreateAbsOpen(false);
      setAbsModalHhId('');
      setAbsModalResidents([]);
      setAbsResidentId('');
      setAbsStartDate(getTodayISO());
      setAbsEndDate('');
      setAbsDestination('');
      setAbsReason('');
      reloadAbsences();
      loadExpiring();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingAbs(false);
    }
  };

  const handleReturnAbsence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!returnTarget || !returnedDate) {
      toastError('Vui lòng chọn ngày trở về thực tế.');
      return;
    }
    if (returnedDate < returnTarget.start_date) {
      toastError(
        `Ngày trở về thực tế không được nhỏ hơn ngày bắt đầu tạm vắng (${returnTarget.start_date}).`
      );
      return;
    }
    setSubmittingReturn(true);
    try {
      await ApiClient.returnTemporaryAbsence(returnTarget.id, returnedDate);
      success('Đã ghi nhận cư dân báo về sớm thành công.');
      setReturnTarget(null);
      reloadAbsences();
      loadExpiring();
    } catch (err: any) {
      toastError(err.message);
    } finally {
      setSubmittingReturn(false);
    }
  };

  const formatHouseholdLabel = (householdId?: number | null, fallbackCode?: string | null) => {
    if (fallbackCode) return fallbackCode;
    if (!householdId) return '---';
    const hh = householdMap.get(householdId);
    if (hh) {
      return `${hh.household_code}${hh.apartment_code ? ` (${hh.apartment_code})` : ''}`;
    }
    return `Hộ #${householdId}`;
  };

  const displayedAbsences = useMemo(() => {
    const rows =
      mergedHhAbsences !== null
        ? mergedHhAbsences.slice((absPage - 1) * PAGE_SIZE, absPage * PAGE_SIZE)
        : absences;
    return rows.map((item) => {
      if (item.household_code || !absFilterHhId || absFilterResidentsHhId !== absFilterHhId) {
        return item;
      }
      const hh = householdMap.get(Number(absFilterHhId));
      return hh?.household_code ? { ...item, household_code: hh.household_code } : item;
    });
  }, [mergedHhAbsences, absences, absPage, absFilterHhId, absFilterResidentsHhId, householdMap]);

  const isWaitingAbsResidents = Boolean(
    absFilterHhId &&
      !absResidentFilter &&
      (loadingAbsFilterResidents || absFilterResidentsHhId !== absFilterHhId)
  );
  const isAbsencesBusy = loadingAbs || isWaitingAbsResidents;
  const displayedAbsTotal = mergedHhAbsences !== null ? mergedHhAbsences.length : absTotal;
  const staysTotalPages = Math.max(1, Math.ceil(staysTotal / PAGE_SIZE));
  const absTotalPages = Math.max(1, Math.ceil(displayedAbsTotal / PAGE_SIZE));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Tạm trú & Tạm vắng</h1>
          <p className="text-xs text-slate-500 mt-1">
            Quản lý hồ sơ tạm trú, khai báo tạm vắng và theo dõi cảnh báo sắp hết hạn trước 15 ngày.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              if (activeTab === 'expiring') loadExpiring();
              else if (activeTab === 'stays') loadStays();
              else reloadAbsences();
            }}
            isLoading={loadingExpiring || loadingStays || loadingAbs || loadingAbsFilterResidents}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Làm mới
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setCreateAbsOpen(true)}
            icon={<PlaneTakeoff className="w-4 h-4" />}
          >
            Đăng ký tạm vắng
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => setCreateStayOpen(true)}
            icon={<Plus className="w-4 h-4" />}
          >
            Đăng ký tạm trú
          </Button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 bg-white p-2 rounded-2xl border border-slate-200 w-fit">
        <button
          onClick={() => setActiveTab('expiring')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
            activeTab === 'expiring'
              ? 'bg-amber-600 text-white shadow-xs'
              : 'text-slate-600 hover:bg-slate-100'
          }`}
        >
          <AlertTriangle className="w-3.5 h-3.5" />
          <span>Cảnh báo hết hạn (≤ 15 ngày)</span>
          {expiringList.length > 0 && (
            <span
              className={`px-1.5 py-0.5 rounded-full text-[10px] font-bold ${
                activeTab === 'expiring'
                  ? 'bg-white/20 text-white'
                  : 'bg-amber-100 text-amber-800'
              }`}
            >
              {expiringList.length}
            </span>
          )}
        </button>

        <button
          onClick={() => setActiveTab('stays')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
            activeTab === 'stays'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 hover:bg-slate-100'
          }`}
        >
          <UserCheck className="w-3.5 h-3.5" />
          <span>Danh sách Tạm trú</span>
        </button>

        <button
          onClick={() => setActiveTab('absences')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 ${
            activeTab === 'absences'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 hover:bg-slate-100'
          }`}
        >
          <PlaneTakeoff className="w-3.5 h-3.5" />
          <span>Danh sách Tạm vắng</span>
        </button>
      </div>

      {/* TAB 1: EXPIRING ALERTS */}
      {activeTab === 'expiring' && (
        <div className="space-y-4">
          {expiringError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <div>
                  <p className="font-bold">Không thể tải cảnh báo hết hạn</p>
                  <p className="text-rose-700 mt-0.5">{expiringError}</p>
                </div>
              </div>
              <Button size="sm" variant="outline" onClick={loadExpiring}>
                Thử lại
              </Button>
            </div>
          )}

          {!expiringError && !loadingExpiring && expiringList.length === 0 ? (
            <EmptyState
              icon={<CheckCircle2 className="w-6 h-6 text-emerald-600" />}
              title="Không có hồ sơ sắp hết hạn"
              description="Tất cả hồ sơ tạm trú và tạm vắng đang hoạt động đều còn thời hạn trên 15 ngày."
            />
          ) : (
            <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
              <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-amber-50/40">
                <div className="flex items-center gap-2 text-xs font-semibold text-amber-900">
                  <CalendarClock className="w-4 h-4 text-amber-600" />
                  <span>Các trường hợp tạm trú / tạm vắng cần nhắc gia hạn hoặc kết thúc</span>
                </div>
                <span className="text-xs font-mono text-slate-500">
                  {expiringList.length} hồ sơ
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                    <tr>
                      <th className="py-3 px-4">Loại hồ sơ</th>
                      <th className="py-3 px-4">Họ và tên</th>
                      <th className="py-3 px-4">Hộ gia đình</th>
                      <th className="py-3 px-4">Ngày hết hạn</th>
                      <th className="py-3 px-4 text-center">Cảnh báo</th>
                      <th className="py-3 px-4 text-right">Xử lý</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {expiringList.map((item) => {
                      const isOverdue = item.days_left < 0;
                      const isToday = item.days_left === 0;
                      const isUrgent = item.days_left <= 7;
                      return (
                        <tr key={`${item.stay_type}-${item.record_id}`} className="hover:bg-slate-50">
                          <td className="py-3 px-4">
                            <Badge
                              variant={item.stay_type === 'TAM_TRU' ? 'purple' : 'info'}
                              size="sm"
                            >
                              {item.stay_type === 'TAM_TRU' ? 'Tạm trú' : 'Tạm vắng'}
                            </Badge>
                          </td>
                          <td className="py-3 px-4 font-semibold text-slate-900">
                            {item.full_name}
                          </td>
                          <td className="py-3 px-4 font-mono text-slate-700">
                            {formatHouseholdLabel(item.household_id, item.household_code)}
                          </td>
                          <td className="py-3 px-4 font-mono text-slate-700">{item.end_date}</td>
                          <td className="py-3 px-4 text-center">
                            <Badge
                              variant={isOverdue || isToday || isUrgent ? 'danger' : 'warning'}
                              dot
                              size="sm"
                            >
                              {isOverdue
                                ? `Quá hạn ${Math.abs(item.days_left)} ngày`
                                : isToday
                                  ? 'Hết hạn hôm nay'
                                  : `Còn ${item.days_left} ngày`}
                            </Badge>
                          </td>
                          <td className="py-3 px-4 text-right">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                setActiveTab(item.stay_type === 'TAM_TRU' ? 'stays' : 'absences')
                              }
                            >
                              Xem danh sách
                            </Button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 2: TEMPORARY STAYS */}
      {activeTab === 'stays' && (
        <div className="space-y-4">
          {staysError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{staysError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={loadStays}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="bg-white p-3 rounded-2xl border border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={staysStatusFilter}
                onChange={(e) => {
                  setStaysStatusFilter(e.target.value);
                  setStaysPage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="ALL">Tất cả trạng thái</option>
                <option value="ACTIVE">Đang tạm trú</option>
                <option value="EXPIRED">Đã hết hạn</option>
                <option value="ENDED">Đã kết thúc</option>
              </select>

              <select
                value={staysHhFilter}
                onChange={(e) => {
                  setStaysHhFilter(e.target.value);
                  setStaysPage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="">Tất cả hộ gia đình</option>
                {households.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.household_code}
                    {h.apartment_code ? ` (${h.apartment_code})` : ''}
                    {h.head_name ? ` - ${h.head_name}` : ''}
                  </option>
                ))}
              </select>
            </div>
            <span className="text-xs font-mono text-slate-500">Tổng số: {staysTotal} hồ sơ</span>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Họ và tên</th>
                    <th className="py-3 px-4">CCCD / SĐT</th>
                    <th className="py-3 px-4">Hộ tiếp nhận</th>
                    <th className="py-3 px-4">Địa chỉ thường trú gốc</th>
                    <th className="py-3 px-4">Thời hạn tạm trú</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    <th className="py-3 px-4 text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {stays.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400">
                        {loadingStays ? 'Đang tải danh sách tạm trú...' : 'Chưa có hồ sơ tạm trú nào.'}
                      </td>
                    </tr>
                  ) : (
                    stays.map((s) => {
                      const meta = STAY_STATUS_META[s.status] || {
                        label: s.status,
                        variant: 'neutral' as const,
                      };
                      return (
                        <tr key={s.id} className="hover:bg-slate-50">
                          <td className="py-3.5 px-4">
                            <p className="font-semibold text-slate-900">{s.full_name}</p>
                            {s.note && (
                              <p className="text-[11px] text-slate-400 truncate max-w-[200px]">
                                {s.note}
                              </p>
                            )}
                          </td>
                          <td className="py-3.5 px-4 font-mono text-slate-700">
                            <p>{s.cccd}</p>
                            {s.phone && <p className="text-[11px] text-slate-400">{s.phone}</p>}
                          </td>
                          <td className="py-3.5 px-4 font-mono text-slate-700">
                            {formatHouseholdLabel(s.household_id, s.household_code)}
                          </td>
                          <td className="py-3.5 px-4 text-slate-600 max-w-xs">
                            {s.permanent_address}
                          </td>
                          <td className="py-3.5 px-4 font-mono text-slate-700">
                            {s.start_date} → {s.end_date}
                          </td>
                          <td className="py-3.5 px-4 text-center">
                            <Badge variant={meta.variant} dot size="sm">
                              {meta.label}
                            </Badge>
                          </td>
                          <td className="py-3.5 px-4 text-right">
                            {s.status === 'ACTIVE' && (
                              <button
                                type="button"
                                disabled={endingStayId === s.id}
                                onClick={() => handleEndStay(s)}
                                className="text-[11px] font-semibold text-rose-600 hover:text-rose-800 px-2.5 py-1 rounded-lg hover:bg-rose-50 transition disabled:opacity-50"
                              >
                                {endingStayId === s.id ? 'Đang kết thúc...' : 'Kết thúc tạm trú'}
                              </button>
                            )}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {staysTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {staysPage} / {staysTotalPages}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={staysPage <= 1 || loadingStays}
                    onClick={() => setStaysPage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={staysPage >= staysTotalPages || loadingStays}
                    onClick={() => setStaysPage((p) => Math.min(staysTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: TEMPORARY ABSENCES */}
      {activeTab === 'absences' && (
        <div className="space-y-4">
          {absError && (
            <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
                <span>{absError}</span>
              </div>
              <Button size="sm" variant="outline" onClick={reloadAbsences}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="bg-white p-3 rounded-2xl border border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={absStatusFilter}
                onChange={(e) => {
                  absRequestSeqRef.current += 1;
                  setAbsStatusFilter(e.target.value);
                  setMergedHhAbsences(null);
                  setAbsPage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="ALL">Tất cả trạng thái</option>
                <option value="ACTIVE">Đang tạm vắng</option>
                <option value="RETURNED">Đã trở về</option>
                <option value="ENDED">Đã kết thúc</option>
              </select>

              <select
                value={absFilterHhId}
                onChange={(e) => {
                  const nextHh = e.target.value;
                  absRequestSeqRef.current += 1;
                  setAbsFilterHhId(nextHh);
                  setAbsResidentFilter('');
                  setAbsFilterResidents([]);
                  setAbsFilterResidentsHhId('');
                  setAbsFilterResidentsError(null);
                  setMergedHhAbsences(null);
                  setAbsences([]);
                  setAbsTotal(0);
                  setAbsError(null);
                  setAbsPage(1);
                }}
                className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="">Lọc theo hộ gia đình (Tất cả)</option>
                {households.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.household_code}
                    {h.apartment_code ? ` (${h.apartment_code})` : ''}
                  </option>
                ))}
              </select>

              {absFilterHhId && (
                <select
                  value={absResidentFilter}
                  disabled={isWaitingAbsResidents || Boolean(absFilterResidentsError)}
                  onChange={(e) => {
                    absRequestSeqRef.current += 1;
                    setAbsResidentFilter(e.target.value);
                    setMergedHhAbsences(null);
                    setAbsences([]);
                    setAbsTotal(0);
                    setAbsPage(1);
                  }}
                  className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100 disabled:bg-slate-100 disabled:text-slate-400 disabled:cursor-not-allowed"
                >
                  <option value="">
                    {isWaitingAbsResidents
                      ? 'Đang tải nhân khẩu trong hộ...'
                      : absFilterResidentsError
                        ? 'Lỗi tải nhân khẩu trong hộ'
                        : 'Tất cả nhân khẩu trong hộ'}
                  </option>
                  {absFilterResidentsHhId === absFilterHhId &&
                    !absFilterResidentsError &&
                    absFilterResidents.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.full_name} {r.cccd ? `(${r.cccd})` : ''}
                      </option>
                    ))}
                </select>
              )}
            </div>
            <span className="text-xs font-mono text-slate-500">
              {isAbsencesBusy
                ? 'Đang tải danh sách...'
                : absError
                  ? 'Không thể tải dữ liệu'
                  : `Tổng số: ${displayedAbsTotal} hồ sơ`}
            </span>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Nhân khẩu</th>
                    <th className="py-3 px-4">Thời hạn tạm vắng</th>
                    <th className="py-3 px-4">Nơi đến</th>
                    <th className="py-3 px-4">Lý do</th>
                    <th className="py-3 px-4">Ngày báo về</th>
                    <th className="py-3 px-4 text-center">Trạng thái</th>
                    <th className="py-3 px-4 text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {displayedAbsences.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400">
                        {loadingAbs ||
                        (absFilterHhId &&
                          !absResidentFilter &&
                          (loadingAbsFilterResidents || absFilterResidentsHhId !== absFilterHhId))
                          ? 'Đang tải danh sách tạm vắng...'
                          : absError
                            ? 'Không thể tải danh sách tạm vắng.'
                            : 'Chưa có hồ sơ tạm vắng nào.'}
                      </td>
                    </tr>
                  ) : (
                    displayedAbsences.map((a) => {
                      const meta = ABSENCE_STATUS_META[a.status] || {
                        label: a.status,
                        variant: 'neutral' as const,
                      };
                      return (
                        <tr key={a.id} className="hover:bg-slate-50">
                          <td className="py-3.5 px-4 font-semibold text-slate-900">
                            {a.resident_name || `Nhân khẩu #${a.resident_id}`}
                            {a.household_code && (
                              <span className="ml-1.5 font-mono text-[11px] font-normal text-slate-500">
                                ({a.household_code})
                              </span>
                            )}
                          </td>
                          <td className="py-3.5 px-4 font-mono text-slate-700">
                            {a.start_date} → {a.end_date}
                          </td>
                          <td className="py-3.5 px-4 text-slate-700">{a.destination || '---'}</td>
                          <td className="py-3.5 px-4 text-slate-600">{a.reason || '---'}</td>
                          <td className="py-3.5 px-4 font-mono text-slate-600">
                            {a.returned_date || '---'}
                          </td>
                          <td className="py-3.5 px-4 text-center">
                            <Badge variant={meta.variant} dot size="sm">
                              {meta.label}
                            </Badge>
                          </td>
                          <td className="py-3.5 px-4 text-right">
                            {a.status === 'ACTIVE' && (
                              <button
                                onClick={() => {
                                  setReturnTarget(a);
                                  setReturnedDate(getTodayISO());
                                }}
                                className="text-[11px] font-semibold text-emerald-600 hover:text-emerald-800 px-2.5 py-1 rounded-lg hover:bg-emerald-50 transition inline-flex items-center gap-1"
                              >
                                <Clock className="w-3 h-3" />
                                <span>Báo về sớm</span>
                              </button>
                            )}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {absTotalPages > 1 && (
              <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {absPage} / {absTotalPages}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={absPage <= 1 || loadingAbs}
                    onClick={() => setAbsPage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={absPage >= absTotalPages || loadingAbs}
                    onClick={() => setAbsPage((p) => Math.min(absTotalPages, p + 1))}
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Modal: Đăng ký Tạm trú */}
      <Modal
        isOpen={createStayOpen}
        onClose={() => setCreateStayOpen(false)}
        size="lg"
        title="Đăng ký tạm trú mới"
        description="Khai báo thông tin khách/người thuê đến ở tạm thời tại căn hộ."
      >
        <form onSubmit={handleCreateStay} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Hộ gia đình & Căn hộ tiếp nhận <span className="text-rose-500">*</span>
            </label>
            <select
              value={stayHouseholdId}
              onChange={(e) => setStayHouseholdId(e.target.value)}
              required
              className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              <option value="">-- Chọn hộ gia đình đang gắn căn hộ --</option>
              {staysWithApartments.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.household_code} • Căn {h.apartment_code}
                  {h.head_name ? ` - Chủ hộ: ${h.head_name}` : ''}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Họ và tên người tạm trú"
              placeholder="Ví dụ: Trần Văn C"
              value={stayFullName}
              onChange={(e) => setStayFullName(e.target.value)}
              required
            />
            <Input
              label="Số CCCD/CMND"
              placeholder="9–12 chữ số"
              value={stayCccd}
              onChange={(e) => setStayCccd(e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Input
              label="Ngày sinh"
              type="date"
              value={stayDob}
              onChange={(e) => setStayDob(e.target.value)}
            />
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Giới tính</label>
              <select
                value={stayGender}
                onChange={(e) => setStayGender(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="NAM">Nam</option>
                <option value="NU">Nữ</option>
                <option value="KHAC">Khác</option>
              </select>
            </div>
            <Input
              label="Số điện thoại"
              placeholder="0912345678"
              value={stayPhone}
              onChange={(e) => setStayPhone(e.target.value)}
            />
          </div>

          <Input
            label="Địa chỉ thường trú gốc"
            placeholder="Số nhà, xã/phường, tỉnh/thành phố theo hộ khẩu..."
            value={stayPermanentAddr}
            onChange={(e) => setStayPermanentAddr(e.target.value)}
            required
          />

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Từ ngày"
              type="date"
              value={stayStartDate}
              onChange={(e) => setStayStartDate(e.target.value)}
              required
            />
            <Input
              label="Đến ngày"
              type="date"
              value={stayEndDate}
              onChange={(e) => setStayEndDate(e.target.value)}
              required
            />
          </div>

          <Input
            label="Ghi chú"
            placeholder="Mục đích lưu trú, mối quan hệ với chủ hộ..."
            value={stayNote}
            onChange={(e) => setStayNote(e.target.value)}
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setCreateStayOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit" isLoading={submittingStay}>
              Xác nhận đăng ký
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Đăng ký Tạm vắng */}
      <Modal
        isOpen={createAbsOpen}
        onClose={() => setCreateAbsOpen(false)}
        title="Đăng ký tạm vắng"
        description="Ghi nhận nhân khẩu thường trú đi công tác, học tập hoặc tạm vắng dài ngày."
      >
        <form onSubmit={handleCreateAbsence} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Chọn hộ gia đình <span className="text-rose-500">*</span>
            </label>
            <select
              value={absModalHhId}
              onChange={(e) => setAbsModalHhId(e.target.value)}
              required
              className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              <option value="">-- Chọn hộ gia đình --</option>
              {activeHouseholds.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.household_code}
                  {h.apartment_code ? ` • Căn ${h.apartment_code}` : ''}
                  {h.head_name ? ` - ${h.head_name}` : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Nhân khẩu thường trú <span className="text-rose-500">*</span>
            </label>
            <select
              value={absResidentId}
              onChange={(e) => setAbsResidentId(e.target.value)}
              required
              disabled={!absModalHhId || loadingModalResidents}
              className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
            >
              {loadingModalResidents ? (
                <option value="">Đang tải nhân khẩu...</option>
              ) : absModalResidents.length === 0 ? (
                <option value="">-- Không có nhân khẩu thường trú --</option>
              ) : (
                absModalResidents.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.full_name} {r.cccd ? `(${r.cccd})` : ''}
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Ngày bắt đầu"
              type="date"
              value={absStartDate}
              onChange={(e) => setAbsStartDate(e.target.value)}
              required
            />
            <Input
              label="Ngày dự kiến về"
              type="date"
              value={absEndDate}
              onChange={(e) => setAbsEndDate(e.target.value)}
              required
            />
          </div>

          <Input
            label="Nơi đến"
            placeholder="Địa phương, cơ quan công tác, trường học..."
            value={absDestination}
            onChange={(e) => setAbsDestination(e.target.value)}
          />

          <Input
            label="Lý do tạm vắng"
            placeholder="Ví dụ: Đi công tác dài hạn, du học..."
            value={absReason}
            onChange={(e) => setAbsReason(e.target.value)}
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setCreateAbsOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit" isLoading={submittingAbs}>
              Lưu khai báo tạm vắng
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Báo về sớm */}
      {returnTarget && (
        <Modal
          isOpen={true}
          onClose={() => setReturnTarget(null)}
          title="Ghi nhận cư dân báo về"
          description={`Khôi phục trạng thái thường trú cho ${
            returnTarget.resident_name || `nhân khẩu #${returnTarget.resident_id}`
          }.`}
        >
          <form onSubmit={handleReturnAbsence} className="space-y-4">
            <Input
              label="Ngày trở về thực tế"
              type="date"
              min={returnTarget.start_date}
              value={returnedDate}
              onChange={(e) => setReturnedDate(e.target.value)}
              required
            />
            <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
              <Button variant="outline" type="button" onClick={() => setReturnTarget(null)}>
                Hủy
              </Button>
              <Button variant="success" type="submit" isLoading={submittingReturn}>
                Xác nhận đã trở về
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
