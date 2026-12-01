import { fmt } from "@/lib/format";
import { CheckCircle2, Lock } from "lucide-react";

const Box = ({ title, children, testid }) => (
  <div data-testid={testid} className="glass rounded-3xl border border-white/8 p-6 mt-6">
    <div className="font-display text-lg font-bold text-white mb-4">{title}</div>
    {children}
  </div>
);

const Levels = ({ info }) => {
  const eligible = info.max_eligible_level || 0;
  const tiers = info.level_self_tiers || [];
  const nextTier = tiers.find((t) => t.max_level > eligible);

  return (
    <Box title="Level Income Plan" testid="port-levels">
      <div className={`flex items-center gap-2 text-sm mb-4 ${eligible >= 10 ? "text-emerald-300" : "text-amber-200"}`}>
        {eligible >= 10 ? <CheckCircle2 className="h-4 w-4" /> : <Lock className="h-4 w-4" />}
        {eligible >= 10
          ? `All 10 levels unlocked — your port investment is $${fmt(info.self_invest_usd)}`
          : eligible > 0
            ? `Levels 1–${eligible} unlocked (investment: $${fmt(info.self_invest_usd)})${nextTier ? ` — invest $${fmt(nextTier.min_usd, 0)} to unlock up to Level ${nextTier.max_level}` : ""}`
            : `Invest at least $100 in Entry or Unity Port to unlock Level 1 (you have $${fmt(info.self_invest_usd)})`}
      </div>

      {/* Tier requirements table */}
      {tiers.length > 0 && (
        <div className="overflow-x-auto mb-4">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left font-mono-merq text-[10px] uppercase tracking-widest text-slate-500">
                <th className="py-1.5">Investment</th><th>Levels Eligible</th><th className="text-right">Status</th>
              </tr>
            </thead>
            <tbody>
              {tiers.map((t) => {
                const met = info.self_invest_usd >= t.min_usd;
                return (
                  <tr key={t.min_usd} className={`border-t border-white/5 ${met ? "text-emerald-300" : "text-slate-400"}`}>
                    <td className="py-1.5 font-mono-merq">${fmt(t.min_usd, 0)}</td>
                    <td className="font-mono-merq">{t.max_level === 1 ? "Level 1" : `Levels 1–${t.max_level}`}</td>
                    <td className="text-right">{met ? <CheckCircle2 className="h-3.5 w-3.5 inline" /> : <Lock className="h-3.5 w-3.5 inline" />}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {info.level_pcts.map((p, i) => {
          const unlocked = i + 1 <= eligible;
          return (
            <div key={i} className={`rounded-xl border px-4 py-3 flex justify-between font-mono-merq text-sm ${unlocked ? "border-emerald-400/20 bg-emerald-400/5" : "border-white/8 bg-white/5"}`}>
              <span className={unlocked ? "text-emerald-300" : "text-slate-500"}>Level {i + 1}</span>
              <span className={unlocked ? "text-amber-300 font-bold" : "text-slate-600 font-bold"}>{fmt(p, 0)}%</span>
            </div>
          );
        })}
      </div>
      <p className="text-xs text-slate-500 mt-3">Paid every day from your team's daily port earnings.</p>
    </Box>
  );
};

const Ranks = ({ info }) => {
  const n = info.next_rank;
  const legs = [0, 1].map((i) => info.legs[i]?.usd || 0);
  return (
    <Box title="Rank & Rewards" testid="port-ranks">
      <div className="flex flex-wrap items-center gap-3 mb-5">
        <span className="font-mono-merq text-[10px] uppercase tracking-widest text-slate-500">Current rank</span>
        <span data-testid="port-current-rank" className="font-display text-2xl font-black gold-text">{info.rank || "No rank yet"}</span>
        {n && <span className="text-xs text-slate-400 ml-auto">Next: <span className="text-amber-300 font-semibold">{n.name}</span> — ${fmt(n.leg_usd, 0)} in two legs{n.need_rank_name ? ` + ${n.need_count} ${n.need_rank_name} in team (${n.have_count}/${n.need_count})` : ""}</span>}
      </div>
      {n && (
        <div className="grid sm:grid-cols-2 gap-3 mb-5">
          {legs.map((v, i) => (
            <div key={i} data-testid={`port-leg-${i + 1}`} className="rounded-xl border border-white/8 bg-white/5 p-4">
              <div className="flex justify-between font-mono-merq text-xs text-slate-400"><span>Leg {i + 1} team business</span><span className="text-white">${fmt(v)} / ${fmt(n.leg_usd, 0)}</span></div>
              <div className="h-1.5 rounded-full bg-white/5 overflow-hidden mt-2"><div className="h-full bg-amber-400 rounded-full" style={{ width: `${Math.min(100, (v / n.leg_usd) * 100)}%` }} /></div>
            </div>
          ))}
        </div>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="text-left font-mono-merq text-[10px] uppercase tracking-widest text-slate-500">
            <th className="py-2">Rank</th><th>Leg 1</th><th>Leg 2</th><th>Condition</th><th className="text-right">Reward</th></tr></thead>
          <tbody>
            {info.ranks.map((r, i) => (
              <tr key={r.name} className={`border-t border-white/5 ${i < info.rank_index ? "text-emerald-300" : "text-slate-300"}`}>
                <td className="py-2 font-display font-bold text-amber-300">{r.name}</td>
                <td className="font-mono-merq">${fmt(r.leg_usd, 0)}</td><td className="font-mono-merq">${fmt(r.leg_usd, 0)}</td>
                <td>{r.need_rank ? `${r.need_count} ${info.ranks[r.need_rank - 1].name}` : "—"}</td>
                <td className="text-right font-mono-merq">{fmt(r.pct, 1)}% · ${fmt(r.leg_usd * 2 * r.pct / 100, 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Box>
  );
};

export const PortIncomeInfo = ({ info, stream }) => {
  if (stream === "port_level_income") return <Levels info={info} />;
  if (stream === "port_rank_rewards") return <Ranks info={info} />;
  return null;
};
