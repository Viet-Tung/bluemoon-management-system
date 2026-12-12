import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Home,
  Users,
  Car,
  FileEdit,
  HeartHandshake,
  RefreshCw,
  Plus,
  Trash2,
  AlertCircle,
  Info,
  ExternalLink,
  CheckCircle2,
  XCircle,
  Clock,
  Eye,
} from 'lucide-react';
import { ApiClient } from '../../api';
import {
  ChangeRequest,
  ChangeRequestStatus,
  ChangeRequestType,
  DonationCampaign,
  Gender,
  PortalHousehold,
  Resident,
} from '../../types';
import { useToast } from '../../context/ToastContext';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge, BadgeVariant } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { EmptyState } from '../../components/common/EmptyState';
import {
  CHANGE_REQUEST_TYPE_LABELS,
  calculateAgeFromDob,
  formatDateTimeVN,
  formatProposedFieldLabel,
  formatProposedFieldValue,
  formatProposedSummary,
  formatVND,
  getTodayISO,
} from '../../utils/format';

type PortalTab = 'household' | 'requests' | 'campaigns';

const PAGE_SIZE = 20;

const RESIDENCE_STATUS_LABELS: Record<string, string> = {
  THUONG_TRU: 'Thường trú',
  TAM_VANG: 'Tạm vắng',
  DA_CHUYEN_DI: 'Đã chuyển đi',
  DA_QUA_DOI: 'Đã qua đời',
};

const RESIDENCE_STATUS_VARIANTS: Record<string, BadgeVariant> = {
  THUONG_TRU: 'thuong_tru',
  TAM_VANG: 'tam_vang',
  DA_CHUYEN_DI: 'neutral',
  DA_QUA_DOI: 'danger',
};

const VEHICLE_TYPE_LABELS: Record<string, string> = {
  MOTORBIKE: 'Xe máy',
  CAR: 'Ô tô',
  BICYCLE: 'Xe đạp / Xe điện',
};

