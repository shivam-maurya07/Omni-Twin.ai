import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ExplanationFactor } from "../types/twin";

export default function ShapBarChart({ factors }: { factors: ExplanationFactor[] }) {
  const data = [...factors].reverse().map((f) => ({
    ...f,
    signedPct: f.direction === "increases_risk" ? f.contribution_pct : -f.contribution_pct,
  }));

  return (
    <div className="h-52 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 20, left: 8, bottom: 4 }}>
          <XAxis type="number" tick={{ fontSize: 9, fill: "#64748b" }} />
          <YAxis
            dataKey="label" type="category" width={140}
            tick={{ fontSize: 10, fill: "#cbd5e1" }}
          />
          <Tooltip
            contentStyle={{ background: "#12161f", border: "1px solid #232a38", fontSize: 11, borderRadius: 6 }}
            formatter={(_v: number, _n: string, entry) => [`${entry.payload.contribution_pct}%`, entry.payload.direction.replace("_", " ")]}
          />
          <Bar dataKey="signedPct" radius={3}>
            {data.map((d, i) => (
              <Cell key={i} fill={d.direction === "increases_risk" ? "#f43f5e" : "#22c55e"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
