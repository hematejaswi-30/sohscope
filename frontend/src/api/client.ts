import type {
  BuyerEvaluateRequest,
  CatalogResponse,
  EvaluateResponse,
  EvidenceExtractResponse,
  HealthResponse,
} from "../types/api";

async function parseError(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: string | Array<{ msg?: string }> };
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail.map((d) => d.msg ?? "Invalid request").join("; ");
    }
  } catch {
    // ignore JSON parse failure
  }
  return `Request failed (${res.status} ${res.statusText})`;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch("/health");
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<HealthResponse>;
}

export async function fetchCatalog(): Promise<CatalogResponse> {
  const res = await fetch("/api/v1/catalog");
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<CatalogResponse>;
}

export async function evaluateBuyer(payload: BuyerEvaluateRequest): Promise<EvaluateResponse> {
  const res = await fetch("/api/v1/evaluate/buyer", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<EvaluateResponse>;
}

export async function extractEvidence(
  file: File,
  localOnly: boolean
): Promise<EvidenceExtractResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("local_only", localOnly ? "true" : "false");
  const res = await fetch("/api/v1/evidence/extract", {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<EvidenceExtractResponse>;
}

export async function evaluatePro(formData: FormData): Promise<EvaluateResponse> {
  const res = await fetch("/api/v1/evaluate/pro", {
    method: "POST",
    body: formData,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<EvaluateResponse>;
}
