import { NextRequest } from "next/server";
import { backendHeaders, backendUrl } from "@/lib/server-backend";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  if (path[0] !== "api" || path.some(part => !/^[\w.-]+$/.test(part) || part === "." || part === "..")) return Response.json({ detail: "Invalid API path." }, { status: 404 });
  if (Number(request.headers.get("content-length") || 0) > 11 * 1024 * 1024) return Response.json({ detail: "Upload too large." }, { status: 413 });
  try {
    const body = ["GET", "HEAD"].includes(request.method) ? undefined : await request.arrayBuffer();
    if (body && body.byteLength > 11 * 1024 * 1024) return Response.json({ detail: "Upload too large." }, { status: 413 });
    const upstream = await fetch(`${backendUrl()}/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`, {
      method: request.method, headers: backendHeaders(request), body,
      redirect: "manual", cache: "no-store", signal: AbortSignal.timeout(45000),
    });
    const headers = new Headers({ "Cache-Control": "no-store, max-age=0", "X-Content-Type-Options": "nosniff" });
    for (const name of ["content-type", "content-disposition", "location", "retry-after"]) {
      const value = upstream.headers.get(name);
      if (value) headers.set(name, value);
    }
    for (const cookie of upstream.headers.getSetCookie()) headers.append("set-cookie", cookie);
    return new Response(upstream.body, { status: upstream.status, headers });
  } catch {
    return Response.json({ detail: "Chưa kết nối được backend trên máy chủ local. Kiểm tra máy và đường hầm kết nối." }, { status: 503, headers: { "Cache-Control": "no-store" } });
  }
}
export const GET = proxy;
export const HEAD = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
export const OPTIONS = proxy;
