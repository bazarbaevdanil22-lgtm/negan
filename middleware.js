const backend = "https://kontur-negan.onrender.com";
const readMethods = new Set(["GET", "HEAD"]);
const forwardedHeaders = ["accept", "content-type", "cookie"];

export const config = {matcher: ["/", "/api/:path*"]};

async function shell(request, target) {
  let signedIn = false;
  const cookie = request.headers.get("cookie");
  if (cookie?.split(";").some(part => part.trim().startsWith("support_session="))) {
    const session = await fetch(backend + "/api/auth/session", {headers: {cookie}, cache: "no-store"});
    if (!session.ok) return new Response("Render unavailable", {status: 503});
    signedIn = Boolean((await session.json()).login);
  }
  const path = signedIn ? "/_shell/workspace.html" : "/_shell/sign-in.html";
  const page = await fetch(target.origin + path, {method: request.method});
  return new Response(page.body, {
    status: page.status,
    headers: {"content-type": "text/html; charset=UTF-8", "cache-control": "no-store"},
  });
}

export default async function middleware(request) {
  const target = new URL(request.url);
  if (target.pathname === "/") {
    if (!readMethods.has(request.method)) return new Response(null, {status: 405, headers: {allow: "GET, HEAD"}});
    try {
      return await shell(request, target);
    } catch {
      return new Response("Render unavailable", {status: 503});
    }
  }
  if (target.pathname.startsWith("/api/webhook/")) {
    return new Response(null, {status: 404});
  }

  const hasBody = !readMethods.has(request.method);
  if (hasBody && request.headers.get("origin") !== target.origin) {
    return Response.json({detail: "Недопустимый источник запроса."}, {status: 403});
  }

  const headers = new Headers();
  for (const name of forwardedHeaders) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  if (hasBody) headers.set("origin", backend);

  let response;
  try {
    response = await fetch(backend + target.pathname + target.search, {
      method: request.method,
      headers,
      body: hasBody ? await request.arrayBuffer() : undefined,
      redirect: "manual",
      cache: "no-store",
    });
  } catch {
    return Response.json({detail: "Сервер Render пока не ответил. Попробуйте ещё раз."}, {status: 502});
  }

  const result = new Headers(response.headers);
  result.delete("content-encoding");
  result.delete("content-length");
  result.set("cache-control", "no-store");
  return new Response(response.body, {status: response.status, headers: result});
}
