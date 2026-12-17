import React, { useMemo, useState } from 'react';
import { BarChart3 } from 'lucide-react';
import { RevenueRow } from '../../types';
import { formatVND } from '../../utils/format';

interface MonthlyRevenueChartProps {
  rows: RevenueRow[];
  title?: string;
  subtitle?: string;
  maxMonths?: number;
}

interface MonthBucket {
  monthKey: string; // YYYY-MM
  label: string; // MM/YYYY
  mandatory: number;
  utility: number;
  donation: number;
  total: number;
}

const STREAM_META = [
  { key: 'mandatory' as const, label: 'Phí quản lý & dịch vụ', color: '#2563eb', dotClass: 'bg-blue-600' },
  { key: 'utility' as const, label: 'Thu hộ tiện ích', color: '#d97706', dotClass: 'bg-amber-600' },
  { key: 'donation' as const, label: 'Quỹ tự nguyện', color: '#059669', dotClass: 'bg-emerald-600' },
];

const formatCompactVND = (val: number): string => {
  if (val === 0) return '0';
  if (val >= 1_000_000_000) {
    const b = val / 1_000_000_000;
    return `${b >= 10 ? b.toFixed(0) : b.toFixed(1).replace('.', ',')} tỷ`;
  }
  if (val >= 1_000_000) {
    const m = val / 1_000_000;
    return `${m >= 100 ? m.toFixed(0) : m.toFixed(1).replace('.', ',')} tr`;
  }
  if (val >= 1_000) {
    return `${Math.round(val / 1_000)} nghìn`;
  }
  return String(val);
};

