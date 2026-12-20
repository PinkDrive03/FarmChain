import type { Role } from "./api";

export type TourText = {vi:string;en:string};
export const text = (vi:string,en:string):TourText=>({vi,en});
export type TourFocus = Record<string,string>;
export type TourStep = {id:string;title:TourText;caption:TourText;href:string;target:string;fallback:string;available:boolean;open?:boolean;advance?:boolean;missing?:TourText;scroll?:"start"|"center"};
const sel=(id:string)=>`[data-tour="${id}"]`;
const dashboard=(page:string,params:Record<string,string|undefined>={})=>{
  const query=new URLSearchParams(Object.entries(params).filter((entry):entry is [string,string]=>Boolean(entry[1])));
  return `/dashboard/${page}${query.size?`?${query}`:""}`;
};
function step(id:string,title:TourText,caption:TourText,href:string,target:string,options:Partial<TourStep>={}):TourStep {
  return {id,title,caption,href,target:sel(target),fallback:sel("workspace"),available:true,...options};
}
const nav=(id:string,title:TourText,caption:TourText,page:string)=>step(id,title,caption,dashboard(page),`nav-${page}`,{advance:true});
const mascot=(href:string,caption:TourText)=>step("mascot",text("Mầm Mơ","Mam Mo"),caption,href,"assistant-launcher");

export function tourSteps(role:Role):TourStep[] {
  if(role==="QA")return tourSteps("PACKER");
  if(role==="FARMER") {
    return [
      nav("home",text("Trang chủ","Home"),text("Theo dõi mùa vụ và công việc cần làm.","Track your seasons and upcoming work."),"tong-quan"),
      nav("areas",text("Vùng trồng","Growing areas"),text("Đăng ký vùng trồng và chọn vị trí trên bản đồ.","Register growing areas and mark their location on the map."),"vung-trong"),
      nav("seasons",text("Mùa vụ","Seasons"),text("Tạo mùa vụ, ghi nhật ký và theo dõi lịch canh tác.","Create seasons, record activities and follow your farming calendar."),"mua-vu"),
      nav("harvest",text("Thu hoạch","Harvest"),text("Quản lý lô thu hoạch và bàn giao cho đơn vị thu mua.","Manage harvested lots and hand them over to a packer."),"lo-nong-san"),
      mascot(dashboard("tong-quan"),text("Hỏi Mầm Mơ và xem nhắc việc, cảnh báo cần chú ý.","Ask Mam Mo for help and check reminders and alerts.")),
    ];
  }
  if(role==="PACKER") {
    return [
      nav("home",text("Tổng quan","Overview"),text("Theo dõi tình trạng lô hàng và công việc cần xử lý.","Track lot status and work needing attention."),"tong-quan"),
      nav("receiving",text("Tiếp nhận","Receiving"),text("Tiếp nhận nông sản và xác nhận khối lượng thực tế.","Receive produce and confirm its actual weight."),"tiep-nhan-dong-goi"),
      step("input-inspection",text("Kiểm định đầu vào","Incoming inspection"),text("Kiểm tra chất lượng trước khi đóng gói.","Check quality before packaging."),dashboard("kiem-duyet",{stage:"input"}),"facility-input"),
      nav("packaging",text("Đóng gói","Packaging"),text("Xử lý nông sản và tạo lô thành phẩm.","Process produce and create finished lots."),"dong-goi"),
      step("finished-inspection",text("Kiểm định thành phẩm","Finished-product inspection"),text("Xác nhận chất lượng trước khi phát hành QR.","Confirm quality before issuing a QR code."),dashboard("kiem-duyet",{stage:"finished"}),"facility-finished"),
      step("quality-records",text("Hồ sơ chất lượng","Quality records"),text("Tra cứu kết quả và minh chứng kiểm định.","Review inspection results and supporting evidence."),dashboard("kiem-duyet",{stage:"records"}),"facility-records"),
      nav("finished",text("Quản lý lô thành phẩm","Finished lots"),text("Quản lý thành phẩm, phát hành QR và xuất hàng.","Manage finished lots, QR labels and dispatches."),"kho-thanh-pham"),
      step("public-trace",text("Truy xuất công khai","Public traceability"),text("Xem thông tin truy xuất hiển thị cho người tiêu dùng.","View the traceability information available to consumers."),dashboard("tong-quan"),"public-trace"),
    ];
  }
  if(role==="ADMIN") {
    return [
      nav("home",text("Tổng quan","Overview"),text("Theo dõi toàn chuỗi và các vấn đề cần xử lý.","Monitor the supply chain and issues needing attention."),"tong-quan"),
      nav("users",text("Người dùng & tổ chức","Users & organizations"),text("Quản lý tài khoản, phân quyền và các đơn vị tham gia.","Manage accounts, permissions and participating organizations."),"tai-khoan"),
      nav("areas",text("Vùng trồng","Growing areas"),text("Xem vùng trồng trên bản đồ và lọc theo tỉnh, cây trồng.","View growing areas on the map and filter by province or crop."),"vung-trong"),
      nav("chain",text("Giám sát chuỗi","Supply monitoring"),text("Theo dõi lô hàng, nguồn gốc và tình trạng chất lượng.","Track lots, their origins and quality status."),"giam-sat-chuoi"),
      nav("system",text("Quản trị hệ thống","System administration"),text("Quản lý danh mục, lịch sử thao tác và trạng thái dịch vụ.","Manage catalogs, activity logs and service status."),"cai-dat"),
      mascot(dashboard("tong-quan"),text("Hỏi Mầm Mơ và xem cảnh báo toàn hệ thống.","Ask Mam Mo for help and check system-wide alerts.")),
    ];
  }
  return [
    step("lookup",text("Quét QR hoặc nhập mã","Scan QR or enter a code"),text("Bấm Quét QR hoặc nhập mã trên tem để xem nguồn gốc sản phẩm.","Tap Scan QR or enter the label's code to trace a product."),"/trace","customer-trace-entry",{target:`${sel("customer-trace-entry")},${sel("customer-scan-entry")}`,fallback:"#customer-main"}),
    step("history",text("Lịch sử truy xuất","Trace history"),text("Xem lại các sản phẩm bạn đã tra cứu tại đây.","Reopen the products you have traced here."),"/trace?tab=history","customer-history",{fallback:"#customer-main"}),
  ];
}

export type TourSession={status:"active"|"closed";current:number;pending:number[];focus:TourFocus;queue?:number[];manual?:boolean;customerVersion?:2;farmerVersion?:2;packerVersion?:2|3;qaVersion?:2|3;adminVersion?:2};
export const tourVersion=(role:Role)=>role==="PACKER"||role==="QA"?3:2;
export const freshTour=():TourSession=>({status:"active",current:0,pending:[],focus:{}});
export function tourKey(accountId:string,role:Role){return `farmchain:onboarding:v1:${encodeURIComponent(accountId)}:${role}`;}
