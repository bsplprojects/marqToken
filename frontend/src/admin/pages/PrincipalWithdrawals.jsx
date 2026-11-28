import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { adminApi } from "../adminApi";
import { fmt, shortAddr } from "@/lib/format";
import { ArrowDownToLine, Search } from "lucide-react";

const KCard = ({ label, value, sub, accent = "amber" }) => {
  const colors = { amber: "text-amber-400", cyan: "text-cyan-400", emerald: "text-emerald-400", rose: "text-rose-400" };
  return (
    <div className="glass rounded-2xl border border-white/8 p-5">
      <div className="font-mono text-[10px] uppercase tracking-widest text-slate-500 mb-1">{label}</div>
      <div className={`font-mono text-2xl font-bold ${colors[accent]}`}>{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
};

export default function PrincipalWithdrawals() {
  const [q, setQ] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: ["admin-principal-withdrawals", q],
    queryFn: async () => (await adminApi.get("/admin/principal-withdrawals", { params: { q: q || undefined } })).data,
  });

  if (isLoading) return <div className="animate-pulse h-64 glass rounded-2xl" />;

  const s = data?.summary || {};

  return (
    <div data-testid="admin-principal-withdrawals">
      <h1 className="font-display text-2xl font-bold text-white mb-6 flex items-center gap-3">
        <ArrowDownToLine className="h-6 w-6 text-amber-400" /> Principal Withdrawals
      </h1>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <KCard label="Total Withdrawals" value={s.count || 0} accent="cyan" />
        <KCard label="Total Principal" value={`$${fmt(s.total_principal || 0, 2)}`} accent="amber" />
        <KCard label="Earned Deducted" value={`$${fmt(s.total_earned_deducted || 0, 2)}`} accent="rose" />
        <KCard label="Returned to Members" value={`$${fmt(s.total_returned || 0, 2)}`} accent="emerald" />
      </div>

      <div className="glass rounded-2xl border border-white/8 p-5">
        <div className="flex items-center gap-3 mb-4">
          <div className="relative flex-1 max-w-xs">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
            <input
              data-testid="pw-search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search wallet address..."
              className="w-full pl-10 pr-4 py-2 rounded-xl bg-white/5 border border-white/10 text-white text-sm font-mono placeholder:text-slate-600 focus:outline-none focus:border-amber-400/30"
            />
          </div>
          <span className="text-xs text-slate-500 font-mono">{data?.rows?.length || 0} records</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left font-mono text-[10px] uppercase tracking-widest text-slate-500 border-b border-white/5">
                <th className="py-2 pr-3">ID</th>
                <th className="pr-3">Member</th>
                <th className="pr-3">Port</th>
                <th className="pr-3 text-right">Principal</th>
                <th className="pr-3 text-right">Earned (Deducted)</th>
                <th className="pr-3 text-right">Returned</th>
                <th className="text-right">Date</th>
              </tr>
            </thead>
            <tbody>
              {(data?.rows || []).map((r) => (
                <tr key={r.id} className="border-t border-white/5 text-slate-300 hover:bg-white/3">
                  <td className="py-2 pr-3 font-mono text-xs text-amber-300">{r.id}</td>
                  <td className="pr-3 font-mono text-xs">{shortAddr(r.address)}</td>
                  <td className="pr-3 capitalize">{r.port || "—"}</td>
                  <td className="pr-3 text-right font-mono">${fmt(r.principal_usd, 2)}</td>
                  <td className="pr-3 text-right font-mono text-rose-400">${fmt(r.earned_usd, 2)}</td>
                  <td className="pr-3 text-right font-mono text-emerald-400">${fmt(r.return_usd, 2)}</td>
                  <td className="text-right font-mono text-xs text-slate-500">{r.created_at?.slice(0, 10)}</td>
                </tr>
              ))}
              {(!data?.rows?.length) && (
                <tr><td colSpan={7} className="text-center py-8 text-slate-500">No principal withdrawals yet</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
