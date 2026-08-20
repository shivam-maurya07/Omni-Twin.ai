import { Car } from "lucide-react";
import type { Vehicle } from "../types/twin";

export default function VehiclePanel({ vehicles }: { vehicles: Vehicle[] }) {
  const flagged = vehicles.filter((v) => v.quality_state !== "nominal").slice(0, 8);
  return (
    <div className="rounded-lg border border-edge bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
        <Car size={15} className="text-slate-300" /> Vehicles At Risk
      </h2>
      {flagged.length === 0 && <p className="text-xs text-slate-500">No vehicles currently flagged.</p>}
      <div className="space-y-1.5">
        {flagged.map((v) => (
          <div key={v.vehicle_id} className="flex items-center justify-between rounded-md border border-edge bg-panel2 px-2.5 py-1.5 text-[11px]">
            <div>
              <div className="font-semibold text-white">{v.vehicle_id}</div>
              <div className="text-slate-500">{v.model} · station {v.current_station ?? "—"}</div>
            </div>
            <div className="text-right">
              <div className={v.quality_state === "flagged" ? "font-semibold text-rose-400" : "font-semibold text-amber-400"}>
                {Math.round(v.defect_risk * 100)}%
              </div>
              {v.predicted_defect_class && <div className="text-slate-500">{v.predicted_defect_class}</div>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
