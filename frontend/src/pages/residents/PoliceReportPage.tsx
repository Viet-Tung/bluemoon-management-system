import React, { useCallback, useEffect, useState } from 'react';
import {
  FileText,
  FileSpreadsheet,
  Download,
  RefreshCw,
  AlertCircle,
  Users,
  UserCheck,
  PlaneTakeoff,
  TrendingUp,
  TrendingDown,
} from 'lucide-react';
import { ApiClient } from '../../api';
import { ResidencyEventType, ResidencyReport, ResidencyReportStatus } from '../../types';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { useToast } from '../../context/ToastContext';
import { getTodayISO, triggerBlobDownload } from '../../utils/format';

const getFirstDayOfCurrentMonth = (): string => {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  return `${y}-${m}-01`;
};

const RESIDENCE_STATUS_META: Record<
  ResidencyReportStatus,
  { label: string; variant: 'thuong_tru' | 'purple' | 'warning' | 'neutral' | 'danger' }
> = {
  THUONG_TRU: { label: 'Thường trú', variant: 'thuong_tru' },
  TAM_TRU: { label: 'Tạm trú', variant: 'purple' },
  TAM_VANG: { label: 'Tạm vắng', variant: 'warning' },
  DA_CHUYEN_DI: { label: 'Đã chuyển đi', variant: 'neutral' },
  DA_QUA_DOI: { label: 'Đã qua đời', variant: 'danger' },
};

const EVENT_TYPE_LABELS: Record<ResidencyEventType, string> = {
  CHUYEN_DEN: 'Chuyển đến',
  CHUYEN_DI: 'Chuyển đi',
  SINH: 'Mới sinh',
  QUA_DOI: 'Qua đời',
  TAM_TRU: 'Tạm trú',
  TAM_VANG: 'Tạm vắng',
  TRO_VE: 'Trở về',
};

const formatDateVN = (dateStr?: string | null): string => {
  if (!dateStr) return '—';
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(dateStr);
  if (match) return `${match[3]}/${match[2]}/${match[1]}`;
  return dateStr;
};

