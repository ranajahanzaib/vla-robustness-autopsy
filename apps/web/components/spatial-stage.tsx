"use client";

import dynamic from "next/dynamic";
import { Box, Rotate3D } from "lucide-react";

const SpatialScene = dynamic(() => import("./spatial-scene"), { ssr: false });

export function SpatialStage({ points }: { points?: [number, number, number][] }) {
  return (
    <div className="spatial-stage" aria-label="Spatial reconstruction preview">
      {points && points.length > 1 ? (
        <SpatialScene points={points} />
      ) : (
        <div className="spatial-empty">
          <div className="spatial-cube"><Box size={22} strokeWidth={1.4} /></div>
          <strong>No spatial telemetry</strong>
          <span>A 3D replay appears here when an observation export includes verified position geometry.</span>
          <small><Rotate3D size={13} /> Geometry is never inferred from a plan</small>
        </div>
      )}
    </div>
  );
}
