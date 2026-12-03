import type { Metadata } from "next";
import {LanguageProvider} from "@/components/language-provider";
import Script from "next/script";
import { PressFeedback, RouteMotion } from "@/components/page-motion";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";
import "./farmer.css";
import "./packer.css";
import "./quality.css";
import "./control.css";
import "./consumer.css";

export const metadata: Metadata = {
  appleWebApp: { capable:true, title:"FarmChain", statusBarStyle:"default" },
  icons:{apple:"/consumer/icon-192.png"},
  title: "FarmChain | Quản lý và truy xuất nông sản",
  description: "Dashboard theo vai trò cho chuỗi nông sản FarmChain.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi">
      <body>
        <LanguageProvider>{children}</LanguageProvider>
        <RouteMotion />
        <PressFeedback />
        {process.env.NODE_ENV === "development" && (
          <Script
            src="https://mcp.figma.com/mcp/html-to-design/capture.js"
            strategy="afterInteractive"
          />
        )}
      </body>
    </html>
  );
}
