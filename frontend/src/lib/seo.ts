export const DEFAULT_SITE_NAME = "AI-Native Journal";
export const DEFAULT_DESCRIPTION =
  "Human-governed, AI-assisted publishing and semantic knowledge library. Read editor-reviewed articles and explore grounded insights.";
export const DEFAULT_OG_IMAGE = "/icon.png";

export function getSiteUrl(): string {
  const raw = (process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000").trim();
  return raw.replace(/\/+$/, "");
}

export function truncateDescription(text: string | null | undefined, maxLen = 155): string {
  if (!text) return DEFAULT_DESCRIPTION;
  const plain = text
    .replace(/<[^>]*>/g, " ")
    .replace(/[\u0000-\u001f\u007f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  if (!plain) return DEFAULT_DESCRIPTION;
  if (plain.length <= maxLen) return plain;
  const sliced = plain.slice(0, maxLen - 1);
  const lastSpace = sliced.lastIndexOf(" ");
  return (lastSpace > 80 ? sliced.slice(0, lastSpace) : sliced).trimEnd() + "…";
}

function sanitizeJsonValue(val: unknown): unknown {
  if (typeof val === "string") {
    return val
      .replace(/<[^>]*>/g, "")
      .replace(/[\u0000-\u001f\u007f]/g, " ")
      .trim();
  }
  if (Array.isArray(val)) {
    return val.map(sanitizeJsonValue);
  }
  if (val && typeof val === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(val)) {
      if (v !== undefined) {
        out[k] = sanitizeJsonValue(v);
      }
    }
    return out;
  }
  return val;
}

export function serializeJsonLd(data: Record<string, unknown>): string {
  const clean = sanitizeJsonValue(data);
  return JSON.stringify(clean).replace(/</g, "\\u003c").replace(/>/g, "\\u003e");
}
