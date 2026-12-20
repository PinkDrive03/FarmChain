import type { Metadata } from "next";
import { CustomerApp } from "@/components/trace/customer-app";
import {Suspense} from "react";
export const metadata:Metadata={title:"Hồ sơ sản phẩm | FarmChain",description:"Thông tin nguồn gốc công khai của sản phẩm."};
export default async function Page({params}:{params:Promise<{code:string}>}){const {code}=await params;return <Suspense><CustomerApp code={code}/></Suspense>;}
