const PAGE_NAME = "FarmChain · Interactive UI";
const roleOrder = ["FARMER", "PACKER", "QA", "ADMIN", "CUSTOMER"];

const rolePages = {
  FARMER: ["Tổng quan", "Lô & bàn giao", "Vùng trồng & canh tác", "Nhật ký hoạt động"],
  PACKER: ["Tổng quan", "Tiếp nhận & đóng gói", "Vùng trồng cung cấp", "Tất cả lô", "Nhật ký hoạt động"],
  QA: ["Tổng quan", "Kiểm duyệt QA", "Vùng trồng liên quan", "Hồ sơ QA", "Lịch sử đánh giá"],
  ADMIN: ["Tổng quan", "Lô toàn hệ thống", "Bản đồ vùng trồng", "Nhật ký hệ thống"],
  CUSTOMER: ["Tổng quan", "Sản phẩm đã truy xuất", "Vùng trồng sản phẩm"],
};

const roleNames = {
  FARMER: "Farmer",
  PACKER: "Packer",
  QA: "QA",
  ADMIN: "Admin",
  CUSTOMER: "Customer",
};

function parseScreenName(name) {
  const match = name.match(/^\d+\s*·\s*(FARMER|PACKER|QA|ADMIN|CUSTOMER)\s*·\s*(.+)$/);
  return match ? { role: match[1], label: match[2].trim() } : null;
}

function reactionTo(destinationId) {
  return [{
    trigger: { type: "ON_CLICK" },
    actions: [{
      type: "NODE",
      destinationId,
      navigation: "NAVIGATE",
      transition: {
        type: "DISSOLVE",
        easing: { type: "EASE_OUT" },
        duration: 0.2,
      },
      resetScrollPosition: true,
    }],
  }];
}

function descendants(root) {
  return "findAll" in root ? root.findAll(() => true) : [];
}

async function setNavigation(node, destination) {
  await node.setReactionsAsync(reactionTo(destination.id));
}

async function makeHotspot(frame, name, x, y, width, height, destination) {
  const hotspot = figma.createRectangle();
  hotspot.name = name;
  hotspot.resize(width, height);
  hotspot.x = x;
  hotspot.y = y;
  hotspot.fills = [{ type: "SOLID", color: { r: 0.03, g: 0.39, b: 0.25 }, opacity: 0.01 }];
  hotspot.strokes = [];
  frame.appendChild(hotspot);
  await setNavigation(hotspot, destination);
}

async function rewirePrototypePage(prototypePage) {
  const frames = prototypePage.findAll((node) => node.type === "FRAME" && parseScreenName(node.name))
    .map((frame) => ({ frame, parsed: parseScreenName(frame.name) }));
  const byRoleLabel = new Map(frames.map(({ frame, parsed }) => [`${parsed.role}|${parsed.label}`, frame]));
  let linked = 0;

  for (const { frame, parsed } of frames) {
    const all = descendants(frame);
    for (const label of rolePages[parsed.role]) {
      const destination = byRoleLabel.get(`${parsed.role}|${label}`);
      const nav = all.find((node) => node.name === `Icon-${label}`);
      if (nav && destination) {
        await setNavigation(nav, destination);
        linked += 1;
      }
    }

    const overview = byRoleLabel.get(`${parsed.role}|Tổng quan`);
    const logoHotspot = all.find((node) => node.name === "Prototype · Logo → Tổng quan");
    if (logoHotspot && overview) {
      await setNavigation(logoHotspot, overview);
      linked += 1;
    }
  }

  const hotspotTargets = [
    ["FARMER|Tổng quan", "Prototype · Tạo lô nông sản", "FARMER|Lô & bàn giao"],
    ["PACKER|Tổng quan", "Prototype · Mở tiếp nhận", "PACKER|Tiếp nhận & đóng gói"],
    ["QA|Tổng quan", "Prototype · Mở kiểm duyệt", "QA|Kiểm duyệt QA"],
    ["ADMIN|Tổng quan", "Prototype · Xem lô hệ thống", "ADMIN|Lô toàn hệ thống"],
    ["CUSTOMER|Tổng quan", "Prototype · Tra cứu", "CUSTOMER|Sản phẩm đã truy xuất"],
  ];
  for (const [sourceKey, hotspotName, destinationKey] of hotspotTargets) {
    const source = byRoleLabel.get(sourceKey);
    const destination = byRoleLabel.get(destinationKey);
    const hotspot = source && descendants(source).find((node) => node.name === hotspotName);
    if (hotspot && destination) {
      await setNavigation(hotspot, destination);
      linked += 1;
    }
  }

  prototypePage.flowStartingPoints = frames
    .filter(({ parsed }) => parsed.label === "Tổng quan")
    .map(({ frame, parsed }) => ({ nodeId: frame.id, name: `${roleNames[parsed.role]} · Demo` }));
  return linked;
}

