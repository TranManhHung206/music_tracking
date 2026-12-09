import React, { useState, useEffect } from 'react';

export interface RankingEntry {
  name: string;
  plays: number;
  cumulative_plays: number;
}

export interface TimelineFrame {
  date: string;
  rankings: RankingEntry[];
}

export interface BarChartRaceProps {
  timeline: TimelineFrame[];
  speedMs?: number;
}

export const BarChartRace: React.FC<BarChartRaceProps> = ({
  timeline,
  speedMs = 1200,
}) => {
  const [currentFrameIndex, setCurrentFrameIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  useEffect(() => {
    let timer: any;
    if (isPlaying) {
      timer = setInterval(() => {
        setCurrentFrameIndex((prev) => {
          if (prev >= timeline.length - 1) {
            setIsPlaying(false);
            return prev;
          }
          return prev + 1;
        });
      }, speedMs);
    }
    return () => clearInterval(timer);
  }, [isPlaying, timeline.length, speedMs]);

  if (!timeline || timeline.length === 0) return null;

  const currentFrame = timeline[currentFrameIndex];
  const sortedRankings = [...currentFrame.rankings]
    .sort((a, b) => b.cumulative_plays - a.cumulative_plays)
    .slice(0, 5);

  const maxVal = Math.max(...sortedRankings.map((r) => r.cumulative_plays), 1);

  return (
    <div className="w-full bg-[#131B2E] border border-slate-800 rounded-2xl p-6 shadow-xl">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h3 className="text-lg font-bold text-white">Bar Chart Race: Top Nghệ Sĩ Qua Các Tháng</h3>
          <p className="text-sm text-slate-400">Xem sự thay đổi thứ hạng nghe nhạc theo thời gian</p>
        </div>
        <div className="flex items-center gap-4">
          <span className="text-xl font-extrabold text-[#1DB954]">{currentFrame.date}</span>
          <button
            onClick={() => setIsPlaying(!isPlaying)}
            className="px-4 py-2 bg-[#1DB954] text-black font-semibold rounded-lg text-sm hover:brightness-110 transition"
          >
            {isPlaying ? 'Tạm dừng' : 'Bắt đầu chạy'}
          </button>
        </div>
      </div>

      <div className="space-y-4">
        {sortedRankings.map((artist, rank) => {
          const widthPercent = (artist.cumulative_plays / maxVal) * 100;
          return (
            <div key={artist.name} className="flex items-center gap-4">
              <span className="w-6 text-sm font-bold text-slate-400">#{rank + 1}</span>
              <span className="w-28 text-sm font-medium text-white truncate">{artist.name}</span>
              <div className="flex-1 bg-slate-800/60 rounded-full h-7 overflow-hidden relative">
                <div
                  className="bg-gradient-to-r from-[#1DB954] to-emerald-400 h-full rounded-full transition-all duration-700 ease-out flex items-center justify-end pr-3"
                  style={{ width: `${Math.max(widthPercent, 5)}%` }}
                >
                  <span className="text-xs font-bold text-black drop-shadow">
                    {artist.cumulative_plays}
                  </span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default BarChartRace;
