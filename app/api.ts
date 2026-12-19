export const domain = process.env.NEXT_PUBLIC_COGNITO_DOMAIN;
export const client = process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID;
export const tokenKey = "batchpilot.identity";
export const workspaceKey = "batchpilot.workspace";
export const usesCognito = Boolean(domain && client);
export const usesHostedLogin = process.env.NEXT_PUBLIC_BATCHPILOT_AUTH_MODE === "owner";
export const usesSignIn = usesHostedLogin || usesCognito;
const api = (process.env.NEXT_PUBLIC_BATCHPILOT_API ?? "http://localhost:8000").replace(/\/$/, "");

export function identityToken(): string | null {
  const raw = sessionStorage.getItem(tokenKey);
  if (!raw) return null;
  try {
    const saved = JSON.parse(raw);
    return saved.expires > Date.now() ? saved.token : null;
  } catch {
    return null;
  }
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

export async function request<T>(path: string, body?: object): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (usesCognito) {
    const token = identityToken();
    if (!token) {
      window.location.reload();
      throw new ApiError("Your sign-in expired.", 401);
    }
    headers.Authorization = "Bearer " + token;
    const selected = sessionStorage.getItem(workspaceKey);
    if (selected) headers["X-BatchPilot-Workspace"] = selected;
  }
  const response = await fetch(api + path, {
    headers, cache: "no-store",
    ...(body === undefined ? {} : { method: "POST", body: JSON.stringify(body) }),
  });
  if (!response.ok) {
    if (usesSignIn && response.status === 401) {
      sessionStorage.removeItem(tokenKey);
      window.location.reload();
    }
    const failure = await response.json().catch(() => ({}));
    throw new ApiError(typeof failure.detail === "string" ? failure.detail :
      Array.isArray(failure.detail) ? failure.detail.map((issue: { msg: string }) => issue.msg).join(" ") :
      "BatchPilot could not complete this request.", response.status);
  }
  return response.json();
}
