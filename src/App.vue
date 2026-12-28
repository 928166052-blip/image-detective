<script setup lang="ts">
import { ref, computed, reactive, onMounted, watchEffect } from "vue";
import {
  Search,
  Sun,
  Moon,
  Settings2,
  History,
  Clipboard,
  ImagePlus,
  RotateCw,
  FlipHorizontal2,
  Crop,
  Undo2,
  Copy,
  X,
  ArrowUpRight,
  ChevronDown,
  LoaderCircle,
  ShieldCheck,
  EyeOff,
  Trash2,
  Scan,
  ExternalLink,
  Image as ImageIcon,
  RefreshCw,
  Save,
  Clock3,
  MousePointer2,
} from "@lucide/vue";
import Art from "./Art.vue";
import {
  compare,
  detail,
  domain,
  group,
  labels,
  pending,
  type Hit,
  type Result,
} from "./logic";

const prefs = reactive(
  Object.assign(
    {
      dark: false,
      enabled: ["anime", "trace", "tin", "baidu"] as string[],
      model: "anime_model_lovelive",
      timeouts: {} as Record<string, number>,
      proxy: "system",
      address: "127.0.0.1:7890",
      save: true,
    },
    JSON.parse(localStorage.getItem("prefs") || "{}"),
  ),
) as {
  dark: boolean;
  enabled: string[];
  model: string;
  timeouts: Record<string, number>;
  proxy: string;
  address: string;
  save: boolean;
};
watchEffect(() => {
  localStorage.setItem("prefs", JSON.stringify(prefs));
  document.documentElement.classList.toggle("dark", prefs.dark);
});
const services = ref<Record<string, [string, string]>>({}),
  models = ref<Record<string, string>>({});
const incog = ref(false),
  drag = ref(false),
  loading = ref(false),
  historic = ref(false),
  modal = ref(""),
  toast = ref(""),
  zoom = ref(""),
  expanded = ref<string[]>([]),
  confirmed = ref(""),
  archive = ref<{ id: number; time: number; results: Result[] }[]>([]);
const original = ref(""),
  src = ref(""),
  name = ref(""),
  dims = ref(""),
  file = ref<HTMLInputElement>(),
  preview = ref<HTMLImageElement>();
const results = ref<Result[]>([]),
  queue = ref<string[]>([]),
  streams = ref(0),
  busy = computed(() => streams.value > 0),
  filter = ref("all");
const count = computed(() => results.value.filter((r) => !pending(r)).length);
const summary = computed(() => compare(results.value));
const hits = computed(() =>
  group(results.value.filter((r) => r.status === "ok")),
);
const visible = computed(() =>
  hits.value.filter(
    (h) => filter.value === "all" || h.keys.includes(filter.value),
  ),
);
const service = (k: string) => services.value[k]?.[0] || k;
const link = (k: string) => services.value[k]?.[1];
const headers = { "X-Detective": "1" };
let timer = 0,
  retry = false;
