import React, { useEffect, useState, useCallback } from 'react';
import {
  Database,
  HardDriveDownload,
  Clock,
  RefreshCw,
  AlertCircle,
  RotateCcw,
  Eye,
  Save,
  CheckCircle2,
  ShieldAlert,
  Loader2,
} from 'lucide-react';
import { ApiClient } from '../../api';
import { BackupJob, BackupPolicy } from '../../types';
import { Button } from '../../components/common/Button';
import { Badge } from '../../components/common/Badge';
import { Input } from '../../components/common/Input';
import { Modal } from '../../components/common/Modal';
import { useToast } from '../../context/useToast';

const PAGE_SIZE = 20;

export const SystemBackupPage: React.FC = () => {
  const { success, error: toastError } = useToast();

  // Backup / Restore Jobs state
  const [jobs, setJobs] = useState<BackupJob[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [backingUp, setBackingUp] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Polling active 202 job (GET /system/backups/{id})
  const [pollingJob, setPollingJob] = useState<BackupJob | null>(null);

  // Backup Policy state (GET/PATCH /system/backup-policy)
  const [policy, setPolicy] = useState<BackupPolicy | null>(null);
  const [policyLoading, setPolicyLoading] = useState(false);
  const [policySaving, setPolicySaving] = useState(false);
  const [cronSchedule, setCronSchedule] = useState('0 2 * * *');
  const [retentionDays, setRetentionDays] = useState('30');
  const [storageTarget, setStorageTarget] = useState('');
  const [policyEnabled, setPolicyEnabled] = useState(true);
  const [policyErrors, setPolicyErrors] = useState<{
    cron_schedule?: string;
    retention_days?: string;
    storage_target?: string;
  }>({});

  // Detail & Restore PA B modals
  const [detailJob, setDetailJob] = useState<BackupJob | null>(null);
  const [loadingDetailId, setLoadingDetailId] = useState<number | null>(null);
  const [restoreTarget, setRestoreTarget] = useState<BackupJob | null>(null);
  const [restoring, setRestoring] = useState(false);
  const [cutoverJob, setCutoverJob] = useState<BackupJob | null>(null);

  const loadPolicy = useCallback(async () => {
    setPolicyLoading(true);
    try {
      const data = await ApiClient.getBackupPolicy();
      setPolicy(data);
      setCronSchedule(data.cron_schedule || '0 2 * * *');
      setRetentionDays(String(data.retention_days ?? 30));
      setStorageTarget(data.storage_target || '');
      setPolicyEnabled(Boolean(data.enabled));
      setPolicyErrors({});
    } catch (err: any) {
      toastError(err.message || 'Không thể tải chính sách sao lưu tự động.');
    } finally {
      setPolicyLoading(false);
    }
  }, [toastError]);

  const loadJobs = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await ApiClient.getBackupJobs({
        page,
        page_size: PAGE_SIZE,
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
      });
      setJobs(data.items || []);
      setTotal(data.total || 0);
    } catch (err: any) {
      const msg = err.message || 'Không thể tải lịch sử sao lưu từ máy chủ.';
      setErrorMessage(msg);
      toastError(msg);
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, toastError]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadPolicy();
    });
    return () => {
      cancelled = true;
    };
  }, [loadPolicy]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadJobs();
    });
    return () => {
      cancelled = true;
    };
  }, [loadJobs]);

  // Poll job status until terminal (SUCCEEDED / FAILED)
  const pollingJobId = pollingJob?.id ?? null;
  const pollingJobStatus = pollingJob?.status ?? null;
  useEffect(() => {
    if (!pollingJobId || (pollingJobStatus !== 'QUEUED' && pollingJobStatus !== 'RUNNING')) {
      return;
    }

    let cancelled = false;
    const timer = setInterval(async () => {
      try {
        const updated = await ApiClient.getBackupJob(pollingJobId);
        if (cancelled) return;

        setPollingJob(updated);
        setJobs((prev) => prev.map((j) => (j.id === updated.id ? updated : j)));

        if (updated.status === 'SUCCEEDED' || updated.status === 'FAILED') {
          clearInterval(timer);
          loadJobs();
          if (updated.status === 'SUCCEEDED') {
            if (updated.job_type === 'RESTORE') {
              success(`Phục hồi dữ liệu #${updated.id} sang CSDL đích đã hoàn tất!`);
              setCutoverJob(updated);
            } else {
              success(`Phiên sao lưu #${updated.id} đã hoàn tất thành công!`);
            }
          } else {
            toastError(
              updated.error_message ||
                `Tác vụ ${updated.job_type === 'RESTORE' ? 'phục hồi' : 'sao lưu'} #${updated.id} thất bại.`
            );
          }
        }
      } catch {
        // Ignore transient poll errors; next tick will retry
      }
    }, 2000);

    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [pollingJobId, pollingJobStatus, loadJobs, success, toastError]);

  const handleSavePolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    const errs: { cron_schedule?: string; retention_days?: string; storage_target?: string } = {};

    const cleanedCron = cronSchedule.trim().split(/\s+/).join(' ');
    if (!cleanedCron || cleanedCron.split(' ').length !== 5) {
      errs.cron_schedule = 'Biểu thức cron phải gồm đúng 5 trường (phút giờ ngày tháng thứ), ví dụ: 0 2 * * *.';
    }

    const parsedRetention = Number(retentionDays);
    if (!Number.isInteger(parsedRetention) || parsedRetention < 30) {
      errs.retention_days = 'Thời gian lưu giữ tối thiểu là 30 ngày (số nguyên).';
    }

    const cleanedTarget = storageTarget.trim();
    if (!cleanedTarget) {
      errs.storage_target = 'Đường dẫn / đích lưu trữ độc lập không được để trống.';
    }

    if (Object.keys(errs).length > 0) {
      setPolicyErrors(errs);
      return;
    }

    setPolicyErrors({});
    setPolicySaving(true);
    try {
      const updated = await ApiClient.updateBackupPolicy({
        cron_schedule: cleanedCron,
        retention_days: parsedRetention,
        storage_target: cleanedTarget,
        enabled: policyEnabled,
      });
      setPolicy(updated);
      setCronSchedule(updated.cron_schedule);
      setRetentionDays(String(updated.retention_days));
      setStorageTarget(updated.storage_target);
      setPolicyEnabled(Boolean(updated.enabled));
      success('Đã lưu chính sách sao lưu tự động thành công!');
    } catch (err: any) {
      toastError(err.message || 'Không thể cập nhật chính sách sao lưu.');
    } finally {
      setPolicySaving(false);
    }
  };

  const handleTriggerBackup = async () => {
    setBackingUp(true);
    try {
      const job = await ApiClient.triggerBackup();
      success(`Đã khởi tạo tiến trình sao lưu dữ liệu (Bản ghi #${job.id}, trạng thái: ${job.status}).`);
      if (job.status === 'QUEUED' || job.status === 'RUNNING') {
        setPollingJob(job);
      }
      if (page !== 1) {
        setPage(1);
      } else {
        loadJobs();
      }
    } catch (err: any) {
      toastError(err.message || 'Không thể kích hoạt sao lưu.');
    } finally {
      setBackingUp(false);
    }
  };

  const handleViewDetail = async (job: BackupJob) => {
    setLoadingDetailId(job.id);
    try {
      const fresh = await ApiClient.getBackupJob(job.id);
      setDetailJob(fresh);
    } catch (err: any) {
      toastError(err.message || 'Không thể tải chi tiết tác vụ.');
    } finally {
      setLoadingDetailId(null);
    }
  };

  const handleConfirmRestore = async () => {
    if (!restoreTarget) return;
    setRestoring(true);
    try {
      const restoreJob = await ApiClient.restoreBackup(restoreTarget.id);
      setRestoreTarget(null);
      success(
        `Đã khởi tạo tác vụ phục hồi #${restoreJob.id} từ bản sao lưu #${restoreTarget.id} sang CSDL đích độc lập.`
      );
      if (restoreJob.status === 'QUEUED' || restoreJob.status === 'RUNNING') {
        setPollingJob(restoreJob);
      } else if (restoreJob.status === 'SUCCEEDED') {
        setCutoverJob(restoreJob);
      }
      if (page !== 1) {
        setPage(1);
      } else {
        loadJobs();
      }
    } catch (err: any) {
      toastError(err.message || 'Không thể khởi tạo phục hồi dữ liệu.');
    } finally {
      setRestoring(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const formatBytes = (bytes?: number | null) => {
    if (bytes === undefined || bytes === null) return '---';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  const getStatusBadge = (status: BackupJob['status']) => {
    switch (status) {
      case 'SUCCEEDED':
        return (
          <Badge variant="success" dot size="sm">
            Thành công
          </Badge>
        );
      case 'RUNNING':
        return (
          <Badge variant="info" dot size="sm">
            Đang chạy
          </Badge>
        );
      case 'QUEUED':
        return (
          <Badge variant="warning" dot size="sm">
            Chờ xử lý
          </Badge>
        );
      case 'FAILED':
        return (
          <Badge variant="danger" dot size="sm">
            Thất bại
          </Badge>
        );
      default:
        return <Badge size="sm">{status}</Badge>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <Database className="w-6 h-6 text-blue-600" />
            <span>Sao lưu & Phục hồi Dữ liệu</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Cấu hình lịch sao lưu tự động hằng ngày (tối thiểu 30 ngày), kích hoạt sao lưu thủ công và phục hồi an toàn sang CSDL đích độc lập.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              loadPolicy();
              loadJobs();
            }}
            isLoading={loading}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Làm mới
          </Button>
          <Button
            onClick={handleTriggerBackup}
            variant="primary"
            size="sm"
            isLoading={backingUp}
            icon={<HardDriveDownload className="w-3.5 h-3.5" />}
          >
            Kích hoạt sao lưu ngay
          </Button>
        </div>
      </div>

      {/* Live Polling Banner */}
      {pollingJob && (pollingJob.status === 'QUEUED' || pollingJob.status === 'RUNNING') && (
        <div className="p-4 rounded-2xl bg-blue-50 border border-blue-200 text-blue-900 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Loader2 className="w-4 h-4 text-blue-600 animate-spin flex-shrink-0" />
            <div>
              <p className="font-bold">
                Đang theo dõi tiến trình {pollingJob.job_type === 'RESTORE' ? 'Phục hồi' : 'Sao lưu'} #{pollingJob.id} ({pollingJob.status === 'QUEUED' ? 'Chờ xử lý' : 'Đang chạy'})
              </p>
              <p className="text-blue-700 mt-0.5">
                Trạng thái sẽ tự động cập nhật sau mỗi 2 giây cho tới khi hoàn tất.
              </p>
            </div>
          </div>
          {getStatusBadge(pollingJob.status)}
        </div>
      )}

      {/* Backend Connection Error Banner */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
            <div>
              <p className="font-bold">Lỗi kết nối máy chủ</p>
              <p className="text-rose-700 mt-0.5">{errorMessage}</p>
            </div>
          </div>
          <Button size="sm" variant="outline" onClick={loadJobs}>
            Thử lại
          </Button>
        </div>
      )}

      {/* Backup Policy Form (GET/PATCH /system/backup-policy) */}
      <form
        onSubmit={handleSavePolicy}
        className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5 space-y-4"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center flex-shrink-0">
              <Clock className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Chính sách sao lưu tự động</h2>
              <p className="text-[11px] text-slate-500">
                Mặc định 02:00 sáng hằng ngày (<code className="font-mono">0 2 * * *</code>), lưu giữ tối thiểu 30 ngày, RTO &le; 2 giờ.
              </p>
            </div>
          </div>
          {policy?.updated_at && (
            <span className="text-[11px] text-slate-400 font-mono">
              Cập nhật: {new Date(policy.updated_at).toLocaleString('vi-VN')}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Input
            label="Lịch chạy Cron (5 trường)"
            placeholder="0 2 * * *"
            value={cronSchedule}
            onChange={(e) => {
              setCronSchedule(e.target.value);
              if (policyErrors.cron_schedule) {
                setPolicyErrors((p) => ({ ...p, cron_schedule: undefined }));
              }
            }}
            error={policyErrors.cron_schedule}
            disabled={policyLoading}
            required
          />

          <Input
            label="Số ngày lưu giữ (tối thiểu 30)"
            type="number"
            min={30}
            value={retentionDays}
            onChange={(e) => {
              setRetentionDays(e.target.value);
              if (policyErrors.retention_days) {
                setPolicyErrors((p) => ({ ...p, retention_days: undefined }));
              }
            }}
            error={policyErrors.retention_days}
            disabled={policyLoading}
            required
          />

          <Input
            label="Đích lưu trữ độc lập"
            placeholder="/var/backups/bluemoon"
            value={storageTarget}
            onChange={(e) => {
              setStorageTarget(e.target.value);
              if (policyErrors.storage_target) {
                setPolicyErrors((p) => ({ ...p, storage_target: undefined }));
              }
            }}
            error={policyErrors.storage_target}
            disabled={policyLoading}
            required
          />
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
          <label className="inline-flex items-center gap-2.5 text-xs font-medium text-slate-700 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={policyEnabled}
              onChange={(e) => setPolicyEnabled(e.target.checked)}
              disabled={policyLoading}
              className="w-4 h-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            <span>Bật lịch sao lưu tự động định kỳ</span>
          </label>

          <Button
            type="submit"
            variant="primary"
            size="sm"
            isLoading={policySaving}
            disabled={policyLoading}
            icon={<Save className="w-3.5 h-3.5" />}
          >
            Lưu chính sách
          </Button>
        </div>
      </form>

      {/* Backup & Restore Jobs Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-800">Lịch sử tác vụ sao lưu & phục hồi</h3>
            <span className="text-xs text-slate-500 font-mono">Tổng số: {total} phiên</span>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500 font-medium">Trạng thái:</span>
            <select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="bg-slate-50 border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
            >
              <option value="ALL">Tất cả</option>
              <option value="SUCCEEDED">Thành công</option>
              <option value="RUNNING">Đang chạy</option>
              <option value="QUEUED">Chờ xử lý</option>
              <option value="FAILED">Thất bại</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Phiên / Loại</th>
                <th className="py-3 px-4">Nguồn kích hoạt</th>
                <th className="py-3 px-4">Thời điểm yêu cầu</th>
                <th className="py-3 px-4">Hoàn tất / Hết hạn</th>
                <th className="py-3 px-4">Dung lượng & Vị trí</th>
                <th className="py-3 px-4 text-center">Trạng thái</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {jobs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">
                    {loading ? 'Đang tải lịch sử sao lưu...' : 'Chưa có bản ghi sao lưu hoặc phục hồi nào.'}
                  </td>
                </tr>
              ) : (
                jobs.map((job) => {
                  const canRestore = job.job_type === 'BACKUP' && job.status === 'SUCCEEDED';
                  return (
                    <tr key={job.id} className="hover:bg-slate-50">
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-bold text-blue-700">#{job.id}</span>
                          <Badge
                            variant={job.job_type === 'RESTORE' ? 'purple' : 'info'}
                            size="sm"
                          >
                            {job.job_type === 'RESTORE' ? 'Phục hồi' : 'Sao lưu'}
                          </Badge>
                        </div>
                        {job.source_backup_id && (
                          <p className="text-[11px] text-slate-500 mt-0.5 font-mono">
                            Nguồn: #{job.source_backup_id}
                          </p>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-slate-700">
                        <p className="font-medium">
                          {job.trigger_type === 'SCHEDULED' ? 'Định kỳ tự động' : 'Thủ công'}
                        </p>
                        <p className="text-[11px] text-slate-400">
                          {job.requested_by ? `Tài khoản #${job.requested_by}` : 'Hệ thống tự động'}
                        </p>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-slate-600 whitespace-nowrap">
                        {new Date(job.requested_at).toLocaleString('vi-VN')}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-slate-600 whitespace-nowrap">
                        <p>{job.finished_at ? new Date(job.finished_at).toLocaleString('vi-VN') : '---'}</p>
                        {job.expires_at && (
                          <p className="text-[10px] text-slate-400 mt-0.5">
                            HSD: {new Date(job.expires_at).toLocaleDateString('vi-VN')}
                          </p>
                        )}
                      </td>
                      <td className="py-3.5 px-4">
                        <p className="font-mono font-semibold text-slate-800">
                          {formatBytes(job.size_bytes)}
                        </p>
                        {job.storage_location && (
                          <p
                            className="text-[11px] font-mono text-slate-500 truncate max-w-[200px]"
                            title={job.storage_location}
                          >
                            {job.storage_location}
                          </p>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <div className="flex flex-col items-center gap-1">
                          {getStatusBadge(job.status)}
                          {job.status === 'FAILED' && job.error_message && (
                            <span
                              className="text-[10px] text-rose-600 max-w-[140px] truncate"
                              title={job.error_message}
                            >
                              {job.error_message}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => handleViewDetail(job)}
                            disabled={loadingDetailId === job.id}
                            className="text-xs font-semibold text-slate-600 hover:text-blue-600 px-2 py-1 rounded-lg hover:bg-blue-50 transition inline-flex items-center gap-1"
                            title="Xem chi tiết tác vụ"
                          >
                            <Eye className="w-3.5 h-3.5" />
                            <span>Chi tiết</span>
                          </button>

                          {canRestore && (
                            <button
                              type="button"
                              onClick={() => setRestoreTarget(job)}
                              className="text-xs font-semibold text-amber-700 hover:text-amber-900 px-2 py-1 rounded-lg hover:bg-amber-50 transition inline-flex items-center gap-1"
                              title="Khôi phục từ bản sao lưu này sang CSDL đích độc lập"
                            >
                              <RotateCcw className="w-3.5 h-3.5" />
                              <span>Phục hồi</span>
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
          <span>
            Trang {page} / {totalPages} (Tổng {total} phiên)
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1 || loading}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Trang trước
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= totalPages || loading}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Trang sau
            </Button>
          </div>
        </div>
      </div>

      {/* Job Detail Modal */}
      {detailJob && (
        <Modal
          isOpen={true}
          onClose={() => setDetailJob(null)}
          title={`Chi tiết tác vụ ${detailJob.job_type === 'RESTORE' ? 'Phục hồi' : 'Sao lưu'} #${detailJob.id}`}
          description="Thông tin chi tiết bản ghi từ máy chủ."
        >
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 p-4 bg-slate-50 border border-slate-200 rounded-2xl">
              <div>
                <p className="text-slate-400">Loại tác vụ</p>
                <p className="font-bold text-slate-900 mt-0.5">{detailJob.job_type}</p>
              </div>
              <div>
                <p className="text-slate-400">Trạng thái</p>
                <div className="mt-1">{getStatusBadge(detailJob.status)}</div>
              </div>
              <div>
                <p className="text-slate-400">Nguồn kích hoạt</p>
                <p className="font-medium text-slate-800 mt-0.5">
                  {detailJob.trigger_type === 'SCHEDULED' ? 'Định kỳ tự động' : 'Thủ công'}
                </p>
              </div>
              <div>
                <p className="text-slate-400">Dung lượng</p>
                <p className="font-mono font-semibold text-slate-800 mt-0.5">
                  {formatBytes(detailJob.size_bytes)}
                </p>
              </div>
              <div>
                <p className="text-slate-400">Thời điểm yêu cầu</p>
                <p className="font-mono text-slate-700 mt-0.5">
                  {new Date(detailJob.requested_at).toLocaleString('vi-VN')}
                </p>
              </div>
              <div>
                <p className="text-slate-400">Thời điểm hoàn tất</p>
                <p className="font-mono text-slate-700 mt-0.5">
                  {detailJob.finished_at
                    ? new Date(detailJob.finished_at).toLocaleString('vi-VN')
                    : '---'}
                </p>
              </div>
              {detailJob.source_backup_id && (
                <div>
                  <p className="text-slate-400">Bản sao lưu nguồn</p>
                  <p className="font-mono font-bold text-blue-700 mt-0.5">
                    #{detailJob.source_backup_id}
                  </p>
                </div>
              )}
              {detailJob.expires_at && (
                <div>
                  <p className="text-slate-400">Hạn lưu giữ</p>
                  <p className="font-mono text-slate-700 mt-0.5">
                    {new Date(detailJob.expires_at).toLocaleString('vi-VN')}
                  </p>
                </div>
              )}
            </div>

            {detailJob.storage_location && (
              <div className="p-3.5 bg-slate-900 text-slate-100 rounded-xl space-y-1">
                <p className="text-[11px] text-slate-400">
                  {detailJob.job_type === 'RESTORE'
                    ? 'CSDL đích đã phục hồi:'
                    : 'Vị trí lưu trữ tệp sao lưu:'}
                </p>
                <p className="font-mono text-emerald-400 break-all select-all">
                  {detailJob.storage_location}
                </p>
              </div>
            )}

            {detailJob.job_type === 'RESTORE' && detailJob.status === 'SUCCEEDED' && (
              <div className="p-3.5 bg-amber-50 border border-amber-200 rounded-xl text-amber-900 space-y-1">
                <p className="font-bold">Hướng dẫn cắt chuyển kết nối CSDL:</p>
                <p className="leading-relaxed">
                  Dữ liệu đã được phục hồi an toàn ra CSDL đích độc lập và tự động đồng bộ bộ đếm số chứng từ (<code className="font-mono">document_counters</code>). Quản trị kỹ thuật vui lòng cập nhật biến môi trường <code className="font-mono font-bold">DATABASE_URL</code> trỏ sang vị trí CSDL đích ở trên và khởi động lại máy chủ ứng dụng để hoàn tất cắt chuyển.
                </p>
              </div>
            )}

            {detailJob.error_message && (
              <div className="p-3.5 bg-rose-50 border border-rose-200 rounded-xl text-rose-800">
                <p className="font-bold">Chi tiết lỗi:</p>
                <p className="mt-1 font-mono break-words">{detailJob.error_message}</p>
              </div>
            )}

            <div className="flex justify-end pt-2">
              <Button variant="primary" size="sm" onClick={() => setDetailJob(null)}>
                Đóng
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Confirm Restore Modal (PA B) */}
      {restoreTarget && (
        <Modal
          isOpen={true}
          onClose={() => !restoring && setRestoreTarget(null)}
          title={`Xác nhận phục hồi từ bản sao lưu #${restoreTarget.id}`}
          description="Phục hồi an toàn vào một CSDL mới độc lập, không ghi đè trực tiếp dữ liệu đang chạy."
        >
          <div className="space-y-4 text-xs">
            <div className="p-4 bg-amber-50 border border-amber-200 rounded-2xl text-amber-950 flex items-start gap-3">
              <ShieldAlert className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
              <div className="space-y-1.5">
                <p className="font-bold">Lưu ý cơ chế phục hồi sang CSDL đích độc lập:</p>
                <ul className="list-disc pl-4 space-y-1 leading-relaxed">
                  <li>
                    Hệ thống sẽ kiểm định tệp sao lưu và phục hồi vào một <strong>CSDL mới độc lập</strong> (<code className="font-mono">bluemoon_restored_*</code>), <strong>không ghi đè</strong> trực tiếp lên CSDL đang chạy.
                  </li>
                  <li>
                    Bộ đếm số biên lai/phiếu thu (<code className="font-mono">document_counters</code>) sẽ được đồng bộ tự động để chống trùng mã chứng từ.
                  </li>
                  <li>
                    Sau khi tiến trình hoàn tất, quản trị viên sẽ nhận đường dẫn CSDL đích để cập nhật <code className="font-mono">DATABASE_URL</code> và khởi động lại dịch vụ.
                  </li>
                </ul>
              </div>
            </div>

            <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl space-y-1.5">
              <div className="flex justify-between">
                <span className="text-slate-500">Mã bản sao lưu nguồn:</span>
                <span className="font-mono font-bold text-slate-900">#{restoreTarget.id}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Thời điểm sao lưu:</span>
                <span className="font-mono text-slate-700">
                  {new Date(restoreTarget.requested_at).toLocaleString('vi-VN')}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Dung lượng:</span>
                <span className="font-mono font-semibold text-slate-800">
                  {formatBytes(restoreTarget.size_bytes)}
                </span>
              </div>
              {restoreTarget.storage_location && (
                <div className="pt-1 border-t border-slate-200">
                  <span className="text-slate-500 block">Tệp nguồn:</span>
                  <span className="font-mono text-slate-700 break-all">
                    {restoreTarget.storage_location}
                  </span>
                </div>
              )}
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setRestoreTarget(null)}
                disabled={restoring}
              >
                Hủy bỏ
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={handleConfirmRestore}
                isLoading={restoring}
                icon={<RotateCcw className="w-3.5 h-3.5" />}
              >
                Bắt đầu phục hồi
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Restore Succeeded — PA B Cutover Instructions Modal */}
      {cutoverJob && (
        <Modal
          isOpen={true}
          onClose={() => setCutoverJob(null)}
          title={`Phục hồi dữ liệu #${cutoverJob.id} thành công!`}
          description="Thực hiện bước cắt chuyển kết nối CSDL để áp dụng dữ liệu đã phục hồi."
        >
          <div className="space-y-4 text-xs">
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-2xl text-emerald-900 flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">CSDL phục hồi đã sẵn sàng</p>
                <p className="mt-0.5 leading-relaxed">
                  Dữ liệu từ bản sao lưu #{cutoverJob.source_backup_id} đã được kiểm định, phục hồi thành công và đồng bộ bộ đếm số chứng từ.
                </p>
              </div>
            </div>

            <div className="p-4 bg-slate-900 text-white rounded-2xl space-y-1.5">
              <p className="text-[11px] text-slate-400">Vị trí / Tên CSDL phục hồi độc lập:</p>
              <p className="font-mono text-sm font-bold text-emerald-400 break-all select-all">
                {cutoverJob.storage_location || 'bluemoon_restored'}
              </p>
            </div>

            <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 space-y-1.5">
              <p className="font-bold text-slate-900">Các bước cắt chuyển cho Quản trị kỹ thuật:</p>
              <ol className="list-decimal pl-4 space-y-1 leading-relaxed">
                <li>
                  Cập nhật biến môi trường <code className="font-mono font-semibold">DATABASE_URL</code> của máy chủ ứng dụng trỏ về CSDL đích ở trên.
                </li>
                <li>Khởi động lại máy chủ ứng dụng và kiểm tra trạng thái qua <code className="font-mono">/api/v1/health</code>.</li>
                <li>Xác minh lại dữ liệu nghiệp vụ trước khi mở lại truy cập cho người dùng.</li>
              </ol>
            </div>

            <div className="flex justify-end pt-2">
              <Button variant="primary" size="sm" onClick={() => setCutoverJob(null)}>
                Đã nắm rõ & Đóng
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
