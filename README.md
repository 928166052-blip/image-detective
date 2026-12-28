# 寻图 Image Detective

## [⬇ 下载 Windows 11 免安装版（x64 · ZIP · 23.5 MiB）](https://github.com/928166052-blip/image-detective/releases/download/v1.0.0/ImageDetective-v1.0.0-win-x64-portable.zip)

**解压后双击即可使用，无需安装 Python、Node.js 或 Git。**　v1.0.0 · [发布说明](https://github.com/928166052-blip/image-detective/releases/tag/v1.0.0) · [SHA-256 校验文件](https://github.com/928166052-blip/image-detective/releases/download/v1.0.0/SHA256SUMS.txt)

1. **解压**　右键点击下载的 ZIP，选择「全部解压」。请保留 `app` 和 `runtime` 文件夹。
2. **启动**　打开解压后的 `ImageDetective` 文件夹，双击 **`启动工作台.bat`**，保持命令窗口开启。浏览器会自动打开。若未打开，请访问 [本机工作台](http://127.0.0.1:17654/)。
3. **搜图**　拖入图片或按 **Ctrl + V** 粘贴截图，勾选引擎，点击「开始搜索」。核对服务名单后点「确认并搜索」，结果会陆续显示。
4. **退出**　双击 **`停止工作台.bat`**。仅关闭网页不会停止服务。

> [!TIP]
> 如果解压后只看到源码，找不到 `runtime` 文件夹，请用上方的免安装版链接重新下载。GitHub 的「Code → Download ZIP」和「Source code」都是源码包。

> **隐私提醒**　预览和编辑在本机完成。确认搜索后，图片副本会上传至所选第三方服务。无痕模式只控制本地历史记录。

![寻图工作台浅色界面](docs/workbench.png)

## 图片处理与结果查看

- **支持格式**　JPG、PNG、WEBP、BMP 和 GIF 首帧。每张不超过 25 MB 和 3200 万像素。也可以点击左侧上传区选择文件。
- **编辑图片**　点击「裁切」，按住鼠标画框并应用。支持顺时针旋转、左右镜像和还原。原图不会被改写。预览会校正方向，透明区域使用白色，长边最长 2400 像素。发送给引擎的副本会去掉原始文件名与 EXIF，转为长边最多 1400 像素的 JPEG。
- **控制搜索**　按 **Ctrl + Enter** 也可以开始搜索。每个引擎都可以单独取消和重试，重试前会再次请你确认上传。
- **查看结果**　点击引擎名展开详情，查看耗时、候选和相似度。点击缩略图放大，按 Esc 关闭。点击来源标题在新标签页核对网页，复制图标复制来源链接。仅当引擎提供原图地址时才有「原图」。

## 怎样选择引擎

| 手里的图片 | 建议 |
| --- | --- |
| 动画完整画面 | 首选 trace.moe 看集数与时间点，配合 AnimeTrace 看候选角色。尽量保留背景 |
| 角色脸部 | AnimeTrace，可切换 lovelive、aqours、gochiusa。Galgame 可选 kira、kirakira 或经典模型 |
| 二次元插画 | 手动勾选 IQDB。具备密钥时可加 SauceNAO。也可在 ascii2d 官网上传 |
| 实物或照片 | TinEye 找相同图片，百度识图找相关网页。按需到 Lens、Bing、Yandex 官网手动搜索 |

默认勾选 AnimeTrace、trace.moe、TinEye 和百度识图。可自由更改。最多三个并发，同一个服务排队使用。超时从取得执行机会时开始计时，IQDB 默认 15 秒，其余 30 秒，可在设置中逐项改为 5 到 120 秒。重试只重新提交指定服务，可能消耗额度。取消能中止本地等待，已发出的图片无法撤回。

**验证、限流或解析失败时**，在「引擎结果」旁点「复制图片」，再点对应引擎的「官网」。打开相机或上传按钮，按 Ctrl + V。网站不支持粘贴时，点「保存副本」，在官网选择保存的 PNG。验证码由本人在官网处理，完成后直接在官网看结果。官网会话不会同步回工作台。额度不足或停服时请等待恢复。

## 结果怎样理解

- 综合区只采纳达到本地提示线的候选。trace.moe 使用 87%、IQDB 使用 70%、SauceNAO 使用 65% 作为筛选提示线，均可在 engines.py 和 src/logic.ts 中查到。这是本工具的经验筛选条件。低相似度命中仍可展开查看。AnimeTrace 使用服务端的不确定标记。
- 不对不同引擎的分数求平均，不把命中条数换算成概率。相似度以服务原值展示，trace.moe 的 0 到 1 数值转换为百分比。未提供分数时留空。
- 比对 AnimeTrace 与 trace.moe 的首选作品名时，会忽略大小写、空白与标点。不同季可能同名，翻译也可能造成差异。来源链接按域名、路径、查询参数去重，忽略常见跟踪参数。同服务只有一票。trace.moe 网格每部每集保留一条，完整候选见详情。
- 「确认出处」是你核对网页后给当前视图加的标记，可撤销，刷新或新搜索后清除。作品资料页、相似图、转载网页都不能自动证明首发出处。缩略图受同源限制或过期时，请打开来源网页。

## 隐私与网络

- 工作台只监听本机地址。便携版使用 `127.0.0.1:17654`，源码版使用 `127.0.0.1:17653`。后端不读取浏览器密码、Cookie 或已有登录状态。服务器只提供 dist 静态文件与本地 API。搜索经互联网完成，选中的第三方可能留存图片。结果预览由浏览器访问外部图片域名。请避免提交隐私或无权分享的图片。
- 设置支持系统代理、直接连接、HTTP 和 SOCKS5。自定义代理填写主机和端口，如 `127.0.0.1:7890`，当前不支持账号密码。系统模式使用 Python 能识别的环境或 Windows 静态代理，PAC 脚本可能不生效。外站、缩略图沿用浏览器网络。手动代理连接需要本机确有可用代理服务。
- 「无痕」仅对当前页面开启，刷新后恢复。设置中可长期关闭历史。启用时最多存 40 次请求的时间、候选、缩略图地址和来源链接，独立重试单独记一条。便携版历史记录位于 `app/data/history.sqlite`，源码版位于 `data/history.sqlite`。历史不存用户图片，回看时不能重试，需重新选择图片。设置或历史面板中可清空。无痕不会清除浏览器缓存、系统剪贴板、保存的副本或第三方记录。
- 可选双击 **配置密钥.bat**，依次输入自己的 SauceNAO 和 trace.moe Key，输入隐藏，直接回车保留，输入减号移除。重启工作台生效。密钥由 Windows DPAPI 按当前账户加密保存在对应的数据目录中，也可使用 SAUCENAO_API_KEY 和 TRACE_MOE_KEY 环境变量。密钥不返回网页，不记录请求日志。分享时请使用原始 ZIP，避免把使用过的文件夹连同密钥和历史记录一起发给他人。

## 源码安装与维护（开发者）

如需修改或自行构建寻图，请按以下步骤安装源码版。使用上方免安装版可跳过本节。

1. 使用 Windows 11 x64，先安装 [Python 3](https://www.python.org/downloads/windows/) 和 [Node.js](https://nodejs.org/)（建议 24 LTS 或 26，含 npm）。确保 python 和 npm 命令可用。
2. 点击 GitHub 的 **Code → Download ZIP**，把压缩包完整解压到可写文件夹。
3. 双击 **一键安装.bat**。首次安装需要联网下载 uv、独立 Python 3.12、依赖并构建前端。保留原安装位置，虚拟环境包含绝对路径。
4. 双击 **启动工作台.bat**。浏览器将打开 [源码版工作台](http://127.0.0.1:17653/)。以后直接运行这个文件即可。

### 源码版文件说明

| 文件或目录 | 用途 |
| --- | --- |
| 一键安装.bat | 使用本目录 uv 和锁文件安装或修复环境，缺少页面时构建。保留已生成的 dist 可免去日常 Node.js 构建 |
| 更新依赖.bat | 先停止服务。更新 Python 和 npm 依赖、构建页面、运行审计。更新前备份锁文件到 .cache。内置 PicImageSearch 保持已测版本 |
| .python、.venv、.tools、.cache | 独立 Python 3.12、虚拟环境、uv、下载及测试缓存 |
| launch.py、server.py、engines.py、key_store.py | 启停、本地 API 与 SSE、搜索适配和密钥管理 |
| PicImageSearch/ | MIT 上游源码及许可证，兼容性改动见下文 |
| src/、public/、dist/ | Vue 3、TypeScript、Tailwind CSS 源码、图标和生产页面 |

## 兼容性与开发

前端使用 Vue 3、TypeScript、Tailwind CSS 和 Vite，后端使用 Python 3.12、FastAPI、Pillow、SQLite 和 SSE。修改前端后，在项目目录运行 `npm run build`，再刷新浏览器。服务绑定到本地回环地址，请勿暴露到公网。

| 服务 | 既往测试情况 |
| --- | --- |
| AnimeTrace、trace.moe | 取得过真实角色与片段结果。AnimeTrace 可能限流，部分模型未充分验证 |
| TinEye、百度识图 | 返回过来源链接，部分站点限制缩略图预览 |
| IQDB | 插画检索成功过，存在间歇超时 |
| SauceNAO | 匿名 API 受限，需要自己的密钥或手动搜图 |
| ascii2d、Yandex、Google Lens、Bing | 曾遇到验证、停服、跳转或解析变化。若自动检索失败，可在官网继续 |

搜索引擎接口可能随时变化。本项目与各搜索服务独立，使用时请遵守对应网站的条款与配额。报告问题时请移除密钥、图片、临时结果链接、个人路径及代理地址。

锁定依赖中的 Pillow 13.0.0 有一项 [ImageMath 安全公告](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)。本项目未调用相关整数除法或取模操作，后续请关注依赖更新。

## 开源许可与致谢

本项目按 [MIT 许可证](LICENSE) 发布。内置 [PicImageSearch 3.12.11](https://github.com/kitUIN/PicImageSearch/tree/v3.12.11) 的 Python 源码，保留 [上游 MIT 许可证](PicImageSearch/LICENSE)。本地适配涉及 IQDB 文件名与媒体类型、Bing 表单字段及安全搜索参数。依赖清单改用 lxml 6.1 以上版本。动画场景搜索直接使用 [trace.moe API](https://github.com/soruly/trace.moe-api)。未捆绑浏览器扩展、模型、密钥或图片索引。
