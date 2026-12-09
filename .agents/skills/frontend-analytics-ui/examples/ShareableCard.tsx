import React, { useRef } from 'react';

export interface ShareableCardProps {
  userName: string;
  avatarUrl?: string;
  personaTitle: string;
  tagline: string;
  topArtists: string[];
  topGenres: string[];
  period: string;
}

export const ShareableCard: React.FC<ShareableCardProps> = ({
  userName,
  avatarUrl,
  personaTitle,
  tagline,
  topArtists,
  topGenres,
  period,
}) => {
  const cardRef = useRef<HTMLDivElement>(null);

  return (
    <div className="flex flex-col items-center gap-4">
      {/* Khung Card xuất ảnh (Tỷ lệ 9:16 tương tự Instagram Story) */}
      <div
        ref={cardRef}
        id="shareable-card-canvas"
        className="w-[360px] h-[640px] bg-gradient-to-b from-[#0F172A] via-[#131B2E] to-[#0B0F17] border-2 border-emerald-500/30 rounded-3xl p-8 flex flex-col justify-between shadow-2xl relative overflow-hidden text-white"
      >
        {/* Glow Effects */}
        <div className="absolute -top-20 -right-20 w-48 h-48 bg-[#1DB954]/20 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute -bottom-20 -left-20 w-48 h-48 bg-purple-500/20 rounded-full blur-3xl pointer-events-none" />

        {/* Header */}
        <div className="flex items-center justify-between z-10">
          <div className="flex items-center gap-3">
            {avatarUrl ? (
              <img src={avatarUrl} alt={userName} className="w-10 h-10 rounded-full border border-slate-700" />
            ) : (
              <div className="w-10 h-10 rounded-full bg-emerald-700 flex items-center justify-center font-bold">
                {userName[0]}
              </div>
            )}
            <div>
              <p className="text-xs text-slate-400">SPOTIFY WRAPPED REALTIME</p>
              <h4 className="text-sm font-bold text-white">{userName}</h4>
            </div>
          </div>
          <span className="text-xs px-2.5 py-1 bg-white/10 rounded-full text-slate-300 font-medium">
            {period}
          </span>
        </div>

        {/* Persona Center */}
        <div className="my-auto text-center z-10">
          <p className="text-xs uppercase tracking-widest text-[#1DB954] font-bold mb-2">
            AI Music Persona
          </p>
          <h2 className="text-2xl font-black text-transparent bg-clip-text bg-gradient-to-r from-emerald-300 via-teal-200 to-cyan-400 mb-3">
            {personaTitle}
          </h2>
          <p className="text-xs text-slate-300 italic px-4 font-light">"{tagline}"</p>
        </div>

        {/* Stats Section */}
        <div className="space-y-4 z-10 bg-slate-900/60 p-4 rounded-2xl border border-slate-800">
          <div>
            <p className="text-[11px] text-slate-400 font-semibold mb-1">TOP NGHỆ SĨ</p>
            <p className="text-sm font-bold text-emerald-400">{topArtists.slice(0, 3).join(' • ')}</p>
          </div>
          <div>
            <p className="text-[11px] text-slate-400 font-semibold mb-1">GU ÂM NHẠC</p>
            <p className="text-xs text-slate-200">{topGenres.slice(0, 3).join(' / ')}</p>
          </div>
        </div>

        {/* Footer */}
        <div className="text-center z-10 pt-2 border-t border-slate-800/80">
          <p className="text-[10px] text-slate-500 font-medium">
            Tạo bởi Music Analytics Dashboard • Spotify Tracker & AI Insights
          </p>
        </div>
      </div>
    </div>
  );
};

export default ShareableCard;
