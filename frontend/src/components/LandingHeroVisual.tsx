"use client";

import { useState } from "react";
import {
  CloudRain,
  Waves,
  Building2,
  Newspaper,
  Archive,
  Compass,
  Crosshair,
  ShieldAlert,
  Radio,
  FileCheck2,
} from "lucide-react";

interface IntelligenceNode {
  id: string;
  label: string;
  sublabel: string;
  provider: string;
  type: string;
  x: number;
  y: number;
  color: string;
  icon: any;
  metric: string;
  status: string;
}

const NODES: IntelligenceNode[] = [
  {
    id: "weather",
    label: "ECMWF IFS Reanalysis",
    sublabel: "Atmospheric Telemetry",
    provider: "Open-Meteo",
    type: "MODELLED_REANALYSIS",
    x: 110,
    y: 85,
    color: "#0ea5e9", // Sky
    icon: CloudRain,
    metric: "79.10 mm Precip · 25.2°C-36.4°C",
    status: "768-DIM VECTORIZED",
  },
  {
    id: "flood",
    label: "GloFAS v4 Streamflow",
    sublabel: "Hydrological Discharge",
    provider: "Copernicus EMS",
    type: "MODELLED_HYDROLOGICAL_ESTIMATE",
    x: 370,
    y: 100,
    color: "#06b6d4", // Cyan
    icon: Waves,
    metric: "629.96 m³/s Peak · 602.81M m³ Vol",
    status: "INTEGRATED DAILY MEAN",
  },
  {
    id: "osm",
    label: "OSM Infrastructure",
    sublabel: "Geospatial Baseline",
    provider: "OpenStreetMap",
    type: "MAPPED_GEOSPATIAL_BASELINE",
    x: 410,
    y: 320,
    color: "#10b981", // Emerald
    icon: Building2,
    metric: "30 Bridges, Culverts & Ways Mapped",
    status: "ODbL GEOMETRY VERIFIED",
  },
  {
    id: "gdelt",
    label: "GDELT News Discovery",
    sublabel: "Public Media Discovery",
    provider: "GDELT DOC 2.0",
    type: "PUBLIC_NEWS_REPORT",
    x: 100,
    y: 330,
    color: "#f59e0b", // Amber
    icon: Newspaper,
    metric: "5 Articles Discovered & Indexed",
    status: "TEMPORAL ATTRIBUTION PRESERVED",
  },
  {
    id: "wayback",
    label: "Wayback Machine",
    sublabel: "Historical Gazettes",
    provider: "Internet Archive",
    type: "ARCHIVED_DOCUMENT_SNAPSHOT",
    x: 240,
    y: 400,
    color: "#a855f7", // Violet
    icon: Archive,
    metric: "Government Portal HTML/PDF Snapshots",
    status: "SHA-256 INTEGRITY LOCKED",
  },
];