const jobs: Record<string, string> = {};
function notify(s: string) {
  toast.value = s;
  clearTimeout(timer);
  timer = window.setTimeout(() => (toast.value = ""), 3300);
}
function close() {
  modal.value = "";
  zoom.value = "";
}
onMounted(async () => {
  try {
    const info = await (await fetch("/api/info")).json();
    services.value = info.services;
    models.value = info.models;
    for (const k in info.services) prefs.timeouts[k] ??= k === "iqdb" ? 15 : 30;
  } catch {
    notify("未连接工作台，请重新启动");
  }
  window.addEventListener("paste", (e) => {
    if (!modal.value && e.clipboardData?.files[0]) {
      e.preventDefault();
      load(e.clipboardData.files[0]);
    }
  });
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") close();
    if (e.key === "Enter" && e.ctrlKey && !modal.value) ask();
  });
});
function reset() {
  brokenImages.clear();
  results.value = [];
  confirmed.value = "";
  filter.value = "all";
  expanded.value = [];
  historic.value = false;
}
async function load(f?: File) {
  if (!f || busy.value || loading.value) return;
  if (f.size > 25 * 1024 * 1024) return notify("请选择 25 MB 以内的图片");
  loading.value = true;
  try {
    const r = await fetch("/api/preview", { method: "POST", headers, body: f });
    if (!r.ok) throw Error();
    const url = URL.createObjectURL(await r.blob());
    if (original.value) URL.revokeObjectURL(original.value);
    original.value = url;
    src.value = url;
    name.value = f.name || "剪贴板图片";
    reset();
  } catch {
    notify("读取失败，请使用支持的格式，最多 3200 万像素");
  } finally {
    loading.value = false;
  }
}
async function paste() {
  try {
    for (const c of await navigator.clipboard.read()) {
      const mime = c.types.find((s) => s.startsWith("image/"));
      if (mime)
        return load(
          new File([await c.getType(mime)], "剪贴板图片", { type: mime }),
        );
    }
    notify("剪贴板中没有图片");
  } catch {
    notify("请直接按 Ctrl + V 粘贴图片");
  }
}
const png = async () => {
  const canvas = document.createElement("canvas"),
    im = preview.value!;
  canvas.width = im.naturalWidth;
  canvas.height = im.naturalHeight;
  canvas.getContext("2d")!.drawImage(im, 0, 0);
  return await new Promise<Blob>((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject())),
  );
};
async function copyImage() {
  try {
    await navigator.clipboard.write([
      new ClipboardItem({ "image/png": await png() }),
    ]);
    notify("图片已复制，可到官网粘贴");
  } catch {
    notify("复制失败，请检查浏览器剪贴板权限或保存副本");
  }
}
async function copyUrl(url: string) {
  try {
    await navigator.clipboard.writeText(url);
    notify("已复制来源链接");
  } catch {
    notify("浏览器未授权复制");
  }
}
function enlarge(url: string) {
  zoom.value = url;
  modal.value = "zoom";
}
function setDims() {
  const el = preview.value!;
  dims.value = el.naturalWidth + " × " + el.naturalHeight;
}
const area = reactive({ x: 0.12, y: 0.12, w: 0.76, h: 0.76 });
let anchor = [0, 0];
function select(e: PointerEvent, begin = false) {
  const el = e.currentTarget as HTMLElement;
  if (!begin && !el.hasPointerCapture(e.pointerId)) return;
  const b = el.getBoundingClientRect();
  const x = Math.min(1, Math.max(0, (e.clientX - b.left) / b.width)),
    y = Math.min(1, Math.max(0, (e.clientY - b.top) / b.height));
  if (begin) {
    el.setPointerCapture(e.pointerId);
    anchor = [x, y];
  }
  Object.assign(area, {
    x: Math.min(anchor[0], x),
    y: Math.min(anchor[1], y),
    w: Math.abs(x - anchor[0]),
    h: Math.abs(y - anchor[1]),
  });
}
function edit(action: string) {
  const im = preview.value!,
    w = im.naturalWidth,
    h = im.naturalHeight;
  const c = document.createElement("canvas"),
    ctx = c.getContext("2d")!;
  if (action === "crop") {
    if (area.w * w < 4 || area.h * h < 4) return notify("请拖出更大的区域");
    c.width = Math.round(w * area.w);
    c.height = Math.round(h * area.h);
    ctx.drawImage(im, -Math.round(w * area.x), -Math.round(h * area.y));
    close();
  } else {
    c.width = action === "rotate" ? h : w;
    c.height = action === "rotate" ? w : h;
    if (action === "rotate") {
      ctx.translate(h, 0);
      ctx.rotate(Math.PI / 2);
    } else {
      ctx.translate(w, 0);
      ctx.scale(-1, 1);
    }
    ctx.drawImage(im, 0, 0);
  }
  src.value = c.toDataURL();
  reset();
}
function remove() {
  URL.revokeObjectURL(original.value);
  src.value = original.value = "";
  reset();
}
function ask(keys = [...prefs.enabled], again = false) {
  if (!src.value || !keys.length || (busy.value && !again) || loading.value)
    return;
  if (historic.value) reset();
  if (
    !/^(system|direct)$/.test(prefs.proxy) &&
    !/^([\w.-]+|\[[\da-f:]+\]):\d{1,5}$/i.test(prefs.address)
  ) {
    modal.value = "settings";
    return notify("代理地址请填写 主机:端口，不包含账号密码");
  }
  if (keys.some((k) => !(prefs.timeouts[k] >= 5 && prefs.timeouts[k] <= 120))) {
    modal.value = "settings";
    return notify("请将超时设为 5～120 秒");
  }
  retry = again;
  queue.value = keys;
  modal.value = "consent";
}
const cancelling = new Set<string>();
async function cancel(k: string) {
  const id = jobs[k];
  cancelling.add(k);
  try {
    await fetch("/api/cancel/" + id + "/" + k, { method: "POST", headers });
  } catch {
    notify("取消请求未送达");
  }
}
async function go() {
  close();
  streams.value++;
  const uid = crypto.randomUUID();
  const keys = queue.value;
  filter.value = "all";
  confirmed.value = "";
  if (!retry) reset();
  for (const k of keys) {
    jobs[k] = uid;
    cancelling.delete(k);
    const row = { key: k, status: "wait", rows: [] };
    const i = results.value.findIndex((r) => r.key === k);
    if (i < 0) results.value.push(row);
    else results.value[i] = row;
  }
  try {
    const opt = {
      engines: Object.fromEntries(keys.map((k) => [k, prefs.timeouts[k]])),
      model: prefs.model,
      save: prefs.save && !incog.value,
      proxy: ["system", "direct"].includes(prefs.proxy)
        ? prefs.proxy
        : prefs.proxy + "://" + prefs.address,
    };
    const resp = await fetch("/api/search/" + uid, {
      method: "POST",
      body: await png(),
      headers: { ...headers, "X-Options": JSON.stringify(opt) },
    });
    if (!resp.ok || !resp.body) throw Error();
    for (const k of keys) if (cancelling.has(k)) cancel(k);
    const reader = resp.body.pipeThrough(new TextDecoderStream()).getReader();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += value;
      const chunks = buf.split("\n\n");
      buf = chunks.pop()!;
      for (const part of chunks)
        if (part.startsWith("data: ")) {
          const row = JSON.parse(part.slice(6));
          if (row.warning) {
            notify(row.warning);
            continue;
          }
          const i = results.value.findIndex((r) => r.key === row.key);
          if (jobs[row.key] !== uid) continue;
          results.value[i] = row;
          if (pending(row) && cancelling.has(row.key)) cancel(row.key);
        }
    }
  } catch {
    notify("请求中断，请检查工作台及代理设置");
  } finally {
    streams.value--;
    for (const r of results.value)
      if (jobs[r.key] === uid && pending(r)) {
        r.status = "network";
        r.note = "本地连接中断";
      }
  }
}
async function history() {
  try {
    archive.value = await (await fetch("/api/history")).json();
    modal.value = "history";
  } catch {
    notify("读取历史失败");
  }
}
async function clearHistory() {
  if (!(await fetch("/api/history", { method: "DELETE", headers })).ok)
    return notify("清空失败");
  archive.value = [];
  if (historic.value) reset();
  modal.value = "history";
}
function displayHistory(rows: Result[]) {
  remove();
  results.value = rows;
  historic.value = true;
  close();
}
const brokenImages = reactive(new Set<string>());
function broken(e: Event) {
  const img = e.target as HTMLImageElement;
  brokenImages.add(img.getAttribute("src") || "");
  img.style.display = "none";
  img.onload = () => {
    img.style.display = "";
  };
}
function toggle(k: string) {
  expanded.value = expanded.value.includes(k)
    ? expanded.value.filter((x) => x !== k)
    : [...expanded.value, k];
}
function checkSource(h: Hit) {
  confirmed.value = confirmed.value === h.url ? "" : h.url;
}
</script>
<template>
  <div
    class="app"
    @dragover.prevent="drag = !busy && !modal"
    @dragleave.prevent="drag = false"
    @drop.prevent="
      drag = false;
      if (!modal) load($event.dataTransfer?.files[0]);
    "
  >
    <header>
      <nav class="flex items-center gap-3">
        <img class="w-9" src="/mark.svg" /><b class="brand">寻图</b
        ><span class="english">Image Detective</span>
        <div class="grow"></div>
        <button
          class="nav"
          :class="{ on: incog }"
          @click="incog = !incog"
          :disabled="busy"
          title="无痕搜索不写入本地历史"
        >
          <EyeOff />无痕<span class="switch" :class="{ on: incog }"></span>
        </button>
        <i class="divider"></i
        ><button class="nav" :disabled="busy" @click="history">
          <History />历史记录
        </button>
        <button class="nav" @click="modal = 'settings'">
          <Settings2 />设置
        </button>
        <button class="icon" @click="prefs.dark = !prefs.dark" title="切换主题">
          <Sun v-if="prefs.dark" /><Moon v-else />
        </button>
      </nav>
    </header>
    <main>
      <aside>
        <div class="line">
          <h2>搜索图片</h2>
          <button v-if="src" @click="file?.click()" :disabled="busy">
            更换图片</button
          ><button v-else @click="paste"><Clipboard />粘贴</button>
        </div>
        <input
          hidden
          type="file"
          ref="file"
          accept="image/png,image/jpeg,image/webp,image/bmp,image/gif"
          @change="
            load(file?.files?.[0]);
            file!.value = '';
          "
        />
        <button v-if="!src" :class="['drop', { drag }]" @click="file?.click()">
          <span class="upload"><ImagePlus /></span
          ><strong>{{ loading ? "正在读取…" : "拖入图片或点击选择" }}</strong
          ><span>也可以按 <kbd>Ctrl</kbd> + <kbd>V</kbd> 粘贴截图</span
          ><small>JPG · PNG · WEBP · BMP · GIF</small>
        </button>
        <div v-else class="preview" :class="{ drag }">
          <img
            ref="preview"
            :src="src"
            @load="setDims"
            @click="enlarge(src)"
            :alt="name"
          /><button
            title="移除"
            :disabled="busy"
            class="float icon"
            @click="remove"
          >
            <X /></button
          ><small>{{ dims }}</small>
        </div>
        <div class="toolbar">
          <button :disabled="!src || busy" @click="modal = 'crop'">
            <Crop />裁切
          </button>
          <button :disabled="!src || busy" @click="edit('rotate')">
            <RotateCw />旋转
          </button>
          <button :disabled="!src || busy" @click="edit('flip')">
            <FlipHorizontal2 />镜像
          </button>
          <button
            :disabled="!src || busy || src === original"
            @click="
              src = original;
              reset();
            "
          >
            <Undo2 />还原
          </button>
        </div>
        <div class="line">
          <h2>
            搜索引擎 <small>{{ prefs.enabled.length }} / 10</small>
          </h2>
          <button
            :disabled="busy"
            @click="
              prefs.enabled =
                prefs.enabled.length === 10 ? [] : Object.keys(services)
            "
          >
            {{ prefs.enabled.length === 10 ? "清空" : "全选" }}
          </button>
        </div>
        <div class="engines">
          <label v-for="(s, k) in services" :key="k"
            ><input
              type="checkbox"
              :disabled="busy"
              :value="k"
              v-model="prefs.enabled"
            />{{ s[0] }}</label
          >
        </div>
        <label class="model"
          >角色模型<select
            v-model="prefs.model"
            :disabled="busy || !prefs.enabled.includes('anime')"
          >
            <option v-for="(v, k) in models" :value="k">{{ v }}</option>
          </select></label
        >
        <button
          class="primary start"
          v-if="!busy"
          :disabled="!src || !prefs.enabled.length || loading"
          @click="ask()"
        >
          <Search />开始搜索<small>Ctrl ↵</small>
        </button>
        <button
          v-else
          class="start"
          @click="results.filter(pending).forEach((r) => cancel(r.key))"
        >
          <X />取消全部搜索
        </button>
        <div class="privacy">
          <ShieldCheck />{{
            incog || !prefs.save
              ? "本次搜索不写入本地历史"
              : "图片仅在确认搜索后上传"
          }}
        </div>
      </aside>
      <section>
        <div class="line top">
          <h1>{{ historic ? "历史搜索" : "综合结果" }}</h1>
          <span v-if="!results.length" class="pill"
            ><i />{{ src ? "准备就绪" : "等待图片" }}</span
          ><span v-else
            >{{ busy ? "正在搜索" : "已完成" }}　{{ count }} /
            {{ results.length }}</span
          >
        </div>
        <div v-if="!results.length" class="empty">
          <Art />
          <h2>{{ src ? "图片已就绪" : "从一张图片开始" }}</h2>
          <p>
            {{
              src
                ? "检查左侧搜索引擎，点击「开始搜索」继续"
                : "添加图片后，在这里查看作品、角色和图片来源"
            }}
          </p>
          <div class="hints">
            <span><MousePointer2 />拖入图片</span
            ><span><Clipboard />粘贴截图</span><span><Scan />裁切识别</span>
          </div>
        </div>
        <template v-else>
          <div class="progress">
            <i :style="{ width: (count / results.length) * 100 + '%' }"></i>
          </div>
          <div class="summary">
            <div
              v-if="summary.trace?.thumb"
              class="still"
              :key="summary.trace.thumb"
            >
              <img
                :src="summary.trace.thumb"
                @error="broken"
                @click="enlarge(summary.trace.thumb)"
              />
            </div>
            <div class="min-w-0">
              <strong v-if="summary.anime || summary.trace"
                >候选作品　{{
                  summary.trace?.title || summary.anime?.title
                }}</strong
              >
              <strong v-else>{{
                hits.length
                  ? "找到 " + hits.length + " 条来源线索"
                  : busy
                    ? "等待引擎返回结果…"
                    : "暂无可靠候选"
              }}</strong>
              <p v-if="summary.anime">
                候选角色　{{ summary.anime.character }} ·
                {{ summary.anime.title }}
              </p>
              <p v-if="summary.trace">trace.moe　{{ detail(summary.trace) }}</p>
              <p v-if="summary.conclusion">{{ summary.conclusion }}</p>
              <p v-if="hits.some((h) => h.keys.length > 1)">
                多个独立引擎返回了相同链接，已置顶展示
              </p>
              <a
                v-if="confirmed"
                :href="confirmed"
                target="_blank"
                rel="noreferrer"
                >你确认的原始出处 · {{ domain(confirmed) }} ↗</a
              >
              <p v-else>原始出处尚未确认，请核对来源网页</p>
            </div>
          </div>
          <div class="line">
            <h2>引擎结果</h2>
            <div class="flex gap-3" v-if="src">
              <a :href="src" download="寻图副本.png"><Save />保存副本</a
              ><button @click="copyImage"><Copy />复制图片</button>
            </div>
          </div>
          <div class="list">
            <div class="result" v-for="r in results" :key="r.key">
              <div class="row">
                <button class="grow min-w-0" @click="toggle(r.key)">
                  <ChevronDown :class="{ up: expanded.includes(r.key) }" /><b>{{
                    service(r.key)
                  }}</b>
                  <span :class="['state', r.status]"
                    ><LoaderCircle
                      v-if="r.status === 'running'"
                      class="animate-spin"
                    />{{ labels[r.status]
                    }}{{ r.rows.length ? " · " + r.rows.length : "" }}</span
                  >
                </button>
                <small>{{ r.elapsed != null ? r.elapsed + " s" : "" }}</small>
                <button v-if="pending(r)" @click="cancel(r.key)">取消</button>
                <button
                  v-else-if="src"
                  @click="ask([r.key], true)"
                  title="独立重试"
                >
                  <RefreshCw />重试
                </button>
                <a
                  :href="link(r.key)"
                  target="_blank"
                  rel="noreferrer"
                  title="打开官网手动搜图"
                  >官网<ArrowUpRight
                /></a>
              </div>
              <p v-if="r.note" class="note">{{ r.note }}</p>
              <div v-if="expanded.includes(r.key)" class="sub">
                <div v-for="h in r.rows" class="entry">
                  <img
                    v-if="h.thumb"
                    loading="lazy"
                    :src="h.thumb"
                    @error="broken"
                    @click="enlarge(h.thumb)"
                  />
                  <div class="grow min-w-0">
                    <b>{{
                      [h.character, h.title].filter(Boolean).join(" · ") ||
                      domain(h.url)
                    }}</b>
                    <p>{{ detail(h) }}</p>
                  </div>
                  <button v-if="h.url" @click="copyUrl(h.url)" title="复制链接">
                    <Copy />
                  </button>
                  <a v-if="h.url" :href="h.url" target="_blank" rel="noreferrer"
                    ><ExternalLink
                  /></a>
                </div>
                <div
                  v-if="!r.rows.length && !pending(r)"
                  class="flex items-center gap-3 flex-wrap"
                >
                  可在官网手动上传或粘贴图片<button
                    v-if="src"
                    @click="copyImage"
                  >
                    <Copy />复制图片</button
                  ><a v-if="src" :href="src" download="寻图副本.png"
                    ><Save />保存副本</a
                  >
                </div>
              </div>
            </div>
          </div>
          <div class="line">
            <h2>
              来源与相关图片 <small>{{ visible.length }}</small>
            </h2>
            <select v-if="hits.length" v-model="filter">
              <option value="all">全部引擎</option>
              <option
                v-for="r in results.filter((s) =>
                  hits.some((h) => h.keys.includes(s.key)),
                )"
                :value="r.key"
              >
                {{ service(r.key) }}
              </option>
            </select>
          </div>
          <div class="gallery">
            <article v-for="h in visible" :key="h.url + (h.seconds ?? 0)">
              <div class="thumb">
                <span
                  v-if="!h.thumb || brokenImages.has(h.thumb)"
                  class="placeholder"
                  ><ImageIcon />预览不可用</span
                ><img
                  v-if="h.thumb"
                  :src="h.thumb"
                  @error="broken"
                  loading="lazy"
                  @click="enlarge(h.thumb)"
                />
              </div>
              <div class="caption">
                <small
                  >{{ h.keys.map(service).join(" + ") }}
                  {{
                    h.seconds != null ? detail(h).split(" · 相似度")[0] : ""
                  }}</small
                >
                <a
                  class="truncate"
                  :title="h.title || h.url"
                  :href="h.url"
                  target="_blank"
                  rel="noreferrer"
                  >{{ h.title || domain(h.url) }}</a
                >
                <p class="truncate">
                  {{ domain(h.url) }}
                  {{ h.score != null ? "· " + h.score + "%" : "" }}
                </p>
                <div class="flex gap-3 items-center">
                  <a
                    :href="h.url"
                    target="_blank"
                    rel="noreferrer"
                    title="打开网页"
                    ><ExternalLink /></a
                  ><button @click="copyUrl(h.url)" title="复制链接">
                    <Copy /></button
                  ><a
                    v-if="h.image"
                    :href="h.image"
                    target="_blank"
                    rel="noreferrer"
                    >原图</a
                  ><button
                    v-if="!h.keys.includes('trace')"
                    class="ml-auto"
                    @click="checkSource(h)"
                  >
                    {{ confirmed === h.url ? "撤销确认" : "确认出处" }}
                  </button>
                </div>
              </div>
            </article>
          </div>
          <p v-if="!hits.length">暂无来源链接。低相似度结果可展开引擎查看。</p>
        </template>
      </section>
    </main>
    <div v-if="modal" class="overlay" @click.self="close">
      <div v-if="modal === 'zoom'" class="zoom">
        <img :src="zoom" @click="close" /><button
          class="icon float"
          @click="close"
        >
          <X />
        </button>
      </div>
      <div
        v-else
        class="dialog"
        :class="{ wide: modal === 'crop' }"
        role="dialog"
      >
        <button class="icon float" @click="close"><X /></button>
        <template v-if="modal === 'crop'">
          <h2>拖动选择裁切区域</h2>
          <div
            class="crop"
            @pointerdown.prevent="select($event, true)"
            @pointermove.prevent="select($event)"
          >
            <img draggable="false" :src="src" />
            <div
              :style="{
                left: area.x * 100 + '%',
                top: area.y * 100 + '%',
                width: area.w * 100 + '%',
                height: area.h * 100 + '%',
              }"
            ></div>
          </div>
          <button class="primary" @click="edit('crop')">应用裁切</button>
        </template>
        <template v-if="modal === 'consent'">
          <h2>确认上传图片</h2>
          <p>
            将当前图片的处理副本发送至以下第三方服务。各服务可能按其政策保留图片，并由浏览器加载结果缩略图。
          </p>
          <div class="tags">
            <span v-for="k in queue">{{ service(k) }}</span>
          </div>
          <p>
            {{
              !incog && prefs.save
                ? "本机将保留结果与链接，不保存上传文件。"
                : "本次不写入工作台历史，第三方仍会收到图片。"
            }}
          </p>
          <div class="actions">
            <button @click="close">返回修改</button
            ><button class="primary" @click="go">确认并搜索</button>
          </div>
        </template>
        <template v-if="modal === 'settings'">
          <h2>工作台设置</h2>
          <label
            >本地历史记录<input
              type="checkbox"
              v-model="prefs.save"
              :disabled="busy"
          /></label>
          <label
            >搜索代理<select v-model="prefs.proxy">
              <option value="system">系统代理</option>
              <option value="direct">直接连接</option>
              <option value="http">HTTP</option>
              <option value="socks5">SOCKS5</option>
            </select></label
          >
          <input
            class="address"
            v-if="['http', 'socks5'].includes(prefs.proxy)"
            v-model.trim="prefs.address"
            placeholder="127.0.0.1:7890"
          />
          <p>双击项目里的「配置密钥.bat」设置 SauceNAO 和 trace.moe 密钥。</p>
          <p>代理仅用于后端搜索。缩略图和官网使用浏览器网络设置。</p>
          <h3>独立超时 · 5 到 120 秒</h3>
          <label v-for="(v, k) in services"
            >{{ v[0]
            }}<input
              type="number"
              min="5"
              max="120"
              v-model.number="prefs.timeouts[k]"
          /></label>
          <div class="actions">
            <button @click="modal = 'clear'"><Trash2 />清空历史</button
            ><button class="primary" @click="close">完成</button>
          </div>
        </template>
        <template v-if="modal === 'history'"
          ><h2>历史记录</h2>
          <p>最多保留 40 次搜索，原始图片不落盘。历史链接可能过期。</p>
          <button
            class="record"
            v-for="a in archive"
            @click="displayHistory(a.results)"
            :disabled="busy"
          >
            <Clock3 />
            <div>
              <b>{{ new Date(a.time * 1000).toLocaleString() }}</b>
              <p>{{ a.results.map((r) => service(r.key)).join(" · ") }}</p>
            </div>
          </button>
          <p v-if="!archive.length">还没有历史记录</p>
          <button v-else @click="modal = 'clear'">
            <Trash2 />清空历史
          </button></template
        >
        <template v-if="modal === 'clear'"
          ><h2>清空全部本地历史？</h2>
          <p>删除后无法恢复。</p>
          <div class="actions">
            <button @click="close">取消</button
            ><button class="primary" @click="clearHistory">确认清空</button>
          </div></template
        >
      </div>
    </div>
    <div class="toast" v-if="toast">{{ toast }}</div>
  </div>
</template>
