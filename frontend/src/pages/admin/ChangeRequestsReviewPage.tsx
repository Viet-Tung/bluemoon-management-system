import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  FileCheck2,
  RefreshCw,
  CheckCircle2,
  XCircle,
  Clock,
  Eye,
  AlertCircle,
  ExternalLink,
  FileText,
} from 'lucide-react';
import { ApiClient } from '../../api';
import { ChangeRequest, ChangeRequestStatus, Household } from '../../types';
import { useToast } from '../../context/useToast';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Modal } from '../../components/common/Modal';
import { EmptyState } from '../../components/common/EmptyState';
import {
  CHANGE_REQUEST_TYPE_LABELS,
  formatDateTimeVN,
  formatProposedFieldLabel,
  formatProposedFieldValue,
  formatProposedSummary,
} from '../../utils/format';

const PAGE_SIZE = 20;

export const ChangeRequestsReviewPage: React.FC = () => {
  const { success, error: toastError } = useToast();

  const [requests, setRequests] = useState<ChangeRequest[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<'ALL' | ChangeRequestStatus>('PENDING');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [households, setHouseholds] = useState<Household[]>([]);

  // Review modal state
  const [selectedRequest, setSelectedRequest] = useState<ChangeRequest | null>(null);
  const [rejectReason, setRejectReason] = useState('');
  const [submittingAction, setSubmittingAction] = useState(false);

  const loadRequests = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const params: { page?: number; page_size?: number; status?: string } = {
        page,
        page_size: PAGE_SIZE,
      };
      if (statusFilter !== 'ALL') params.status = statusFilter;

      const res = await ApiClient.getChangeRequests(params);
      setRequests(res.items || []);
      setTotal(res.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải danh sách đề nghị chỉnh sửa thông tin.';
      setErrorMessage(msg);
      toastError(msg);
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, toastError]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadRequests();
    });
    return () => {
      cancelled = true;
    };
  }, [loadRequests]);

  useEffect(() => {
    let active = true;
    ApiClient.fetchAllPages<Household>((p, ps) =>
      ApiClient.getHouseholds({ page: p, page_size: ps })
    )
      .then((items) => {
        if (active) setHouseholds(items);
      })
      .catch(() => {
        // Non-blocking household label lookup
      });
    return () => {
      active = false;
    };
  }, []);

  const householdMap = useMemo(() => {
    const map = new Map<number, Household>();
    households.forEach((h) => map.set(h.id, h));
    return map;
  }, [households]);

  const resolveHouseholdLabel = (req: ChangeRequest) => {
    if (req.apartment_code || req.household_code) {
      return `${req.apartment_code ? `Căn hộ ${req.apartment_code}` : ''}${
        req.apartment_code && req.household_code ? ' · ' : ''
      }${req.household_code || ''}`;
    }
    const hh = householdMap.get(req.household_id);
    if (hh) {
      return `${hh.apartment_code ? `Căn hộ ${hh.apartment_code} · ` : ''}${hh.household_code}${
        hh.head_name ? ` (${hh.head_name})` : ''
      }`;
    }
    return `Mã hộ ${req.household_id}`;
  };

  const handleApprove = async () => {
    if (!selectedRequest) return;
    if (
      !window.confirm(
        `Phê duyệt yêu cầu #${selectedRequest.id}? Dữ liệu hộ khẩu / nhân khẩu sẽ được cập nhật chính thức.`
      )
    ) {
      return;
    }
    setSubmittingAction(true);
    try {
      await ApiClient.approveChangeRequest(selectedRequest.id);
      success(`Đã phê duyệt yêu cầu chỉnh sửa #${selectedRequest.id}.`);
      setSelectedRequest(null);
      loadRequests();
    } catch (err: any) {
      if (err?.code === 'REQUEST_ALREADY_PROCESSED') {
        toastError('Yêu cầu này đã được xử lý trước đó. Danh sách sẽ được cập nhật lại.');
        setSelectedRequest(null);
        loadRequests();
      } else if (err?.code === 'DUPLICATE_CCCD') {
        toastError(
          err?.details?.[0]?.message ||
            err.message ||
            'Không thể duyệt do số CCCD bị trùng với nhân khẩu khác trong hệ thống.'
        );
      } else {
        toastError(err.message || 'Không thể phê duyệt yêu cầu.');
      }
    } finally {
      setSubmittingAction(false);
    }
  };

  const handleReject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRequest) return;
    if (!rejectReason.trim()) {
      toastError('Vui lòng nhập lý do từ chối để cư dân nắm thông tin.');
      return;
    }
    setSubmittingAction(true);
    try {
      await ApiClient.rejectChangeRequest(selectedRequest.id, rejectReason.trim());
      success(`Đã từ chối yêu cầu #${selectedRequest.id}.`);
      setSelectedRequest(null);
      setRejectReason('');
      loadRequests();
    } catch (err: any) {
      if (err?.code === 'REQUEST_ALREADY_PROCESSED') {
        toastError('Yêu cầu này đã được xử lý trước đó. Danh sách sẽ được cập nhật lại.');
        setSelectedRequest(null);
        loadRequests();
      } else {
        toastError(err.message || 'Không thể từ chối yêu cầu.');
      }
    } finally {
      setSubmittingAction(false);
    }
  };

  const renderStatusBadge = (status: ChangeRequestStatus) => {
    if (status === 'APPROVED') {
      return (
        <Badge variant="success">
          <span className="inline-flex items-center gap-1">
            <CheckCircle2 className="w-3 h-3" /> Đã duyệt
          </span>
        </Badge>
      );
    }
    if (status === 'REJECTED') {
      return (
        <Badge variant="danger">
          <span className="inline-flex items-center gap-1">
            <XCircle className="w-3 h-3" /> Đã từ chối
          </span>
        </Badge>
      );
    }
    return (
      <Badge variant="warning">
        <span className="inline-flex items-center gap-1">
          <Clock className="w-3 h-3" /> Chờ duyệt
        </span>
      </Badge>
    );
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight flex items-center gap-2.5">
            <FileCheck2 className="w-6 h-6 text-blue-600" />
            <span>Duyệt Đề nghị Chỉnh sửa Hồ sơ</span>
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Kiểm tra thông tin và tài liệu minh chứng cư dân gửi từ Cổng thông tin trước khi cập
            nhật dữ liệu chính thức.
          </p>
        </div>

        <Button variant="outline" size="sm" onClick={loadRequests} disabled={loading}>
          <RefreshCw className={`w-4 h-4 mr-1.5 ${loading ? 'animate-spin' : ''}`} />
          Làm mới
        </Button>
      </div>

      {/* Filters & Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            {(
              [
                { value: 'PENDING', label: 'Chờ xét duyệt' },
                { value: 'APPROVED', label: 'Đã phê duyệt' },
                { value: 'REJECTED', label: 'Đã từ chối' },
                { value: 'ALL', label: 'Tất cả' },
              ] as const
            ).map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => {
                  setStatusFilter(opt.value);
                  setPage(1);
                }}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-colors ${
                  statusFilter === opt.value
                    ? 'bg-blue-600 text-white shadow-xs'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <span className="text-xs text-slate-500">Tổng số: {total} yêu cầu</span>
        </div>

        {errorMessage && (
          <div className="bg-red-50 border border-red-200 text-red-700 text-xs rounded-xl p-3 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {loading && requests.length === 0 ? (
          <div className="py-12 text-center text-sm text-slate-500">
            Đang tải danh sách yêu cầu chỉnh sửa...
          </div>
        ) : requests.length === 0 ? (
          <EmptyState
            icon={<FileCheck2 className="w-6 h-6" />}
            title="Không có đề nghị chỉnh sửa nào"
            description={
              statusFilter === 'PENDING'
                ? 'Hiện tại không còn yêu cầu nào đang chờ Ban Quản Trị phê duyệt.'
                : 'Không tìm thấy yêu cầu nào khớp với bộ lọc đã chọn.'
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="py-3 px-4">Mã / Thời gian</th>
                  <th className="py-3 px-4">Hộ gia đình</th>
                  <th className="py-3 px-4">Loại đề nghị</th>
                  <th className="py-3 px-4">Thông tin đề xuất</th>
                  <th className="py-3 px-4 text-center">Trạng thái</th>
                  <th className="py-3 px-4 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {requests.map((req) => (
                  <tr key={req.id} className="hover:bg-slate-50/60">
                    <td className="py-3 px-4 whitespace-nowrap">
                      <div className="font-mono text-xs font-bold text-slate-800">#{req.id}</div>
                      <div className="text-[11px] text-slate-500">
                        {formatDateTimeVN(req.created_at)}
                      </div>
                    </td>
                    <td className="py-3 px-4 text-xs font-medium text-slate-800">
                      {resolveHouseholdLabel(req)}
                    </td>
                    <td className="py-3 px-4 text-xs font-semibold text-slate-700 whitespace-nowrap">
                      {CHANGE_REQUEST_TYPE_LABELS[req.request_type] || req.request_type}
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-600 max-w-md">
                      <div className="line-clamp-2">{formatProposedSummary(req.proposed_data)}</div>
                      {req.evidence_files && req.evidence_files.length > 0 && (
                        <span className="inline-block mt-1 text-[11px] text-blue-600 font-medium">
                          {req.evidence_files.length} tệp minh chứng đính kèm
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-center whitespace-nowrap">
                      {renderStatusBadge(req.status)}
                    </td>
                    <td className="py-3 px-4 text-right whitespace-nowrap">
                      <Button
                        variant={req.status === 'PENDING' ? 'primary' : 'outline'}
                        size="sm"
                        onClick={() => {
                          setSelectedRequest(req);
                          setRejectReason('');
                        }}
                      >
                        <Eye className="w-3.5 h-3.5 mr-1" />
                        {req.status === 'PENDING' ? 'Xem & Duyệt' : 'Xem chi tiết'}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs text-slate-600">
            <span>
              Trang {page} / {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Trước
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Sau
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* Review Modal */}
      <Modal
        isOpen={!!selectedRequest}
        onClose={() => setSelectedRequest(null)}
        title={`Xử lý đề nghị chỉnh sửa #${selectedRequest?.id || ''}`}
        description={
          selectedRequest
            ? `${resolveHouseholdLabel(selectedRequest)} · ${
                CHANGE_REQUEST_TYPE_LABELS[selectedRequest.request_type] ||
                selectedRequest.request_type
              }`
            : ''
        }
        size="lg"
      >
        {selectedRequest && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between bg-slate-50 border border-slate-200 rounded-xl p-3">
              <div className="space-y-0.5">
                <p className="font-semibold text-slate-800">
                  Ngày gửi: {formatDateTimeVN(selectedRequest.created_at)}
                </p>
                {selectedRequest.resident_id && (
                  <p className="text-slate-500">
                    Mã nhân khẩu mục tiêu: #{selectedRequest.resident_id}
                  </p>
                )}
              </div>
              {renderStatusBadge(selectedRequest.status)}
            </div>

            <div>
              <h4 className="font-semibold text-slate-700 mb-2">Dữ liệu đề xuất cập nhật:</h4>
              <div className="border border-slate-200 rounded-xl divide-y divide-slate-100">
                {Object.entries(selectedRequest.proposed_data || {}).map(([key, val]) => (
                  <div key={key} className="flex justify-between gap-4 px-3 py-2">
                    <span className="text-slate-500">{formatProposedFieldLabel(key)}</span>
                    <span className="font-semibold text-slate-900 text-right">
                      {formatProposedFieldValue(key, val)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {selectedRequest.evidence_files && selectedRequest.evidence_files.length > 0 && (
              <div>
                <h4 className="font-semibold text-slate-700 mb-2">Tài liệu minh chứng:</h4>
                <ul className="space-y-1.5">
                  {selectedRequest.evidence_files.map((file, idx) => {
                    const isHttpUrl = /^https?:\/\//i.test(file);
                    const displayName = isHttpUrl ? file : file.split('/').pop() || file;
                    return (
                      <li
                        key={`${file}-${idx}`}
                        className="flex items-center justify-between gap-2 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2"
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <FileText className="w-3.5 h-3.5 text-slate-500 flex-shrink-0" />
                          <div className="min-w-0">
                            <p className="font-medium text-slate-800 truncate" title={file}>
                              {displayName}
                            </p>
                            {!isHttpUrl && (
                              <p className="font-mono text-[10px] text-slate-400 truncate">
                                {file}
                              </p>
                            )}
                          </div>
                        </div>
                        {isHttpUrl ? (
                          <a
                            href={file}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-blue-600 hover:underline inline-flex items-center gap-1 ml-2 flex-shrink-0"
                          >
                            Mở <ExternalLink className="w-3 h-3" />
                          </a>
                        ) : (
                          <Badge variant="info" size="sm">
                            Tệp đã tải lên
                          </Badge>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}

            {selectedRequest.status === 'PENDING' ? (
              <form
                onSubmit={handleReject}
                className="space-y-4 pt-3 border-t border-slate-200"
              >
                <Input
                  label="Lý do từ chối (bắt buộc nếu từ chối)"
                  placeholder="VD: Ảnh CCCD mờ hoặc thông tin không khớp với sổ hộ khẩu..."
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                />
                <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setSelectedRequest(null)}
                  >
                    Đóng
                  </Button>
                  <div className="flex items-center gap-2">
                    <Button type="submit" variant="danger" disabled={submittingAction}>
                      <XCircle className="w-3.5 h-3.5 mr-1" />
                      Từ chối
                    </Button>
                    <Button
                      type="button"
                      variant="primary"
                      onClick={handleApprove}
                      disabled={submittingAction}
                    >
                      <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                      Phê duyệt
                    </Button>
                  </div>
                </div>
              </form>
            ) : (
              <div className="space-y-2 pt-2 border-t border-slate-200">
                {selectedRequest.reject_reason && (
                  <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-3">
                    <span className="font-semibold">Lý do từ chối: </span>
                    {selectedRequest.reject_reason}
                  </div>
                )}
                {selectedRequest.reviewed_at && (
                  <p className="text-slate-500">
                    Thời gian xử lý: {formatDateTimeVN(selectedRequest.reviewed_at)}
                  </p>
                )}
                <div className="flex justify-end">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setSelectedRequest(null)}
                  >
                    Đóng
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};