export const PoliceReportPage: React.FC = () => {
  const { success, error: toastError } = useToast();

  const [fromDate, setFromDate] = useState<string>(() => getFirstDayOfCurrentMonth());
  const [toDate, setToDate] = useState<string>(() => getTodayISO());
  const [report, setReport] = useState<ResidencyReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState<'xlsx' | 'pdf' | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadReport = useCallback(
    async (fromVal: string, toVal: string) => {
      if (!fromVal || !toVal) {
        toastError('Vui lòng chọn đầy đủ khoảng thời gian báo cáo.');
        return;
      }
      if (fromVal > toVal) {
        toastError('Ngày bắt đầu không được lớn hơn ngày kết thúc.');
        return;
      }
      setLoading(true);
      setErrorMessage(null);
      try {
        const data = await ApiClient.getResidencyReport({ from: fromVal, to: toVal });
        setReport(data);
      } catch (err: any) {
        const msg = err.message || 'Không thể tải báo cáo nhân khẩu định kỳ.';
        setErrorMessage(msg);
        toastError(msg);
      } finally {
        setLoading(false);
      }
    },
    [toastError]
  );

  useEffect(() => {
    loadReport(fromDate, toDate);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleExport = async (format: 'xlsx' | 'pdf') => {
    if (!fromDate || !toDate || fromDate > toDate) {
      toastError('Khoảng thời gian báo cáo không hợp lệ.');
      return;
    }
    setExporting(format);
    try {
      const { blob, filename } = await ApiClient.downloadResidencyReport({
        from: fromDate,
        to: toDate,
        format,
      });
      const fallbackName = `bao-cao-nhan-khau-${fromDate}-${toDate}.${format}`;
      triggerBlobDownload(blob, filename || fallbackName);
      success(
        format === 'pdf'
          ? 'Đã tải báo cáo nhân khẩu định kỳ định dạng PDF.'
          : 'Đã tải báo cáo nhân khẩu định kỳ định dạng Excel (.xlsx).'
      );
    } catch (err: any) {
      toastError(err.message || `Không thể xuất báo cáo định dạng ${format.toUpperCase()}.`);
    } finally {
      setExporting(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <FileText className="w-6 h-6 text-indigo-600" />
            <span>Báo cáo Nhân khẩu Định kỳ (Công an khu vực)</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Tổng hợp tình hình thường trú, tạm trú, tạm vắng và biến động nhân khẩu trong kỳ để báo cáo Công an khu vực.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => handleExport('xlsx')}
            isLoading={exporting === 'xlsx'}
            disabled={loading || exporting !== null}
            icon={<FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />}
          >
            Xuất Excel (.xlsx)
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => handleExport('pdf')}
            isLoading={exporting === 'pdf'}
            disabled={loading || exporting !== null}
            icon={<Download className="w-3.5 h-3.5" />}
          >
            Xuất PDF (.pdf)
          </Button>
        </div>
      </div>

      {/* Date Range Filter */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          loadReport(fromDate, toDate);
        }}
        className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs flex flex-col sm:flex-row sm:items-end gap-3"
      >
        <div className="flex-1 grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Input
            label="Từ ngày"
            type="date"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
            required
          />
          <Input
            label="Đến ngày"
            type="date"
            value={toDate}
            min={fromDate || undefined}
            onChange={(e) => setToDate(e.target.value)}
            required
          />
        </div>
        <Button
          type="submit"
          variant="primary"
          size="sm"
          isLoading={loading}
          icon={<RefreshCw className="w-3.5 h-3.5" />}
        >
          Tạo báo cáo
        </Button>
      </form>

      {/* Error Banner */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
          <Button size="sm" variant="outline" onClick={() => loadReport(fromDate, toDate)}>
            Thử lại
          </Button>
        </div>
      )}

      {/* 5 KPI Summary Cards */}
      {report && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 text-[11px] font-semibold">
              <span>Thường trú</span>
              <Users className="w-4 h-4 text-emerald-600" />
            </div>
            <p className="text-2xl font-extrabold text-slate-900 mt-1.5 font-mono">
              {report.permanent_count}
            </p>
          </div>
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 text-[11px] font-semibold">
              <span>Tạm trú</span>
              <UserCheck className="w-4 h-4 text-purple-600" />
            </div>
            <p className="text-2xl font-extrabold text-slate-900 mt-1.5 font-mono">
              {report.temporary_stay_count}
            </p>
          </div>
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 text-[11px] font-semibold">
              <span>Tạm vắng</span>
              <PlaneTakeoff className="w-4 h-4 text-amber-600" />
            </div>
            <p className="text-2xl font-extrabold text-slate-900 mt-1.5 font-mono">
              {report.temporary_absence_count}
            </p>
          </div>
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 text-[11px] font-semibold">
              <span>Biến động tăng</span>
              <TrendingUp className="w-4 h-4 text-blue-600" />
            </div>
            <p className="text-2xl font-extrabold text-blue-700 mt-1.5 font-mono">
              +{report.increase_count}
            </p>
          </div>
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 text-[11px] font-semibold">
              <span>Biến động giảm</span>
              <TrendingDown className="w-4 h-4 text-rose-600" />
            </div>
            <p className="text-2xl font-extrabold text-rose-700 mt-1.5 font-mono">
              -{report.decrease_count}
            </p>
          </div>
        </div>
      )}

      {/* Detail Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-slate-800">
              Danh sách nhân khẩu & biến động trong kỳ
            </h3>
            {report && (
              <p className="text-[11px] text-slate-500 mt-0.5 font-mono">
                Kỳ báo cáo: {formatDateVN(report.from_date)} → {formatDateVN(report.to_date)}
              </p>
            )}
          </div>
          <span className="text-xs font-mono text-slate-500">
            Tổng dòng: {report?.items?.length || 0}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-700 font-bold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-3 text-center whitespace-nowrap w-12">STT</th>
                <th className="py-3 px-3 whitespace-nowrap">Căn hộ</th>
                <th className="py-3 px-3 whitespace-nowrap">Mã hộ</th>
                <th className="py-3 px-3 whitespace-nowrap">Họ và tên</th>
                <th className="py-3 px-3 whitespace-nowrap">Ngày sinh</th>
                <th className="py-3 px-3 whitespace-nowrap">CCCD</th>
                <th className="py-3 px-3 whitespace-nowrap min-w-[220px]">Địa chỉ thường trú</th>
                <th className="py-3 px-3 text-center whitespace-nowrap">Trạng thái cư trú</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-400">
                    Đang tổng hợp dữ liệu báo cáo nhân khẩu định kỳ...
                  </td>
                </tr>
              ) : !report || report.items.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-400">
                    Không có dữ liệu nhân khẩu hoặc biến động trong khoảng thời gian đã chọn.
                  </td>
                </tr>
              ) : (
                report.items.map((row, idx) => {
                  const statusMeta = RESIDENCE_STATUS_META[row.residence_status] || {
                    label: row.residence_status,
                    variant: 'neutral' as const,
                  };
                  return (
                    <tr
                      key={`${row.household_code}-${row.resident_id ?? 'tr'}-${idx}`}
                      className="hover:bg-slate-50"
                    >
                      <td className="py-3 px-3 text-center font-mono text-slate-400 whitespace-nowrap">
                        {idx + 1}
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        {row.apartment_code ? (
                          <span className="inline-block font-mono font-semibold bg-blue-50 text-blue-700 px-2 py-0.5 rounded text-[11px]">
                            {row.apartment_code}
                          </span>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                      <td className="py-3 px-3 font-mono font-semibold text-slate-800 whitespace-nowrap">
                        {row.household_code || '—'}
                      </td>
                      <td className="py-3 px-3 font-semibold text-slate-900 whitespace-nowrap">
                        {row.full_name}
                      </td>
                      <td className="py-3 px-3 font-mono text-slate-600 whitespace-nowrap">
                        {formatDateVN(row.date_of_birth)}
                      </td>
                      <td className="py-3 px-3 font-mono text-slate-700 whitespace-nowrap">
                        {row.cccd || '—'}
                      </td>
                      <td className="py-3 px-3 text-slate-600 min-w-[220px] max-w-[320px]">
                        <div
                          className="line-clamp-2 leading-relaxed"
                          title={row.permanent_address || undefined}
                        >
                          {row.permanent_address || '—'}
                        </div>
                      </td>
                      <td className="py-3 px-3 text-center whitespace-nowrap">
                        <div className="inline-flex flex-col items-center gap-1">
                          <Badge variant={statusMeta.variant} dot size="sm" className="whitespace-nowrap">
                            {statusMeta.label}
                          </Badge>
                          {row.event_type && (
                            <span className="text-[10px] text-slate-500 whitespace-nowrap">
                              {EVENT_TYPE_LABELS[row.event_type] || row.event_type}
                              {row.effective_date ? ` · ${formatDateVN(row.effective_date)}` : ''}
                            </span>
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
      </div>
    </div>
  );
};
