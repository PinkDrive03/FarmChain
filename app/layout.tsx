import type { Metadata } from "next";
import {LanguageProvider} from "@/components/language-provider";
import { FARMCHAIN_DESCRIPTION, FARMCHAIN_TITLE } from "@/lib/brand";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";
import "./farmer.css";
import "./packer.css";
import "./quality.css";
import "./control.css";
import "./consumer.css";
import "./experience.css";
import "./design-system.css";
import "./journey-story.css";
import "./presentation.css";
import "./typography.css";
import "./workflow.css";
import "./mammo.css";
import "./mobile-app.css";
import "./onboarding.css";
import "./evidence.css";

export const metadata: Metadata = {
  appleWebApp: { capable:true, title:"FarmChain", statusBarStyle:"default" },
  icons:{apple:"/consumer/icon-192.png"},
  title: FARMCHAIN_TITLE,
  description: FARMCHAIN_DESCRIPTION,
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi" suppressHydrationWarning>
      <head><script id="workspace-appearance" dangerouslySetInnerHTML={{__html:`try{if(location.pathname==="/dang-nhap"||location.pathname.startsWith("/dashboard/")){const stored=JSON.parse(localStorage.getItem("farmchain-dashboard-preferences")||"{}");document.documentElement.dataset.mode=stored.appearance==="dark"?"dark":"light";}}catch{}`}}/></head>
      <body>
        <LanguageProvider>{children}</LanguageProvider>
      </body>
    </html>
  );
}