export const PortalPage: React.FC = () => {
  const { success, error: toastError } = useToast();
  const [activeTab, setActiveTab] = useState<PortalTab>('household');

  // Tab 1: Household & Residents (US-33)
  const [portalData, setPortalData] = useState<PortalHousehold | null>(null);
  const [loadingHousehold, setLoadingHousehold] = useState(false);
  const [householdError, setHouseholdError] = useState<string | null>(null);

  // Tab 2: Change Requests (US-34)
  const [requests, setRequests] = useState<ChangeRequest[]>([]);
  const [requestsTotal, setRequestsTotal] = useState(0);
  const [requestsLoaded, setRequestsLoaded] = useState(false);
  const [requestsPage, setRequestsPage] = useState(1);
  const [loadingRequests, setLoadingRequests] = useState(false);
  const [requestsError, setRequestsError] = useState<string | null>(null);
  const [detailRequest, setDetailRequest] = useState<ChangeRequest | null>(null);

  // Create Change Request Modal
  const [createOpen, setCreateOpen] = useState(false);
  const [reqType, setReqType] = useState<ChangeRequestType>('UPDATE_RESIDENT');
  const [selectedResidentId, setSelectedResidentId] = useState<string>('');
  const [submittingRequest, setSubmittingRequest] = useState(false);

  // Structured proposed_data fields
  const [resFullName, setResFullName] = useState('');
  const [resDob, setResDob] = useState('');
  const [resGender, setResGender] = useState<Gender>('NAM');
  const [resCccd, setResCccd] = useState('');
  const [resPhone, setResPhone] = useState('');
  const [resEmail, setResEmail] = useState('');
  const [resRelationship, setResRelationship] = useState('');
  const [hhPhone, setHhPhone] = useState('');
  const [hhEmail, setHhEmail] = useState('');
  const [hhNote, setHhNote] = useState('');

  // evidence_files string array
  const [evidenceInput, setEvidenceInput] = useState('');
  const [evidenceFiles, setEvidenceFiles] = useState<string[]>([]);

  // Tab 3: Donation Campaigns aggregate (US-40)
  const [campaigns, setCampaigns] = useState<DonationCampaign[]>([]);
  const [campaignsTotal, setCampaignsTotal] = useState(0);
  const [campaignsPage, setCampaignsPage] = useState(1);
  const [loadingCampaigns, setLoadingCampaigns] = useState(false);
  const [campaignsError, setCampaignsError] = useState<string | null>(null);

  const requestsSeqRef = useRef(0);
  const campaignsSeqRef = useRef(0);

  const loadHousehold = useCallback(async () => {
    setLoadingHousehold(true);
    setHouseholdError(null);
    try {
      const data = await ApiClient.getPortalHousehold();
      setPortalData(data);
    } catch (err: any) {
      setHouseholdError(err.message || 'Không thể tải hồ sơ hộ gia đình.');
    } finally {
      setLoadingHousehold(false);
    }
  }, []);

  const loadRequests = useCallback(async () => {
    const seq = ++requestsSeqRef.current;
    setLoadingRequests(true);
    setRequestsError(null);
    try {
      const res = await ApiClient.getPortalChangeRequests({
        page: requestsPage,
        page_size: PAGE_SIZE,
      });
      if (seq !== requestsSeqRef.current) return;
      setRequests(res.items || []);
      setRequestsTotal(res.total || 0);
      setRequestsLoaded(true);
    } catch (err: any) {
      if (seq !== requestsSeqRef.current) return;
      setRequestsError(err.message || 'Không thể tải danh sách đề nghị chỉnh sửa.');
    } finally {
      if (seq === requestsSeqRef.current) {
        setLoadingRequests(false);
      }
    }
  }, [requestsPage]);

  const loadCampaigns = useCallback(async () => {
    const seq = ++campaignsSeqRef.current;
    setLoadingCampaigns(true);
    setCampaignsError(null);
    try {
      const res = await ApiClient.getPortalDonationCampaigns({
        page: campaignsPage,
        page_size: PAGE_SIZE,
      });
      if (seq !== campaignsSeqRef.current) return;
      setCampaigns(res.items || []);
      setCampaignsTotal(res.total || 0);
    } catch (err: any) {
      if (seq !== campaignsSeqRef.current) return;
      setCampaignsError(err.message || 'Không thể tải danh sách đợt vận động quỹ.');
    } finally {
      if (seq === campaignsSeqRef.current) {
        setLoadingCampaigns(false);
      }
    }
  }, [campaignsPage]);

  useEffect(() => {
    loadHousehold();
  }, [loadHousehold]);

  useEffect(() => {
    if (activeTab === 'requests') {
      loadRequests();
    } else if (activeTab === 'campaigns') {
      loadCampaigns();
    }
  }, [activeTab, loadRequests, loadCampaigns]);

  const prefillResidentForm = (res?: Resident) => {
    if (!res) {
      setResFullName('');
      setResDob('');
      setResGender('NAM');
      setResCccd('');
      setResPhone('');
      setResEmail('');
      setResRelationship('');
      return;
    }
    setResFullName(res.full_name || '');
    setResDob(res.date_of_birth || '');
    setResGender((res.gender as Gender) || 'NAM');
    setResCccd(res.cccd || '');
    setResPhone(res.phone || '');
    setResEmail(res.email || '');
    setResRelationship(res.relationship_to_head || '');
  };

  const openCreateModal = (type: ChangeRequestType, resident?: Resident) => {
    setReqType(type);
    setEvidenceInput('');
    setEvidenceFiles([]);

    if (type === 'UPDATE_RESIDENT') {
      const target = resident || portalData?.residents?.[0];
      setSelectedResidentId(target ? String(target.id) : '');
      prefillResidentForm(target);
    } else if (type === 'ADD_RESIDENT') {
      setSelectedResidentId('');
      prefillResidentForm(undefined);
    } else {
      setSelectedResidentId('');
      setHhPhone(portalData?.household.contact_phone || '');
      setHhEmail(portalData?.household.contact_email || '');
      setHhNote(portalData?.household.note || '');
    }

    setCreateOpen(true);
  };

  const handleRequestTypeChange = (nextType: ChangeRequestType) => {
    setReqType(nextType);
    if (nextType === 'UPDATE_RESIDENT') {
      const first = portalData?.residents?.[0];
      setSelectedResidentId(first ? String(first.id) : '');
      prefillResidentForm(first);
    } else if (nextType === 'ADD_RESIDENT') {
      setSelectedResidentId('');
      prefillResidentForm(undefined);
    } else {
      setSelectedResidentId('');
      setHhPhone(portalData?.household.contact_phone || '');
      setHhEmail(portalData?.household.contact_email || '');
      setHhNote(portalData?.household.note || '');
    }
  };

  const handleAddEvidence = () => {
    const trimmed = evidenceInput.trim();
    if (!trimmed) return;
    if (!evidenceFiles.includes(trimmed)) {
      setEvidenceFiles((prev) => [...prev, trimmed]);
    }
    setEvidenceInput('');
  };

  const handleSubmitRequest = async (e: React.FormEvent) => {
    e.preventDefault();

    const todayISO = getTodayISO();
    const proposedData: Record<string, any> = {};
    let residentIdNum: number | undefined;

    if (reqType === 'UPDATE_RESIDENT') {
      if (!selectedResidentId) {
        toastError('Vui lòng chọn nhân khẩu cần đề nghị chỉnh sửa.');
        return;
      }
      residentIdNum = Number(selectedResidentId);
      const original = portalData?.residents.find((r) => String(r.id) === selectedResidentId);
      if (!original) {
        toastError('Không tìm thấy nhân khẩu đã chọn trong hồ sơ hộ.');
        return;
      }

      if (!resFullName.trim()) {
        toastError('Họ và tên nhân khẩu không được để trống.');
        return;
      }
      if (!resDob) {
        toastError('Ngày sinh nhân khẩu không được để trống.');
        return;
      }
      if (resDob > todayISO) {
        toastError('Ngày sinh không được lớn hơn ngày hiện tại.');
        return;
      }

      const trimmedCccd = resCccd.trim();
      const age = calculateAgeFromDob(resDob);
      const dobChanged = resDob !== (original.date_of_birth || '');
      const cccdChanged = trimmedCccd !== (original.cccd || '');
      if (trimmedCccd && !/^[0-9]{9,12}$/.test(trimmedCccd)) {
        toastError('Số CCCD/CMND phải gồm từ 9 đến 12 chữ số.');
        return;
      }
      if ((dobChanged || cccdChanged) && age !== null && age >= 14 && !trimmedCccd) {
        toastError('Nhân khẩu từ 14 tuổi trở lên bắt buộc có số CCCD/CMND (9–12 chữ số).');
        return;
      }

      if (resFullName.trim() !== (original.full_name || '')) {
        proposedData.full_name = resFullName.trim();
      }
      if (resDob !== (original.date_of_birth || '')) {
        proposedData.date_of_birth = resDob;
      }
      if (resGender !== ((original.gender as Gender) || 'NAM')) {
        proposedData.gender = resGender;
      }
      if (trimmedCccd !== (original.cccd || '')) {
        proposedData.cccd = trimmedCccd || null;
      }
      if (resPhone.trim() !== (original.phone || '')) {
        proposedData.phone = resPhone.trim();
      }
      if (resEmail.trim() !== (original.email || '')) {
        proposedData.email = resEmail.trim();
      }
      if (resRelationship.trim() !== (original.relationship_to_head || '')) {
        proposedData.relationship_to_head = resRelationship.trim();
      }
    } else if (reqType === 'ADD_RESIDENT') {
      if (!resFullName.trim() || !resDob || !resRelationship.trim()) {
        toastError('Vui lòng nhập đầy đủ họ tên, ngày sinh và quan hệ với chủ hộ.');
        return;
      }
      if (resDob > todayISO) {
        toastError('Ngày sinh không được lớn hơn ngày hiện tại.');
        return;
      }

      const trimmedCccd = resCccd.trim();
      const age = calculateAgeFromDob(resDob);
      if (age !== null && age >= 14) {
        if (!/^[0-9]{9,12}$/.test(trimmedCccd)) {
          toastError('Nhân khẩu từ 14 tuổi trở lên bắt buộc nhập CCCD/CMND (9–12 chữ số).');
          return;
        }
      } else if (trimmedCccd && !/^[0-9]{9,12}$/.test(trimmedCccd)) {
        toastError('Số CCCD/CMND phải gồm từ 9 đến 12 chữ số.');
        return;
      }

      proposedData.full_name = resFullName.trim();
      proposedData.date_of_birth = resDob;
      proposedData.gender = resGender;
      proposedData.relationship_to_head = resRelationship.trim();
      if (trimmedCccd) proposedData.cccd = trimmedCccd;
      if (resPhone.trim()) proposedData.phone = resPhone.trim();
      if (resEmail.trim()) proposedData.email = resEmail.trim();
    } else {
      const origHh = portalData?.household;
      if (hhPhone.trim() !== (origHh?.contact_phone || '')) {
        proposedData.contact_phone = hhPhone.trim();
      }
      if (hhEmail.trim() !== (origHh?.contact_email || '')) {
        proposedData.contact_email = hhEmail.trim();
      }
      if (hhNote.trim() !== (origHh?.note || '')) {
        proposedData.note = hhNote.trim();
      }
    }

    if (Object.keys(proposedData).length === 0) {
      toastError('Bạn chưa thay đổi thông tin nào so với hồ sơ hiện tại.');
      return;
    }

    const pendingEvidence = evidenceInput.trim();
    const finalEvidenceFiles =
      pendingEvidence && !evidenceFiles.includes(pendingEvidence)
        ? [...evidenceFiles, pendingEvidence]
        : evidenceFiles;

    setSubmittingRequest(true);
    try {
      await ApiClient.createPortalChangeRequest({
        request_type: reqType,
        resident_id: residentIdNum,
        proposed_data: proposedData,
        evidence_files: finalEvidenceFiles.length > 0 ? finalEvidenceFiles : undefined,
      });
      success('Đã gửi đề nghị chỉnh sửa thông tin lên Ban Quản Trị.');
      setEvidenceInput('');
      setEvidenceFiles([]);
      setCreateOpen(false);
      if (activeTab !== 'requests') {
        setRequestsPage(1);
        setActiveTab('requests');
      } else if (requestsPage !== 1) {
        setRequestsPage(1);
      } else {
        loadRequests();
      }
    } catch (err: any) {
      toastError(err.message || 'Không thể gửi đề nghị chỉnh sửa.');
    } finally {
      setSubmittingRequest(false);
    }
  };

  const renderStatusBadge = (status: ChangeRequestStatus) => {
    if (status === 'APPROVED') {
      return (
        <Badge variant="success">
          <span className="inline-flex items-center gap-1">
            <CheckCircle2 className="w-3 h-3" /> Đã phê duyệt
          </span>
        </Badge>
      );
    }
    if (status === 'REJECTED') {
      return (
        <Badge variant="danger">
          <span className="inline-flex items-center gap-1">
            <XCircle className="w-3 h-3" /> Bị từ chối
          </span>
        </Badge>
      );
    }
    return (
      <Badge variant="warning">
        <span className="inline-flex items-center gap-1">
          <Clock className="w-3 h-3" /> Chờ xét duyệt
        </span>
      </Badge>
    );
  };

  const requestsTotalPages = Math.max(1, Math.ceil(requestsTotal / PAGE_SIZE));
  const campaignsTotalPages = Math.max(1, Math.ceil(campaignsTotal / PAGE_SIZE));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight flex items-center gap-2.5">
            <Home className="w-6 h-6 text-blue-600" />
            <span>Cổng Thông Tin Cư Dân</span>
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Tra cứu hồ sơ hộ gia đình, gửi yêu cầu điều chỉnh nhân khẩu và theo dõi các quỹ đóng
            góp tự nguyện.
          </p>
        </div>

        <Button
          variant="primary"
          size="sm"
          onClick={() => openCreateModal('UPDATE_RESIDENT')}
          disabled={!portalData}
        >
          <Plus className="w-4 h-4 mr-1.5" />
          Gửi đề nghị chỉnh sửa
        </Button>
      </div>

      {/* Tabs Container */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="border-b border-slate-200 px-4 flex flex-wrap items-center gap-6">
          <button
            type="button"
            onClick={() => setActiveTab('household')}
            className={`py-3.5 text-sm font-semibold border-b-2 transition-colors ${
              activeTab === 'household'
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            Hồ sơ hộ & Nhân khẩu
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('requests')}
            className={`py-3.5 text-sm font-semibold border-b-2 transition-colors ${
              activeTab === 'requests'
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            Đề nghị chỉnh sửa
            {requestsLoaded
              ? ` (${requestsTotal})`
              : loadingRequests
                ? ' (...)'
                : requestsError
                  ? ' (!)'
                  : ''}
          </button>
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
          </button>
        </div>

        {/* TAB 1: HOUSEHOLD PROFILE */}
        {activeTab === 'household' && (
          <div className="p-5 space-y-6">
            <div className="flex items-center justify-end">
              <Button
                variant="outline"
                size="sm"
                onClick={loadHousehold}
                disabled={loadingHousehold}
              >
                <RefreshCw
                  className={`w-3.5 h-3.5 mr-1.5 ${loadingHousehold ? 'animate-spin' : ''}`}
                />
                Làm mới hồ sơ
              </Button>
            </div>

            {householdError && (
              <div className="bg-red-50 border border-red-200 text-red-700 text-xs rounded-xl p-3 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{householdError}</span>
              </div>
            )}

            {loadingHousehold && !portalData ? (
              <div className="py-12 text-center text-sm text-slate-500">
                Đang tải hồ sơ hộ gia đình của bạn...
              </div>
            ) : !portalData ? (
              <EmptyState
                icon={<Home className="w-6 h-6" />}
                title="Chưa có thông tin hộ gia đình"
                description="Tài khoản của bạn hiện chưa được gắn với hộ gia đình nào. Vui lòng liên hệ Ban Quản Trị."
              />
            ) : (
              <>
                {/* Household summary card */}
                <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5">
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-4 border-b border-slate-200">
                    <div>
                      <div className="flex items-center gap-2.5">
                        <h2 className="text-lg font-bold text-slate-900">
                          {portalData.household.apartment_code
                            ? `Căn hộ ${portalData.household.apartment_code}`
                            : portalData.household.household_code}
                        </h2>
                        <Badge
                          variant={
                            portalData.household.status === 'ACTIVE' ? 'success' : 'neutral'
                          }
                        >
                          {portalData.household.status === 'ACTIVE'
                            ? 'Đang cư trú'
                            : 'Ngừng hoạt động'}
                        </Badge>
                      </div>
                      <p className="text-xs text-slate-500 mt-0.5">
                        Mã hộ: <span className="font-mono">{portalData.household.household_code}</span>
                        {portalData.household.floor != null && ` · Tầng ${portalData.household.floor}`}
                        {portalData.household.area_m2 != null &&
                          ` · Diện tích ${portalData.household.area_m2} m²`}
                      </p>
                    </div>

                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => openCreateModal('UPDATE_HOUSEHOLD')}
                    >
                      <FileEdit className="w-3.5 h-3.5 mr-1.5" />
                      Đề nghị sửa thông tin hộ
                    </Button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-4 text-xs">
                    <div>
                      <span className="text-slate-500 block">Chủ hộ</span>
                      <span className="font-semibold text-slate-900 text-sm">
                        {portalData.household.head_name || '---'}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500 block">Số điện thoại liên hệ</span>
                      <span className="font-semibold text-slate-900 text-sm">
                        {portalData.household.contact_phone ||
                          portalData.household.head_phone ||
                          '---'}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500 block">Email liên hệ</span>
                      <span className="font-semibold text-slate-900 text-sm">
                        {portalData.household.contact_email || '---'}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Residents list */}
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <Users className="w-4 h-4 text-blue-600" />
                      <span>Danh sách nhân khẩu ({portalData.residents.length})</span>
                    </h3>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => openCreateModal('ADD_RESIDENT')}
                    >
                      <Plus className="w-3.5 h-3.5 mr-1" />
                      Đề nghị bổ sung nhân khẩu
                    </Button>
                  </div>

                  {portalData.residents.length === 0 ? (
                    <div className="text-xs text-slate-500 border border-dashed border-slate-200 rounded-xl p-4 text-center">
                      Chưa ghi nhận nhân khẩu nào trong hộ gia đình.
                    </div>
                  ) : (
                    <div className="overflow-x-auto border border-slate-200 rounded-xl">
                      <table className="w-full text-left border-collapse">
                        <thead>
                          <tr className="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                            <th className="py-2.5 px-4">Họ và tên</th>
                            <th className="py-2.5 px-4">Ngày sinh</th>
                            <th className="py-2.5 px-4">Quan hệ</th>
                            <th className="py-2.5 px-4">CCCD / Liên hệ</th>
                            <th className="py-2.5 px-4 text-center">Cư trú</th>
                            <th className="py-2.5 px-4 text-right">Thao tác</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 text-xs">
                          {portalData.residents.map((r) => (
                            <tr key={r.id} className="hover:bg-slate-50/70">
                              <td className="py-3 px-4 font-semibold text-slate-900">
                                <div className="flex items-center gap-2">
                                  <span>{r.full_name}</span>
                                  {r.is_head && <Badge variant="info">Chủ hộ</Badge>}
                                </div>
                              </td>
                              <td className="py-3 px-4 text-slate-600 whitespace-nowrap">
                                {r.date_of_birth}
                              </td>
                              <td className="py-3 px-4 text-slate-700">
                                {r.relationship_to_head || (r.is_head ? 'Chủ hộ' : '---')}
                              </td>
                              <td className="py-3 px-4 text-slate-600">
                                <div>CCCD: {r.cccd || '---'}</div>
                                {r.phone && <div className="text-slate-500">SĐT: {r.phone}</div>}
                              </td>
                              <td className="py-3 px-4 text-center">
                                <Badge
                                  variant={
                                    RESIDENCE_STATUS_VARIANTS[r.residence_status] || 'neutral'
                                  }
                                >
                                  {RESIDENCE_STATUS_LABELS[r.residence_status] || r.residence_status}
                                </Badge>
                              </td>
                              <td className="py-3 px-4 text-right whitespace-nowrap">
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={() => openCreateModal('UPDATE_RESIDENT', r)}
                                >
                                  <FileEdit className="w-3 h-3 mr-1" />
                                  Đề nghị sửa
                                </Button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                {/* Optional Vehicles table if returned by Backend */}
                {Array.isArray(portalData.vehicles) && portalData.vehicles.length > 0 && (
                  <div className="space-y-3">
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <Car className="w-4 h-4 text-emerald-600" />
                      <span>Phương tiện đã đăng ký ({portalData.vehicles.length})</span>
                    </h3>
                    <div className="overflow-x-auto border border-slate-200 rounded-xl">
                      <table className="w-full text-left border-collapse">
                        <thead>
                          <tr className="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                            <th className="py-2.5 px-4">Biển số</th>
                            <th className="py-2.5 px-4">Loại xe</th>
                            <th className="py-2.5 px-4">Hãng / Màu sắc</th>
                            <th className="py-2.5 px-4 text-center">Trạng thái</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 text-xs">
                          {portalData.vehicles.map((v) => (
                            <tr key={v.id}>
                              <td className="py-2.5 px-4 font-mono font-bold text-slate-800">
                                {v.plate_number}
                              </td>
                              <td className="py-2.5 px-4">
                                {VEHICLE_TYPE_LABELS[v.vehicle_type] || v.vehicle_type}
                              </td>
                              <td className="py-2.5 px-4 text-slate-600">
                                {[v.brand, v.color].filter(Boolean).join(' - ') || '---'}
                              </td>
                              <td className="py-2.5 px-4 text-center">
                                <Badge variant={v.status === 'ACTIVE' ? 'success' : 'neutral'}>
                                  {v.status === 'ACTIVE' ? 'Đang gửi' : 'Đã hủy'}
                                </Badge>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 text-xs text-slate-600 flex items-start gap-2.5">
                  <Info className="w-4 h-4 text-slate-400 flex-shrink-0 mt-0.5" />
                  <span>
                    Mục tra cứu hóa đơn và tải biên lai điện tử trực tuyến đang được hoàn thiện.
                    Hiện tại Quý cư dân vui lòng liên hệ Quầy thu ngân hoặc Ban Quản Trị để nhận
                    giấy báo phí và biên lai.
                  </span>
                </div>
              </>
            )}
          </div>
        )}

        {/* TAB 2: CHANGE REQUESTS (US-34) */}
        {activeTab === 'requests' && (
          <div className="p-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-slate-500">
                Mọi yêu cầu chỉnh sửa sẽ được Ban Quản Trị kiểm tra và phê duyệt trước khi cập
                nhật vào hồ sơ chính thức.
              </p>
              <div className="flex items-center gap-2">
                <Button variant="outline" size="sm" onClick={loadRequests} disabled={loadingRequests}>
                  <RefreshCw
                    className={`w-3.5 h-3.5 mr-1.5 ${loadingRequests ? 'animate-spin' : ''}`}
                  />
                  Làm mới
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => openCreateModal('UPDATE_RESIDENT')}
                  disabled={!portalData}
                >
                  <Plus className="w-3.5 h-3.5 mr-1" />
                  Gửi đề nghị
                </Button>
              </div>
            </div>

            {requestsError && (
              <div className="bg-red-50 border border-red-200 text-red-700 text-xs rounded-xl p-3 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 flex-shrink-0" />
                  <span>{requestsError}</span>
                </div>
                <Button size="sm" variant="outline" onClick={loadRequests}>
                  Thử lại
                </Button>
              </div>
            )}

            {loadingRequests && requests.length === 0 ? (
              <div className="py-12 text-center text-sm text-slate-500">
                Đang tải danh sách đề nghị chỉnh sửa...
              </div>
            ) : !requestsError && requests.length === 0 ? (
              <EmptyState
                icon={<FileEdit className="w-6 h-6" />}
                title="Bạn chưa gửi đề nghị chỉnh sửa nào"
                description="Nếu thông tin nhân khẩu hoặc liên hệ hộ gia đình chưa chính xác, hãy gửi yêu cầu cập nhật tại đây."
                actionText={portalData ? 'Gửi đề nghị đầu tiên' : undefined}
                onAction={portalData ? () => openCreateModal('UPDATE_RESIDENT') : undefined}
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="py-3 px-4">Thời gian gửi</th>
                      <th className="py-3 px-4">Loại đề nghị</th>
                      <th className="py-3 px-4">Nội dung đề xuất</th>
                      <th className="py-3 px-4 text-center">Trạng thái</th>
                      <th className="py-3 px-4 text-right">Chi tiết</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-sm">
                    {requests.map((req) => (
                      <tr key={req.id} className="hover:bg-slate-50/60">
                        <td className="py-3 px-4 text-xs text-slate-600 whitespace-nowrap">
                          {formatDateTimeVN(req.created_at)}
                        </td>
                        <td className="py-3 px-4 font-medium text-slate-800 whitespace-nowrap">
                          {CHANGE_REQUEST_TYPE_LABELS[req.request_type] || req.request_type}
                        </td>
                        <td className="py-3 px-4 text-xs text-slate-600 max-w-md">
                          <div className="line-clamp-2">
                            {formatProposedSummary(req.proposed_data)}
                          </div>
                          {req.reject_reason && (
                            <p className="text-red-600 mt-1 font-medium">
                              Lý do từ chối: {req.reject_reason}
                            </p>
                          )}
                        </td>
                        <td className="py-3 px-4 text-center whitespace-nowrap">
                          {renderStatusBadge(req.status)}
                        </td>
                        <td className="py-3 px-4 text-right whitespace-nowrap">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setDetailRequest(req)}
                          >
                            <Eye className="w-3.5 h-3.5 mr-1" />
                            Xem
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {requestsTotalPages > 1 && (
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs text-slate-600">
                <span>
                  Trang {requestsPage} / {requestsTotalPages} (Tổng {requestsTotal} đề nghị)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={requestsPage <= 1}
                    onClick={() => setRequestsPage((p) => Math.max(1, p - 1))}
                  >
                    Trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={requestsPage >= requestsTotalPages}
                    onClick={() => setRequestsPage((p) => Math.min(requestsTotalPages, p + 1))}
                  >
                    Sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: VOLUNTARY DONATION CAMPAIGNS (US-40) */}
        {activeTab === 'campaigns' && (
          <div className="p-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="bg-blue-50 border border-blue-200 rounded-xl px-3.5 py-2.5 text-xs text-blue-900 flex items-center gap-2">
                <Info className="w-4 h-4 text-blue-600 flex-shrink-0" />
                <span>
                  Cổng cư dân công khai tổng số tiền toàn khu đã quyên góp cho từng đợt vận động nhằm
                  bảo mật mức đóng góp riêng tư của từng hộ gia đình.
                </span>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={loadCampaigns}
                disabled={loadingCampaigns}
              >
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
                <Button size="sm" variant="outline" onClick={loadCampaigns}>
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
                title="Hiện chưa có đợt vận động quỹ nào"
                description="Khi Ban Quản Trị phát động các quỹ đóng góp tự nguyện, thông tin tổng hợp sẽ hiển thị tại đây."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {campaigns.map((camp) => (
                  <div
                    key={camp.id}
                    className="rounded-2xl border border-slate-200 p-4 flex flex-col justify-between gap-4 hover:border-blue-300 transition-colors"
                  >
                    <div className="space-y-2">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <span className="text-[11px] font-mono text-slate-400">{camp.code}</span>
                          <h3 className="text-base font-bold text-slate-900">{camp.name}</h3>
                        </div>
                        <Badge
                          variant={
                            camp.status === 'ACTIVE'
                              ? 'success'
                              : camp.status === 'CLOSED'
                                ? 'neutral'
                                : 'warning'
                          }
                        >
                          {camp.status === 'ACTIVE'
                            ? 'Đang vận động'
                            : camp.status === 'CLOSED'
                              ? 'Đã kết thúc'
                              : 'Chuẩn bị'}
                        </Badge>
                      </div>
                      {camp.description && (
                        <p className="text-xs text-slate-600">{camp.description}</p>
                      )}
                      <p className="text-xs text-slate-500">
                        Thời gian: {camp.start_date}
                        {camp.end_date ? ` → ${camp.end_date}` : ''}
                      </p>
                    </div>

                    <div className="bg-emerald-50/70 border border-emerald-100 rounded-xl p-3 flex items-center justify-between text-xs">
                      <div>
                        <span className="text-slate-600 block">Tổng quỹ đã tiếp nhận</span>
                        <span className="text-base font-bold text-emerald-700">
                          {formatVND(camp.total_collected)}
                        </span>
                      </div>
                      <div className="text-right">
                        <span className="text-slate-600 block">Số lượt ủng hộ</span>
                        <span className="text-sm font-semibold text-slate-800">
                          {camp.donation_count} hộ / lượt
                        </span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {campaignsTotalPages > 1 && (
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs text-slate-600">
                <span>
                  Trang {campaignsPage} / {campaignsTotalPages} (Tổng {campaignsTotal} đợt)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={campaignsPage <= 1}
                    onClick={() => setCampaignsPage((p) => Math.max(1, p - 1))}
                  >
                    Trước
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={campaignsPage >= campaignsTotalPages}
                    onClick={() => setCampaignsPage((p) => Math.min(campaignsTotalPages, p + 1))}
                  >
                    Sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Modal: Submit Change Request (US-34) */}
      <Modal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Gửi đề nghị chỉnh sửa thông tin"
        description="Thông tin đề xuất sẽ được Ban Quản Trị xem xét và phê duyệt."
        size="lg"
      >
        <form onSubmit={handleSubmitRequest} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Loại đề nghị *
            </label>
            <select
              value={reqType}
              onChange={(e) => handleRequestTypeChange(e.target.value as ChangeRequestType)}
              className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              <option value="UPDATE_RESIDENT">Cập nhật thông tin nhân khẩu</option>
              <option value="ADD_RESIDENT">Đăng ký bổ sung nhân khẩu mới</option>
              <option value="UPDATE_HOUSEHOLD">Cập nhật thông tin liên hệ hộ gia đình</option>
            </select>
          </div>

          {reqType === 'UPDATE_RESIDENT' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Chọn nhân khẩu cần chỉnh sửa *
              </label>
              <select
                value={selectedResidentId}
                onChange={(e) => {
                  const id = e.target.value;
                  setSelectedResidentId(id);
                  const found = portalData?.residents.find((r) => String(r.id) === id);
                  prefillResidentForm(found);
                }}
                required
                className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="">-- Chọn nhân khẩu --</option>
                {(portalData?.residents || []).map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.full_name} ({r.relationship_to_head || (r.is_head ? 'Chủ hộ' : 'Thành viên')})
                  </option>
                ))}
              </select>
            </div>
          )}

          {(reqType === 'UPDATE_RESIDENT' || reqType === 'ADD_RESIDENT') && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input
                label={`Họ và tên${reqType === 'ADD_RESIDENT' ? ' *' : ''}`}
                value={resFullName}
                onChange={(e) => setResFullName(e.target.value)}
                required={reqType === 'ADD_RESIDENT'}
              />
              <Input
                label={`Ngày sinh${reqType === 'ADD_RESIDENT' ? ' *' : ''}`}
                type="date"
                value={resDob}
                onChange={(e) => setResDob(e.target.value)}
                required={reqType === 'ADD_RESIDENT'}
              />
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Giới tính
                </label>
                <select
                  value={resGender}
                  onChange={(e) => setResGender(e.target.value as Gender)}
                  className="w-full bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
                >
                  <option value="NAM">Nam</option>
                  <option value="NU">Nữ</option>
                  <option value="KHAC">Khác</option>
                </select>
              </div>
              <Input
                label={`Quan hệ với chủ hộ${reqType === 'ADD_RESIDENT' ? ' *' : ''}`}
                placeholder="VD: Vợ, Con, Bố, Mẹ..."
                value={resRelationship}
                onChange={(e) => setResRelationship(e.target.value)}
                required={reqType === 'ADD_RESIDENT'}
              />
              <Input
                label="Số CCCD/CMND"
                value={resCccd}
                onChange={(e) => setResCccd(e.target.value)}
              />
              <Input
                label="Số điện thoại"
                value={resPhone}
                onChange={(e) => setResPhone(e.target.value)}
              />
              <div className="sm:col-span-2">
                <Input
                  label="Email"
                  type="email"
                  value={resEmail}
                  onChange={(e) => setResEmail(e.target.value)}
                />
              </div>
            </div>
          )}

          {reqType === 'UPDATE_HOUSEHOLD' && (
            <div className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Input
                  label="Số điện thoại liên hệ mới"
                  value={hhPhone}
                  onChange={(e) => setHhPhone(e.target.value)}
                />
                <Input
                  label="Email liên hệ mới"
                  type="email"
                  value={hhEmail}
                  onChange={(e) => setHhEmail(e.target.value)}
                />
              </div>
              <Input
                label="Ghi chú đề nghị"
                placeholder="Mô tả lý do thay đổi thông tin liên hệ hộ..."
                value={hhNote}
                onChange={(e) => setHhNote(e.target.value)}
              />
            </div>
          )}

          {/* Evidence files strings */}
          <div className="space-y-2 pt-2 border-t border-slate-100">
            <label className="block text-xs font-semibold text-slate-700">
              Tài liệu / Đường dẫn minh chứng đính kèm (tùy chọn)
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={evidenceInput}
                onChange={(e) => setEvidenceInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleAddEvidence();
                  }
                }}
                placeholder="Nhập đường dẫn ảnh CCCD / giấy khai sinh hoặc mã hồ sơ..."
                className="flex-1 bg-white border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
              <Button type="button" variant="outline" size="sm" onClick={handleAddEvidence}>
                Thêm tệp
              </Button>
            </div>
            {evidenceFiles.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {evidenceFiles.map((item) => (
                  <span
                    key={item}
                    className="inline-flex items-center gap-1.5 bg-slate-100 text-slate-700 px-2.5 py-1 rounded-lg text-xs"
                  >
                    <span className="max-w-[240px] truncate">{item}</span>
                    <button
                      type="button"
                      onClick={() =>
                        setEvidenceFiles((prev) => prev.filter((x) => x !== item))
                      }
                      className="text-slate-400 hover:text-red-600"
                      title="Xóa tài liệu"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2.5 pt-3 border-t border-slate-100">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Hủy
            </Button>
            <Button type="submit" variant="primary" disabled={submittingRequest}>
              {submittingRequest ? 'Đang gửi...' : 'Gửi đề nghị'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Change Request Detail */}
      <Modal
        isOpen={!!detailRequest}
        onClose={() => setDetailRequest(null)}
        title={`Chi tiết đề nghị #${detailRequest?.id || ''}`}
        size="md"
      >
        {detailRequest && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between bg-slate-50 rounded-xl p-3 border border-slate-200">
              <div>
                <p className="font-semibold text-slate-900">
                  {CHANGE_REQUEST_TYPE_LABELS[detailRequest.request_type] ||
                    detailRequest.request_type}
                </p>
                <p className="text-slate-500 mt-0.5">
                  Ngày gửi: {formatDateTimeVN(detailRequest.created_at)}
                </p>
              </div>
              {renderStatusBadge(detailRequest.status)}
            </div>

            {detailRequest.reject_reason && (
              <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-3">
                <p className="font-semibold">Lý do từ chối từ Ban Quản Trị:</p>
                <p className="mt-0.5">{detailRequest.reject_reason}</p>
              </div>
            )}

            <div>
              <h4 className="font-semibold text-slate-700 mb-2">Thông tin đề xuất cập nhật:</h4>
              <div className="border border-slate-200 rounded-xl divide-y divide-slate-100">
                {Object.entries(detailRequest.proposed_data || {}).map(([key, value]) => (
                  <div key={key} className="flex justify-between gap-4 px-3 py-2">
                    <span className="text-slate-500">{formatProposedFieldLabel(key)}</span>
                    <span className="font-medium text-slate-900 text-right">
                      {formatProposedFieldValue(key, value)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {detailRequest.evidence_files && detailRequest.evidence_files.length > 0 && (
              <div>
                <h4 className="font-semibold text-slate-700 mb-2">Tài liệu minh chứng:</h4>
                <ul className="space-y-1.5">
                  {detailRequest.evidence_files.map((file, idx) => (
                    <li
                      key={`${file}-${idx}`}
                      className="flex items-center justify-between bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5"
                    >
                      <span className="truncate font-mono text-[11px]">{file}</span>
                      {/^https?:\/\//i.test(file) && (
                        <a
                          href={file}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-blue-600 hover:underline inline-flex items-center gap-1 ml-2 flex-shrink-0"
                        >
                          Mở <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="flex justify-end pt-2">
              <Button variant="primary" size="sm" onClick={() => setDetailRequest(null)}>
                Đóng
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