export default function LandingHeroVisual() {
  const [activeNode, setActiveNode] = useState<IntelligenceNode | null>(NODES[0]);

  const centerX = 240;
  const centerY = 210;

  return (
    <div className="relative w-full max-w-[540px] mx-auto bg-editorial-surface/90 border border-editorial-border rounded-xl p-5 shadow-2xl backdrop-blur select-none">
      {/* Top HUD Header */}
      <div className="flex items-center justify-between pb-3 mb-3 border-b border-editorial-border text-[10px] font-mono">
        <div className="flex items-center space-x-2">
          <span className="w-2 h-2 rounded-full bg-signal-500 animate-ping" />
          <span className="text-ivory-100 font-semibold tracking-wider">
            RADAR HUD · SECTOR 28.61° N / 77.21° E
          </span>
        </div>
        <div className="flex items-center space-x-2 text-ivory-500">
          <Crosshair className="w-3.5 h-3.5 text-signal-500" />
          <span>GRID: 9KM IFS / 0.05° GLOFAS</span>
        </div>
      </div>

      {/* SVG Intelligence Canvas */}
      <div className="relative w-full aspect-[480/420] overflow-hidden rounded-lg bg-editorial-bg border border-editorial-border/70 flex items-center justify-center">
        {/* Subtle coordinate grid overlay */}
        <div className="absolute inset-0 bg-grid-pattern opacity-30 pointer-events-none" />

        <svg viewBox="0 0 480 430" className="w-full h-full">
          <defs>
            {/* Radar sweep gradient */}
            <radialGradient id="radarGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#f97316" stopOpacity="0.25" />
              <stop offset="70%" stopColor="#f97316" stopOpacity="0.05" />
              <stop offset="100%" stopColor="#f97316" stopOpacity="0" />
            </radialGradient>

            {/* Linear connector gradients */}
            <linearGradient id="connectorLine" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#ea580c" stopOpacity="0.6" />
              <stop offset="100%" stopColor="#2c3850" stopOpacity="0.3" />
            </linearGradient>
          </defs>

          {/* Range rings */}
          <circle cx={centerX} cy={centerY} r="65" fill="none" stroke="#20283a" strokeWidth="1" strokeDasharray="3 3" />
          <circle cx={centerX} cy={centerY} r="125" fill="none" stroke="#20283a" strokeWidth="1" strokeDasharray="4 4" />
          <circle cx={centerX} cy={centerY} r="185" fill="none" stroke="#182030" strokeWidth="1" />

          {/* Crosshairs */}
          <line x1={centerX} y1="20" x2={centerX} y2="400" stroke="#1a2233" strokeWidth="1" />
          <line x1="20" y1={centerY} x2="460" y2={centerY} stroke="#1a2233" strokeWidth="1" />

          {/* Radar Sweep beam */}
          <g className="origin-[240px_210px] animate-radar-sweep pointer-events-none">
            <line x1={centerX} y1={centerY} x2={centerX + 185} y2={centerY} stroke="#f97316" strokeWidth="1.5" strokeOpacity="0.4" />
            <path
              d={`M ${centerX} ${centerY} L ${centerX + 185} ${centerY} A 185 185 0 0 0 ${centerX + 130} ${centerY - 130} Z`}
              fill="url(#radarGlow)"
            />
          </g>

          {/* Vector connection paths to nodes */}
          {NODES.map((node) => {
            const isSelected = activeNode?.id === node.id;
            return (
              <g key={`edge-${node.id}`}>
                <line
                  x1={centerX}
                  y1={centerY}
                  x2={node.x}
                  y2={node.y}
                  stroke={isSelected ? "#f97316" : "#28344d"}
                  strokeWidth={isSelected ? 1.8 : 1}
                  strokeDasharray={isSelected ? "none" : "3 3"}
                  strokeOpacity={isSelected ? 0.9 : 0.6}
                  className="transition-all duration-300"
                />
                {/* Flow indicator dot on edge */}
                <circle
                  cx={(centerX + node.x) / 2}
                  cy={(centerY + node.y) / 2}
                  r="2"
                  fill={isSelected ? "#f97316" : "#3b4864"}
                />
              </g>
            );
          })}

          {/* Central Target Incident Node */}
          <g>
            <circle
              cx={centerX}
              cy={centerY}
              r="28"
              fill="#131824"
              stroke="#ea580c"
              strokeWidth="2"
              className="shadow-glow"
            />
            <circle
              cx={centerX}
              cy={centerY}
              r="34"
              fill="none"
              stroke="#ea580c"
              strokeWidth="1"
              strokeOpacity="0.4"
              className="animate-pulse-slow"
            />
            <circle cx={centerX} cy={centerY} r="7" fill="#ea580c" />
            <text
              x={centerX}
              y={centerY + 44}
              textAnchor="middle"
              className="text-[10px] font-mono fill-ivory-100 font-bold tracking-wider"
            >
              INCIDENT CORE
            </text>
            <text
              x={centerX}
              y={centerY + 56}
              textAnchor="middle"
              className="text-[8px] font-mono fill-signal-400 font-medium"
            >
              DELHI YAMUNA BASIN
            </text>
          </g>

          {/* Peripheral Intelligence Nodes */}
          {NODES.map((node) => {
            const isSelected = activeNode?.id === node.id;
            return (
              <g
                key={node.id}
                onClick={() => setActiveNode(node)}
                className="cursor-pointer transition-transform duration-200"
                style={{ transformOrigin: `${node.x}px ${node.y}px` }}
              >
                {/* Outer halo */}
                <circle
                  cx={node.x}
                  cy={node.y}
                  r={isSelected ? 24 : 18}
                  fill="#0e121a"
                  stroke={isSelected ? node.color : "#2c3850"}
                  strokeWidth={isSelected ? 2 : 1.2}
                  className="transition-all duration-200"
                />

                {/* Pulsing selection ring */}
                {isSelected && (
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r={30}
                    fill="none"
                    stroke={node.color}
                    strokeWidth="1"
                    strokeDasharray="2 2"
                    className="animate-spin"
                    style={{ animationDuration: "10s" }}
                  />
                )}

                {/* Center dot */}
                <circle cx={node.x} cy={node.y} r={isSelected ? 5 : 3.5} fill={node.color} />

                {/* Node Label */}
                <text
                  x={node.x}
                  y={node.y > centerY ? node.y + 24 : node.y - 18}
                  textAnchor="middle"
                  className={`text-[9px] font-mono font-semibold transition-colors duration-200 ${
                    isSelected ? "fill-ivory-50" : "fill-ivory-400"
                  }`}
                >
                  {node.label}
                </text>
              </g>
            );
          })}
        </svg>

        {/* Live Coordinate Crosshair Badge */}
        <div className="absolute bottom-2 left-2 bg-editorial-surface/90 border border-editorial-border px-2 py-1 rounded text-[9px] font-mono text-ivory-400 flex items-center space-x-1.5">
          <Radio className="w-2.5 h-2.5 text-signal-500 animate-pulse" />
          <span>REAL-TIME MULTI-CONNECTOR SYNC</span>
        </div>
      </div>

      {/* Active Node Intelligence Card (Interactive Inspector) */}
      {activeNode && (
        <div className="mt-3.5 bg-editorial-card border border-editorial-border rounded-lg p-3 space-y-1.5 text-xs font-mono transition-all">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <span
                className="w-2.5 h-2.5 rounded-full"
                style={{ backgroundColor: activeNode.color }}
              />
              <span className="text-ivory-100 font-bold">{activeNode.label}</span>
              <span className="text-[10px] text-ivory-500 font-normal">
                ({activeNode.provider})
              </span>
            </div>
            <span
              className="text-[9px] px-1.5 py-0.5 rounded font-bold uppercase tracking-wider"
              style={{
                backgroundColor: `${activeNode.color}20`,
                color: activeNode.color,
                border: `1px solid ${activeNode.color}40`,
              }}
            >
              {activeNode.status}
            </span>
          </div>

          <div className="text-[11px] text-ivory-300 font-serif leading-snug">
            {activeNode.metric}
          </div>

          <div className="text-[9px] text-ivory-500 pt-1 border-t border-editorial-border/60 flex items-center justify-between">
            <span>TAXONOMY: {activeNode.type}</span>
            <span className="text-signal-400">CLICK NODES TO INSPECT</span>
          </div>
        </div>
      )}
    </div>
  );
}
