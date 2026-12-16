# 队友使用指南：Tailscale + Toonflow AI 短剧画布

> 画布服务器：家里总服务器（Tailscale 名称 `cabbage`，IP `100.108.46.6`）
> 画布网址：**http://100.108.46.6:3000** （MagicDNS 备用：http://cabbage.taild84d04.ts.net:3000）

---

## 一、先在笔记本电脑上安装 Tailscale

Tailscale 用来把你和团队的画布服务器放进同一个加密虚拟局域网；不装它打不开下面的网址。

### Windows 笔记本

1. 打开 https://tailscale.com/download/windows ，下载并运行安装包。
2. 安装完成后点击右下角托盘里的 Tailscale 图标，选择 **Sign in / 登录**。
3. 使用**管理员（我）邀请你加入的账号**登录（见下一节）；登录后托盘图标显示 **Connected** 即可。
4. 若浏览器弹出登录页，按提示完成登录即可。

### macOS 笔记本

1. 打开 macOS App Store 搜索 **Tailscale** 安装，或从 https://tailscale.com/download/mac 下载。
2. 打开 Tailscale，点击 **Sign in**，使用管理员邀请的账号登录。
3. 顶部菜单栏出现 Tailscale 图标且显示 Connected 即可。

### 加入团队的 tailnet（需要管理员先邀请）

Tailscale 默认只允许同一 tailnet 的设备互访，所以需要管理员（yhsun060421）在 Tailscale 管理后台：

- 打开 https://login.tailscale.com/admin/users ，点击 **Invite** 邀请你的邮箱；你收到邮件后点击邀请链接、登录并接受。
- 或者管理员在 https://login.tailscale.com/admin/machines 找到名为 **cabbage** 的服务器，点击 **Share** 分享给你。
- 加入成功后，你在自己电脑终端执行 `tailscale status`，应该能看到：
  ```text
  100.108.46.6   cabbage   yhsun060421@   windows
  ```

---

## 二、打开画布网站

1. 确认自己电脑的 Tailscale 已连接（图标为 Connected）。
2. 浏览器打开：**http://100.108.46.6:3000**
   - 备用地址：http://cabbage.taild84d04.ts.net:3000
   - 如果打不开，先在终端 `ping 100.108.46.6` 或在 Tailscale 列表中确认 `cabbage` 在线。
3. 首次打开会看到 Toonflow 首页，工作目录选择 **myProject**，进入项目 **workspaces** 即可看到画布（里面已有测试用的“视频生成”节点）。

---

## 三、在画布里生成视频

1. 进入项目画布后，点击画布上方的 **视频生成** 添加节点（或打开已有节点）。
2. 在节点里输入提示词，例如：
   > 一只橘猫坐在海边看日落，微风吹动毛发，镜头缓慢推进，电影感
3. 选择参数：
   - 生成模型：**MiniMax H3 Turbo（优云 5090）**
   - 画幅：16:9 / 9:16 / 1:1 / 4:3 / 3:4
   - 清晰度：480P / 600P / 720P / 768P
   - 时长：2–15 秒
4. 点击 **生成视频**，等待 2–5 分钟（第一次会先启动云端 GPU，再生成视频）。
5. 生成完成后视频会直接显示在节点里，可播放、下载或继续迭代。

> 说明：**网站本身跑在家里总服务器上，云端 GPU 只是按需被调用**。云端算力关机省电时，网站照样能打开；只有点“生成视频”时才会自动启动云端实例，生成完成后自动关机。请耐心等待，不要连续重复点击生成；云端余额/库存不足时会提示失败，请稍后再试或联系管理员。

---

## 四、重要提醒

- 这个画布**只在 Tailscale 内网可见**，请勿把网址发到外网或公开分享。
- 画布服务本身没有账号登录界面，**Tailscale 就是门禁**；不要把自己的 Tailscale 账号借给无关人员。
- 多人同时打开同一个项目时共享同一份画布/素材；修改画布节点前先和大家沟通，避免同时改动互相覆盖。
- 生成的视频会保存到服务器工作区 `data/toonflow/workspaces/`，也请在节点里及时下载所需成片。
- **如果电脑开了代理/梯子（Clash、sing-box 等）导致打不开或提示 502/一直转圈**：把 `100.*`（Tailscale 地址段 `100.64.0.0/10`）加入系统或浏览器代理的“绕过/直连”列表，或暂时关闭代理后刷新页面即可。本机总服务器已把 `100.*;*.ts.net;cabbage` 加入 Windows 代理绕过列表。
- 打不开网页 / 生成失败：先检查 Tailscale 是否 Connected；仍不行请联系管理员检查总服务器（画布服务）和优云算力状态。
