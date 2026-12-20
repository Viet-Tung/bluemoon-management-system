import React, { useEffect, useState, useCallback } from 'react';
import { createPortal } from 'react-dom';
import {
  Users,
  Plus,
  RefreshCw,
  AlertCircle,
  Search,
  Pencil,
  Trash2,
  Eye,
  FileSpreadsheet,
  UserCheck,
  Building2,
  History,
  Printer,
  FileText,
} from 'lucide-react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ApiClient } from '../../api';
import {
  Household,
  ResidencyEvent,
  ResidencyEventCreateType,
  ResidencyEventType,
  Resident,
} from '../../types';
import { getTodayISO } from '../../utils/format';
import { useAuth } from '../../context/useAuth';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { ExcelImportModal } from '../../components/common/ExcelImportModal';
import { useToast } from '../../context/useToast';

const EVENT_TYPE_META: Record<
  ResidencyEventType,
  { label: string; variant: 'info' | 'warning' | 'danger' | 'success' | 'purple' | 'neutral' }
> = {
  CHUYEN_DEN: { label: 'Chuyển đến', variant: 'info' },
  CHUYEN_DI: { label: 'Chuyển đi', variant: 'neutral' },
  SINH: { label: 'Mới sinh', variant: 'success' },
  QUA_DOI: { label: 'Qua đời', variant: 'danger' },
  TAM_TRU: { label: 'Tạm trú', variant: 'purple' },
  TAM_VANG: { label: 'Tạm vắng', variant: 'warning' },
  TRO_VE: { label: 'Trở về', variant: 'success' },
};

const PAGE_SIZE = 20;

const calculateAge = (dobStr: string): number | null => {
  if (!dobStr) return null;
  const dob = new Date(dobStr);
  if (isNaN(dob.getTime())) return null;
  const today = new Date();
  let age = today.getFullYear() - dob.getFullYear();
  const m = today.getMonth() - dob.getMonth();
  if (m < 0 || (m === 0 && today.getDate() < dob.getDate())) {
    age--;
  }
  return age;
};

