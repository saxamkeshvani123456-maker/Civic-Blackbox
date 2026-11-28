"use client";

import { useState, useEffect, useRef, useMemo, useCallback } from "react";
import {
  InvestigationGraphResponse,
  TemporalAnalysisResponse,
  GraphNode,
  GraphEdge,
  EntityType,
  RelationshipType,
  TemporalEvent,
  TemporalConflict,
} from "@/lib/types";
import { getInvestigationGraph, getInvestigationTimeline } from "@/lib/api";
import {
  Network,
  Clock,
  Layers,
  Search,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  ShieldAlert,
  AlertTriangle,
  Info,
  CheckCircle2,
  XCircle,
  Hash,
  Database,
  ExternalLink,
  ChevronRight,
  Filter,
  Maximize2,
} from "lucide-react";

interface KnowledgeGraphViewProps {
  investigationId: string;
}

// Color palette mapping for Entity Types
const ENTITY_COLORS: Record<EntityType, { bg: string; border: string; text: string; fill: string }> = {
  INVESTIGATION: { bg: "bg-indigo-950/80", border: "border-indigo-500", text: "text-indigo-300", fill: "#6366f1" },
  INCIDENT: { bg: "bg-red-950/80", border: "border-red-500", text: "text-red-300", fill: "#ef4444" },
  CLAIM: { bg: "bg-amber-950/80", border: "border-amber-500", text: "text-amber-300", fill: "#f59e0b" },
  OBSERVATION: { bg: "bg-emerald-950/80", border: "border-emerald-500", text: "text-emerald-300", fill: "#10b981" },
  EVIDENCE_DOCUMENT: { bg: "bg-cyan-950/80", border: "border-cyan-500", text: "text-cyan-300", fill: "#06b6d4" },
  SOURCE_PROVIDER: { bg: "bg-purple-950/80", border: "border-purple-500", text: "text-purple-300", fill: "#a855f7" },
  LOCATION: { bg: "bg-rose-950/80", border: "border-rose-500", text: "text-rose-300", fill: "#f43f5e" },
  EVENT: { bg: "bg-orange-950/80", border: "border-orange-500", text: "text-orange-300", fill: "#fb923c" },
  PUBLIC_AUTHORITY: { bg: "bg-yellow-950/80", border: "border-yellow-500", text: "text-yellow-300", fill: "#eab308" },
};

// Edge relationship colors
const RELATIONSHIP_COLORS: Record<RelationshipType, string> = {
  SUPPORTS: "#10b981", // Emerald
  CONTRADICTS: "#ef4444", // Red
  REPORTED_BY: "#c084fc", // Purple
  DERIVED_FROM: "#22d3ee", // Cyan
  LOCATED_AT: "#fb7185", // Rose
  OCCURRED_DURING: "#fb923c", // Orange
  RELATED_TO: "#94a3b8", // Slate
};

interface NodePosition {
  x: number;
  y: number;
  vx: number;
  vy: number;
}

