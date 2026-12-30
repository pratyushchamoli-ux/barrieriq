import type {
  ApiErrorEnvelope,
  CommodityDetail,
  CommodityList,
  FormatType,
  HealthResponse,
  ParseRequest,
  ParseResponse,
  PhysicalState,
  RecommendationRequest,
  RecommendationResponse,
  StructureDetail,
  StructureList,
} from "../types/api";

const RAW_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
export const API_BASE_URL = RAW_BASE.replace(/\/+$/, "");

export interface RequestOptions {
  signal?: AbortSignal;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Array<Record<string, unknown>> | null;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Array<Record<string, unknown>> | null = null,
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    let payload: ApiErrorEnvelope | null = null;
    try {
      payload = (await res.json()) as ApiErrorEnvelope;
    } catch {
      // ignore non-JSON body
    }
    const errBody = payload?.error;
    throw new ApiClientError(
      res.status,
      errBody?.code ?? `http_${res.status}`,
      errBody?.message ?? `Request failed (${res.status})`,
      errBody?.details ?? null,
    );
  }

  return (await res.json()) as T;
}

/** GET /api/v1/health (also handles 503 degraded payload gracefully if JSON is returned) */
export async function getHealth(options?: RequestOptions): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/health`, { signal: options?.signal });
  if (res.status === 200 || res.status === 503) {
    return (await res.json()) as HealthResponse;
  }
  throw new ApiClientError(res.status, `http_${res.status}`, `Health probe failed (${res.status})`);
}

export async function getCommodities(options?: RequestOptions): Promise<CommodityList> {
  return requestJson<CommodityList>("/api/v1/commodities", { signal: options?.signal });
}

export async function getCommodityDetail(
  key: string | number,
  options?: RequestOptions,
): Promise<CommodityDetail> {
  return requestJson<CommodityDetail>(
    `/api/v1/commodities/${encodeURIComponent(String(key))}`,
    { signal: options?.signal },
  );
}

export interface StructureFilterParams {
  format_type?: FormatType | "";
  physical_state?: PhysicalState | "";
}

export async function getStructures(
  filters?: StructureFilterParams,
  options?: RequestOptions,
): Promise<StructureList> {
  const params = new URLSearchParams();
  if (filters?.format_type) params.set("format_type", filters.format_type);
  if (filters?.physical_state) params.set("physical_state", filters.physical_state);
  const qs = params.toString();
  return requestJson<StructureList>(`/api/v1/packaging-structures${qs ? `?${qs}` : ""}`, {
    signal: options?.signal,
  });
}

export async function getStructureDetail(
  code: string,
  options?: RequestOptions,
): Promise<StructureDetail> {
  // FastAPI route uses `{code:path}` so slash-delimited codes like `BOPP/MetPET/LDPE` resolve cleanly
  const encodedSegments = code.split("/").map((seg) => encodeURIComponent(seg)).join("/");
  return requestJson<StructureDetail>(`/api/v1/packaging-structures/${encodedSegments}`, {
    signal: options?.signal,
  });
}

export async function parseDescription(
  body: ParseRequest,
  options?: RequestOptions,
): Promise<ParseResponse> {
  return requestJson<ParseResponse>("/api/v1/parse", {
    method: "POST",
    body: JSON.stringify(body),
    signal: options?.signal,
  });
}

export async function postRecommendations(
  body: RecommendationRequest,
  options?: RequestOptions,
): Promise<RecommendationResponse> {
  return requestJson<RecommendationResponse>("/api/v1/recommendations", {
    method: "POST",
    body: JSON.stringify(body),
    signal: options?.signal,
  });
}
