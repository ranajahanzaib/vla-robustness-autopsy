"use client";

import { Canvas } from "@react-three/fiber";
import { Grid, OrbitControls } from "@react-three/drei";
import { BufferGeometry, Line, LineBasicMaterial, Vector3 } from "three";
import { useMemo } from "react";

function Trajectory({ points }: { points: [number, number, number][] }) {
  const trajectory = useMemo(() => {
    const geometry = new BufferGeometry().setFromPoints(points.map((point) => new Vector3(...point)));
    const material = new LineBasicMaterial({ color: "#54d7e4" });
    return new Line(geometry, material);
  }, [points]);
  return <primitive object={trajectory} />;
}

export default function SpatialScene({ points }: { points: [number, number, number][] }) {
  return (
    <Canvas camera={{ position: [3, 3, 5], fov: 42 }} aria-label="Verified trajectory spatial preview">
      <color attach="background" args={["#0b1016"]} />
      <ambientLight intensity={0.7} />
      <Grid args={[8, 8]} cellColor="#202a35" sectionColor="#31404c" fadeDistance={12} />
      <axesHelper args={[1.5]} />
      <Trajectory points={points} />
      <OrbitControls enableDamping />
    </Canvas>
  );
}
