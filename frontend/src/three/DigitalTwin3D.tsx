import { Suspense, useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Html, Line, OrbitControls, Text } from "@react-three/drei";
import * as THREE from "three";
import type { Station, Vehicle } from "../types/twin";

const RISK_HEX: Record<string, string> = {
  green: "#22c55e",
  yellow: "#f5a524",
  orange: "#f97316",
  red: "#ef4444",
  blue: "#2dd4bf",
};

const RISK_LABEL: Record<string, string> = {
  green: "Normal",
  yellow: "Warning",
  orange: "Degrading",
  red: "High risk",
  blue: "Intervention",
};

interface Props {
  stations: Station[];
  vehicles: Vehicle[];
  selected: string | null;
  onSelect: (id: string) => void;
  scenarioTarget: string | null;
}

// world-space layout: mirrors the same row/col topology as the 2D grid,
// so physical adjacency in 3D matches physical adjacency in the sim
function layout(stations: Station[]) {
  const cols = Math.max(...stations.map((s) => s.col), 0) + 1;
  const spacing = 2.6;
  return new Map(
    stations.map((s) => {
      const x = (s.col - (cols - 1) / 2) * spacing;
      const z = s.row * spacing * 1.15;
      return [s.id, new THREE.Vector3(x, 0, z)] as const;
    })
  );
}

function StationNode({
  station, position, selected, isScenarioTarget, onSelect,
}: {
  station: Station;
  position: THREE.Vector3;
  selected: boolean;
  isScenarioTarget: boolean;
  onSelect: (id: string) => void;
}) {
  const color = RISK_HEX[station.risk_level] ?? "#7d8798";
  const meshRef = useRef<THREE.Mesh>(null);
  const pulseT = useRef(Math.random() * 10);

  useFrame((_, delta) => {
    pulseT.current += delta;
    if (meshRef.current && (station.risk_level === "red" || isScenarioTarget)) {
      const s = 1 + Math.sin(pulseT.current * 4) * 0.06;
      meshRef.current.scale.setScalar(s);
    }
  });

  const occupied = station.current_vehicle !== null;
  const queueRatio = station.capacity > 0 ? station.queue_length / station.capacity : 0;

  return (
    <group position={position}>
      {/* base platform */}
      <mesh position={[0, -0.02, 0]} receiveShadow>
        <cylinderGeometry args={[0.95, 0.95, 0.04, 24]} />
        <meshStandardMaterial color="#171d26" roughness={0.7} metalness={0.15} />
      </mesh>

      {/* risk ring */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]}>
        <ringGeometry args={[0.78, 0.95, 32]} />
        <meshBasicMaterial color={color} toneMapped={false} transparent opacity={0.85} />
      </mesh>

      {/* station tower */}
      <mesh
        ref={meshRef}
        position={[0, 0.42, 0]}
        onClick={(e) => { e.stopPropagation(); onSelect(station.id); }}
        castShadow
      >
        <boxGeometry args={[0.62, 0.84, 0.62]} />
        <meshStandardMaterial
          color={selected ? "#171d26" : "#12161c"}
          emissive={color}
          emissiveIntensity={selected ? 0.9 : station.risk_level === "green" ? 0.25 : 0.55}
          roughness={0.35}
          metalness={0.4}
        />
      </mesh>

      {selected && (
        <mesh position={[0, 0.42, 0]}>
          <boxGeometry args={[0.72, 0.94, 0.72]} />
          <meshBasicMaterial color="#2dd4bf" wireframe toneMapped={false} />
        </mesh>
      )}

      {/* queue indicator bar */}
      {queueRatio > 0 && (
        <mesh position={[0.5, 0.06 + queueRatio * 0.25, 0.5]}>
          <boxGeometry args={[0.1, queueRatio * 0.5, 0.1]} />
          <meshStandardMaterial color="#f5a524" emissive="#f5a524" emissiveIntensity={0.4} />
        </mesh>
      )}

      {/* occupied vehicle glyph */}
      {occupied && (
        <mesh position={[0, 0.92, 0]}>
          <sphereGeometry args={[0.09, 12, 12]} />
          <meshStandardMaterial color="#e8ecf1" emissive="#2dd4bf" emissiveIntensity={0.6} />
        </mesh>
      )}

      {/* station ID -- large, bold, outlined so it reads over any background */}
      <Text
        position={[0, 1.95, 0]}
        fontSize={0.34}
        fontWeight="bold"
        color={selected ? "#2dd4bf" : "#ffffff"}
        outlineWidth={0.028}
        outlineColor="#0a0d12"
        anchorX="center"
        anchorY="bottom"
      >
        {station.id}
      </Text>

      {/* station name -- always-visible chip, billboarded, raised clear of the
          tower top / vehicle glyph so the glowing station itself stays visible */}
      <Html position={[0, 1.65, 0]} center distanceFactor={10} occlude zIndexRange={[0, 10]}>
        <div
          className="pointer-events-none whitespace-nowrap rounded-sm border px-1.5 py-0.5 font-mono text-[9.5px] font-medium backdrop-blur-sm"
          style={{
            borderColor: selected ? "#2dd4bf80" : "#232a36",
            backgroundColor: "#0a0d12cc",
            color: selected ? "#2dd4bf" : "#c7ceda",
          }}
        >
          {station.name}
        </div>
      </Html>

      {/* click-to-inspect info card, rendered in 3D space well above the
          selected station so the glowing tower/ring stays fully in view */}
      {selected && (
        <Html position={[0, 2.85, 0]} center distanceFactor={9} zIndexRange={[10, 20]}>
          <div className="w-52 rounded border border-signal/40 bg-panel/95 p-2.5 shadow-xl backdrop-blur-sm">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="font-display text-[12px] font-semibold text-ink">{station.id}</span>
              <span
                className="rounded-sm px-1.5 py-px font-mono text-[9px] font-semibold uppercase tracking-wide"
                style={{ backgroundColor: `${color}26`, color }}
              >
                {RISK_LABEL[station.risk_level]}
              </span>
            </div>
            <div className="mb-2 truncate font-mono text-[10px] text-dim">{station.name}</div>
            <div className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
              <Row label="Status" value={station.status} />
              <Row label="Queue" value={`${station.queue_length}/${station.capacity}`} />
              <Row label="Bottleneck" value={`${Math.round(station.bottleneck_probability * 100)}%`} valueColor={station.bottleneck_probability > 0.45 ? "#f97316" : undefined} />
              <Row label="Defect" value={`${Math.round(station.defect_probability * 100)}%`} valueColor={station.defect_probability > 0.45 ? "#ef4444" : undefined} />
              <Row label="Health" value={`${Math.round(station.health * 100)}%`} />
              <Row label="Cycle" value={`${station.cycle_time.toFixed(1)}s`} />
            </div>
            <div className="mt-2 border-t border-hairline pt-1.5 text-center font-mono text-[9px] text-dim">
              Full detail panel open on the right →
            </div>
          </div>
        </Html>
      )}
    </group>
  );
}

