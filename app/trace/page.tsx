import type { Metadata } from "next";
import { CustomerApp } from "@/components/trace/customer-app";
export const metadata:Metadata={title:"Truy xuất sản phẩm | FarmChain",description:"Quét QR để xem nguồn gốc, kiểm định và hành trình sản phẩm."};
export default async function Page({searchParams}:{searchParams:Promise<{code?:string}>}){const {code}=await searchParams;return <CustomerApp code={typeof code==="string"&&code.trim()?code.trim():undefined}/>;}
