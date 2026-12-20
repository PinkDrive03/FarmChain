// Imported only by server route handlers. Never send this key to the browser.
export function backendHeaders(request: Request) {
  const headers = new Headers();
  for (const name of ["accept", "accept-language", "content-type", "cookie", "origin", "idempotency-key", "sec-fetch-site"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  if (process.env.FARMCHAIN_PROXY_SECRET) headers.set("x-farmchain-proxy-key", process.env.FARMCHAIN_PROXY_SECRET);
  return headers;
}

export function backendUrl() {
  const value = process.env.FARMCHAIN_BACKEND_URL || "http://127.0.0.1:8000";
  const url = new URL(value);
  if (process.env.VERCEL && url.protocol !== "https:") throw new Error("Hosted frontend requires an HTTPS backend tunnel.");
  return value.replace(/\/$/, "");
}