export default function KnowledgeGraphView({ investigationId }: KnowledgeGraphViewProps) {
  const [activeTab, setActiveTab] = useState<"graph" | "temporal" | "clusters">("graph");
  const [graphData, setGraphData] = useState<InvestigationGraphResponse | null>(null);
  const [timelineData, setTimelineData] = useState<TemporalAnalysisResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Selection state
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);

  // Filters
  const [selectedEntityTypes, setSelectedEntityTypes] = useState<Set<EntityType>>(
    new Set<EntityType>([
      "INVESTIGATION",
      "INCIDENT",
      "CLAIM",
      "OBSERVATION",
      "EVIDENCE_DOCUMENT",
      "SOURCE_PROVIDER",
      "LOCATION",
      "EVENT",
      "PUBLIC_AUTHORITY",
    ])
  );
  const [selectedRelationshipTypes, setSelectedRelationshipTypes] = useState<Set<RelationshipType>>(
    new Set<RelationshipType>([
      "SUPPORTS",
      "CONTRADICTS",
      "REPORTED_BY",
      "DERIVED_FROM",
      "LOCATED_AT",
      "OCCURRED_DURING",
      "RELATED_TO",
    ])
  );
  const [searchQuery, setSearchQuery] = useState<string>("");

  // Canvas / SVG Transform
  const [zoom, setZoom] = useState<number>(1);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState<boolean>(false);
  const [dragStart, setDragStart] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [draggedNodeId, setDraggedNodeId] = useState<string | null>(null);

  // Node positions map
  const [nodePositions, setNodePositions] = useState<Record<string, NodePosition>>({});

  const svgRef = useRef<SVGSVGElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  // 1. Fetch graph & timeline data
  useEffect(() => {
    let isMounted = true;
    async function loadData() {
      try {
        setLoading(true);
        setError(null);
        const [gRes, tRes] = await Promise.all([
          getInvestigationGraph(investigationId),
          getInvestigationTimeline(investigationId),
        ]);
        if (isMounted) {
          setGraphData(gRes);
          setTimelineData(tRes);
        }
      } catch (err: any) {
        if (isMounted) {
          setError(err?.message || "Failed to load knowledge graph and timeline data");
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    if (investigationId) {
      loadData();
    }

    return () => {
      isMounted = false;
    };
  }, [investigationId]);

  // 2. Compute Layout Positions whenever graphData is loaded
  useEffect(() => {
    if (!graphData || graphData.nodes.length === 0) return;

    const width = 850;
    const height = 550;
    const centerX = width / 2;
    const centerY = height / 2;

    const positions: Record<string, NodePosition> = {};

    // Group nodes by entity type for structured initial concentric radial placement
    const nodes = graphData.nodes;
    const typeRadiusMap: Record<EntityType, number> = {
      INVESTIGATION: 0,
      INCIDENT: 70,
      LOCATION: 140,
      SOURCE_PROVIDER: 170,
      EVIDENCE_DOCUMENT: 240,
      CLAIM: 310,
      OBSERVATION: 310,
      EVENT: 250,
      PUBLIC_AUTHORITY: 210,
    };

    // Count nodes per entity type to distribute angles
    const countsByType: Record<string, number> = {};
    nodes.forEach((n) => {
      countsByType[n.entity_type] = (countsByType[n.entity_type] || 0) + 1;
    });

    const indexByType: Record<string, number> = {};

    nodes.forEach((node) => {
      const radius = typeRadiusMap[node.entity_type] ?? 200;
      if (radius === 0) {
        positions[node.id] = { x: centerX, y: centerY, vx: 0, vy: 0 };
      } else {
        const totalInType = countsByType[node.entity_type] || 1;
        const idx = indexByType[node.entity_type] || 0;
        indexByType[node.entity_type] = idx + 1;

        // Spread angles evenly with slight jitter per layer
        const angleOffset = (node.entity_type.charCodeAt(0) % 7) * 0.4;
        const angle = (idx / totalInType) * 2 * Math.PI + angleOffset;
        positions[node.id] = {
          x: centerX + Math.cos(angle) * radius,
          y: centerY + Math.sin(angle) * radius,
          vx: 0,
          vy: 0,
        };
      }
    });

    // Run quick spring relaxation iterations to untangle overlapping nodes
    const edges = graphData.edges;
    const iterations = 50;
    const kRepel = 4000;
    const kSpring = 0.04;
    const idealEdgeLen = 110;

    for (let iter = 0; iter < iterations; iter++) {
      // Repulsion between all pairs of nodes
      for (let i = 0; i < nodes.length; i++) {
        const nA = nodes[i];
        const posA = positions[nA.id];
        if (!posA) continue;

        for (let j = i + 1; j < nodes.length; j++) {
          const nB = nodes[j];
          const posB = positions[nB.id];
          if (!posB) continue;

          const dx = posB.x - posA.x;
          const dy = posB.y - posA.y;
          const distSq = dx * dx + dy * dy + 1;
          const dist = Math.sqrt(distSq);

          if (dist < 280) {
            const force = kRepel / distSq;
            const fx = (dx / dist) * force;
            const fy = (dy / dist) * force;

            if (nA.entity_type !== "INVESTIGATION") {
              posA.vx -= fx;
              posA.vy -= fy;
            }
            if (nB.entity_type !== "INVESTIGATION") {
              posB.vx += fx;
              posB.vy += fy;
            }
          }
        }
      }

      // Edge spring attraction
      for (const edge of edges) {
        const posA = positions[edge.source];
        const posB = positions[edge.target];
        if (!posA || !posB) continue;

        const dx = posB.x - posA.x;
        const dy = posB.y - posA.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        const displacement = dist - idealEdgeLen;
        const force = displacement * kSpring;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;

        posA.vx += fx;
        posA.vy += fy;
        posB.vx -= fx;
        posB.vy -= fy;
      }

      // Update positions with damping
      nodes.forEach((n) => {
        if (n.entity_type === "INVESTIGATION") return;
        const p = positions[n.id];
        if (!p) return;
        p.x += p.vx * 0.45;
        p.y += p.vy * 0.45;
        p.vx = 0;
        p.vy = 0;

        // Keep inside bounds
        p.x = Math.max(50, Math.min(width - 50, p.x));
        p.y = Math.max(50, Math.min(height - 50, p.y));
      });
    }

    setNodePositions(positions);
  }, [graphData]);

  // Filtered nodes and edges
  const filteredNodes = useMemo(() => {
    if (!graphData) return [];
    return graphData.nodes.filter((node) => {
      if (!selectedEntityTypes.has(node.entity_type)) return false;
      if (searchQuery.trim() !== "") {
        const q = searchQuery.toLowerCase();
        const matchesLabel = node.label.toLowerCase().includes(q);
        const matchesId = node.id.toLowerCase().includes(q);
        const matchesType = node.entity_type.toLowerCase().includes(q);
        return matchesLabel || matchesId || matchesType;
      }
      return true;
    });
  }, [graphData, selectedEntityTypes, searchQuery]);

  const activeNodeIdSet = useMemo(() => {
    return new Set(filteredNodes.map((n) => n.id));
  }, [filteredNodes]);

  const filteredEdges = useMemo(() => {
    if (!graphData) return [];
    return graphData.edges.filter((edge) => {
      if (!selectedRelationshipTypes.has(edge.relationship_type)) return false;
      return activeNodeIdSet.has(edge.source) && activeNodeIdSet.has(edge.target);
    });
  }, [graphData, selectedRelationshipTypes, activeNodeIdSet]);

  // Connected nodes map for hover highlighting
  const connectedNodeIds = useMemo(() => {
    if (!hoveredNodeId && !selectedNode) return null;
    const targetId = hoveredNodeId || selectedNode?.id;
    if (!targetId || !graphData) return null;

    const ids = new Set<string>([targetId]);
    graphData.edges.forEach((edge) => {
      if (edge.source === targetId) ids.add(edge.target);
      if (edge.target === targetId) ids.add(edge.source);
    });
    return ids;
  }, [hoveredNodeId, selectedNode, graphData]);

  // Pan and Zoom handlers
  const handleMouseDown = (e: React.MouseEvent<SVGSVGElement>) => {
    if ((e.target as HTMLElement).tagName === "svg" || (e.target as HTMLElement).id === "bg-rect") {
      setIsPanning(true);
      setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
    }
  };

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (isPanning) {
      setPan({ x: e.clientX - dragStart.x, y: e.clientY - dragStart.y });
    } else if (draggedNodeId && nodePositions[draggedNodeId]) {
      const rect = svgRef.current?.getBoundingClientRect();
      if (!rect) return;
      const mouseX = (e.clientX - rect.left - pan.x) / zoom;
      const mouseY = (e.clientY - rect.top - pan.y) / zoom;
      setNodePositions((prev) => ({
        ...prev,
        [draggedNodeId]: {
          x: mouseX,
          y: mouseY,
          vx: 0,
          vy: 0,
        },
      }));
    }
  };

  const handleMouseUp = () => {
    setIsPanning(false);
    setDraggedNodeId(null);
  };

  const resetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setSelectedNode(null);
    setSelectedEdge(null);
  };

  const toggleEntityType = (type: EntityType) => {
    setSelectedEntityTypes((prev) => {
      const next = new Set(prev);
      if (next.has(type)) {
        if (next.size > 1) next.delete(type);
      } else {
        next.add(type);
      }
      return next;
    });
  };

  const toggleRelationshipType = (type: RelationshipType) => {
    setSelectedRelationshipTypes((prev) => {
      const next = new Set(prev);
      if (next.has(type)) {
        if (next.size > 1) next.delete(type);
      } else {
        next.add(type);
      }
      return next;
    });
  };

  // Node selection handler
  const handleNodeClick = (node: GraphNode, e: React.MouseEvent) => {
    e.stopPropagation();
    setSelectedNode(node);
    setSelectedEdge(null);
  };

  // Edge selection handler
  const handleEdgeClick = (edge: GraphEdge, e: React.MouseEvent) => {
    e.stopPropagation();
    setSelectedEdge(edge);
    setSelectedNode(null);
  };

  if (loading) {
    return (
      <div className="bg-editorial-card border border-editorial-border rounded-lg p-10 flex flex-col items-center justify-center space-y-4">
        <div className="animate-spin w-8 h-8 border-2 border-signal-500 border-t-transparent rounded-full" />
        <span className="font-mono text-xs tracking-wider text-ivory-400 uppercase">
          SYNCHRONIZING KNOWLEDGE GRAPH & TEMPORAL INTELLIGENCE...
        </span>
      </div>
    );
  }

  if (error || !graphData) {
    return (
      <div className="bg-editorial-card border border-red-900/60 rounded-lg p-8 space-y-3">
        <div className="flex items-center space-x-2 text-red-400 font-mono text-sm">
          <AlertTriangle className="w-5 h-5 text-red-400" />
          <span className="font-bold">KNOWLEDGE GRAPH ENGINE FAULT</span>
        </div>
        <p className="text-xs font-mono text-ivory-400 leading-relaxed">
          {error || "No graph response received for this investigation."}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* 1. EPISTEMIC DISCLAIMER BANNER (STRICT NON-ATTRIBUTION RULE) */}
      <div className="bg-amber-950/40 border border-amber-900/70 rounded-lg p-4 flex items-start space-x-3 text-amber-300">
        <ShieldAlert className="w-5 h-5 text-amber-400 flex-shrink-0 mt-0.5" />
        <div className="space-y-1 text-xs font-mono">
          <span className="font-bold tracking-wider uppercase text-amber-200 block">
            EPISTEMIC BOUNDARY & NON-ATTRIBUTION PRINCIPLE
          </span>
          <p className="text-amber-300/90 leading-relaxed">
            {graphData.analysis.epistemic_disclaimer}
          </p>
        </div>
      </div>

      {/* 2. TAB NAVIGATION & HIGH-LEVEL METRICS */}
      <div className="bg-editorial-card border border-editorial-border rounded-lg p-4 sm:p-5 shadow-lg space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-editorial-border pb-4">
          <div className="flex items-center space-x-2">
            <button
              onClick={() => setActiveTab("graph")}
              className={`flex items-center space-x-2 px-3 py-1.5 rounded text-xs font-mono transition-colors cursor-pointer ${
                activeTab === "graph"
                  ? "bg-signal-950 text-signal-400 border border-signal-800 font-bold"
                  : "text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60"
              }`}
            >
              <Network className="w-4 h-4" />
              <span>TOPOLOGY GRAPH ({graphData.nodes.length} NODES)</span>
            </button>

            <button
              onClick={() => setActiveTab("temporal")}
              className={`flex items-center space-x-2 px-3 py-1.5 rounded text-xs font-mono transition-colors cursor-pointer ${
                activeTab === "temporal"
                  ? "bg-signal-950 text-signal-400 border border-signal-800 font-bold"
                  : "text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60"
              }`}
            >
              <Clock className="w-4 h-4" />
              <span>
                TEMPORAL INTELLIGENCE ({timelineData ? timelineData.total_events : 0} EVENTS)
              </span>
            </button>

            <button
              onClick={() => setActiveTab("clusters")}
              className={`flex items-center space-x-2 px-3 py-1.5 rounded text-xs font-mono transition-colors cursor-pointer ${
                activeTab === "clusters"
                  ? "bg-signal-950 text-signal-400 border border-signal-800 font-bold"
                  : "text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60"
              }`}
            >
              <Layers className="w-4 h-4" />
              <span>
                CLUSTERS ({graphData.analysis.connected_clusters_count})
              </span>
            </button>
          </div>

          <div className="text-[11px] font-mono text-ivory-500">
            NETWORKX ANALYZED | {graphData.analysis.total_edges} EDGES
          </div>
        </div>

        {/* METRICS STRIP */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="bg-editorial-surface/70 border border-editorial-border p-3 rounded">
            <span className="text-[10px] font-mono uppercase text-ivory-500 block">TOTAL NODES</span>
            <span className="font-mono text-lg font-bold text-ivory-100">{graphData.analysis.total_nodes}</span>
          </div>

          <div className="bg-editorial-surface/70 border border-editorial-border p-3 rounded">
            <span className="text-[10px] font-mono uppercase text-ivory-500 block">TYPED EDGES</span>
            <span className="font-mono text-lg font-bold text-ivory-100">{graphData.analysis.total_edges}</span>
          </div>

          <div className="bg-editorial-surface/70 border border-editorial-border p-3 rounded">
            <span className="text-[10px] font-mono uppercase text-ivory-500 block">CLUSTERS</span>
            <span className="font-mono text-lg font-bold text-indigo-400">
              {graphData.analysis.connected_clusters_count}
            </span>
          </div>

          <div className="bg-editorial-surface/70 border border-editorial-border p-3 rounded">
            <span className="text-[10px] font-mono uppercase text-ivory-500 block">SUPPORTED CLAIMS</span>
            <span className="font-mono text-lg font-bold text-emerald-400">
              {graphData.analysis.claims_supported_count}
            </span>
          </div>

          <div className="bg-editorial-surface/70 border border-editorial-border p-3 rounded">
            <span className="text-[10px] font-mono uppercase text-ivory-500 block">CONFLICTS</span>
            <span className={`font-mono text-lg font-bold ${graphData.analysis.claims_conflicting_count > 0 ? "text-red-400" : "text-ivory-400"}`}>
              {graphData.analysis.claims_conflicting_count}
            </span>
          </div>

          <div className="bg-editorial-surface/70 border border-editorial-border p-3 rounded">
            <span className="text-[10px] font-mono uppercase text-ivory-500 block">ISOLATED RECORDS</span>
            <span className="font-mono text-lg font-bold text-ivory-400">
              {graphData.analysis.isolated_evidence_count}
            </span>
          </div>
        </div>
      </div>

      {/* 3. TAB CONTENT */}
      {activeTab === "graph" && (
        <div className="space-y-4">
          {/* Controls & Filter Bar */}
          <div className="bg-editorial-card border border-editorial-border rounded-lg p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3 text-xs font-mono">
              {/* Search */}
              <div className="relative flex-1 min-w-[220px]">
                <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-ivory-500" />
                <input
                  type="text"
                  placeholder="Filter nodes by ID, label, or entity..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full bg-editorial-surface border border-editorial-border pl-8 pr-3 py-1.5 rounded text-ivory-100 text-xs placeholder:text-ivory-600 focus:outline-none focus:border-signal-500"
                />
              </div>

              {/* Zoom & View Controls */}
              <div className="flex items-center space-x-1.5">
                <button
                  onClick={() => setZoom((z) => Math.min(2.5, z + 0.15))}
                  className="p-1.5 bg-editorial-surface border border-editorial-border rounded text-ivory-300 hover:text-ivory-100 hover:bg-editorial-border cursor-pointer"
                  title="Zoom In"
                >
                  <ZoomIn className="w-4 h-4" />
                </button>
                <button
                  onClick={() => setZoom((z) => Math.max(0.4, z - 0.15))}
                  className="p-1.5 bg-editorial-surface border border-editorial-border rounded text-ivory-300 hover:text-ivory-100 hover:bg-editorial-border cursor-pointer"
                  title="Zoom Out"
                >
                  <ZoomOut className="w-4 h-4" />
                </button>
                <button
                  onClick={resetView}
                  className="p-1.5 bg-editorial-surface border border-editorial-border rounded text-ivory-300 hover:text-ivory-100 hover:bg-editorial-border cursor-pointer"
                  title="Reset Layout & Zoom"
                >
                  <RotateCcw className="w-4 h-4" />
                </button>
                <span className="text-[11px] text-ivory-500 font-mono px-1">
                  {Math.round(zoom * 100)}%
                </span>
              </div>
            </div>

            {/* Entity Type Toggle Pills */}
            <div className="space-y-1.5 pt-1">
              <span className="text-[10px] font-mono uppercase text-ivory-500 block">
                FILTER BY ENTITY TYPE:
              </span>
              <div className="flex flex-wrap gap-1.5 text-[11px] font-mono">
                {(Object.keys(ENTITY_COLORS) as EntityType[]).map((type) => {
                  const active = selectedEntityTypes.has(type);
                  const count = graphData.nodes.filter((n) => n.entity_type === type).length;
                  const c = ENTITY_COLORS[type];
                  return (
                    <button
                      key={type}
                      onClick={() => toggleEntityType(type)}
                      className={`px-2 py-0.5 rounded border transition-all cursor-pointer flex items-center space-x-1.5 ${
                        active
                          ? `${c.bg} ${c.border} ${c.text} font-semibold shadow-sm`
                          : "bg-editorial-surface/40 border-editorial-border/60 text-ivory-600 line-through opacity-60"
                      }`}
                    >
                      <span
                        className="w-2 h-2 rounded-full inline-block"
                        style={{ backgroundColor: c.fill }}
                      />
                      <span>{type.replace(/_/g, " ")}</span>
                      <span className="text-[10px] opacity-75">({count})</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Relationship Type Toggle Pills */}
            <div className="space-y-1.5 pt-1">
              <span className="text-[10px] font-mono uppercase text-ivory-500 block">
                FILTER BY RELATIONSHIP:
              </span>
              <div className="flex flex-wrap gap-1.5 text-[10px] font-mono">
                {(Object.keys(RELATIONSHIP_COLORS) as RelationshipType[]).map((rel) => {
                  const active = selectedRelationshipTypes.has(rel);
                  const color = RELATIONSHIP_COLORS[rel];
                  const count = graphData.edges.filter((e) => e.relationship_type === rel).length;
                  return (
                    <button
                      key={rel}
                      onClick={() => toggleRelationshipType(rel)}
                      className={`px-2 py-0.5 rounded border transition-all cursor-pointer flex items-center space-x-1.5 ${
                        active
                          ? "bg-editorial-surface border-editorial-border text-ivory-200 font-medium"
                          : "bg-editorial-surface/20 border-editorial-border/30 text-ivory-600 line-through opacity-50"
                      }`}
                    >
                      <span
                        className="w-1.5 h-1.5 rounded-full inline-block"
                        style={{ backgroundColor: color }}
                      />
                      <span>{rel}</span>
                      <span className="text-ivory-500">({count})</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Interactive Graph Canvas & Side Inspector */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {/* SVG Visualizer */}
            <div
              ref={containerRef}
              className="lg:col-span-2 relative bg-editorial-surface/40 border border-editorial-border rounded-lg overflow-hidden h-[580px] select-none"
            >
              <div className="absolute top-3 left-3 z-10 bg-editorial-bg/80 backdrop-blur-sm border border-editorial-border/70 px-2.5 py-1 rounded text-[10px] font-mono text-ivory-400 pointer-events-none">
                CLICK NODE/EDGE FOR INSPECTOR | DRAG TO REPOSITION | PAN BACKGROUND
              </div>

              <svg
                ref={svgRef}
                className="w-full h-full cursor-grab active:cursor-grabbing"
                onMouseDown={handleMouseDown}
                onMouseMove={handleMouseMove}
                onMouseUp={handleMouseUp}
              >
                <rect
                  id="bg-rect"
                  width="100%"
                  height="100%"
                  fill="transparent"
                  onClick={() => {
                    setSelectedNode(null);
                    setSelectedEdge(null);
                  }}
                />

                <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
                  {/* Arrowhead marker definitions */}
                  <defs>
                    {(Object.keys(RELATIONSHIP_COLORS) as RelationshipType[]).map((rel) => (
                      <marker
                        key={`marker-${rel}`}
                        id={`arrow-${rel}`}
                        viewBox="0 0 10 10"
                        refX="22"
                        refY="5"
                        markerWidth="6"
                        markerHeight="6"
                        orient="auto-start-reverse"
                      >
                        <path
                          d="M 0 1 L 9 5 L 0 9 z"
                          fill={RELATIONSHIP_COLORS[rel]}
                          opacity="0.85"
                        />
                      </marker>
                    ))}
                  </defs>

                  {/* EDGES */}
                  <g className="edges">
                    {filteredEdges.map((edge) => {
                      const posA = nodePositions[edge.source];
                      const posB = nodePositions[edge.target];
                      if (!posA || !posB) return null;

                      const isSelected = selectedEdge?.id === edge.id;
                      const isHighlighted =
                        connectedNodeIds?.has(edge.source) && connectedNodeIds?.has(edge.target);
                      const color = RELATIONSHIP_COLORS[edge.relationship_type] || "#94a3b8";

                      const midX = (posA.x + posB.x) / 2;
                      const midY = (posA.y + posB.y) / 2;

                      return (
                        <g key={edge.id} className="cursor-pointer" onClick={(e) => handleEdgeClick(edge, e)}>
                          <line
                            x1={posA.x}
                            y1={posA.y}
                            x2={posB.x}
                            y2={posB.y}
                            stroke={color}
                            strokeWidth={isSelected ? 3 : isHighlighted ? 2 : 1.2}
                            strokeOpacity={isSelected ? 1 : isHighlighted ? 0.9 : 0.45}
                            strokeDasharray={
                              edge.relationship_type === "CONTRADICTS"
                                ? "4,3"
                                : edge.relationship_type === "RELATED_TO"
                                ? "2,2"
                                : undefined
                            }
                            markerEnd={`url(#arrow-${edge.relationship_type})`}
                          />
                          {/* Hover / click hit target buffer */}
                          <line
                            x1={posA.x}
                            y1={posA.y}
                            x2={posB.x}
                            y2={posB.y}
                            stroke="transparent"
                            strokeWidth={14}
                          />
                          {/* Mini edge label on hover or selection */}
                          {(isSelected || isHighlighted) && (
                            <text
                              x={midX}
                              y={midY - 4}
                              fill={color}
                              fontSize="8"
                              fontFamily="monospace"
                              textAnchor="middle"
                              className="font-bold pointer-events-none drop-shadow"
                            >
                              {edge.relationship_type}
                            </text>
                          )}
                        </g>
                      );
                    })}
                  </g>

                  {/* NODES */}
                  <g className="nodes">
                    {filteredNodes.map((node) => {
                      const pos = nodePositions[node.id];
                      if (!pos) return null;

                      const isSelected = selectedNode?.id === node.id;
                      const isConnected = connectedNodeIds ? connectedNodeIds.has(node.id) : true;
                      const c = ENTITY_COLORS[node.entity_type] || ENTITY_COLORS.INVESTIGATION;

                      const radius =
                        node.entity_type === "INVESTIGATION"
                          ? 18
                          : node.entity_type === "INCIDENT"
                          ? 15
                          : node.entity_type === "LOCATION"
                          ? 13
                          : node.entity_type === "SOURCE_PROVIDER"
                          ? 12
                          : 10;

                      return (
                        <g
                          key={node.id}
                          transform={`translate(${pos.x}, ${pos.y})`}
                          className="cursor-pointer"
                          onMouseDown={(e) => {
                            e.stopPropagation();
                            setDraggedNodeId(node.id);
                          }}
                          onClick={(e) => handleNodeClick(node, e)}
                          onMouseEnter={() => setHoveredNodeId(node.id)}
                          onMouseLeave={() => setHoveredNodeId(null)}
                        >
                          {/* Outer pulse circle for selection */}
                          {isSelected && (
                            <circle
                              r={radius + 6}
                              fill="none"
                              stroke={c.fill}
                              strokeWidth={2}
                              strokeDasharray="3,2"
                              className="animate-spin"
                            />
                          )}

                          {/* Node Main Circle */}
                          <circle
                            r={radius}
                            fill={c.fill}
                            fillOpacity={isConnected ? 0.9 : 0.25}
                            stroke="#1a1e24"
                            strokeWidth={2}
                          />

                          {/* Node label text */}
                          <text
                            y={radius + 12}
                            textAnchor="middle"
                            fill={isConnected ? "#f8fafc" : "#64748b"}
                            fontSize="9"
                            fontFamily="monospace"
                            className="pointer-events-none select-none font-medium drop-shadow"
                          >
                            {node.label.length > 22 ? `${node.label.slice(0, 20)}...` : node.label}
                          </text>

                          {/* Entity Type Tiny Subtitle */}
                          <text
                            y={radius + 21}
                            textAnchor="middle"
                            fill={c.fill}
                            fontSize="7"
                            fontFamily="monospace"
                            className="pointer-events-none select-none opacity-80"
                          >
                            {node.entity_type}
                          </text>
                        </g>
                      );
                    })}
                  </g>
                </g>
              </svg>
            </div>

            {/* SIDE INSPECTOR PANEL */}
            <div className="bg-editorial-card border border-editorial-border rounded-lg p-5 flex flex-col h-[580px] overflow-y-auto space-y-4">
              <div className="pb-3 border-b border-editorial-border flex items-center justify-between">
                <span className="text-xs font-mono font-bold uppercase tracking-wider text-signal-400">
                  {selectedNode
                    ? "NODE ATTRIBUTES INSPECTOR"
                    : selectedEdge
                    ? "TYPED RELATIONSHIP INSPECTOR"
                    : "GRAPH INSPECTOR"}
                </span>
                {(selectedNode || selectedEdge) && (
                  <button
                    onClick={() => {
                      setSelectedNode(null);
                      setSelectedEdge(null);
                    }}
                    className="text-ivory-500 hover:text-ivory-200 text-xs font-mono"
                  >
                    Clear
                  </button>
                )}
              </div>

              {/* NODE DETAILS */}
              {selectedNode && (
                <div className="space-y-4 text-xs font-mono">
                  <div className="space-y-1">
                    <span
                      className={`inline-block px-2 py-0.5 rounded text-[10px] font-bold border uppercase ${
                        ENTITY_COLORS[selectedNode.entity_type]?.bg
                      } ${ENTITY_COLORS[selectedNode.entity_type]?.border} ${
                        ENTITY_COLORS[selectedNode.entity_type]?.text
                      }`}
                    >
                      {selectedNode.entity_type.replace(/_/g, " ")}
                    </span>
                    <h3 className="font-serif text-base font-bold text-ivory-50 leading-snug">
                      {selectedNode.label}
                    </h3>
                    <span className="text-ivory-500 text-[10px] block select-all">
                      ID: {selectedNode.id}
                    </span>
                  </div>

                  {/* Properties table */}
                  <div className="bg-editorial-surface/80 border border-editorial-border rounded p-3 space-y-2.5">
                    <span className="text-[10px] font-mono uppercase text-ivory-400 block border-b border-editorial-border/60 pb-1">
                      EXTRACTED PROPERTIES & ATTRIBUTES
                    </span>

                    {/* Claims specifics */}
                    {Boolean(selectedNode.properties.statement) && (
                      <div className="space-y-1">
                        <span className="text-[10px] text-ivory-500 block">STATEMENT</span>
                        <p className="font-serif text-xs text-ivory-200 leading-relaxed bg-editorial-bg/70 p-2 rounded">
                          {String(selectedNode.properties.statement)}
                        </p>
                      </div>
                    )}

                    {Boolean(selectedNode.properties.verbatim_quote) && (
                      <div className="space-y-1">
                        <span className="text-[10px] text-ivory-500 block">VERBATIM QUOTE</span>
                        <blockquote className="italic text-xs text-amber-200/90 bg-amber-950/20 p-2 rounded border-l-2 border-amber-600">
                          &ldquo;{String(selectedNode.properties.verbatim_quote)}&rdquo;
                        </blockquote>
                      </div>
                    )}

                    {/* Status & Confidence */}
                    <div className="grid grid-cols-2 gap-2 text-[11px]">
                      {Boolean(selectedNode.properties.epistemic_status) && (
                        <div>
                          <span className="text-[10px] text-ivory-500 block">STATUS</span>
                          <span className="text-signal-400 font-bold">
                            {String(selectedNode.properties.epistemic_status)}
                          </span>
                        </div>
                      )}
                      {Boolean(selectedNode.properties.confidence) && (
                        <div>
                          <span className="text-[10px] text-ivory-500 block">CONFIDENCE</span>
                          <span className="text-emerald-400 font-bold">
                            {String(selectedNode.properties.confidence)}
                          </span>
                        </div>
                      )}
                    </div>

                    {/* Evidence Document specifics */}
                    {Boolean(selectedNode.properties.evidence_id) && (
                      <div className="space-y-1">
                        <span className="text-[10px] text-ivory-500 block">EVIDENCE ID</span>
                        <span className="text-ivory-300 select-all block text-[10px] font-mono">
                          {String(selectedNode.properties.evidence_id)}
                        </span>
                      </div>
                    )}

                    {Boolean(selectedNode.properties.sha256_hash) && (
                      <div className="space-y-1">
                        <span className="text-[10px] text-ivory-500 block">CRYPTOGRAPHIC SHA-256</span>
                        <span className="text-ivory-300 select-all block text-[10px] truncate" title={String(selectedNode.properties.sha256_hash)}>
                          {String(selectedNode.properties.sha256_hash)}
                        </span>
                      </div>
                    )}

                    {Boolean(selectedNode.properties.source_url) && (
                      <div className="space-y-1">
                        <span className="text-[10px] text-ivory-500 block">ORIGIN URL</span>
                        <a
                          href={String(selectedNode.properties.source_url)}
                          target="_blank"
                          rel="noreferrer"
                          className="text-signal-400 hover:underline flex items-center space-x-1 text-[11px] truncate"
                        >
                          <span className="truncate">{String(selectedNode.properties.source_url)}</span>
                          <ExternalLink className="w-3 h-3 flex-shrink-0" />
                        </a>
                      </div>
                    )}

                    {/* Timestamps */}
                    <div className="grid grid-cols-2 gap-2 text-[10px] pt-1">
                      <div>
                        <span className="text-ivory-500 block">PHYSICAL TIME</span>
                        <span className="text-ivory-200">
                          {selectedNode.properties.event_timestamp_utc
                            ? String(selectedNode.properties.event_timestamp_utc)
                            : "UNKNOWN"}
                        </span>
                      </div>
                      <div>
                        <span className="text-ivory-500 block">RETRIEVAL TIME</span>
                        <span className="text-ivory-200">
                          {selectedNode.properties.retrieval_timestamp_utc
                            ? String(selectedNode.properties.retrieval_timestamp_utc)
                            : "N/A"}
                        </span>
                      </div>
                    </div>

                    {/* Public Authority specifics */}
                    {Boolean(selectedNode.properties.authority_name) && (
                      <div className="space-y-1">
                        <span className="text-[10px] text-yellow-500 block">CUSTODIAL ROLE</span>
                        <p className="text-ivory-300 text-xs">
                          Identified as official public custodian of missing records. Zero legal liability inferred.
                        </p>
                      </div>
                    )}
                  </div>

                  {/* Connected Edges */}
                  <div className="space-y-1.5">
                    <span className="text-[10px] font-mono uppercase text-ivory-500 block">
                      INCIDENT GRAPH CONNECTIONS
                    </span>
                    <div className="space-y-1">
                      {graphData.edges
                        .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
                        .map((edge) => {
                          const isSource = edge.source === selectedNode.id;
                          const otherNodeId = isSource ? edge.target : edge.source;
                          const otherNode = graphData.nodes.find((n) => n.id === otherNodeId);
                          return (
                            <div
                              key={edge.id}
                              onClick={() => setSelectedEdge(edge)}
                              className="p-2 bg-editorial-surface rounded border border-editorial-border/60 hover:border-signal-500 cursor-pointer flex items-center justify-between text-[11px]"
                            >
                              <div className="flex items-center space-x-1.5 truncate">
                                <span className="font-bold text-signal-400">
                                  {isSource ? "→" : "←"} {edge.relationship_type}
                                </span>
                                <span className="text-ivory-300 truncate">
                                  {otherNode?.label || otherNodeId}
                                </span>
                              </div>
                              <ChevronRight className="w-3.5 h-3.5 text-ivory-500 flex-shrink-0" />
                            </div>
                          );
                        })}
                    </div>
                  </div>
                </div>
              )}

              {/* EDGE DETAILS */}
              {selectedEdge && (
                <div className="space-y-4 text-xs font-mono">
                  <div className="space-y-1">
                    <span
                      className="inline-block px-2 py-0.5 rounded text-[10px] font-bold border uppercase"
                      style={{
                        borderColor: RELATIONSHIP_COLORS[selectedEdge.relationship_type],
                        color: RELATIONSHIP_COLORS[selectedEdge.relationship_type],
                        backgroundColor: `${RELATIONSHIP_COLORS[selectedEdge.relationship_type]}15`,
                      }}
                    >
                      RELATIONSHIP: {selectedEdge.relationship_type}
                    </span>
                    <div className="text-sm font-semibold text-ivory-100 flex items-center space-x-2 pt-1">
                      <span className="truncate">{selectedEdge.source}</span>
                      <span>→</span>
                      <span className="truncate">{selectedEdge.target}</span>
                    </div>
                    <span className="text-ivory-500 text-[10px] block select-all">
                      ID: {selectedEdge.id}
                    </span>
                  </div>

                  <div className="bg-editorial-surface/80 border border-editorial-border rounded p-3 space-y-2.5">
                    <span className="text-[10px] font-mono uppercase text-ivory-400 block border-b border-editorial-border/60 pb-1">
                      PROVENANCE & VALIDATION
                    </span>

                    {selectedEdge.source_provenance && (
                      <div>
                        <span className="text-[10px] text-ivory-500 block">SOURCE PROVENANCE</span>
                        <p className="text-ivory-200 text-xs bg-editorial-bg/70 p-2 rounded">
                          {selectedEdge.source_provenance}
                        </p>
                      </div>
                    )}

                    <div className="grid grid-cols-2 gap-2 text-[11px]">
                      <div>
                        <span className="text-[10px] text-ivory-500 block">CONFIDENCE</span>
                        <span className="text-emerald-400 font-bold">
                          {selectedEdge.confidence || "STANDARD"}
                        </span>
                      </div>
                      <div>
                        <span className="text-[10px] text-ivory-500 block">VERIFICATION</span>
                        <span className="text-signal-400 font-bold">
                          {selectedEdge.verification_status || "ANALYZED"}
                        </span>
                      </div>
                    </div>

                    {selectedEdge.supporting_evidence_ids.length > 0 && (
                      <div className="space-y-1">
                        <span className="text-[10px] text-ivory-500 block">
                          SUPPORTING EVIDENCE ({selectedEdge.supporting_evidence_ids.length})
                        </span>
                        <div className="space-y-1">
                          {selectedEdge.supporting_evidence_ids.map((evId, idx) => (
                            <span
                              key={idx}
                              className="text-ivory-300 bg-editorial-card p-1.5 rounded block text-[10px] select-all font-mono border border-editorial-border"
                            >
                              {evId}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* DEFAULT PLACEHOLDER */}
              {!selectedNode && !selectedEdge && (
                <div className="flex-1 flex flex-col items-center justify-center text-center p-6 space-y-3 text-ivory-500">
                  <Network className="w-10 h-10 stroke-[1.2] opacity-40" />
                  <p className="text-xs font-mono">
                    Select any entity node or connecting edge on the canvas to inspect its cryptographic
                    provenance, timestamps, and relational attributes.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 4. TEMPORAL INTELLIGENCE TAB */}
      {activeTab === "temporal" && timelineData && (
        <div className="space-y-6">
          {/* Temporal Metrics Summary */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
            <div className="bg-editorial-card border border-editorial-border p-4 rounded-lg space-y-1">
              <span className="text-[10px] uppercase text-ivory-500">TOTAL EVENTS</span>
              <span className="text-xl font-bold text-ivory-100 block">
                {timelineData.total_events}
              </span>
            </div>

            <div className="bg-editorial-card border border-emerald-900/60 p-4 rounded-lg space-y-1">
              <span className="text-[10px] uppercase text-emerald-400">EXACT TIMESTAMPS</span>
              <span className="text-xl font-bold text-emerald-400 block">
                {timelineData.exact_timestamp_count}
              </span>
            </div>

            <div className="bg-editorial-card border border-amber-900/60 p-4 rounded-lg space-y-1">
              <span className="text-[10px] uppercase text-amber-400">RANGE SPANS</span>
              <span className="text-xl font-bold text-amber-400 block">
                {timelineData.range_timestamp_count}
              </span>
            </div>

            <div className="bg-editorial-card border border-slate-700/60 p-4 rounded-lg space-y-1">
              <span className="text-[10px] uppercase text-ivory-400">CRAWLER RETRIEVAL</span>
              <span className="text-xl font-bold text-ivory-400 block">
                {timelineData.unknown_timestamp_count}
              </span>
            </div>
          </div>

          {/* Date Conflict Alert (If present) */}
          {timelineData.date_conflicts.length > 0 && (
            <div className="bg-red-950/40 border border-red-900/70 rounded-lg p-4 space-y-3">
              <div className="flex items-center space-x-2 text-red-400 font-mono text-xs">
                <AlertTriangle className="w-4 h-4 text-red-400 flex-shrink-0" />
                <span className="font-bold tracking-wider uppercase">
                  DETECTED TEMPORAL CONFLICTS ({timelineData.date_conflicts.length})
                </span>
              </div>
              <div className="space-y-2">
                {timelineData.date_conflicts.map((conf, ci) => (
                  <div
                    key={ci}
                    className="bg-red-950/60 border border-red-900/50 p-3 rounded text-xs font-mono text-ivory-200 space-y-1"
                  >
                    <p>{conf.conflict_description}</p>
                    <span className="text-[10px] text-red-300 block">
                      Sources: {conf.sources.join(", ")}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Temporal Events Chronological Stream */}
          <div className="bg-editorial-card border border-editorial-border rounded-lg p-6 space-y-6">
            <div className="flex items-center justify-between pb-4 border-b border-editorial-border">
              <div className="flex items-center space-x-2 text-xs font-mono text-signal-400">
                <Clock className="w-4 h-4" />
                <span className="font-bold uppercase tracking-wider">
                  CHRONOLOGICAL RECONSTRUCTION (ZERO DATE FABRICATION)
                </span>
              </div>
              <span className="text-[11px] font-mono text-ivory-500">
                EARLIEST: {timelineData.earliest_event_utc ? new Date(timelineData.earliest_event_utc).toUTCString() : "N/A"}
              </span>
            </div>

            <div className="space-y-4">
              {timelineData.events.map((evt, idx) => {
                const isExact = evt.precision === "EXACT";
                const isRange = evt.precision === "RANGE";
                const isUnknown = evt.precision === "UNKNOWN";

                return (
                  <div
                    key={evt.event_id || idx}
                    className="bg-editorial-surface/70 border border-editorial-border rounded-lg p-4 space-y-3 relative"
                  >
                    {/* Header */}
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-signal-400">{evt.event_type}</span>
                        {/* Precision Pill */}
                        <span
                          className={`text-[10px] px-2 py-0.5 rounded font-mono font-bold uppercase border ${
                            isExact
                              ? "bg-emerald-950/80 border-emerald-600/70 text-emerald-300"
                              : isRange
                              ? "bg-amber-950/80 border-amber-600/70 text-amber-300"
                              : "bg-slate-900/80 border-slate-700 text-ivory-400"
                          }`}
                        >
                          PRECISION: {evt.precision}
                        </span>

                        <span className="bg-editorial-card border border-editorial-border text-ivory-400 text-[10px] px-2 py-0.5 rounded uppercase">
                          {evt.temporal_relation}
                        </span>
                      </div>

                      <span className="text-[11px] text-ivory-400 font-mono">
                        PROVIDER: <span className="text-signal-400 font-semibold">{evt.source_provider}</span>
                      </span>
                    </div>

                    {/* Timestamps Comparison */}
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px] font-mono bg-editorial-bg/60 p-2.5 rounded border border-editorial-border/60">
                      <div>
                        <span className="text-ivory-500 block text-[10px]">RECORDED DATE STR</span>
                        <span className="text-ivory-200 font-bold block">{evt.date_str}</span>
                      </div>
                      <div>
                        <span className="text-ivory-500 block text-[10px]">EVENT OCCURRENCE (PHYSICAL)</span>
                        <span className="block">
                          {evt.event_timestamp_utc ? (
                            <span className="text-emerald-400">{evt.event_timestamp_utc}</span>
                          ) : (
                            <span className="text-ivory-500 italic">UNKNOWN / UNSTATED</span>
                          )}
                        </span>
                      </div>
                      <div>
                        <span className="text-ivory-500 block text-[10px]">CRAWLER RETRIEVAL (INGEST)</span>
                        <span className="text-ivory-300 block">{evt.retrieval_timestamp_utc || "N/A"}</span>
                      </div>
                    </div>

                    {/* Description */}
                    <p className="font-serif text-xs text-ivory-200 leading-relaxed bg-editorial-card/60 p-3 rounded border border-editorial-border/60">
                      {evt.description}
                    </p>

                    {/* Supporting Link / Evidence */}
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] font-mono text-ivory-500 pt-1">
                      <span className="select-all">Evidence: {evt.evidence_id}</span>
                      {evt.source_url && (
                        <a
                          href={evt.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-signal-400 hover:underline flex items-center space-x-1"
                        >
                          <span>Origin Source</span>
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* 5. CLUSTERS & GAPS TAB */}
      {activeTab === "clusters" && (
        <div className="space-y-6">
          <div className="bg-editorial-card border border-editorial-border rounded-lg p-6 space-y-4">
            <div className="flex items-center space-x-2 text-xs font-mono text-signal-400 pb-2 border-b border-editorial-border">
              <Layers className="w-4 h-4" />
              <span className="font-bold uppercase tracking-wider">
                CONNECTED EVIDENCE TOPOLOGY CLUSTERS ({graphData.analysis.clusters.length})
              </span>
            </div>

            <p className="text-xs font-mono text-ivory-400 leading-relaxed">
              Disjoint connected components identify independent evidentiary islands. Dense clusters
              represent cross-corroborated spatial and temporal reports, whereas isolated islands
              indicate unlinked data sources or unused discovery pipelines.
            </p>

            <div className="space-y-3 pt-2">
              {graphData.analysis.clusters.map((cluster, ci) => (
                <div
                  key={ci}
                  className="bg-editorial-surface/70 border border-editorial-border rounded-lg p-4 space-y-2"
                >
                  <div className="flex items-center justify-between text-xs font-mono">
                    <span className="font-bold text-indigo-400">
                      CLUSTER #{ci + 1} ({cluster.length} NODES)
                    </span>
                    <span className="text-[10px] text-ivory-500">
                      {ci === 0 ? "PRIMARY INVESTIGATION COMPONENT" : "DISJOINT SUBSYSTEM"}
                    </span>
                  </div>

                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {cluster.map((nodeId) => {
                      const node = graphData.nodes.find((n) => n.id === nodeId);
                      const c = node
                        ? ENTITY_COLORS[node.entity_type]
                        : { bg: "bg-slate-900", text: "text-ivory-300", border: "border-slate-700" };
                      return (
                        <span
                          key={nodeId}
                          onClick={() => {
                            if (node) {
                              setSelectedNode(node);
                              setActiveTab("graph");
                            }
                          }}
                          className={`text-[10px] font-mono px-2 py-0.5 rounded border cursor-pointer hover:border-signal-500 transition-colors ${c.bg} ${c.text} ${c.border}`}
                          title={nodeId}
                        >
                          {node?.label || nodeId}
                        </span>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