export const ResidentsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const isBqt = hasRole('BQT');
  const navigate = useNavigate();
  const { success, error: toastError } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  // Households list & selected household
  const [households, setHouseholds] = useState<Household[]>([]);
  const [hhSearch, setHhSearch] = useState('');
  const [debouncedHhSearch, setDebouncedHhSearch] = useState('');
  const [selectedHouseholdId, setSelectedHouseholdId] = useState<number | null>(() => {
    const param = searchParams.get('household_id');
    return param ? Number(param) : null;
  });
  const [selectedHousehold, setSelectedHousehold] = useState<Household | null>(null);

  // Residents list state
  const [residents, setResidents] = useState<Resident[]>([]);
  const [totalResidents, setTotalResidents] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [includeDeleted, setIncludeDeleted] = useState(false);

  const [loadingHouseholds, setLoadingHouseholds] = useState(false);
  const [loadingResidents, setLoadingResidents] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Import Excel modal (BQT only)
  const [importOpen, setImportOpen] = useState(
    () => isBqt && searchParams.get('import') === '1'
  );

  // Create Resident Modal
  const [addOpen, setAddOpen] = useState(false);
  const [fullName, setFullName] = useState('');
  const [dob, setDob] = useState('1995-01-01');
  const [gender, setGender] = useState('NAM');
  const [cccd, setCccd] = useState('');
  const [noCccdReason, setNoCccdReason] = useState('');
  const [permanentAddress, setPermanentAddress] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [relationship, setRelationship] = useState('');
  const [isHead, setIsHead] = useState(false);
  const [recordArrivalEvent, setRecordArrivalEvent] = useState(false);
  const [arrivalEventType, setArrivalEventType] = useState<'CHUYEN_DEN' | 'SINH'>('CHUYEN_DEN');
  const [arrivalEventDate, setArrivalEventDate] = useState(() => getTodayISO());
  const [arrivalEventReason, setArrivalEventReason] = useState('');

  // Edit Resident Modal
  const [editOpen, setEditOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<Resident | null>(null);
  const [editName, setEditName] = useState('');
  const [editDob, setEditDob] = useState('');
  const [editGender, setEditGender] = useState('NAM');
  const [editCccd, setEditCccd] = useState('');
  const [editNoCccdReason, setEditNoCccdReason] = useState('');
  const [editPermanentAddress, setEditPermanentAddress] = useState('');
  const [editPhone, setEditPhone] = useState('');
  const [editEmail, setEditEmail] = useState('');
  const [editRelationship, setEditRelationship] = useState('');

  // Household Residency Events Modal (US-10 / AC-10.1)
  const [hhEventsOpen, setHhEventsOpen] = useState(false);
  const [hhEvents, setHhEvents] = useState<ResidencyEvent[]>([]);
  const [hhEventsTotal, setHhEventsTotal] = useState(0);
  const [hhEventsPage, setHhEventsPage] = useState(1);
  const [loadingHhEvents, setLoadingHhEvents] = useState(false);
  const [hhEventsError, setHhEventsError] = useState<string | null>(null);

  // Detail Modal
  const [detailResident, setDetailResident] = useState<Resident | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Delete Resident Modal
  const [deleteTarget, setDeleteTarget] = useState<Resident | null>(null);
  const [deleteReason, setDeleteReason] = useState('');

  // Residency Events Modal (US-07, US-11)
  const [eventsTarget, setEventsTarget] = useState<Resident | null>(null);
  const [eventsList, setEventsList] = useState<ResidencyEvent[]>([]);
  const [loadingEvents, setLoadingEvents] = useState(false);
  const [eventsError, setEventsError] = useState<string | null>(null);
  const [newEventType, setNewEventType] = useState<ResidencyEventCreateType>('CHUYEN_DI');
  const [newEventDate, setNewEventDate] = useState(() => getTodayISO());
  const [newEventReason, setNewEventReason] = useState('');
  const [submittingEvent, setSubmittingEvent] = useState(false);

  const [hasAutoSelected, setHasAutoSelected] = useState(false);

  // Sync URL parameter when household_id changes externally (e.g., from Omnibox)
  useEffect(() => {
    const paramId = searchParams.get('household_id');
    if (!paramId) return;
    const parsed = Number(paramId);
    if (isNaN(parsed)) return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) {
        setHasAutoSelected(true);
        setSelectedHouseholdId(parsed);
        setPage(1);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [searchParams]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedHhSearch(hhSearch.trim());
    }, 300);
    return () => clearTimeout(timer);
  }, [hhSearch]);

  const loadHouseholds = useCallback(async () => {
    setLoadingHouseholds(true);
    try {
      const items = await ApiClient.fetchAllPages((pageIdx, pageSize) =>
        ApiClient.getHouseholds({
          page: pageIdx,
          page_size: pageSize,
          q: debouncedHhSearch || undefined,
        })
      );
      setHouseholds(items);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải danh sách hộ gia đình.');
    } finally {
      setLoadingHouseholds(false);
    }
  }, [debouncedHhSearch, toastError]);

  useEffect(() => {
    if (
      !hasAutoSelected &&
      !selectedHouseholdId &&
      !searchParams.get('household_id') &&
      households.length > 0
    ) {
      const firstActive = households.find((h) => h.status === 'ACTIVE') || households[0];
      let cancelled = false;
      Promise.resolve().then(() => {
        if (!cancelled) {
          setSelectedHouseholdId(firstActive.id);
          setHasAutoSelected(true);
        }
      });
      return () => {
        cancelled = true;
      };
    }
  }, [hasAutoSelected, selectedHouseholdId, searchParams, households]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadHouseholds();
    });
    return () => {
      cancelled = true;
    };
  }, [loadHouseholds]);

  const loadSelectedHouseholdInfo = useCallback(async () => {
    if (!selectedHouseholdId) {
      setSelectedHousehold(null);
      return;
    }
    const found = households.find((h) => h.id === selectedHouseholdId);
    if (found) {
      setSelectedHousehold(found);
      return;
    }
    try {
      const hh = await ApiClient.getHousehold(selectedHouseholdId);
      setSelectedHousehold(hh);
    } catch {
      setSelectedHousehold(null);
    }
  }, [selectedHouseholdId, households]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadSelectedHouseholdInfo();
    });
    return () => {
      cancelled = true;
    };
  }, [loadSelectedHouseholdInfo]);

  const loadResidents = useCallback(async () => {
    if (!selectedHouseholdId) {
      setResidents([]);
      setTotalResidents(0);
      return;
    }
    setLoadingResidents(true);
    setErrorMessage(null);
    try {
      const res = await ApiClient.getHouseholdResidents(selectedHouseholdId, {
        page,
        page_size: PAGE_SIZE,
        residence_status: statusFilter !== 'ALL' ? statusFilter : undefined,
        include_deleted: isBqt ? includeDeleted : undefined,
      });
      setResidents(res.items || []);
      setTotalResidents(res.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải danh sách nhân khẩu của hộ.';
      setErrorMessage(msg);
      toastError(msg);
    } finally {
      setLoadingResidents(false);
    }
  }, [selectedHouseholdId, page, statusFilter, includeDeleted, isBqt, toastError]);

  const loadHouseholdEvents = useCallback(async () => {
    if (!selectedHouseholdId || !hhEventsOpen) return;
    setLoadingHhEvents(true);
    setHhEventsError(null);
    try {
      const res = await ApiClient.getHouseholdEvents(selectedHouseholdId, {
        page: hhEventsPage,
        page_size: PAGE_SIZE,
      });
      setHhEvents(res.items || []);
      setHhEventsTotal(res.total || 0);
    } catch (err: any) {
      setHhEventsError(err.message || 'Không thể tải lịch sử biến động của hộ gia đình.');
    } finally {
      setLoadingHhEvents(false);
    }
  }, [selectedHouseholdId, hhEventsOpen, hhEventsPage]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadHouseholdEvents();
    });
    return () => {
      cancelled = true;
    };
  }, [loadHouseholdEvents]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadResidents();
    });
    return () => {
      cancelled = true;
    };
  }, [loadResidents]);

  const handleSelectHousehold = (idStr: string) => {
    const id = idStr ? Number(idStr) : null;
    setHasAutoSelected(true);
    setSelectedHouseholdId(id);
    setPage(1);
    if (id) {
      setSearchParams({ household_id: String(id) });
    } else {
      setSearchParams({});
    }
  };

  const resetAddForm = () => {
    setFullName('');
    setDob('1995-01-01');
    setGender('NAM');
    setCccd('');
    setNoCccdReason('');
    setPermanentAddress('');
    setPhone('');
    setEmail('');
    setRelationship('');
    setIsHead(false);
    setRecordArrivalEvent(false);
    setArrivalEventType('CHUYEN_DEN');
    setArrivalEventDate(getTodayISO());
    setArrivalEventReason('');
  };

  const handleAddResident = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedHouseholdId) return;

    const age = calculateAge(dob);
    const trimmedCccd = cccd.trim();
    const trimmedNoCccdReason = noCccdReason.trim();
    const trimmedPermAddr = permanentAddress.trim();
    const trimmedRel = relationship.trim() || (isHead ? 'Chủ hộ' : '');

    if (!trimmedPermAddr) {
      toastError('Vui lòng nhập địa chỉ thường trú.');
      return;
    }
    if (!trimmedRel) {
      toastError('Vui lòng nhập quan hệ với chủ hộ.');
      return;
    }

    if (age !== null && age >= 14) {
      if (!/^([0-9]{9}|[0-9]{12})$/.test(trimmedCccd)) {
        toastError('Nhân khẩu từ 14 tuổi trở lên bắt buộc nhập CCCD/CMND hợp lệ (9 hoặc 12 chữ số).');
        return;
      }
    } else if (trimmedCccd) {
      if (!/^([0-9]{9}|[0-9]{12})$/.test(trimmedCccd)) {
        toastError('CCCD/CMND phải gồm 9 hoặc 12 chữ số.');
        return;
      }
    } else if (!trimmedNoCccdReason) {
      toastError('Trẻ dưới 14 tuổi chưa có CCCD cần nhập lý do chưa có CCCD.');
      return;
    }

    if (recordArrivalEvent) {
      if (!arrivalEventDate || (dob && arrivalEventDate < dob)) {
        toastError('Ngày hiệu lực biến động không được nhỏ hơn ngày sinh.');
        return;
      }
      if (!arrivalEventReason.trim()) {
        toastError('Vui lòng nhập lý do biến động kèm theo.');
        return;
      }
    }

    try {
      await ApiClient.createResident(selectedHouseholdId, {
        full_name: fullName.trim(),
        date_of_birth: dob,
        gender,
        cccd: trimmedCccd || null,
        no_cccd_reason: trimmedCccd ? null : trimmedNoCccdReason || null,
        permanent_address: trimmedPermAddr,
        phone: phone.trim() || undefined,
        email: email.trim() || undefined,
        relationship_to_head: trimmedRel,
        is_head: isHead,
        arrival_event: recordArrivalEvent
          ? {
              event_type: arrivalEventType,
              effective_date: arrivalEventDate,
              reason: arrivalEventReason.trim(),
            }
          : undefined,
      });
      success(`Đã thêm nhân khẩu "${fullName.trim()}" vào hộ gia đình!`);
      setAddOpen(false);
      resetAddForm();
      loadResidents();
      loadHouseholds();
    } catch (err: any) {
      toastError(err.message);
    }
  };

  const handleEditResident = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;

    const age = calculateAge(editDob);
    const trimmedCccd = editCccd.trim();
    const trimmedNoCccdReason = editNoCccdReason.trim();

    if (age !== null && age >= 14) {
      if (!/^([0-9]{9}|[0-9]{12})$/.test(trimmedCccd)) {
        toastError('Nhân khẩu từ 14 tuổi trở lên bắt buộc nhập CCCD/CMND hợp lệ (9 hoặc 12 chữ số).');
        return;
      }
    } else if (trimmedCccd) {
      if (!/^([0-9]{9}|[0-9]{12})$/.test(trimmedCccd)) {
        toastError('CCCD/CMND phải gồm 9 hoặc 12 chữ số.');
        return;
      }
    } else if (!trimmedNoCccdReason) {
      toastError('Trẻ dưới 14 tuổi chưa có CCCD cần nhập lý do chưa có CCCD.');
      return;
    }

    try {
      await ApiClient.updateResident(editTarget.id, {
        full_name: editName.trim(),
        date_of_birth: editDob,
        gender: editGender,
        cccd:
          (age !== null && age < 14) || trimmedCccd !== (editTarget.cccd || '')
            ? trimmedCccd || null
            : undefined,
        no_cccd_reason: trimmedCccd ? null : trimmedNoCccdReason || null,
        permanent_address: editPermanentAddress.trim() || undefined,
        phone: editPhone.trim(),
        email: editEmail.trim(),
        relationship_to_head: editRelationship.trim(),
      });
      success(`Đã cập nhật thông tin nhân khẩu "${editName.trim()}"!`);
      setEditOpen(false);
      setEditTarget(null);
      loadResidents();
      loadHouseholds();
    } catch (err: any) {
      toastError(err.message);
    }
  };

  const handleOpenDetail = async (id: number) => {
    setLoadingDetail(true);
    try {
      const detail = await ApiClient.getResident(id);
      setDetailResident(detail);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải chi tiết nhân khẩu.');
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleDeleteResident = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!deleteTarget) return;
    try {
      await ApiClient.deleteResident(deleteTarget.id, deleteReason.trim() || undefined);
      success(`Đã xóa nhân khẩu "${deleteTarget.full_name}" khỏi danh sách hiện hành.`);
      setDeleteTarget(null);
      setDeleteReason('');
      loadResidents();
      loadHouseholds();
    } catch (err: any) {
      toastError(err.message);
    }
  };

  const fetchResidentEventsAll = (residentId: number) =>
    ApiClient.fetchAllPages((page, pageSize) =>
      ApiClient.getResidentEvents(residentId, { page, page_size: pageSize })
    );

  const handleReloadEvents = async (residentId: number) => {
    setLoadingEvents(true);
    setEventsError(null);
    try {
      const [list, refreshedResident] = await Promise.all([
        fetchResidentEventsAll(residentId),
        ApiClient.getResident(residentId).catch(() => null),
      ]);
      const sorted = [...list].sort(
        (a, b) => b.effective_date.localeCompare(a.effective_date) || b.id - a.id
      );
      setEventsList(sorted);
      if (refreshedResident) {
        setEventsTarget((curr) =>
          curr && curr.id === residentId ? refreshedResident : curr
        );
      }
    } catch (err: any) {
      setEventsError(err.message || 'Không thể tải lịch sử biến động cư trú.');
    } finally {
      setLoadingEvents(false);
    }
  };

  const handleOpenEventsModal = async (r: Resident) => {
    setEventsTarget(r);
    setEventsList([]);
    setEventsError(null);
    setNewEventType('CHUYEN_DI');
    setNewEventDate(getTodayISO());
    setNewEventReason('');
    setLoadingEvents(true);
    try {
      const list = await fetchResidentEventsAll(r.id);
      const sorted = [...list].sort(
        (a, b) => b.effective_date.localeCompare(a.effective_date) || b.id - a.id
      );
      setEventsList(sorted);
    } catch (err: any) {
      setEventsError(err.message || 'Không thể tải lịch sử biến động cư trú.');
    } finally {
      setLoadingEvents(false);
    }
  };

  const handleCreateEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!eventsTarget || submittingEvent) return;
    if (!newEventReason.trim()) {
      toastError('Vui lòng nhập lý do biến động cư trú.');
      return;
    }
    setSubmittingEvent(true);
    try {
      await ApiClient.createResidentEvent(eventsTarget.id, {
        event_type: newEventType,
        effective_date: newEventDate,
        reason: newEventReason.trim(),
      });

      setNewEventReason('');

      try {
        const [list, refreshedResident] = await Promise.all([
          fetchResidentEventsAll(eventsTarget.id),
          ApiClient.getResident(eventsTarget.id).catch(() => null),
        ]);
        const sorted = [...list].sort(
          (a, b) => b.effective_date.localeCompare(a.effective_date) || b.id - a.id
        );
        setEventsList(sorted);
        setEventsError(null);
        if (refreshedResident) {
          setEventsTarget(refreshedResident);
        }
        loadResidents();
        loadHouseholds();
        success(
          `Đã ghi nhận biến động cho "${(refreshedResident || eventsTarget).full_name}".`
        );
      } catch (refreshErr: any) {
        const partialMsg = `Đã ghi nhận biến động cho "${eventsTarget.full_name}", nhưng chưa thể làm mới danh sách lịch sử (${
          refreshErr?.message || 'lỗi kết nối'
        }).`;
        setEventsError(partialMsg);
        toastError(partialMsg);
        loadResidents();
        loadHouseholds();
      }
    } catch (err: any) {
      toastError(err.message || 'Không thể ghi nhận biến động cư trú.');
    } finally {
      setSubmittingEvent(false);
    }
  };

  const getGenderLabel = (g: string) => {
    switch (g) {
      case 'NAM':
        return 'Nam';
      case 'NU':
        return 'Nữ';
      case 'KHAC':
        return 'Khác';
      default:
        return g;
    }
  };

  const getStatusBadge = (r: Resident) => {
    if (r.is_deleted) {
      return <Badge variant="danger" size="sm">Đã xóa</Badge>;
    }
    switch (r.residence_status) {
      case 'THUONG_TRU':
        return <Badge variant="thuong_tru" dot size="sm">Thường trú</Badge>;
      case 'TAM_VANG':
        return <Badge variant="tam_vang" dot size="sm">Tạm vắng</Badge>;
      case 'DA_CHUYEN_DI':
        return <Badge variant="neutral" dot size="sm">Đã chuyển đi</Badge>;
      case 'DA_QUA_DOI':
        return <Badge variant="neutral" dot size="sm">Đã qua đời</Badge>;
      default:
        return <Badge size="sm">{r.residence_status}</Badge>;
    }
  };

  const addAge = calculateAge(dob);
  const editAge = calculateAge(editDob);
  const totalPages = Math.max(1, Math.ceil(totalResidents / PAGE_SIZE));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <Users className="w-6 h-6 text-blue-600" />
            <span>Quản lý Nhân khẩu & Nhập liệu Excel</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Tra cứu, bổ sung, chỉnh sửa hồ sơ nhân khẩu theo hộ gia đình và nhập danh sách hàng loạt từ Excel.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              loadHouseholds();
              loadResidents();
            }}
            isLoading={loadingResidents || loadingHouseholds}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Làm mới
          </Button>
          {isBqt && (
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={() => navigate('/police-report')}
                icon={<FileText className="w-3.5 h-3.5 text-indigo-600" />}
              >
                Báo cáo nhân khẩu định kỳ
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={!selectedHouseholdId}
                onClick={() => {
                  setHhEventsPage(1);
                  setHhEventsOpen(true);
                }}
                icon={<History className="w-3.5 h-3.5 text-indigo-600" />}
              >
                Lịch sử biến động hộ
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setImportOpen(true)}
                icon={<FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />}
              >
                Nhập từ Excel (.xlsx)
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={!selectedHouseholdId}
                onClick={() => {
                  resetAddForm();
                  setAddOpen(true);
                }}
                icon={<Plus className="w-3.5 h-3.5" />}
              >
                Thêm nhân khẩu
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Household Selector & Summary */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <Input
            label="Tìm nhanh hộ gia đình"
            placeholder="Nhập mã hộ, tên chủ hộ, SĐT..."
            value={hhSearch}
            onChange={(e) => setHhSearch(e.target.value)}
            icon={<Search className="w-4 h-4" />}
          />

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Chọn hộ gia đình
            </label>
            <select
              value={selectedHouseholdId || ''}
              onChange={(e) => handleSelectHousehold(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              <option value="">-- Chọn hộ gia đình cần xem --</option>
              {households.map((hh) => (
                <option key={hh.id} value={hh.id}>
                  {hh.household_code} {hh.apartment_code ? `(${hh.apartment_code})` : ''} -{' '}
                  {hh.head_name || 'Chưa rõ chủ hộ'} [{hh.member_count} người]
                </option>
              ))}
            </select>
          </div>
        </div>

        {selectedHousehold && (
          <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div>
              <span className="text-slate-400 block text-[11px]">Mã hộ gia đình</span>
              <span className="font-mono font-bold text-blue-700">
                {selectedHousehold.household_code}
              </span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Căn hộ đang ở</span>
              <span className="font-semibold text-slate-800 flex items-center gap-1">
                <Building2 className="w-3.5 h-3.5 text-slate-400" />
                {selectedHousehold.apartment_code || 'Chưa gán'}
              </span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Chủ hộ đại diện</span>
              <span className="font-semibold text-slate-800 flex items-center gap-1">
                <UserCheck className="w-3.5 h-3.5 text-blue-600" />
                {selectedHousehold.head_name || 'Chưa khai báo'}
              </span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Trạng thái & Quy mô</span>
              <div className="flex items-center gap-2 mt-0.5">
                <Badge
                  variant={selectedHousehold.status === 'ACTIVE' ? 'success' : 'danger'}
                  size="sm"
                >
                  {selectedHousehold.status === 'ACTIVE' ? 'Đang ở' : 'Đã dừng'}
                </Badge>
                <span className="font-semibold text-slate-700">
                  {selectedHousehold.member_count} nhân khẩu
                </span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Error Banner */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
            <div>
              <p className="font-bold">Không thể tải dữ liệu nhân khẩu</p>
              <p className="text-rose-700 mt-0.5">{errorMessage}</p>
            </div>
          </div>
          <Button size="sm" variant="outline" onClick={loadResidents}>
            Thử lại
          </Button>
        </div>
      )}

      {/* Residents Filters */}
      <div className="bg-white p-3 rounded-2xl border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
          >
            <option value="ALL">Tất cả trạng thái cư trú</option>
            <option value="THUONG_TRU">Thường trú</option>
            <option value="TAM_VANG">Tạm vắng</option>
            <option value="DA_CHUYEN_DI">Đã chuyển đi</option>
            <option value="DA_QUA_DOI">Đã qua đời</option>
          </select>

          {isBqt && (
            <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={includeDeleted}
                onChange={(e) => {
                  setIncludeDeleted(e.target.checked);
                  setPage(1);
                }}
                className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              <span>Hiển thị nhân khẩu đã xóa</span>
            </label>
          )}
        </div>

        <span className="text-xs text-slate-500 font-mono">
          Tổng số nhân khẩu: {totalResidents}
        </span>
      </div>

      {/* Residents Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Họ và tên</th>
                <th className="py-3 px-4">Ngày sinh</th>
                <th className="py-3 px-4">Giới tính</th>
                <th className="py-3 px-4">Số CCCD/CMND</th>
                <th className="py-3 px-4">Liên hệ</th>
                <th className="py-3 px-4">Quan hệ</th>
                <th className="py-3 px-4 text-center">Trạng thái</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {!selectedHouseholdId ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-400">
                    Vui lòng chọn một hộ gia đình để xem danh sách nhân khẩu.
                  </td>
                </tr>
              ) : residents.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-400">
                    {loadingResidents
                      ? 'Đang tải danh sách nhân khẩu...'
                      : 'Chưa có nhân khẩu nào trong hộ gia đình này.'}
                  </td>
                </tr>
              ) : (
                residents.map((r) => (
                  <tr
                    key={r.id}
                    className={`hover:bg-slate-50 ${r.is_deleted ? 'opacity-60 bg-slate-50/60' : ''}`}
                  >
                    <td className="py-3.5 px-4 font-semibold text-slate-900">
                      <div className="flex items-center gap-2">
                        <span>{r.full_name}</span>
                        {r.is_head && (
                          <Badge variant="info" size="sm">
                            Chủ hộ
                          </Badge>
                        )}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 font-mono text-slate-600">{r.date_of_birth}</td>
                    <td className="py-3.5 px-4 text-slate-700">{getGenderLabel(r.gender)}</td>
                    <td className="py-3.5 px-4 font-mono text-slate-700">{r.cccd || '---'}</td>
                    <td className="py-3.5 px-4 text-slate-600">
                      <p>{r.phone || '---'}</p>
                      {r.email && <p className="text-[11px] text-slate-400">{r.email}</p>}
                    </td>
                    <td className="py-3.5 px-4 text-slate-700">
                      {r.relationship_to_head || (r.is_head ? 'Chủ hộ' : '---')}
                    </td>
                    <td className="py-3.5 px-4 text-center">{getStatusBadge(r)}</td>
                    <td className="py-3.5 px-4 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => handleOpenDetail(r.id)}
                          disabled={loadingDetail}
                          className="p-1.5 rounded-lg text-slate-600 hover:text-blue-600 hover:bg-blue-50 transition"
                          title="Xem chi tiết"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        {!r.is_deleted && (
                          <button
                            onClick={() => handleOpenEventsModal(r)}
                            className="p-1.5 rounded-lg text-indigo-600 hover:bg-indigo-50 transition"
                            title="Lịch sử & ghi nhận biến động cư trú"
                          >
                            <History className="w-3.5 h-3.5" />
                          </button>
                        )}
                        {isBqt && !r.is_deleted && (
                          <>
                            <button
                              onClick={() => {
                                setEditTarget(r);
                                setEditName(r.full_name);
                                setEditDob(r.date_of_birth);
                                setEditGender(r.gender);
                                setEditCccd(r.cccd || '');
                                setEditNoCccdReason(r.no_cccd_reason || '');
                                setEditPermanentAddress(r.permanent_address || '');
                                setEditPhone(r.phone || '');
                                setEditEmail(r.email || '');
                                setEditRelationship(r.relationship_to_head || '');
                                setEditOpen(true);
                              }}
                              className="p-1.5 rounded-lg text-slate-600 hover:text-blue-600 hover:bg-blue-50 transition"
                              title="Chỉnh sửa nhân khẩu"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              onClick={() => {
                                setDeleteTarget(r);
                                setDeleteReason('');
                              }}
                              className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 transition"
                              title="Xóa nhân khẩu"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
          <span>
            Trang {page} / {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1 || loadingResidents}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Trang trước
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= totalPages || loadingResidents}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Trang sau
            </Button>
          </div>
        </div>
      </div>

      {/* Modal: Thêm nhân khẩu */}
      <Modal
        isOpen={addOpen}
        onClose={() => setAddOpen(false)}
        title="Thêm nhân khẩu mới"
        description={`Thêm thành viên mới vào hộ ${selectedHousehold?.household_code || ''}.`}
      >
        <form onSubmit={handleAddResident} className="space-y-4">
          <Input
            label="Họ và tên"
            placeholder="Ví dụ: Nguyễn Văn B"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
          />

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Ngày sinh"
              type="date"
              value={dob}
              onChange={(e) => setDob(e.target.value)}
              required
            />
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Giới tính <span className="text-rose-500">*</span>
              </label>
              <select
                value={gender}
                onChange={(e) => setGender(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="NAM">Nam</option>
                <option value="NU">Nữ</option>
                <option value="KHAC">Khác</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Số CCCD/CMND"
              placeholder={
                addAge !== null && addAge < 14
                  ? 'Không bắt buộc với trẻ dưới 14 tuổi'
                  : '9 hoặc 12 chữ số (Bắt buộc từ 14 tuổi)'
              }
              value={cccd}
              onChange={(e) => {
                setCccd(e.target.value);
                if (e.target.value.trim()) setNoCccdReason('');
              }}
              required={addAge !== null && addAge >= 14}
              helperText={
                addAge !== null
                  ? addAge >= 14
                    ? `Tuổi hiện tại: ${addAge} tuổi — Bắt buộc có CCCD/CMND.`
                    : `Tuổi hiện tại: ${addAge} tuổi — Có thể để trống kèm lý do.`
                  : undefined
              }
            />
            <Input
              label="Lý do chưa có CCCD"
              placeholder="Ví dụ: Trẻ em dưới 14 tuổi chưa cấp CCCD"
              value={noCccdReason}
              onChange={(e) => setNoCccdReason(e.target.value)}
              disabled={cccd.trim().length > 0}
              required={addAge !== null && addAge < 14 && cccd.trim().length === 0}
            />
          </div>

          <Input
            label="Địa chỉ thường trú"
            placeholder="Số nhà, xã/phường, quận/huyện, tỉnh/thành phố..."
            value={permanentAddress}
            onChange={(e) => setPermanentAddress(e.target.value)}
            required
          />

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Số điện thoại"
              placeholder="0912345678"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
            <Input
              label="Email"
              type="email"
              placeholder="email@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <Input
            label="Quan hệ với chủ hộ"
            placeholder="Ví dụ: Vợ, Con, Bố, Mẹ..."
            value={relationship}
            onChange={(e) => setRelationship(e.target.value)}
            required={!isHead}
          />

          <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={isHead}
              onChange={(e) => {
                setIsHead(e.target.checked);
                if (e.target.checked && !relationship.trim()) {
                  setRelationship('Chủ hộ');
                }
              }}
              className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            <span>Đặt làm chủ hộ (Chỉ dùng nếu hộ hiện chưa có chủ hộ)</span>
          </label>

          {/* Optional arrival_event (AC-07.1) */}
          <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-3">
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={recordArrivalEvent}
                onChange={(e) => setRecordArrivalEvent(e.target.checked)}
                className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              <span>Ghi nhận đồng thời biến động cư trú (Chuyển đến / Mới sinh)</span>
            </label>

            {recordArrivalEvent && (
              <div className="space-y-3 pt-1">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Loại biến động <span className="text-rose-500">*</span>
                    </label>
                    <select
                      value={arrivalEventType}
                      onChange={(e) =>
                        setArrivalEventType(e.target.value as 'CHUYEN_DEN' | 'SINH')
                      }
                      className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
                    >
                      <option value="CHUYEN_DEN">Chuyển đến</option>
                      <option value="SINH">Mới sinh</option>
                    </select>
                  </div>
                  <Input
                    label="Ngày hiệu lực"
                    type="date"
                    min={dob || undefined}
                    value={arrivalEventDate}
                    onChange={(e) => setArrivalEventDate(e.target.value)}
                    required
                  />
                </div>
                <Input
                  label="Lý do biến động"
                  placeholder="Ví dụ: Chuyển về sống cùng gia đình, khai sinh mới..."
                  value={arrivalEventReason}
                  onChange={(e) => setArrivalEventReason(e.target.value)}
                  required
                />
              </div>
            )}
          </div>

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setAddOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit">
              Lưu nhân khẩu
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Chỉnh sửa nhân khẩu */}
      <Modal
        isOpen={editOpen}
        onClose={() => setEditOpen(false)}
        title={`Cập nhật nhân khẩu: ${editTarget?.full_name || ''}`}
        description="Cập nhật thông tin cá nhân của nhân khẩu. Để thay đổi chủ hộ, hãy thao tác tại màn hình Hộ gia đình."
      >
        <form onSubmit={handleEditResident} className="space-y-4">
          <Input
            label="Họ và tên"
            value={editName}
            onChange={(e) => setEditName(e.target.value)}
            required
          />

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Ngày sinh"
              type="date"
              value={editDob}
              onChange={(e) => setEditDob(e.target.value)}
              required
            />
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Giới tính <span className="text-rose-500">*</span>
              </label>
              <select
                value={editGender}
                onChange={(e) => setEditGender(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="NAM">Nam</option>
                <option value="NU">Nữ</option>
                <option value="KHAC">Khác</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Số CCCD/CMND"
              placeholder="9 hoặc 12 chữ số"
              value={editCccd}
              onChange={(e) => {
                setEditCccd(e.target.value);
                if (e.target.value.trim()) setEditNoCccdReason('');
              }}
              required={editAge !== null && editAge >= 14}
              helperText={
                editAge !== null
                  ? editAge >= 14
                    ? `Tuổi hiện tại: ${editAge} tuổi — Bắt buộc có CCCD/CMND.`
                    : `Tuổi hiện tại: ${editAge} tuổi — Có thể để trống kèm lý do.`
                  : undefined
              }
            />
            <Input
              label="Lý do chưa có CCCD"
              placeholder="Trẻ em dưới 14 tuổi..."
              value={editNoCccdReason}
              onChange={(e) => setEditNoCccdReason(e.target.value)}
              disabled={editCccd.trim().length > 0}
              required={editAge !== null && editAge < 14 && editCccd.trim().length === 0}
            />
          </div>

          <Input
            label="Địa chỉ thường trú"
            value={editPermanentAddress}
            onChange={(e) => setEditPermanentAddress(e.target.value)}
          />

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Số điện thoại"
              value={editPhone}
              onChange={(e) => setEditPhone(e.target.value)}
            />
            <Input
              label="Email"
              type="email"
              value={editEmail}
              onChange={(e) => setEditEmail(e.target.value)}
            />
          </div>

          <Input
            label="Quan hệ với chủ hộ"
            value={editRelationship}
            onChange={(e) => setEditRelationship(e.target.value)}
          />

          <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
            <Button variant="outline" type="button" onClick={() => setEditOpen(false)}>
              Hủy
            </Button>
            <Button variant="primary" type="submit">
              Lưu thay đổi
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Chi tiết nhân khẩu */}
      {detailResident && (
        <Modal
          isOpen={true}
          onClose={() => setDetailResident(null)}
          title={`Hồ sơ nhân khẩu: ${detailResident.full_name}`}
          description={`Mã nhân khẩu #${detailResident.id}`}
        >
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3 p-4 bg-slate-50 border border-slate-200 rounded-2xl">
              <div>
                <span className="text-slate-400 block">Họ và tên</span>
                <span className="font-bold text-slate-900">{detailResident.full_name}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Vai trò trong hộ</span>
                <span className="font-semibold text-slate-800">
                  {detailResident.is_head
                    ? 'Chủ hộ'
                    : detailResident.relationship_to_head || 'Thành viên'}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Ngày sinh</span>
                <span className="font-mono text-slate-800">{detailResident.date_of_birth}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Giới tính</span>
                <span className="text-slate-800">{getGenderLabel(detailResident.gender)}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Số CCCD/CMND</span>
                <span className="font-mono text-slate-800">{detailResident.cccd || '---'}</span>
              </div>
              {!detailResident.cccd && detailResident.no_cccd_reason && (
                <div>
                  <span className="text-slate-400 block">Lý do chưa có CCCD</span>
                  <span className="text-slate-700">{detailResident.no_cccd_reason}</span>
                </div>
              )}
              <div className="col-span-2">
                <span className="text-slate-400 block">Địa chỉ thường trú</span>
                <span className="text-slate-800">{detailResident.permanent_address || '---'}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Số điện thoại</span>
                <span className="font-mono text-slate-800">{detailResident.phone || '---'}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Email</span>
                <span className="text-slate-800">{detailResident.email || '---'}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Trạng thái cư trú</span>
                <div className="mt-0.5">{getStatusBadge(detailResident)}</div>
              </div>
              {detailResident.status_reason && (
                <div className="col-span-2">
                  <span className="text-slate-400 block">Ghi chú trạng thái</span>
                  <span className="text-slate-700">{detailResident.status_reason}</span>
                </div>
              )}
            </div>

            <div className="flex justify-end">
              <Button variant="primary" size="sm" onClick={() => setDetailResident(null)}>
                Đóng
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Modal: Xóa mềm nhân khẩu */}
      {deleteTarget && (
        <Modal
          isOpen={true}
          onClose={() => setDeleteTarget(null)}
          title="Xác nhận xóa nhân khẩu"
          description={`Xóa nhân khẩu "${deleteTarget.full_name}" khỏi danh sách cư trú hiện hành (dữ liệu lịch sử vẫn được bảo toàn).`}
        >
          <form onSubmit={handleDeleteResident} className="space-y-4">
            {deleteTarget.is_head && (
              <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-900">
                Nhân khẩu này đang là chủ hộ. Nếu hộ đang hoạt động, vui lòng đổi chủ hộ trước khi xóa.
              </div>
            )}

            <Input
              label="Lý do xóa (Tùy chọn)"
              placeholder="Ví dụ: Nhập nhầm thông tin, đã chuyển khẩu..."
              value={deleteReason}
              onChange={(e) => setDeleteReason(e.target.value)}
            />

            <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
              <Button variant="outline" type="button" onClick={() => setDeleteTarget(null)}>
                Hủy
              </Button>
              <Button variant="danger" type="submit">
                Xác nhận xóa
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Modal: Biến động nhân khẩu (US-07, US-11) */}
      {eventsTarget && (() => {
        const eventsPrintSheet = (
          <div className="printable-area bg-white p-4 border border-slate-200 rounded-xl space-y-4 text-xs print:border-0 print:rounded-none print:p-0">
            <div className="border-b border-slate-200 pb-3">
              <p className="text-[11px] font-bold uppercase tracking-wider text-blue-700">
                Chung cư BlueMoon • Hồ sơ biến động cư trú
              </p>
              <h4 className="text-base font-extrabold text-slate-900 mt-0.5">
                {eventsTarget.full_name}
              </h4>
              <p className="text-slate-600 mt-0.5">
                Hộ {selectedHousehold?.household_code || `#${eventsTarget.household_id}`}
                {selectedHousehold?.apartment_code
                  ? ` • Căn hộ ${selectedHousehold.apartment_code}`
                  : ''}
                {eventsTarget.cccd ? ` • CCCD: ${eventsTarget.cccd}` : ''}
              </p>
            </div>

            <div className="border border-slate-200 rounded-xl overflow-hidden print:overflow-visible">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-2.5 px-3">Ngày hiệu lực</th>
                    <th className="py-2.5 px-3">Loại biến động</th>
                    <th className="py-2.5 px-3">Lý do / Ghi chú</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loadingEvents ? (
                    <tr>
                      <td colSpan={3} className="py-6 text-center text-slate-400">
                        Đang tải lịch sử biến động...
                      </td>
                    </tr>
                  ) : eventsList.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="py-6 text-center text-slate-400">
                        Chưa có biến động cư trú nào được ghi nhận.
                      </td>
                    </tr>
                  ) : (
                    eventsList.map((ev) => {
                      const meta = EVENT_TYPE_META[ev.event_type] || {
                        label: ev.event_type,
                        variant: 'neutral' as const,
                      };
                      return (
                        <tr key={ev.id}>
                          <td className="py-2.5 px-3 font-mono text-slate-700">
                            {ev.effective_date}
                          </td>
                          <td className="py-2.5 px-3">
                            <Badge variant={meta.variant} size="sm">
                              {meta.label}
                            </Badge>
                          </td>
                          <td className="py-2.5 px-3 text-slate-700">{ev.reason || '---'}</td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        );

        return (
          <>
            <Modal
              isOpen={true}
              onClose={() => setEventsTarget(null)}
              size="lg"
              title={`Biến động nhân khẩu — ${eventsTarget.full_name}`}
              description="Theo dõi lịch sử chuyển đến, chuyển đi, mới sinh, qua đời, trở về và in phiếu tổng hợp."
            >
              <div className="space-y-4 text-xs">
                {eventsError && (
                  <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-center justify-between gap-2">
                    <span>{eventsError}</span>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={loadingEvents}
                      onClick={() => handleReloadEvents(eventsTarget.id)}
                    >
                      Tải lại
                    </Button>
                  </div>
                )}

                {isBqt &&
                  !eventsTarget.is_deleted &&
                  (eventsTarget.residence_status === 'DA_QUA_DOI' ? (
                    <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs">
                      Nhân khẩu này đang ở trạng thái <strong>Đã qua đời</strong> nên không thể
                      ghi nhận thêm biến động cư trú mới.
                    </div>
                  ) : (
                    <form
                      onSubmit={handleCreateEvent}
                      className="p-4 bg-slate-50 border border-slate-200 rounded-2xl space-y-3"
                    >
                      <p className="font-bold text-slate-800">Ghi nhận biến động mới</p>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                            Loại biến động <span className="text-rose-500">*</span>
                          </label>
                          <select
                            value={newEventType}
                            onChange={(e) =>
                              setNewEventType(e.target.value as ResidencyEventCreateType)
                            }
                            className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-100"
                          >
                            <option value="CHUYEN_DI">Chuyển đi</option>
                            <option value="CHUYEN_DEN">Chuyển đến</option>
                            <option value="SINH">Mới sinh</option>
                            <option value="QUA_DOI">Qua đời</option>
                          </select>
                        </div>
                        <Input
                          label="Ngày hiệu lực"
                          type="date"
                          value={newEventDate}
                          onChange={(e) => setNewEventDate(e.target.value)}
                          required
                        />
                      </div>
                      <Input
                        label="Lý do / Ghi chú biến động"
                        placeholder="Ví dụ: Chuyển nơi ở mới, khai sinh, chuyển đến ở cùng gia đình..."
                        value={newEventReason}
                        onChange={(e) => setNewEventReason(e.target.value)}
                        required
                      />
                      <div className="flex justify-end">
                        <Button variant="primary" size="sm" type="submit" isLoading={submittingEvent}>
                          Lưu biến động
                        </Button>
                      </div>
                    </form>
                  ))}

                {eventsPrintSheet}

                <div className="flex justify-end gap-2 no-print pt-2">
                  <Button variant="outline" size="sm" onClick={() => setEventsTarget(null)}>
                    Đóng
                  </Button>
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={loadingEvents}
                    onClick={() => window.print()}
                    icon={<Printer className="w-3.5 h-3.5" />}
                  >
                    In lịch sử biến động
                  </Button>
                </div>
              </div>
            </Modal>

            {createPortal(
              <div className="print-portal-root" aria-hidden="true">
                {eventsPrintSheet}
              </div>,
              document.body
            )}
          </>
        );
      })()}

      {/* Modal: Lịch sử biến động toàn hộ gia đình (US-10 / AC-10.1) */}
      <Modal
        isOpen={hhEventsOpen}
        onClose={() => setHhEventsOpen(false)}
        size="lg"
        title={`Lịch sử biến động cư trú — Hộ ${selectedHousehold?.household_code || ''}`}
        description="Tổng hợp đầy đủ lịch sử biến động (Chuyển đến, Chuyển đi, Sinh, Qua đời, Tạm trú, Tạm vắng, Trở về) của toàn bộ hộ gia đình."
      >
        <div className="space-y-4 text-xs">
          {hhEventsError && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-center justify-between gap-2">
              <span>{hhEventsError}</span>
              <Button size="sm" variant="outline" onClick={loadHouseholdEvents}>
                Thử lại
              </Button>
            </div>
          )}

          <div className="border border-slate-200 rounded-xl overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase text-[11px]">
                  <tr>
                    <th className="py-2.5 px-3">Ngày hiệu lực</th>
                    <th className="py-2.5 px-3">Loại biến động</th>
                    <th className="py-2.5 px-3">Cư dân liên quan</th>
                    <th className="py-2.5 px-3">Lý do / Ghi chú</th>
                    <th className="py-2.5 px-3">Cán bộ ghi nhận</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loadingHhEvents ? (
                    <tr>
                      <td colSpan={5} className="py-6 text-center text-slate-400">
                        Đang tải lịch sử biến động hộ...
                      </td>
                    </tr>
                  ) : hhEvents.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-6 text-center text-slate-400">
                        Chưa có biến động cư trú nào của hộ gia đình này.
                      </td>
                    </tr>
                  ) : (
                    hhEvents.map((ev) => {
                      const meta = EVENT_TYPE_META[ev.event_type] || {
                        label: ev.event_type,
                        variant: 'neutral' as const,
                      };
                      return (
                        <tr key={ev.id} className="hover:bg-slate-50">
                          <td className="py-2.5 px-3 font-mono text-slate-700">
                            {ev.effective_date}
                          </td>
                          <td className="py-2.5 px-3">
                            <Badge variant={meta.variant} size="sm">
                              {meta.label}
                            </Badge>
                          </td>
                          <td className="py-2.5 px-3 font-medium text-slate-800">
                            {ev.resident_name || '---'}
                          </td>
                          <td className="py-2.5 px-3 text-slate-600">{ev.reason || '---'}</td>
                          <td className="py-2.5 px-3 text-slate-500">
                            {ev.created_by_name || (ev.created_by ? `User #${ev.created_by}` : '---')}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {Math.ceil(hhEventsTotal / PAGE_SIZE) > 1 && (
              <div className="px-3 py-2.5 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Trang {hhEventsPage} / {Math.max(1, Math.ceil(hhEventsTotal / PAGE_SIZE))} (Tổng:{' '}
                  {hhEventsTotal})
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={hhEventsPage <= 1 || loadingHhEvents}
                    onClick={() => setHhEventsPage((p) => Math.max(1, p - 1))}
                  >
                    Trang trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={
                      hhEventsPage >= Math.max(1, Math.ceil(hhEventsTotal / PAGE_SIZE)) ||
                      loadingHhEvents
                    }
                    onClick={() =>
                      setHhEventsPage((p) =>
                        Math.min(Math.max(1, Math.ceil(hhEventsTotal / PAGE_SIZE)), p + 1)
                      )
                    }
                  >
                    Trang sau
                  </Button>
                </div>
              </div>
            )}
          </div>

          <div className="flex justify-end">
            <Button variant="primary" size="sm" onClick={() => setHhEventsOpen(false)}>
              Đóng
            </Button>
          </div>
        </div>
      </Modal>

      {/* Modal: Import Excel */}
      {isBqt && (
        <ExcelImportModal
          isOpen={importOpen}
          onClose={() => setImportOpen(false)}
          onSuccess={() => {
            loadHouseholds();
            loadResidents();
          }}
        />
      )}
    </div>
  );
};
