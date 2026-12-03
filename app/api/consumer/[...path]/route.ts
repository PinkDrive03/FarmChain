import { NextRequest } from "next/server";

// Same-origin gateway makes QR scans work on a phone; never expose server credentials.
const backend = (process.env.FARMCHAIN_BACKEND_URL || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
async function gateway(request: NextRequest, context: { params: Promise<{path:string[]}> }) {
 const {path}=await context.params;
 const target=path.join("/");
 const allowed=request.method==="GET"
  ? /^(auth\/me|customer\/feedback|public\/trace\/[A-Za-z0-9_-]{1,96}(?:\/(?:qr\.svg|files\/[A-Za-z0-9_-]{1,96}))?)$/.test(target)
  : /^(auth\/(?:login|logout)|public\/feedback\/status|public\/trace\/[A-Za-z0-9_-]{1,96}\/(?:feedback|assistant))$/.test(target);
 if(!allowed)return Response.json({detail:"Đường dẫn không được hỗ trợ."},{status:404});
 try{
  const body=request.method==="GET"?undefined:await request.text();
  if(body&&body.length>12000)return Response.json({detail:"Nội dung quá dài."},{status:413});
  const headers:Record<string,string>={"Content-Type":"application/json"};
  headers["Accept-Language"]=request.headers.get("accept-language")||"vi";
  if(request.headers.get("cookie"))headers.Cookie=request.headers.get("cookie")!;
  if(request.headers.get("origin"))headers.Origin=request.headers.get("origin")!;
  const r=await fetch(`${backend}/api/${target}`,{method:request.method,headers,body,cache:"no-store",redirect:"manual",signal:AbortSignal.timeout(30000)});
  const responseHeaders:Record<string,string>={"Content-Type":r.headers.get("content-type")||"application/json","Cache-Control":"no-store, max-age=0","X-Content-Type-Options":"nosniff"};
  if(r.headers.get("set-cookie"))responseHeaders["Set-Cookie"]=r.headers.get("set-cookie")!;
  if(r.status===307&&target.includes("/files/")&&r.headers.get("location")?.startsWith("https://"))responseHeaders.Location=r.headers.get("location")!;
  return new Response(r.body,{status:r.status,headers:responseHeaders});
 }catch{return Response.json({detail:"Chưa kết nối được máy chủ. Không thể xác nhận trạng thái sản phẩm hiện tại."},{status:503,headers:{"Cache-Control":"no-store"}});}
}
export const GET=gateway;
export const POST=gateway;