export const MonthlyRevenueChart: React.FC<MonthlyRevenueChartProps> = ({
  rows,
  title = 'Biểu đồ thực thu theo tháng (3 luồng thu độc lập)',
  subtitle = 'Chỉ tính giao dịch hợp lệ chưa hủy; tách riêng phí bắt buộc, thu hộ tiện ích và quỹ tự nguyện.',
  maxMonths = 12,
}) => {
  const [chartMode, setChartMode] = useState<'stacked' | 'grouped'>('stacked');
  const [hoveredKey, setHoveredKey] = useState<string | null>(null);

  const buckets = useMemo<MonthBucket[]>(() => {
    const map = new Map<string, MonthBucket>();
    for (const r of rows || []) {
      const rawDate = r.period_month || '';
      const monthKey = rawDate.length >= 7 ? rawDate.slice(0, 7) : 'Khác';
      const [yyyy, mm] = monthKey.includes('-') ? monthKey.split('-') : ['', monthKey];
      const label = yyyy && mm ? `${mm}/${yyyy}` : monthKey;

      let bucket = map.get(monthKey);
      if (!bucket) {
        bucket = { monthKey, label, mandatory: 0, utility: 0, donation: 0, total: 0 };
        map.set(monthKey, bucket);
      }

      const amt = Math.max(0, Number(r.collected) || 0);
      if (r.revenue_category === 'MANDATORY_FEE') bucket.mandatory += amt;
      else if (r.revenue_category === 'UTILITY_PASS_THROUGH') bucket.utility += amt;
      else if (r.revenue_category === 'VOLUNTARY_DONATION') bucket.donation += amt;
      bucket.total = bucket.mandatory + bucket.utility + bucket.donation;
    }

    const sorted = Array.from(map.values()).sort((a, b) => a.monthKey.localeCompare(b.monthKey));
    return sorted.length > maxMonths ? sorted.slice(sorted.length - maxMonths) : sorted;
  }, [rows, maxMonths]);

  const maxVal = useMemo(() => {
    let m = 0;
    for (const b of buckets) {
      if (chartMode === 'stacked') {
        if (b.total > m) m = b.total;
      } else {
        m = Math.max(m, b.mandatory, b.utility, b.donation);
      }
    }
    return m > 0 ? m : 1;
  }, [buckets, chartMode]);

  const hoveredBucket = useMemo(
    () => buckets.find((b) => b.monthKey === hoveredKey) || null,
    [buckets, hoveredKey]
  );

  // SVG layout coordinates
  const svgWidth = Math.max(560, buckets.length * 76 + 96);
  const svgHeight = 250;
  const padLeft = 64;
  const padRight = 24;
  const padTop = 18;
  const padBottom = 38;
  const plotW = svgWidth - padLeft - padRight;
  const plotH = svgHeight - padTop - padBottom;
  const gridTicks = [0, 0.25, 0.5, 0.75, 1];

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-blue-600" />
            <span>{title}</span>
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>
        </div>

        <div className="inline-flex items-center bg-slate-100 p-1 rounded-xl self-start sm:self-auto">
          <button
            type="button"
            onClick={() => setChartMode('stacked')}
            className={`px-3 py-1 rounded-lg text-[11px] font-semibold transition ${
              chartMode === 'stacked'
                ? 'bg-white text-blue-700 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Xếp chồng
          </button>
          <button
            type="button"
            onClick={() => setChartMode('grouped')}
            className={`px-3 py-1 rounded-lg text-[11px] font-semibold transition ${
              chartMode === 'grouped'
                ? 'bg-white text-blue-700 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            So sánh luồng
          </button>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-4">
          {STREAM_META.map((s) => (
            <div key={s.key} className="inline-flex items-center gap-1.5 text-slate-600">
              <span className={`w-2.5 h-2.5 rounded-xs ${s.dotClass}`} />
              <span>{s.label}</span>
            </div>
          ))}
        </div>

        {hoveredBucket && (
          <div className="text-[11px] bg-slate-900 text-white px-3 py-1.5 rounded-xl flex flex-wrap items-center gap-x-3 gap-y-1 shadow-xs">
            <span className="font-bold text-blue-300">Tháng {hoveredBucket.label}:</span>
            <span>Quản lý: {formatVND(hoveredBucket.mandatory)}</span>
            <span>Thu hộ: {formatVND(hoveredBucket.utility)}</span>
            <span>Quỹ: {formatVND(hoveredBucket.donation)}</span>
            <span className="font-bold text-emerald-300">Tổng: {formatVND(hoveredBucket.total)}</span>
          </div>
        )}
      </div>

      {buckets.length === 0 ? (
        <div className="h-52 flex flex-col items-center justify-center text-slate-400 text-xs bg-slate-50/70 rounded-xl border border-dashed border-slate-200">
          <BarChart3 className="w-8 h-8 text-slate-300 mb-2" />
          <p>Chưa có dữ liệu giao dịch thu hợp lệ để vẽ biểu đồ.</p>
        </div>
      ) : (
        <div className="overflow-x-auto pb-1">
          <svg
            viewBox={`0 0 ${svgWidth} ${svgHeight}`}
            className="w-full min-w-[540px] h-[250px] select-none"
            role="img"
            aria-label={title}
          >
            {/* Horizontal gridlines + Y labels */}
            {gridTicks.map((ratio) => {
              const y = padTop + plotH * (1 - ratio);
              const val = Math.round(maxVal * ratio);
              return (
                <g key={ratio}>
                  <line
                    x1={padLeft}
                    y1={y}
                    x2={svgWidth - padRight}
                    y2={y}
                    stroke={ratio === 0 ? '#cbd5e1' : '#e2e8f0'}
                    strokeDasharray={ratio === 0 ? undefined : '4 4'}
                    strokeWidth={1}
                  />
                  <text
                    x={padLeft - 8}
                    y={y + 4}
                    textAnchor="end"
                    className="fill-slate-400 text-[10px] font-mono"
                  >
                    {formatCompactVND(val)}
                  </text>
                </g>
              );
            })}

            {/* Bars per month */}
            {buckets.map((b, idx) => {
              const slotW = plotW / buckets.length;
              const centerX = padLeft + slotW * idx + slotW / 2;
              const isHovered = hoveredKey === b.monthKey;

              if (chartMode === 'stacked') {
                const barW = Math.min(38, slotW * 0.56);
                const x = centerX - barW / 2;
                const hMand = (b.mandatory / maxVal) * plotH;
                const hUtil = (b.utility / maxVal) * plotH;
                const hDon = (b.donation / maxVal) * plotH;

                const yMand = padTop + plotH - hMand;
                const yUtil = yMand - hUtil;
                const yDon = yUtil - hDon;

                return (
                  <g
                    key={b.monthKey}
                    className="cursor-pointer"
                    onMouseEnter={() => setHoveredKey(b.monthKey)}
                    onMouseLeave={() => setHoveredKey(null)}
                  >
                    {isHovered && (
                      <rect
                        x={padLeft + slotW * idx + 4}
                        y={padTop}
                        width={Math.max(0, slotW - 8)}
                        height={plotH}
                        rx={8}
                        fill="#f1f5f9"
                      />
                    )}
                    {hMand > 0 && (
                      <rect
                        x={x}
                        y={yMand}
                        width={barW}
                        height={hMand}
                        rx={hUtil === 0 && hDon === 0 ? 4 : 0}
                        fill="#2563eb"
                      >
                        <title>{`Tháng ${b.label} — Phí quản lý: ${formatVND(b.mandatory)}`}</title>
                      </rect>
                    )}
                    {hUtil > 0 && (
                      <rect
                        x={x}
                        y={yUtil}
                        width={barW}
                        height={hUtil}
                        rx={hDon === 0 ? 4 : 0}
                        fill="#d97706"
                      >
                        <title>{`Tháng ${b.label} — Thu hộ tiện ích: ${formatVND(b.utility)}`}</title>
                      </rect>
                    )}
                    {hDon > 0 && (
                      <rect x={x} y={yDon} width={barW} height={hDon} rx={4} fill="#059669">
                        <title>{`Tháng ${b.label} — Quỹ tự nguyện: ${formatVND(b.donation)}`}</title>
                      </rect>
                    )}
                    <text
                      x={centerX}
                      y={svgHeight - 14}
                      textAnchor="middle"
                      className={`text-[11px] font-mono ${
                        isHovered ? 'fill-slate-900 font-bold' : 'fill-slate-500'
                      }`}
                    >
                      {b.label}
                    </text>
                  </g>
                );
              }

              // Grouped mode: 3 side-by-side bars
              const groupW = Math.min(48, slotW * 0.72);
              const singleW = Math.max(6, (groupW - 6) / 3);
              const startX = centerX - (singleW * 3 + 6) / 2;
              const vals = [
                { v: b.mandatory, color: '#2563eb', name: 'Phí quản lý' },
                { v: b.utility, color: '#d97706', name: 'Thu hộ tiện ích' },
                { v: b.donation, color: '#059669', name: 'Quỹ tự nguyện' },
              ];

              return (
                <g
                  key={b.monthKey}
                  className="cursor-pointer"
                  onMouseEnter={() => setHoveredKey(b.monthKey)}
                  onMouseLeave={() => setHoveredKey(null)}
                >
                  {isHovered && (
                    <rect
                      x={padLeft + slotW * idx + 4}
                      y={padTop}
                      width={Math.max(0, slotW - 8)}
                      height={plotH}
                      rx={8}
                      fill="#f1f5f9"
                    />
                  )}
                  {vals.map((item, subIdx) => {
                    const h = (item.v / maxVal) * plotH;
                    const y = padTop + plotH - h;
                    const x = startX + subIdx * (singleW + 3);
                    return h > 0 ? (
                      <rect
                        key={item.name}
                        x={x}
                        y={y}
                        width={singleW}
                        height={h}
                        rx={3}
                        fill={item.color}
                      >
                        <title>{`Tháng ${b.label} — ${item.name}: ${formatVND(item.v)}`}</title>
                      </rect>
                    ) : null;
                  })}
                  <text
                    x={centerX}
                    y={svgHeight - 14}
                    textAnchor="middle"
                    className={`text-[11px] font-mono ${
                      isHovered ? 'fill-slate-900 font-bold' : 'fill-slate-500'
                    }`}
                  >
                    {b.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}
    </div>
  );
};
