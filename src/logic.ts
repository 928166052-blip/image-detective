export interface Hit {
  title: string;
  character: string;
  author: string;
  url: string;
  image: string;
  thumb: string;
  score: number | null;
  seconds?: number;
  episode?: string | number;
  uncertain?: boolean;
}
export interface Result {
  key: string;
  status: string;
  rows: Hit[];
  elapsed?: number;
  note?: string;
}
export const labels: Record<string, string> = {
  wait: "等待搜索",
  running: "正在搜索",
  ok: "搜索成功",
  low: "低相似度",
  empty: "未找到匹配",
  verify: "需要人工验证",
  limit: "达到使用上限",
  network: "网络不可达",
  api: "接口失效",
  parse: "解析失败",
  cancel: "已取消",
};
export const pending = (r: Result) => ["wait", "running"].includes(r.status);
export const domain = (url: string) =>
  url ? new URL(url).hostname.replace(/^www\./, "") : "";
export function detail(h: Hit) {
  return [
    h.author && "作者 " + h.author,
    h.episode != null ? "第 " + h.episode + " 集" : "",
    h.seconds != null
      ? Math.floor(h.seconds / 60) +
        ":" +
        String(h.seconds % 60).padStart(2, "0")
      : "",
    h.score != null ? "相似度 " + h.score + "%" : "",
    h.uncertain ? "模型不确定" : "",
  ]
    .filter(Boolean)
    .join(" · ");
}
function canonical(url: string) {
  const u = new URL(url);
  for (const k of [...u.searchParams.keys()])
    if (/^utm_|^fbclid$/.test(k)) u.searchParams.delete(k);
  u.searchParams.sort();
  return domain(url) + u.pathname.replace(/\/$/, "") + u.search;
}
export function group(results: Result[]) {
  const hits = new Map<string, Hit & { keys: string[] }>();
  for (const r of results)
    for (const h of r.rows) {
      if (!h.url) continue;
      if (
        h.score != null &&
        h.score <
          ({ trace: 87, sauce: 65, iqdb: 70 } as Record<string, number>)[r.key]
      )
        continue;
      const id = canonical(h.url) + (r.key === "trace" ? "#" + h.episode : "");
      const old = hits.get(id);
      if (!old) hits.set(id, { ...h, keys: [r.key] });
      else if (!old.keys.includes(r.key)) old.keys.push(r.key);
    }
  return [...hits.values()].sort((a, b) => b.keys.length - a.keys.length);
}
export function compare(results: Result[]) {
  const first = (k: string) =>
    results.find((r) => r.key === k && r.status === "ok")?.rows[0];
  const anime = first("anime"),
    trace = first("trace");
  const norm = (s: string) =>
    s
      .normalize("NFKC")
      .toLowerCase()
      .replace(/[\s\p{P}]/gu, "");
  let conclusion = "";
  if (anime?.title && trace?.title) {
    conclusion =
      norm(anime.title) === norm(trace.title)
        ? "两个引擎的候选作品名相符（忽略标点，季数待核实）"
        : "两个引擎的作品名不同，请核对译名与画面";
  } else if (results.some((r) => r.status === "low"))
    conclusion = "低相似度结果仅供参考，详见对应引擎";
  return { anime, trace, conclusion };
}