async function main() {
  await figma.loadAllPagesAsync();
  const existingPrototypePage = figma.root.children.find((page) => page.name === PAGE_NAME);
  if (existingPrototypePage) {
    await figma.setCurrentPageAsync(existingPrototypePage);
    const linked = await rewirePrototypePage(existingPrototypePage);
    const testHotspot = existingPrototypePage.findOne(
      (node) => node.name === "Prototype · Tạo lô nông sản",
    );
    if (testHotspot) {
      figma.currentPage.selection = [testHotspot];
      figma.viewport.scrollAndZoomIntoView([testHotspot]);
    }
    for (const page of [...figma.root.children]) {
      if (page.id !== existingPrototypePage.id) page.remove();
    }
    figma.notify(`Đã cập nhật ${linked} liên kết và dọn các page cũ.`);
    figma.closePlugin();
    return;
  }

  let sourcePage = null;
  let importedRoot = null;

  for (const page of figma.root.children) {
    const match = page.children.find((node) =>
      node.type === "FRAME" &&
      "children" in node &&
      node.children.some((child) => child.name === "Screens"),
    );
    if (match) {
      sourcePage = page;
      importedRoot = match;
      break;
    }
  }

  if (!importedRoot) {
    figma.notify("Không tìm thấy Frame import chứa nhóm Screens.", { error: true });
    figma.closePlugin();
    return;
  }

  const screensGroup = importedRoot.children.find((child) => child.name === "Screens");
  if (!screensGroup || !("children" in screensGroup)) {
    figma.notify("Nhóm Screens không hợp lệ.", { error: true });
    figma.closePlugin();
    return;
  }

  const screenGroups = screensGroup.children.filter((node) => parseScreenName(node.name));
  if (screenGroups.length !== 21) {
    figma.notify(`Cần 21 màn, hiện tìm thấy ${screenGroups.length}.`, { error: true });
    figma.closePlugin();
    return;
  }

  const prototypePage = figma.createPage();
  prototypePage.name = PAGE_NAME;
  prototypePage.backgrounds = [{ type: "SOLID", color: { r: 0.055, g: 0.075, b: 0.065 } }];
  await figma.setCurrentPageAsync(prototypePage);

  const frames = [];
  for (let roleIndex = 0; roleIndex < roleOrder.length; roleIndex += 1) {
    const role = roleOrder[roleIndex];
    const labels = rolePages[role];
    const section = figma.createSection();
    section.name = `${String(roleIndex + 1).padStart(2, "0")} · ${roleNames[role].toUpperCase()}`;
    if (typeof section.resizeWithoutConstraints === "function") {
      section.resizeWithoutConstraints(labels.length * 1540 + 80, 1010);
    } else {
      section.resize(labels.length * 1540 + 80, 1010);
    }
    section.x = 0;
    section.y = roleIndex * 1110;
    prototypePage.appendChild(section);

    for (let pageIndex = 0; pageIndex < labels.length; pageIndex += 1) {
      const label = labels[pageIndex];
      const group = screenGroups.find((node) => {
        const parsed = parseScreenName(node.name);
        return parsed && parsed.role === role && parsed.label === label;
      });
      if (!group) throw new Error(`Thiếu màn ${role} · ${label}`);
      const parsed = parseScreenName(group.name);
      const frame = figma.createFrame();
      frame.name = group.name;
      frame.resize(1440, 900);
      frame.clipsContent = true;
      frame.fills = [];
      section.appendChild(frame);
      frame.x = 40 + pageIndex * 1540;
      frame.y = 60;
      frame.appendChild(group);
      group.x = 0;
      group.y = 0;
      frames.push({ frame, parsed });
    }
  }

  const byRoleLabel = new Map(frames.map(({ frame, parsed }) => [`${parsed.role}|${parsed.label}`, frame]));
  let linked = 0;

  for (const { frame, parsed } of frames) {
    const labels = rolePages[parsed.role];
    const all = descendants(frame);
    for (const label of labels) {
      const destination = byRoleLabel.get(`${parsed.role}|${label}`);
      const nav = all.find((node) => node.name === `Icon-${label}`);
      if (nav && destination) {
        await setNavigation(nav, destination);
        linked += 1;
      }
    }

    const overview = byRoleLabel.get(`${parsed.role}|Tổng quan`);
    if (overview && parsed.label !== "Tổng quan") {
      await makeHotspot(frame, "Prototype · Logo → Tổng quan", 18, 22, 58, 52, overview);
      linked += 1;
    }
  }

  const farmerLots = byRoleLabel.get("FARMER|Lô & bàn giao");
  const farmerOverview = byRoleLabel.get("FARMER|Tổng quan");
  if (farmerLots && farmerOverview) {
    await makeHotspot(farmerOverview, "Prototype · Tạo lô nông sản", 1184, 120, 220, 48, farmerLots);
    linked += 1;
  }

  const packerIntake = byRoleLabel.get("PACKER|Tiếp nhận & đóng gói");
  const packerOverview = byRoleLabel.get("PACKER|Tổng quan");
  if (packerIntake && packerOverview) {
    await makeHotspot(packerOverview, "Prototype · Mở tiếp nhận", 132, 348, 758, 486, packerIntake);
    linked += 1;
  }

  const qaReview = byRoleLabel.get("QA|Kiểm duyệt QA");
  const qaOverview = byRoleLabel.get("QA|Tổng quan");
  if (qaReview && qaOverview) {
    await makeHotspot(qaOverview, "Prototype · Mở kiểm duyệt", 132, 348, 758, 486, qaReview);
    linked += 1;
  }

  const adminLots = byRoleLabel.get("ADMIN|Lô toàn hệ thống");
  const adminOverview = byRoleLabel.get("ADMIN|Tổng quan");
  if (adminLots && adminOverview) {
    await makeHotspot(adminOverview, "Prototype · Xem lô hệ thống", 132, 348, 758, 486, adminLots);
    linked += 1;
  }

  const customerProducts = byRoleLabel.get("CUSTOMER|Sản phẩm đã truy xuất");
  const customerOverview = byRoleLabel.get("CUSTOMER|Tổng quan");
  if (customerProducts && customerOverview) {
    await makeHotspot(customerOverview, "Prototype · Tra cứu", 742, 324, 136, 54, customerProducts);
    linked += 1;
  }

  prototypePage.flowStartingPoints = frames
    .filter(({ parsed }) => parsed.label === "Tổng quan")
    .map(({ frame, parsed }) => ({ nodeId: frame.id, name: `${roleNames[parsed.role]} · Demo` }));

  for (const page of [...figma.root.children]) {
    if (page.id !== prototypePage.id) page.remove();
  }
  figma.currentPage.selection = frames.filter(({ parsed }) => parsed.label === "Tổng quan").map(({ frame }) => frame);
  figma.viewport.scrollAndZoomIntoView(figma.currentPage.selection);
  figma.notify(`Đã tạo ${frames.length} frame và ${linked} liên kết prototype.`);
  figma.closePlugin();
}

main().catch((error) => {
  console.error(error);
  figma.notify(`Lỗi nối prototype: ${error.message}`, { error: true });
  figma.closePlugin();
});
