<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Talaria 的实时通知**

[Hermes Agent](https://github.com/NousResearch/hermes-agent) 的插件，通知一产生就发送到 [Talaria](https://github.com/0t2/hermes-talaria-android) Android 应用。<br>
没有自己的服务器：它就运行在你已有的 Hermes 内部。

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;<b>简体中文</b>&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[安装](#安装) · [更新日志](../CHANGELOG.md) · [Talaria Android 版](https://github.com/0t2/hermes-talaria-android) · [Talaria 网页版](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**一句话概括**

- Hermes 上装一个插件，手机上装 ntfy 应用，再在 Talaria 里打开一个开关：通知从晚几分钟变成几秒内送达。
- 不需要再运行别的东西。推送默认经由公共的 `ntfy.sh`，它看到的始终只是加密后的消息。
- 可选：在 tailnet 内自建 ntfy 服务器，这样任何内容都不会离开你的网络，也没有每日上限。
- 不确定选哪种？把[下面的提示词](#让你的-hermes-来配置)交给你的 Hermes：它会查看你的环境，建议其中一种。

> [!NOTE]
> Talaria 是非官方客户端，并非由 Nous Research 开发、认可或提供支持。

没有这个插件，Talaria 也能用：它会自己检查定时任务的报告和回复是否已经完成，只是会晚几分钟。在你的 Hermes 上装好这个插件后，通知会在几秒内送达你注册的每一台设备。

## 需要安装什么

- **在 Hermes 主机上**：这个插件。它运行在 Hermes 内部，不需要启动其他服务。
- **在每部手机或平板上**：[ntfy](https://ntfy.sh) 应用，由它接收推送，再转交给 Talaria。
- **不需要自己的服务器。** 推送默认经由公共的 `ntfy.sh`，它看到的始终只是加密后的消息。自建 ntfy 服务器是可选的。

目前只支持 ntfy。Talaria 使用 [UnifiedPush](https://unifiedpush.org)，所以其他分发应用也许能用，但都没有测试过。

传送推送有两种方式：

| | TL;DR | 适用情况 |
|---|---|---|
| **`ntfy.sh`**（默认） | 不用运行或设置任何东西。有每日消息上限。 | 想让需要维护的东西最少，或者手机不在 tailnet 中。 |
| **[Tailscale 上自建的 ntfy](#在-tailscale-上自建-ntfy-服务器)** | 一个容器加一行 `tailscale serve`。没有上限，任何内容都不会离开你的网络。手机必须一直连着 Tailscale。 | Hermes 主机和你的手机已经在同一个 tailnet 中。 |

## 安装

**TL;DR**：在 Hermes 主机上运行两条命令，再在应用里打开一个开关。

Talaria Notify 支持 Hermes 0.23.6 和 1.0.0，并在这两个版本上测试。它需要启用 Hermes Mobile 插件（`hermes-mobile-app-connector`）。只要能下载到，Hermes 默认就会安装并启用它。

Hermes 0.23.6 从在线的插件目录获取这个 connector 的条目，因此全新的离线安装里没有 connector。Hermes 1.0.0 把这个条目收进了自带的目录，但全新安装时仍然需要下载插件本身。

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

无论 Hermes 直接装在宿主机上还是运行在 Docker 容器里，用的都是这两条命令。无需重启。

在终端中运行时，安装结束时会出现一个菜单，列出插件的两项设置。选择 **Done**（或按 `q`）：除非你自建的 ntfy 服务器没有 TLS，否则默认值就是对的。

然后在每台设备的 Talaria 中：“设置”→“通知”→“实时通知”。设备注册之后，`hermes send -t push "test"` 会发送一条走完整条链路的通知，不调用模型。

Android 的“实时进度”默认关闭。可在每台设备上单独开启，静默接收 Hermes Mobile 的 `/activity` 更新。这些更新会消耗推送配额。旧版插件仍可发送常规通知。

更新：`hermes plugins update talaria-notify`。Hermes 0.23.6 会自行重新加载插件并给出提示；如果它转而要求重启，就运行 `hermes gateway restart`（单独运行的控制台也要重启）。

如果之前安装的是中继地址还不带令牌的版本（见 [CHANGELOG.md](../CHANGELOG.md)），更新后一定要重启 gateway，单独运行的控制台也要重启：在此之前，Hermes 交给各个应用的仍是旧地址，而更新后的中继已经不再响应这个地址。重启之后，每个配置文件都需要重新配对。Talaria 会在下次同步时自行完成；打开应用，或者把实时通知关掉再打开，则会立即完成。在设备完成配对之前，通知靠应用自己的检查送达，会晚几分钟。

移除：先在应用里关闭实时通知，再运行 `hermes plugins remove talaria-notify`，然后重启 Hermes（`hermes gateway restart`，单独运行的控制台也要重启）。Hermes 卸载插件时，插件会停止监听；如果你的 Hermes 不会卸载它，重启可以确保它停下来。留下来的是顶层 Hermes 主目录中的 `plugin-data/talaria-notify/`：`devices.json`（每台设备的推送端点和公钥）、`relay-token`，以及 `devices.json.lock`（如果文件损坏过，还会有 `devices.json.corrupt`）。插件移除之后，再删掉这个文件夹。之所以要先处理应用，是因为仍处于配对状态的配置文件会把中继地址留在 Hermes 里，而那个地址已经没有任何东西响应。

### 让你的 Hermes 来配置

**TL;DR**：把这段粘贴到和你的 Hermes 的对话里。它会检查你的环境、安装插件、根据你的环境推荐一种推送服务器，并在运行任何 Hermes 之外的操作之前等你回答。

```text
在这个 Hermes 上为 Talaria 配置实时通知。先阅读
https://github.com/0t2/hermes-talaria-notify 的 README，然后按下面的步骤进行。
凡是会改动这台机器上 Hermes 以外内容的操作，都要先问我。

1. 检查以下各项，并把结果告诉我：
   - 你的 Hermes 版本（插件在 0.23.6 和 1.0.0 上测试过），以及
     `hermes-mobile-app-connector` 插件是否已启用；
   - 你是直接运行在宿主机上，还是在 Docker 容器里；
   - 这台机器有没有 Tailscale（`tailscale status`）和 Docker（`docker version`）；
   - 这里是否已经有 ntfy 服务器在运行。

2. 安装插件：`hermes plugins install 0t2/hermes-talaria-notify --enable`，然后运行
   `hermes talaria-notify doctor`。把 doctor 的输出给我看。如果安装时弹出设置菜单，
   保持默认值。不要修改 Hermes 的其他任何设置。

3. 推荐一种传送推送的方式，用两三句话说明，并说出你在第 1 步发现的情况，
   然后等我回答：
   - 公共的 `ntfy.sh`：不用运行任何东西，有每日消息上限，手机只要能上网就行。
     这台机器没有 Tailscale 或没有 Docker，或者我想让需要维护的东西最少时，
     推荐这种。
   - 在我的 tailnet 内自建 ntfy：一个容器加一行 `tailscale serve`，没有上限，
     任何内容都不会离开我的网络，但手机必须一直连着 Tailscale。这台机器在
     tailnet 中且有 Docker 可用时，推荐这种，并问我手机是否在同一个 tailnet 中。
   - 自建 ntfy 但不用 HTTPS：只有我主动要求时才这样做。它需要插件设置
     `allow_http_endpoints: true`。

4. 如果我选择自建 ntfy，按 README 中的
   "Example: ntfy in Docker behind tailscale serve" 操作。先看 `tailscale serve status`，
   选一个空闲的 HTTPS 端口，不要动已经在提供的内容。完成后通过 tailnet 地址
   检查 `/v1/health`。如果你在容器里，无法运行 Docker 或 Tailscale，就把按这台
   机器填好的命令给我，等我说已经运行了再继续。如果 Hermes 运行在容器里，
   还要从容器内部确认 ntfy 的地址能解析，并且有响应。

5. 最后告诉我在手机上要做什么，并填好真实地址：安装 ntfy 应用；如果用的是
   我自己的服务器，在 ntfy 的设置里把它设为默认服务器；然后在 Talaria 中打开
   “设置”→“通知”→“实时通知”并开启（如果原本就开着，先关再开）。
   提醒我不要手动订阅主题。
   然后主动提出运行 `hermes send -t push "test"`，并在 gateway 日志里查找
   `talaria-notify: sent to <host>` 这一行，确认它走的是哪台服务器。
```

## 工作原理

```
Hermes 完成一个定时任务或一条回复
  -> Hermes Mobile 插件通过 loopback 把通知发给这个插件
  -> 这个插件为每台已注册的设备加密通知（Web Push，RFC 8291），再发到
     该设备的 ntfy 端点
  -> 设备上的 ntfy 应用把它交给 Talaria，由 Talaria 解密并发出通知
```

- 插件只监听 `127.0.0.1:8377`。不向网络开放任何东西，只发出对外的请求。
- 这个监听器只响应 Hermes 主机上的程序。它会拒绝由网页发出的请求（带有 `Origin`，或者 `Host` 不是 `127.0.0.1:8377` 或 `localhost:8377`）、经过代理的请求（`X-Forwarded-…`、`Forwarded` 或 `Via`），以及插件自己发出的请求，这样设备的端点就无法把通知再引回来。不要在它前面放代理。
- Hermes 发送通知的地址以一个随机令牌结尾。令牌在首次使用时生成，保存在 `plugin-data/talaria-notify/relay-token` 中，只有你能读取。不带令牌的请求会得到 `404`，因此这台机器上其他用户运行的程序无法让任何东西发到你的设备，也无从得知有哪些设备、推送结果如何。你自己运行的程序能读取这个文件，就像它们能读取你 Hermes 主目录里的其他内容一样。
- 以上只在 Hermes 占用着这个端口时成立。如果有程序抢在 Hermes 之前监听 `127.0.0.1:8377`，或者在 gateway 停止期间监听，Hermes 发往那里的内容就会被它收到：带令牌的地址，以及经 Hermes 加密的通知，后者它无法读取。这时插件会在日志中说明（`port 8377 is held by a program that does not answer as this plugin's relay`），`doctor` 也会失败。这台机器上的任何程序还可以让监听器一直忙碌，使通知只能靠应用自己的检查送达，也就是延迟到达。在与你不信任的人共用的机器上，请让 gateway 保持运行，并在通知停止时查看 `doctor`。
- 除了通知的类型，它不读取内容，原样转发 Hermes Mobile 插件发来的东西。通知的文字已经由 Hermes 用只有你的设备持有的密钥加密，并且还会为每台设备再加密一次。
- 有哪些通知、任务在什么情况下保持静默，由 Hermes Mobile 插件决定，不由这个插件决定。
- 设备通过受 Hermes 登录保护的路由注册。注册信息保存在 Hermes 主目录的 `plugin-data/talaria-notify/devices.json` 中，只有你能读取，其中包含每台设备的推送端点和公钥。
- 删除 `relay-token` 会生成一个新的令牌。之后每个配置文件都需要重新配对，与“安装”一节所说的那次更新之后一样。
- 日志只记录推送服务器的主机名和结果，绝不记录端点、密钥或任何文字。

## 限制

- **`ntfy.sh` 免费使用时有每日消息上限。** 每条通知在每台设备上各计一次。达到上限后插件不会重试；应用自己的检查稍后仍会把报告带来。要保持在上限以内，可以在应用里选择设备接收哪几类通知，或者自建 ntfy 服务器。
- **没有在 Windows 上试过。** 监听器在那里会独占端口，但还没有在上面实际运行过。
- **同一个配置文件不能同时与官方的 Hermes Mobile 应用配对。** Hermes 为每个配置文件只保留一个中继地址。
- **在 `plugins.isolation: host` 下完全没有推送通知**，因为 Hermes Mobile 插件本身在那里无法运行。
- 每次尝试推送的总时限是 10 秒，包含查询服务器名称、建立连接、发送推送和读取响应。遇到连接不上、超时、`408`、可重试的 `5xx` 或名称查询名额已满等暂时性问题时，只要队列有空位，最多可重试三次。三次重试分别安排在前一次失败后的 1、2、4 秒，与首次尝试分开执行，同时最多四个。如果三次都重试且无需排队，每次都立即出错约需 7 秒，每次都超时约需 47 秒。重试结束后如果仍未送达，就丢弃发给该设备的这条通知。名称查询名额已满不会增加设备的失败次数。
- Hermes 停止或卸载插件时，排队的推送会被丢弃，正在发送的推送也可能中断。Talaria 之后会通过自己的检查取得报告。
- 设备上的 ntfy 应用没有连接到 ntfy 时（已卸载，或尚未设置好），ntfy 会返回 `507`。这种情况不会重试，注册也会保留。
- 连续五条通知都没有送达的设备，会从每次都尝试改为每 15 分钟尝试一次，直到有一条推送送达为止；状态路由会显示这一点，`doctor` 也会注明。这次检查在排队或进行中时，其他通知会跳过该设备。连续 30 天没有成功，它的注册就会被移除；推送服务器表示端点已不存在（`404`、`410`）时则立即移除。应用下次同步时会自行重新注册。无法加密或被 `allow_http_endpoints` 阻止的推送不计入这些限制。
- 通知太长、一条推送放不下时（约 4 KB），会换成一条不含正文的简短消息。Talaria 不会为这条消息显示任何东西；稍后由它自己的检查把报告带来。
- 每个配置文件最多 16 台设备，有设备的配置文件最多 64 个。
- `doctor` 显示中继启动后，每条现有注册的最新推送结果，以及所有配置文件中最近 32 条自动移除的原因。重新注册会清除之前的结果。
- 中继在首次发送和每次重试前都会检查注册信息。如果注册已移除或替换，或者设备仍在冷却期内，中继就会跳过该设备。如果使用同一注册信息的测试推送成功，排队中的通知仍会发出。更新后，如果控制台仍在运行旧版代码，请先重启再注册。旧版在同一秒内写入两条内容完全相同的注册时，中继无法区分。
- 万一 `devices.json` 损坏，就不会转发任何东西，每次有通知时日志都会记录这一点，`doctor` 也会失败。下一台前来注册的设备会开始一个新文件；插件会把旧文件留在旁边并改名为 `devices.json.corrupt`，不会覆盖它。旧文件里的设备需要把实时通知关掉再打开。无法打开的 `devices.json` 或 `relay-token`（所有者或权限被改动过）会保持原样，并以同样的方式报告：把权限改对即可，不需要重新配对。文件损坏时，删除设备会返回错误，并把文件留在原处。

## 设置

在顶层 Hermes 主目录的 `config.yaml` 中，位于 `plugins.entries.talaria-notify.settings` 下：

| 键 | 默认值 | 含义 |
|---|---|---|
| `port` | `8377` | 中继使用的 loopback 端口 |
| `private_inbox` | `false` | 允许 `talaria-cli` 发送 Android 私人收件箱提醒，不含消息正文或标题。配对后用 `talaria push NAME CODE` 启用，`talaria push NAME off` 停用。 |
| `allow_http_endpoints` | `false` | 也发送到 `http://` 端点：没有 TLS 的自建 ntfy |

使用 `ntfy.sh` 时没有任何东西需要设置：它的端点本来就是 `https://`，Hermes 也不需要为这个插件准备证书。

修改 `port` 后要重启 Hermes：监听器这时才会迁过去，各个应用会在下次同步时用新地址重新配对。`allow_http_endpoints` 在每次发送时读取：关掉之后，插件就不再发送到它开着时注册的 `http://` 端点。无法使用的设置（端口不在 1024 到 65535 之间、配置无法读取）会改用默认值，并且 `doctor` 会一直失败，直到改正为止。

## 在 Tailscale 上自建 ntfy 服务器

**TL;DR**：在 Hermes 旁边运行 ntfy，把它放到 `tailscale serve` 后面以获得 HTTPS，再让 ntfy 应用指向它。插件不需要为此做任何设置。

可选。在 tailnet 内有一台 ntfy 服务器，通知就完全不会离开你自己的网络，也与 `ntfy.sh` 及其限制无关。这个插件不需要为此做任何改动：ntfy 应用交给 Talaria 哪个端点，它就发到哪个端点。

需要做的事：

1. **运行 ntfy**：在 tailnet 内的一台机器上运行，用 Hermes 主机本身就可以。参见 [ntfy 的安装指南](https://docs.ntfy.sh/install/)。
2. **通过 Tailscale 为它提供 HTTPS**，这样就符合插件的默认设置（只发送到 `https://` 端点）。为 tailnet 开启 MagicDNS 和 HTTPS 证书后，[`tailscale serve`](https://tailscale.com/kb/1312/serve) 会把 ntfy 的端口放到 `https://<machine>.<tailnet>.ts.net` 后面，并带有真正的证书。
3. **设置 ntfy 的 `base-url`**：设为那个地址，并加上 `behind-proxy: true`。设备拿到的端点是根据 `base-url` 拼出来的；设错的话，Hermes 会被引到一个它访问不到的地址。
4. **如果你开启了 ntfy 的访问控制**，要允许任何人向 UnifiedPush 的主题发布：`ntfy access '*' 'up*' write-only`。主题名称就是秘密，和 `ntfy.sh` 上一样。
5. **在每台设备的 ntfy 应用中**，把那个地址设为默认服务器，再把 Talaria 的实时通知关掉再打开，让每台设备在你的服务器上注册端点。

### 示例：Docker 中的 ntfy 配合 tailscale serve

**TL;DR**：在 Hermes 主机上运行三条命令，在手机上改两项设置。

这是这个插件实际用过的一种配置：Hermes 直接安装在 Mac 上，ntfy 运行在同一台机器的 Docker 中，手机在同一个 tailnet 里。把 `<machine>.<tailnet>.ts.net` 换成这台机器的 tailnet 名称（`tailscale status` 会显示），把 `8447` 换成 `tailscale serve status` 尚未列出的任意 HTTPS 端口。

```sh
# 1. ntfy，只监听 loopback，并告诉它设备会使用哪个地址
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. 只在 tailnet 内提供 HTTPS，使用 Tailscale 的证书
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. 通过手机将要使用的地址检查
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

在手机上，保持 Tailscale 连接的情况下：

1. 在 ntfy 应用中：右上角的菜单 →“设置”（Settings）→“默认服务器”（Default server），填入 `https://<machine>.<tailnet>.ts.net:8447`。不要手动订阅主题：那不会改变默认服务器，而且 Talaria 会创建自己的主题。
2. 在 Talaria 中：“设置”→“通知”→“实时通知”。把它打开，如果原本就开着，先关再开，让设备在你的服务器上注册。之后 ntfy 的列表里会多出一个 Talaria 的条目。

3. 可选：对于不是 `ntfy.sh` 的服务器，ntfy 应用会建议改用 WebSocket，以便更省电。接受它的提示（“Use WebSockets”），或者在“设置”（Settings）→“高级”（Advanced）→“连接协议”（Connection protocol）中设置。服务器端不需要任何改动：`tailscale serve` 会让 WebSocket 直接通过（通过 tailnet 地址访问时，`/<topic>/ws` 会返回 `101 Switching Protocols`）。如果之后应用报告连接错误，把同一项设置改回去。

要确认通知走了哪里，在 Hermes gateway 的日志中查找插件的这一行：`talaria-notify: sent to <host>: HTTP 200`。如果它写的还是 `ntfy.sh`，说明设备还没有在你的服务器上注册。

这里的服务器不需要登录：tailnet 中的任何设备都能发布和订阅，主题名称就是秘密，和 `ntfy.sh` 上一样。从 tailnet 外面什么都访问不到，因为 `tailscale serve`（不同于 `tailscale funnel`）只在 tailnet 内提供。插件的 `allow_http_endpoints` 保持 `false`：地址是 `https://`。

要撤销：`tailscale serve --https=8447 off` 和 `docker rm -f ntfy`。

没有试过：Docker 容器中的 Hermes 访问 tailnet 地址。

### 需要了解的事

- **使用哪台服务器由设备决定，而不是插件。** 插件会发送到每台设备注册时使用的端点。更换服务器要在 ntfy 应用中操作，再从 Talaria 重新注册；更新或重启插件不会迁移任何东西。
- **每台设备都必须一直连着 Tailscale。** 没有连接期间收不到推送；Talaria 自己的检查稍后仍会把报告带来。Android 同一时间只能运行一个 VPN。
- **Hermes 主机必须能访问 ntfy 的地址。** Hermes 运行在 Docker 容器中时，要从容器内部确认 tailnet 名称能解析，并且有响应。
- 对于不是 `ntfy.sh` 的服务器，ntfy 应用会自己保持一条连接，连接期间会显示一条常驻通知。
- 不用 HTTPS 的话，用设置 `allow_http_endpoints: true` 代替第 2 步。Tailscale 本来就会加密连接，每条通知也会为它的设备另行加密。

## 这个插件依赖什么

它位于 Hermes 自己的 Hermes Mobile 插件之后，依赖那个插件目前在做、却没有为第三方写入文档的两件事：它接受 loopback `http://` 上的中继，以及它发往那里的内容的格式。只要其中一项改变，实时通知就会停止，Talaria 会退回到自己的检查，直到这个插件更新为止。

这个插件会从 Hermes 内部启动一个小型的 HTTP 监听器。Hermes 的插件文档既没有提供这种做法，也没有禁止。

## 面向应用开发者

这个插件没有绑定 Talaria。任何能接收 UnifiedPush 的 app 都能收到同样的通知：

1. 向 UnifiedPush distributor（例如 ntfy）注册，拿到 endpoint 和它的 Web Push 密钥。
2. 通过 Hermes 登录后的路由，把设备登记到这个插件。
3. 用这个插件 status 路由给出的 relay 地址，把 profile 和 Hermes Mobile 插件配对。保存它返回的 `install_id` 和 `preview_key`。
4. 每条推送先解开 Web Push，再用 `preview_key` 打开封装的部分。没有封装部分的消息直接丢弃。

路由、步骤和消息格式写在 [docs/protocol.md](protocol.md) 中。

动手之前要知道：

- **不支持浏览器推送。** 推送不带 VAPID 头，而浏览器的推送服务需要它，所以网页无法通过浏览器自身的推送收到通知。
- **只试过 ntfy** 这一个 distributor。UnifiedPush 的 distributor 有 Android 和 Linux 版，iOS 没有。
- **一个 profile 只有一个 relay。** 通过这个插件配对的 profile 就不再与官方 Hermes Mobile app 配对，反之亦然。

## 开发

```sh
python -m pytest --no-skips    # 需要 pytest、cryptography、fastapi 和 httpx；缺少后两个时，路由测试会被跳过
```

每个 pull request 都会在 GitHub 上运行同样的测试（`.github/workflows/test.yml`）。提交修改代码的 PR 之前，先运行 pytest，并在 Hermes 0.23.6 和 1.0.0 上测试。在每个版本上安装插件、运行 `hermes talaria-notify doctor`，再用 `hermes send -t push "test"` 向一台注册在本地推送服务器上的设备发送一条测试通知。

修改代码时哪些事必须保持不变，见 [AGENTS.md](../AGENTS.md)。

## 项目状态

版本 0.2.0。私人收件箱的到件提醒默认关闭。目前在一部 Android 手机上用过，分别经由 `ntfy.sh` 和放在 Tailscale 后面的自建 ntfy（[上面的示例](#示例docker-中的-ntfy-配合-tailscale-serve)），也对着本地的推送服务器用过。

## 致谢

Talaria 的灵感来自 kaishi00 开发的 iOS 客户端 [hermes-conduit](https://github.com/kaishi00/hermes-conduit)。它是独立的项目，对照 Hermes 原生 API 从零实现：没有共用 hermes-conduit 的代码，也不兼容 Conduit 的插件和协议。名字取自 Hermes 脚上那双带翅膀的凉鞋。[Hermes Agent](https://github.com/NousResearch/hermes-agent) 由 Nous Research 开发。推送经由 [UnifiedPush](https://unifiedpush.org) 和 [ntfy](https://ntfy.sh) 传送。

## 许可证

采用 [MIT](../LICENSE) 许可证，与 [hermes-conduit](https://github.com/kaishi00/hermes-conduit) 相同。这个插件不附带任何第三方代码：它使用 Hermes 自带的 `cryptography` 和 FastAPI 软件包。
