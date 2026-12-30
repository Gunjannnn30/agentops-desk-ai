import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

function getBackendBaseUrl(): string {
  return (process.env.BACKEND_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
}

async function handleProxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  const { path } = await context.params;
  const joinedPath = (path || []).join("/");

  // Restrict proxy to approved backend API paths only
  if (!joinedPath.startsWith("api/v1/") && joinedPath !== "health" && joinedPath !== "ready") {
    return NextResponse.json({ detail: "Disallowed proxy path." }, { status: 403 });
  }

  const targetUrl = new URL(`${getBackendBaseUrl()}/${joinedPath}`);
  request.nextUrl.searchParams.forEach((value, key) => {
    targetUrl.searchParams.append(key, value);
  });

  const forwardHeaders = new Headers();
  const allowedHeaderNames = ["content-type", "cookie", "x-csrf-token", "x-request-id", "accept"];
  for (const name of allowedHeaderNames) {
    const val = request.headers.get(name);
    if (val) forwardHeaders.set(name, val);
  }

  const method = request.method.toUpperCase();
  const hasBody = !["GET", "HEAD", "OPTIONS"].includes(method);
  const body = hasBody ? await request.arrayBuffer() : undefined;

  let backendResp: Response;
  try {
    backendResp = await fetch(targetUrl.toString(), {
      method,
      headers: forwardHeaders,
      body,
      cache: "no-store",
      redirect: "manual",
    });
  } catch {
    return NextResponse.json(
      { detail: "Backend API is unreachable. Ensure the FastAPI service is running." },
      { status: 502 }
    );
  }

  const respHeaders = new Headers();
  const contentType = backendResp.headers.get("content-type");
  if (contentType) respHeaders.set("content-type", contentType);
  const traceId = backendResp.headers.get("x-trace-id");
  if (traceId) respHeaders.set("x-trace-id", traceId);

  // Forward all Set-Cookie headers cleanly so HttpOnly session & CSRF cookies stay same-origin
  const getSetCookie = (backendResp.headers as unknown as { getSetCookie?: () => string[] }).getSetCookie;
  if (typeof getSetCookie === "function") {
    for (const cookie of getSetCookie.call(backendResp.headers)) {
      respHeaders.append("set-cookie", cookie);
    }
  } else {
    const singleCookie = backendResp.headers.get("set-cookie");
    if (singleCookie) respHeaders.append("set-cookie", singleCookie);
  }

  const responseData = await backendResp.arrayBuffer();
  return new NextResponse(responseData, {
    status: backendResp.status,
    headers: respHeaders,
  });
}

export async function GET(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return handleProxy(req, ctx);
}
export async function POST(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return handleProxy(req, ctx);
}
export async function PATCH(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return handleProxy(req, ctx);
}
export async function PUT(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return handleProxy(req, ctx);
}
export async function DELETE(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return handleProxy(req, ctx);
}
