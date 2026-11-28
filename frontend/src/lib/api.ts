/**
 * CIVIC BLACK BOX — TYPED API CLIENT & SSE STREAM MANAGER
 * Connects frontend to the real FastAPI backend.
 */

import {
  HealthData,
  InvestigationStartRequest,
  InvestigationResponse,
  InvestigationProgressEvent,
  InvestigationGraphResponse,
  TemporalAnalysisResponse,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

/**
 * Validates backend asynchronous connectivity to MongoDB, Qdrant, and Gemini.
 */
export async function checkBackendHealth(): Promise<HealthData | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/health`, {
      cache: "no-store",
    });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}: ${res.statusText}`);
    }
    return (await res.json()) as HealthData;
  } catch (error) {
    console.warn("Backend health check failed:", error);
    return null;
  }
}

/**
 * Initiates an autonomous investigation via POST /api/v1/investigations/start
 */
export async function startInvestigation(
  req: InvestigationStartRequest,
  signal?: AbortSignal
): Promise<InvestigationResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/investigations/start`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(req),
    signal,
  });

  if (!res.ok) {
    let errorDetail = `HTTP ${res.status}: ${res.statusText}`;
    try {
      const errJson = await res.json();
      if (errJson.detail) {
        errorDetail = typeof errJson.detail === "string"
          ? errJson.detail
          : JSON.stringify(errJson.detail);
      }
    } catch {
      // ignore
    }
    throw new Error(errorDetail);
  }

  return (await res.json()) as InvestigationResponse;
}

/**
 * Retrieves full investigation report & state via GET /api/v1/investigations/{id}
 */
export async function getInvestigation(
  investigationId: string,
  signal?: AbortSignal
): Promise<InvestigationResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/investigations/${encodeURIComponent(investigationId)}`,
    {
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal,
    }
  );

  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: Failed to load investigation ${investigationId}`);
  }

  return (await res.json()) as InvestigationResponse;
}

/**
 * Lists past investigations via GET /api/v1/investigations
 */
export async function listInvestigations(
  limit: number = 20,
  signal?: AbortSignal
): Promise<InvestigationResponse[]> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/investigations?limit=${limit}`,
    {
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal,
    }
  );

  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: Failed to retrieve investigation history`);
  }

  return (await res.json()) as InvestigationResponse[];
}

/**
 * Retrieves the Knowledge Graph for an investigation via GET /api/v1/investigations/{id}/graph
 */
export async function getInvestigationGraph(
  investigationId: string,
  signal?: AbortSignal
): Promise<InvestigationGraphResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/investigations/${encodeURIComponent(investigationId)}/graph`,
    {
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal,
    }
  );

  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: Failed to load knowledge graph for ${investigationId}`);
  }

  return (await res.json()) as InvestigationGraphResponse;
}

/**
 * Retrieves the Temporal Intelligence timeline for an investigation via GET /api/v1/investigations/{id}/timeline
 */
export async function getInvestigationTimeline(
  investigationId: string,
  signal?: AbortSignal
): Promise<TemporalAnalysisResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/investigations/${encodeURIComponent(investigationId)}/timeline`,
    {
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal,
    }
  );

  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: Failed to load temporal timeline for ${investigationId}`);
  }

  return (await res.json()) as TemporalAnalysisResponse;
}

/**
 * Manages Server-Sent Events (SSE) streaming for real-time investigation execution updates.
 * Includes automatic reconnection and graceful fallback status polling if streaming terminates.
 */
export function subscribeInvestigationStream(
  investigationId: string,
  callbacks: {
    onEvent: (event: InvestigationProgressEvent) => void;
    onError?: (error: Error) => void;
    onComplete?: () => void;
  }
): () => void {
  let isClosed = false;
  let eventSource: EventSource | null = null;
  let pollingInterval: NodeJS.Timeout | null = null;
  let retryCount = 0;
  const maxRetries = 3;

  const stopPolling = () => {
    if (pollingInterval) {
      clearInterval(pollingInterval);
      pollingInterval = null;
    }
  };

  const startFallbackPolling = () => {
    if (isClosed || pollingInterval) return;
    console.info(`[SSE] Activating fallback status polling for ${investigationId}`);
    pollingInterval = setInterval(async () => {
      try {
        const inv = await getInvestigation(investigationId);
        callbacks.onEvent({
          investigation_id: inv.investigation_id,
          status: inv.status,
          message: `Status poll: ${inv.status} (${inv.steps.length} steps executed)`,
          step: inv.steps.length > 0 ? inv.steps[inv.steps.length - 1] : undefined,
          timestamp_utc: new Date().toISOString(),
        });

        if (inv.status === "COMPLETED" || inv.status === "FAILED") {
          stopPolling();
          callbacks.onComplete?.();
        }
      } catch (pollErr) {
        console.warn("[Polling] Fallback check error:", pollErr);
      }
    }, 2500);
  };

  const connectSSE = () => {
    if (isClosed) return;

    try {
      const streamUrl = `${API_BASE_URL}/api/v1/investigations/${encodeURIComponent(investigationId)}/stream`;
      eventSource = new EventSource(streamUrl);

      eventSource.onmessage = (event) => {
        try {
          if (!event.data || event.data.startsWith(":")) {
            return; // keep-alive ping
          }
          const parsed = JSON.parse(event.data) as InvestigationProgressEvent;
          callbacks.onEvent(parsed);

          if (parsed.status === "COMPLETED" || parsed.status === "FAILED") {
            cleanup();
            callbacks.onComplete?.();
          }
        } catch (parseErr) {
          console.warn("[SSE] Error parsing event message:", parseErr);
        }
      };

      eventSource.onerror = (errEvent) => {
        if (isClosed) return;
        console.warn(`[SSE] Connection error on stream for ${investigationId}:`, errEvent);
        if (eventSource) {
          eventSource.close();
          eventSource = null;
        }

        if (retryCount < maxRetries) {
          retryCount++;
          const delay = Math.min(1000 * Math.pow(2, retryCount), 5000);
          console.info(`[SSE] Reconnecting in ${delay}ms (attempt ${retryCount}/${maxRetries})...`);
          setTimeout(connectSSE, delay);
        } else {
          callbacks.onError?.(new Error("SSE connection dropped. Switching to fallback polling."));
          startFallbackPolling();
        }
      };
    } catch (e) {
      console.error("[SSE] Failed to construct EventSource:", e);
      startFallbackPolling();
    }
  };

  connectSSE();

  const cleanup = () => {
    isClosed = true;
    if (eventSource) {
      eventSource.close();
      eventSource = null;
    }
    stopPolling();
  };

  return cleanup;
}
