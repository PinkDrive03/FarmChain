"use client";
import {createContext,useCallback,useContext,useEffect,useMemo,useState,type ReactNode,type ComponentProps} from "react";
import {translateUi,type UiLocale} from "@/lib/i18n";
import {usePathname} from "next/navigation";
const LanguageContext=createContext<{locale:UiLocale;setLocale:(locale:UiLocale)=>void}>({locale:"vi",setLocale:()=>{}});
export function LanguageProvider({children,initialLocale="vi"}:{children:ReactNode;initialLocale?:UiLocale}){
 const [locale,update]=useState<UiLocale>(initialLocale);
 const pathname=usePathname();
 const setLocale=useCallback((next:UiLocale)=>{update(next);try{localStorage.setItem("farmchain-locale",next);const preferences=JSON.parse(localStorage.getItem("farmchain-dashboard-preferences")||"{}");localStorage.setItem("farmchain-dashboard-preferences",JSON.stringify({...preferences,locale:next}));}catch{}},[]);
 useEffect(()=>{try{const saved=localStorage.getItem("farmchain-locale")||JSON.parse(localStorage.getItem("farmchain-dashboard-preferences")||"{}").locale;if(saved==="vi"||saved==="en")update(saved);}catch{}},[]);
 useEffect(()=>{document.documentElement.lang=locale;
 const segment=pathname?.split("/")[2]||"";
 const titles:Record<string,string>={"tong-quan":"Tổng quan","vung-trong":"Vùng trồng","mua-vu":"Mùa vụ & canh tác","lo-nong-san":"Lô thu hoạch","ban-giao":"Bàn giao","canh-bao-ai":"Cảnh báo AI","tai-khoan":"Tài khoản & phân quyền","to-chuc":"Tổ chức & đối tác","giam-sat-chuoi":"Giám sát chuỗi cung ứng","chat-luong-thu-hoi":"Chất lượng & thu hồi","danh-muc":"Danh mục dữ liệu","cai-dat":"Cài đặt hệ thống","tiep-nhan-dong-goi":"Tiếp nhận & thu mua","kho-nguyen-lieu":"Kho nguyên liệu","dong-goi":"Phân loại & đóng gói","kiem-dinh-chat-luong":"Kiểm định chất lượng","kho-thanh-pham":"Kho thành phẩm","qr-xuat-kho":"QR & xuất kho","yeu-cau-kiem-dinh":"Yêu cầu kiểm định","kiem-duyet":"Kiểm định & đánh giá","truy-vet-nguon-goc":"Truy vết nguồn gốc","chung-nhan":"Chứng nhận","cach-ly-thu-hoi":"Cách ly & thu hồi","nhat-ky":"Lịch sử hoạt động","audit-log":"Audit Log","ai-monitoring":"AI Monitoring","blockchain-explorer":"Blockchain Explorer"};
 const title=pathname?.startsWith("/dashboard/")?titles[segment]||"Tổng quan":pathname?.startsWith("/trace/")?"Hồ sơ sản phẩm | FarmChain":pathname==="/trace"?"Truy xuất sản phẩm | FarmChain":pathname==="/dang-nhap"?"Đăng nhập | FarmChain":"FarmChain";
 document.title=translateUi(title,locale)+(title.includes("FarmChain")?"":" | FarmChain");
 },[locale,pathname]);
 const value=useMemo(()=>({locale,setLocale}),[locale,setLocale]);
 return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}
export const useLanguage=()=>useContext(LanguageContext);
export function useT(){const {locale}=useLanguage();return useMemo(()=>Object.assign(<T,>(value:T)=>translateUi(value,locale),{locale}),[locale]);}
export function UiText({text}:{text:string}){const t=useT();return t(text);}

export function UiNav({label,...props}:ComponentProps<"nav">&{label:string}){const t=useT();return <nav {...props} aria-label={t(label)}/>;}
