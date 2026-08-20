import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { TelemetryPoint } from "../types/twin";

interface Props {
  data: TelemetryPoint[];
  dataKey: keyof TelemetryPoint;
  color: string;
  label: string;
  domain?: [number, number];
}

export default function TelemetryChart({ data, dataKey, color, label, domain }: Props) {
  return (
    <div className="h-28 w-full">
      <div className="mb-0.5 text-[10px] uppercase tracking-wide text-slate-500">{label}</div>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
          <CartesianGrid stroke="#1f2530" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="tick" hide />
          <YAxis tick={{ fontSize: 9, fill: "#64748b" }} width={32} domain={domain ?? ["auto", "auto"]} />
          <Tooltip
            contentStyle={{ background: "#12161f", border: "1px solid #232a38", fontSize: 11, borderRadius: 6 }}
            labelFormatter={(t) => `tick ${t}`}
          />
          <Line type="monotone" dataKey={dataKey} stroke={color} dot={false} strokeWidth={1.75} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
