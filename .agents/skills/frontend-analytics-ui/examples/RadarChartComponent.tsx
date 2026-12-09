import React from 'react';
import {
  ResponsiveContainer,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  Radar,
  Tooltip,
} from 'recharts';

export interface AudioFeatureItem {
  attribute: string;
  score: number;
  description?: string;
}

export interface RadarChartProps {
  data: AudioFeatureItem[];
  title?: string;
}

export const RadarChartComponent: React.FC<RadarChartProps> = ({
  data,
  title = 'Âm Hưởng Âm Nhạc (Audio Features)',
}) => {
  return (
    <div className="w-full bg-[#131B2E] border border-slate-800 rounded-2xl p-6 shadow-xl">
      <h3 className="text-lg font-bold text-white mb-2">{title}</h3>
      <p className="text-sm text-slate-400 mb-6">
        Phân tích các đặc tính âm thanh theo chuẩn thuật toán Spotify
      </p>

      <div className="w-full h-72">
        <ResponsiveContainer width="100%" height="100%">
          <RadarChart cx="50%" cy="50%" outerRadius="80%" data={data}>
            <PolarGrid stroke="#334155" />
            <PolarAngleAxis
              dataKey="attribute"
              tick={{ fill: '#94A3B8', fontSize: 12, fontWeight: 500 }}
            />
            <Radar
              name="Chỉ số"
              dataKey="score"
              stroke="#1DB954"
              fill="#1DB954"
              fillOpacity={0.45}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#0B0F17',
                borderColor: '#1E293B',
                borderRadius: '8px',
                color: '#F8FAFC',
              }}
              formatter={(value: any) => [`${(Number(value) * 100).toFixed(0)}%`, 'Chỉ số']}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

export default RadarChartComponent;
