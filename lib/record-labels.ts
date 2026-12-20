import labels from "./record-labels.json";

// Display aliases only. Database IDs and original audit/evidence snapshots stay intact.
const replacements: Record<string, string> = { ...labels.texts, ...labels.codes };
const pattern = new RegExp(Object.keys(replacements).sort((a, b) => b.length - a.length).map(value => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"), "g");
const originalFields = new Set(["old", "new", "originalReason", "snapshot", "snapshotJson", "payload", "payloadJson", "evidence"]);

export function recordLabel(value: string): string {
  return value.replace(pattern, match => replacements[match]);
}

export function presentRecords<T>(value: T): T {
  if (typeof value === "string") return recordLabel(value) as T;
  if (Array.isArray(value)) return value.map(item => presentRecords(item)) as T;
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [
      key, originalFields.has(key) ? item : presentRecords(item),
    ])) as T;
  }
  return value;
}
