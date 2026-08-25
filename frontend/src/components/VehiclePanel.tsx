import { Car } from "lucide-react";
import type { Vehicle } from "../types/twin";

export default function VehiclePanel({ vehicles }: { vehicles: Vehicle[] }) {
  const flagged = vehicles.filter((v) => v.quality_state !== "nominal").slice(0, 8);
  return (
    <div className="rounded border border-hairline bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 font-display text-[13px] font-semibold tracking-tight text-ink">
        <Car size={14} className="text-dim" /> Vehicles At Risk
      </h2>
      {flagged.length === 0 && <p className="text-[12px] text-dim">No vehicles currently flagged.</p>}
      <div className="space-y-1.5">
        {flagged.map((v) => (
          <div key={v.vehicle_id} className="flex items-center justify-between rounded-sm border border-hairline bg-raised px-2.5 py-1.5 text-[11px]">
            <div>
              <div className="font-mono font-medium text-ink">{v.vehicle_id}</div>
              <div className="text-dim">{v.model} · station {v.current_station ?? "—"}</div>
            </div>
            <div className="text-right">
              <div className={`font-mono font-semibold ${v.quality_state === "flagged" ? "text-crimson" : "text-amber"}`}>
                {Math.round(v.defect_risk * 100)}%
              </div>
              {v.predicted_defect_class && <div className="text-dim">{v.predicted_defect_class}</div>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
