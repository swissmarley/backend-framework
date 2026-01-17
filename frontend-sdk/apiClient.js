// apiClient.js
export class ApiError extends Error {
  constructor(message, status, details) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

export function createApiClient({
  baseUrl,
  getToken,              // async () => "token"
  strongAuthProvider,    // async () => ({ pfxBase64, pfxPassword })
  defaultTimeoutMs = 15000,
}) {
  async function request(path, {
    method = "GET",
    headers = {},
    body = null,
    auth = "none",        // "none" | "bearer" | "strong"
    timeoutMs,
  } = {}) {
    const finalHeaders = { "Accept": "application/json", ...headers };

    // ----------------------------
    // Auth handling (3 levels)
    // ----------------------------
    if (auth === "bearer" || auth === "strong") {
      if (!getToken) throw new ApiError("Bearer auth required but getToken() not configured", 0, null);
      const token = await getToken();
      if (!token) throw new ApiError("Bearer auth required but token is missing", 0, null);
      finalHeaders["Authorization"] = `Bearer ${token}`;
    }

    if (auth === "strong") {
      if (!strongAuthProvider) throw new ApiError("Strong auth required but strongAuthProvider not configured", 0, null);
      const strong = await strongAuthProvider();
      if (!strong?.pfxBase64 || !strong?.pfxPassword) {
        throw new ApiError("Strong auth required but certificate/password missing", 0, null);
      }
      finalHeaders["X-Client-Pfx"] = strong.pfxBase64;
      finalHeaders["X-Client-Pfx-Password"] = strong.pfxPassword;
    }

    // JSON body support
    let finalBody = body;
    if (body && typeof body === "object" && !(body instanceof FormData)) {
      finalHeaders["Content-Type"] = "application/json";
      finalBody = JSON.stringify(body);
    }

    // Request id for tracing
    finalHeaders["X-Request-Id"] = crypto?.randomUUID ? crypto.randomUUID() : String(Date.now());

    // Timeout
    const controller = new AbortController();
    const t = setTimeout(() => controller.abort(), timeoutMs ?? defaultTimeoutMs);

    let res;
    try {
      res = await fetch(`${baseUrl}${path}`, {
        method,
        headers: finalHeaders,
        body: finalBody,
        signal: controller.signal,
      });
    } catch (e) {
      clearTimeout(t);
      throw new ApiError("Network error or timeout", 0, { cause: String(e) });
    } finally {
      clearTimeout(t);
    }

    const text = await res.text();
    const contentType = res.headers.get("content-type") || "";
    const data = contentType.includes("application/json") && text ? JSON.parse(text) : text;

    if (!res.ok) {
      const msg =
        (data && data.detail && data.detail.error && data.detail.error.message) ||
        (data && data.detail && typeof data.detail === "string" && data.detail) ||
        (data && data.error && data.error.message) ||
        (typeof data === "string" ? data : "Request failed");

      throw new ApiError(msg, res.status, data);
    }

    return data;
  }

  return {
    request,
    get: (path, opts) => request(path, { ...opts, method: "GET" }),
    post: (path, body, opts) => request(path, { ...opts, method: "POST", body }),
    put: (path, body, opts) => request(path, { ...opts, method: "PUT", body }),
    patch: (path, body, opts) => request(path, { ...opts, method: "PATCH", body }),
    del: (path, opts) => request(path, { ...opts, method: "DELETE" }),
  };
}
