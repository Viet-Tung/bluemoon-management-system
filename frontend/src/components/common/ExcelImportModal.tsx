import React, { useState, useRef } from 'react';
import {
  Upload,
  FileSpreadsheet,
  CheckCircle2,
  AlertTriangle,
  X,
  SearchCheck,
  Copy,
  KeyRound,
} from 'lucide-react';
import { ApiClient, ApiError } from '../../api';
import { ApiErrorDetail, ImportPreviewResult, ImportResult } from '../../types';
import { Modal } from './Modal';
import { Button } from './Button';
import { useToast } from '../../context/ToastContext';

interface ExcelImportModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

export const ExcelImportModal: React.FC<ExcelImportModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
}) => {
  const { success, error: toastError } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [previewResult, setPreviewResult] = useState<ImportPreviewResult | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [errorSummary, setErrorSummary] = useState<string | null>(null);
  const [rowErrors, setRowErrors] = useState<ApiErrorDetail[]>([]);

  const resetState = () => {
    setSelectedFile(null);
    setPreviewResult(null);
    setImportResult(null);
    setErrorSummary(null);
    setRowErrors([]);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleClose = () => {
    resetState();
    onClose();
  };

  const validateAndSetFile = (file: File | undefined) => {
    setPreviewResult(null);
    setImportResult(null);
    setErrorSummary(null);
    setRowErrors([]);

    if (!file) {
      setSelectedFile(null);
      return;
    }

    if (!file.name.toLowerCase().endsWith('.xlsx')) {
      setErrorSummary('Chỉ hỗ trợ định dạng tệp Excel (.xlsx).');
      setSelectedFile(null);
      return;
    }

    if (file.size > MAX_FILE_SIZE_BYTES) {
      setErrorSummary('Kích thước tệp vượt quá giới hạn cho phép (tối đa 10 MB).');
      setSelectedFile(null);
      return;
    }

    setSelectedFile(file);
  };

  // Step 1: Preview validation without persisting (POST /import/excel/preview)
  const handlePreview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      toastError('Vui lòng chọn tệp Excel (.xlsx) trước khi kiểm tra.');
      return;
    }

    setPreviewing(true);
    setPreviewResult(null);
    setImportResult(null);
    setErrorSummary(null);
    setRowErrors([]);

    try {
      const res = await ApiClient.previewImportExcel(selectedFile);
      setPreviewResult(res);
      if (res.error_rows > 0) {
        setRowErrors(res.errors || []);
        setErrorSummary(
          `Phát hiện ${res.error_rows}/${res.total_rows} dòng có lỗi. Vui lòng sửa tệp Excel và kiểm tra lại trước khi nhập.`
        );
      } else if (res.valid_rows === 0) {
        setErrorSummary('Tệp Excel không có dòng dữ liệu hợp lệ nào để nhập.');
      } else {
        success(`Kiểm tra hợp lệ ${res.valid_rows}/${res.total_rows} dòng. Bạn có thể bấm Xác nhận nhập.`);
      }
    } catch (err: any) {
      if (err instanceof ApiError) {
        setErrorSummary(err.message);
        setRowErrors(err.details || []);
      } else {
        setErrorSummary(err.message || 'Không thể kiểm tra tệp Excel.');
      }
      toastError(err.message || 'Kiểm tra tệp Excel thất bại.');
    } finally {
      setPreviewing(false);
    }
  };

  // Step 2: Confirm atomic import (POST /import/excel)
  const handleConfirmImport = async () => {
    if (!selectedFile || !previewResult || previewResult.error_rows > 0 || previewResult.valid_rows === 0) {
      return;
    }

    setImporting(true);
    setErrorSummary(null);
    setRowErrors([]);

    try {
      const res = await ApiClient.importExcel(selectedFile);
      setImportResult(res);
      success(`Nhập dữ liệu thành công: ${res.imported_rows}/${res.total_rows} dòng.`);
      if (onSuccess) onSuccess();
    } catch (err: any) {
      if (err instanceof ApiError) {
        setErrorSummary(err.message);
        setRowErrors(err.details || []);
      } else {
        setErrorSummary(err.message || 'Không thể nhập dữ liệu từ tệp Excel.');
      }
      toastError(err.message || 'Nhập dữ liệu Excel thất bại.');
    } finally {
      setImporting(false);
    }
  };

  const handleCopyAccounts = () => {
    const accounts = importResult?.created_accounts || [];
    if (accounts.length === 0) return;
    const text = accounts
      .map((a) => `${a.username}\t${a.temporary_password}`)
      .join('\n');
    navigator.clipboard?.writeText(text).then(
      () => success('Đã sao chép danh sách tài khoản Cư dân vào bộ nhớ tạm.'),
      () => toastError('Không thể sao chép tự động, vui lòng bôi đen để sao chép.')
    );
  };

  const canConfirmImport =
    Boolean(selectedFile) &&
    Boolean(previewResult) &&
    previewResult!.error_rows === 0 &&
    previewResult!.valid_rows > 0 &&
    !importResult;

  return (
    <Modal
      isOpen={isOpen}
      onClose={handleClose}
      size="lg"
      title="Nhập dữ liệu Căn hộ, Hộ & Nhân khẩu từ Excel (2 bước)"
      description="Bước 1: Kiểm tra trước toàn bộ dữ liệu mà chưa lưu DB. Bước 2: Xác nhận nhập nguyên tử khi sạch lỗi."
    >
      <form onSubmit={handlePreview} className="space-y-4 text-xs">
        {/* Step Indicator */}
        <div className="flex items-center gap-2 text-[11px] font-semibold">
          <span
            className={`px-2.5 py-1 rounded-full ${
              !previewResult
                ? 'bg-blue-600 text-white'
                : 'bg-emerald-100 text-emerald-800'
            }`}
          >
            1. Tải lên &amp; Xem trước
          </span>
          <span className="text-slate-300">&rarr;</span>
          <span
            className={`px-2.5 py-1 rounded-full ${
              importResult
                ? 'bg-emerald-600 text-white'
                : canConfirmImport
                ? 'bg-blue-600 text-white'
                : 'bg-slate-100 text-slate-400'
            }`}
          >
            2. Xác nhận nhập &amp; Nhận tài khoản
          </span>
        </div>

        {/* Expected format guide */}
        <div className="p-3.5 bg-blue-50 border border-blue-200 rounded-2xl text-blue-900 space-y-2">
          <div className="flex items-center gap-2 font-bold">
            <FileSpreadsheet className="w-4 h-4 text-blue-600" />
            <span>Cấu trúc cột tiêu đề chuẩn DOC-01 (Dòng 1 của Sheet đầu tiên)</span>
          </div>
          <p className="text-blue-800 leading-relaxed">
            <span className="font-semibold">Các cột chính:</span>{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Mã căn hộ</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Địa chỉ căn hộ</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Tầng</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Diện tích</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Mã hộ</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">SĐT liên hệ</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Họ và tên</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Ngày sinh</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Giới tính</code>,{' '}
            <code className="bg-white/80 px-1.5 py-0.5 rounded font-mono text-[11px]">Địa chỉ thường trú</code>
          </p>
          <p className="text-[11px] text-blue-700">
            * Hỗ trợ ngày sinh YYYY-MM-DD hoặc DD/MM/YYYY. Giới tính: Nam / Nữ / Khác. Công dân &ge; 14 tuổi cần CCCD/CMND (9–12 chữ số) hoặc lý do chưa cấp cho trẻ nhỏ.
          </p>
        </div>

        {/* File Picker */}
        <div
          onClick={() => fileInputRef.current?.click()}
          className="border-2 border-dashed border-slate-300 hover:border-blue-500 hover:bg-blue-50/30 rounded-2xl p-5 text-center cursor-pointer transition"
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx"
            className="hidden"
            onChange={(e) => validateAndSetFile(e.target.files?.[0])}
          />
          <Upload className="w-7 h-7 text-blue-600 mx-auto mb-2" />
          {selectedFile ? (
            <div className="space-y-1">
              <p className="font-bold text-slate-900">{selectedFile.name}</p>
              <p className="text-[11px] text-slate-500">
                Dung lượng: {(selectedFile.size / 1024).toFixed(1)} KB
              </p>
              <button
                type="button"
                onClick={(ev) => {
                  ev.stopPropagation();
                  resetState();
                }}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-600 hover:underline mt-1"
              >
                <X className="w-3 h-3" />
                <span>Chọn tệp khác</span>
              </button>
            </div>
          ) : (
            <div>
              <p className="font-semibold text-slate-700">
                Nhấn để chọn tệp Excel (.xlsx) từ máy tính
              </p>
              <p className="text-[11px] text-slate-400 mt-1">Dung lượng tối đa 10 MB</p>
            </div>
          )}
        </div>

        {/* Step 1 Preview Summary */}
        {previewResult && !importResult && (
          <div className="grid grid-cols-3 gap-3">
            <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-center">
              <p className="text-[11px] text-slate-500">Tổng số dòng</p>
              <p className="text-lg font-bold font-mono text-slate-900">
                {previewResult.total_rows}
              </p>
            </div>
            <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-center">
              <p className="text-[11px] text-emerald-700">Dòng hợp lệ</p>
              <p className="text-lg font-bold font-mono text-emerald-800">
                {previewResult.valid_rows}
              </p>
            </div>
            <div
              className={`p-3 border rounded-xl text-center ${
                previewResult.error_rows > 0
                  ? 'bg-rose-50 border-rose-200'
                  : 'bg-slate-50 border-slate-200'
              }`}
            >
              <p
                className={`text-[11px] ${
                  previewResult.error_rows > 0 ? 'text-rose-700' : 'text-slate-500'
                }`}
              >
                Dòng có lỗi
              </p>
              <p
                className={`text-lg font-bold font-mono ${
                  previewResult.error_rows > 0 ? 'text-rose-800' : 'text-slate-700'
                }`}
              >
                {previewResult.error_rows}
              </p>
            </div>
          </div>
        )}

        {canConfirmImport && (
          <div className="p-3.5 bg-emerald-50 border border-emerald-200 rounded-2xl text-emerald-900 flex items-start gap-2.5">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">Toàn bộ dữ liệu đều hợp lệ — Sẵn sàng nhập</p>
              <p className="text-emerald-800 mt-0.5">
                Bấm nút <strong>Xác nhận nhập vào hệ thống</strong> để lưu dữ liệu và tự động khởi tạo tài khoản Cư dân cho các hộ mới.
              </p>
            </div>
          </div>
        )}

        {/* Step 2 Success Result + Created Accounts */}
        {importResult && (
          <div className="space-y-3">
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-2xl text-emerald-900 flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
              <div className="space-y-1">
                <p className="font-bold">Nhập dữ liệu hoàn tất!</p>
                <p className="text-emerald-800">
                  Đã lưu{' '}
                  <span className="font-bold font-mono">{importResult.imported_rows}</span> /{' '}
                  <span className="font-mono">{importResult.total_rows}</span> dòng
                  {importResult.households_created !== undefined && (
                    <>
                      {' · '}
                      <span className="font-bold font-mono">{importResult.households_created}</span> hộ mới
                    </>
                  )}
                  {importResult.residents_created !== undefined && (
                    <>
                      {' · '}
                      <span className="font-bold font-mono">{importResult.residents_created}</span> nhân khẩu mới
                    </>
                  )}
                  .
                </p>
              </div>
            </div>

            {importResult.created_accounts && importResult.created_accounts.length > 0 && (
              <div className="p-4 bg-slate-900 text-white rounded-2xl space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-bold text-amber-400">
                    <KeyRound className="w-4 h-4" />
                    <span>
                      Tài khoản Cư dân vừa khởi tạo ({importResult.created_accounts.length})
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={handleCopyAccounts}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-[11px] font-semibold text-emerald-300 transition"
                  >
                    <Copy className="w-3 h-3" />
                    <span>Sao chép tất cả</span>
                  </button>
                </div>
                <div className="max-h-48 overflow-y-auto rounded-xl border border-slate-800">
                  <table className="w-full text-[11px] text-left">
                    <thead className="bg-slate-800 text-slate-300 sticky top-0">
                      <tr>
                        <th className="py-2 px-3">Tên đăng nhập</th>
                        <th className="py-2 px-3">Mật khẩu tạm thời</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 font-mono">
                      {importResult.created_accounts.map((acc) => (
                        <tr key={acc.username}>
                          <td className="py-1.5 px-3 text-white font-semibold">{acc.username}</td>
                          <td className="py-1.5 px-3 text-emerald-400 select-all">
                            {acc.temporary_password}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="text-[10px] text-slate-400 italic">
                  * Vui lòng lưu lại danh sách mật khẩu tạm thời trước khi đóng hộp thoại.
                </p>
              </div>
            )}
          </div>
        )}

        {/* Validation Errors */}
        {errorSummary && (
          <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl text-rose-900 space-y-3">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="w-5 h-5 text-rose-600 flex-shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">Dữ liệu chưa hợp lệ — Chưa có bản ghi nào được lưu</p>
                <p className="text-rose-700 mt-0.5">{errorSummary}</p>
              </div>
            </div>

            {rowErrors.length > 0 && (
              <div className="bg-white rounded-xl border border-rose-200 overflow-hidden max-h-56 overflow-y-auto">
                <table className="w-full text-[11px] text-left">
                  <thead className="bg-rose-100/70 text-rose-900 font-bold sticky top-0">
                    <tr>
                      <th className="py-2 px-3">Dòng</th>
                      <th className="py-2 px-3">Trường dữ liệu</th>
                      <th className="py-2 px-3">Chi tiết lỗi</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-rose-100">
                    {rowErrors.map((errItem, idx) => (
                      <tr key={idx}>
                        <td className="py-2 px-3 font-mono font-bold text-rose-700">
                          {errItem.row ?? '---'}
                        </td>
                        <td className="py-2 px-3 font-mono text-slate-700">
                          {errItem.field || '---'}
                        </td>
                        <td className="py-2 px-3 text-rose-800">{errItem.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        <div className="flex flex-wrap justify-end gap-2.5 pt-4 border-t border-slate-100">
          <Button variant="outline" type="button" onClick={handleClose}>
            Đóng
          </Button>
          {!importResult && (
            <>
              <Button
                variant={canConfirmImport ? 'outline' : 'primary'}
                type="submit"
                isLoading={previewing}
                disabled={!selectedFile || previewing || importing}
                icon={<SearchCheck className="w-3.5 h-3.5" />}
              >
                Bước 1: Kiểm tra xem trước
              </Button>
              <Button
                variant="primary"
                type="button"
                onClick={handleConfirmImport}
                isLoading={importing}
                disabled={!canConfirmImport || importing || previewing}
                icon={<Upload className="w-3.5 h-3.5" />}
              >
                Bước 2: Xác nhận nhập
              </Button>
            </>
          )}
        </div>
      </form>
    </Modal>
  );
};