function Row({ label, value, valueColor }: { label: string; value: string; valueColor?: string }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-dim">{label}</span>
      <span style={{ color: valueColor ?? "#e8ecf1" }} className="font-medium">{value}</span>
    </div>
  );
}

function FlowLine({ points }: { points: THREE.Vector3[] }) {
  if (points.length < 2) return null;
  return <Line points={points} color="#2dd4bf" lineWidth={1} transparent opacity={0.35} />;
}

function Floor() {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.06, 6]} receiveShadow>
      <planeGeometry args={[40, 40]} />
      <meshStandardMaterial color="#0a0d12" roughness={1} />
    </mesh>
  );
}

export default function DigitalTwin3D({ stations, selected, onSelect, scenarioTarget }: Props) {
  const positions = useMemo(() => layout(stations), [stations]);
  const orderedPoints = useMemo(
    () => stations.map((s) => positions.get(s.id)!).filter(Boolean),
    [stations, positions]
  );

  if (stations.length === 0) return null;

  const center = orderedPoints.reduce((acc, p) => acc.add(p), new THREE.Vector3()).divideScalar(orderedPoints.length || 1);

  return (
    <div className="h-[480px] w-full overflow-hidden rounded border border-hairline bg-panel">
      <Canvas shadows camera={{ position: [center.x + 8.5, 10.5, center.z + 12], fov: 44 }}>
        <Suspense fallback={null}>
          <color attach="background" args={["#0a0d12"]} />
          <fog attach="fog" args={["#0a0d12", 18, 34]} />
          <ambientLight intensity={0.35} />
          <directionalLight position={[6, 10, 4]} intensity={0.9} castShadow />
          <pointLight position={[center.x, 6, center.z]} intensity={0.3} color="#2dd4bf" />

          <Floor />
          <FlowLine points={orderedPoints} />

          {stations.map((s) => {
            const pos = positions.get(s.id);
            if (!pos) return null;
            return (
              <StationNode
                key={s.id}
                station={s}
                position={pos}
                selected={selected === s.id}
                isScenarioTarget={s.id === scenarioTarget}
                onSelect={onSelect}
              />
            );
          })}

          <OrbitControls
            target={[center.x, 0.4, center.z]}
            enablePan={false}
            minDistance={6}
            maxDistance={26}
            maxPolarAngle={Math.PI / 2.15}
            autoRotate={!selected}
            autoRotateSpeed={0.4}
          />
        </Suspense>
      </Canvas>
    </div>
  );
}
