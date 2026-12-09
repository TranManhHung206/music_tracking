import React from 'react';

export interface HeatmapCell {
  day_of_week: number; // 1 = Thứ 2, 7 = Chủ Nhật
  day_name?: string;
  hour: number;        // 0..23
  count: number;
}

export interface ListeningHeatmapProps {
  data: HeatmapCell[];
}

const DAYS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
const HOURS = Array.from({ length: 24 }, (_, i) => i);

export const ListeningHeatmap: React.FC<ListeningHeatmapProps> = ({ data }) => {
  // Tìm max count để chuẩn hóa dải màu
  const maxCount = Math.max(...data.map((d) => d.count), 1);

  const getCellColor = (count: number) => {
    if (count === 0) return 'bg-slate-800/40';
    const ratio = count / maxCount;
    if (ratio < 0.25) return 'bg-emerald-950 text-emerald-400';
    if (ratio < 0.5) return 'bg-emerald-800 text-emerald-200';
    if (ratio < 0.75) return 'bg-emerald-600 text-white';
    return 'bg-[#1DB954] text-black font-bold';
  };

  const getCount = (day: number, hour: number) => {
    const item = data.find((d) => d.day_of_week === day && d.hour === hour);
    return item ? item.count : 0;
  };

  return (
    <div className="w-full bg-[#131B2E] border border-slate-800 rounded-2xl p-6 shadow-xl overflow-x-auto">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h3 className="text-lg font-bold text-white">Mật Độ Nghe Nhạc 24x7 (Listening Heatmap)</h3>
          <p className="text-sm text-slate-400">Khung giờ bạn hay thưởng thức âm nhạc nhất</p>
        </div>
      </div>

      <div className="min-w-[650px]">
        {/* Hours Header */}
        <div className="grid grid-cols-[40px_repeat(24,1fr)] gap-1 text-[10px] text-slate-500 mb-2 text-center">
          <div></div>
          {HOURS.map((h) => (
            <div key={h}>{h % 3 === 0 ? `${h}h` : ''}</div>
          ))}
        </div>

        {/* Heatmap Grid */}
        <div className="space-y-1">
          {DAYS.map((dayLabel, index) => {
            const dayNum = index + 1;
            return (
              <div key={dayNum} className="grid grid-cols-[40px_repeat(24,1fr)] gap-1 items-center">
                <span className="text-xs font-semibold text-slate-400 text-center">{dayLabel}</span>
                {HOURS.map((hour) => {
                  const count = getCount(dayNum, hour);
                  return (
                    <div
                      key={hour}
                      title={`${dayLabel} lúc ${hour}:00 - ${count} bài`}
                      className={`h-6 rounded flex items-center justify-center text-[9px] cursor-pointer transition-transform hover:scale-110 ${getCellColor(
                        count
                      )}`}
                    >
                      {count > 0 ? count : ''}
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default ListeningHeatmap;
