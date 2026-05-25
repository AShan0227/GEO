# Browser Automation References

> 目标：服务刺猬的真实 AI 入口采样，不做炫技型浏览器 agent。所有框架都必须服从北极星：AI 推荐占有率提升、绝对 AI 排序提升、描述质量提升。
> Last updated: 2026-05-15

## 1. 结论

现阶段主执行器继续用 Playwright，不直接换成全自动 agent。

原因很简单：刺猬最需要的是可复测、可审计、可归因的数据采样。Playwright 的固定 profile、页面快照、截图、网络响应日志更适合做证据底座。

开源 agent 框架可以做第二层增强：

1. Browser Use：适合研究 persistent browser、真实 profile、CLI 分步控制、复杂页面探索。
2. Stagehand：适合学习 `observe / act / extract`，页面结构变动时降低选择器维护成本。
3. Skyvern：适合参考 workflow、视觉理解、多步骤表单/登录恢复。
4. Playwright Trace：适合采样失败复盘，记录 DOM、截图、网络、console 和时间线。

## 2. 准入规则

可以引入的能力：

1. 提高登录态复用稳定性。
2. 提高页面元素识别成功率。
3. 提高截图、HTML、网络日志、trace 的证据完整性。
4. 提高失败恢复能力。
5. 降低页面改版后的维护成本。

不能引入的能力：

1. 让黑盒 agent 自己判断样本是否有效。
2. 没有 raw answer、截图、HTML、网络日志就计入指标。
3. 绕过验证码、短信、扫码或平台风控。
4. 把登录页、首页推荐、弹窗文本当成 AI 回答。
5. 把代理采样当成平台原生排序。

## 3. 当前落地

已经落地到代码：

1. `browser-login-prepare`：打开真实入口，让人登录，保存本地 profile。
2. `browser-sampling-run`：复用 profile 采样真实入口。
3. 登录页识别：手机号、验证码、扫码、会话过期、未登录脚本状态全部进入人工队列。
4. 证据保存：每条采样保存 screenshot、HTML snapshot、network log。
5. Truth Gate：只有真实问答成功的样本才算 completed。
6. `browser-account-pool-template`：生成不含手机号、邮箱、密码、cookie 的账号别名池。
7. `browser-account-login-prepare`：按账号 profile 打开入口，让人完成登录和验证。
8. `browser-account-sampling-run`：按账号租约并发采样，一个账号同一时间只跑一个任务序列。

## 4. 后续可引入

短期：

1. Playwright trace zip：失败样本自动保存 trace，方便回放。
2. 每个平台单独 selector strategy：豆包、元宝、Kimi、DeepSeek 各自维护提交/等待/回答提取策略。
3. 登录态哨兵：每天先跑 1 条 stable query，确认 profile 没过期。

中期：

1. Stagehand observe/extract：只在元素定位失败时调用，不替代 truth gate。
2. Browser Use CLI/Profile：参考其真实 profile 复用和分步控制。
3. Skyvern-style workflow：用于复杂发布后台、CMS、媒体号、店铺页面，不用于指标采样的最终判定。

长期：

1. 浏览器任务队列。
2. 并发隔离 profile。
3. 采样 trace viewer。
4. 平台漂移检测。
5. 失败自修复策略库。

## 5. 多账号并发参考结论

行业和开源方案的共识是：账号并发的基础不是“一个浏览器多开很多登录态”，而是隔离会话、持久状态、租约和失败剔除。

1. Playwright：官方认证文档明确把认证态保存为文件，并支持多个账号/角色使用不同 `storageState` 或多个 `BrowserContext`；BrowserContext 本身就是独立浏览器会话。刺猬借鉴的是“每个账号一个隔离状态”，但真实 AI 入口更依赖完整浏览器 profile，所以默认用 persistent profile 而不是只用 cookie 文件。
2. Crawlee SessionPool：适合学习 session 池、cookie/代理/失败状态绑定、blocked session 剔除。刺猬不直接用它采 AI 入口，因为我们不是普通爬虫；但账号租约、健康状态、冷却和失败隔离可以参考。
3. Browserbase：生产化浏览器基础设施提供隔离 session、持久 cookie/session、并发扩容和凭证管理，适合作为后期云端替换层。前期本地版先用 Playwright profile 复刻它的核心结构。
4. Browser Use：适合学习真实 Chrome profile、storage state、云端 persistent profile 和 agent 操作浏览器；刺猬可借鉴登录态复用和复杂页面操作，但不让 agent 自己决定样本是否有效。

刺猬当前选择：

1. `account_id` 只能是别名，如 `doubao_a01`，不能写手机号、邮箱、密码、SMS、cookie。
2. 每个账号对应一个 `profile_dir`，登录由人完成，系统只复用本地 profile。
3. 每个账号同一时刻只拿一个 lease；同账号任务串行，不并发抢同一个 profile。
4. 并发来自多个账号、多 profile、多平台队列。
5. 被登录页、验证码、短信、异常验证挡住时，任务进入 Human-in-the-loop，不绕平台风控。
