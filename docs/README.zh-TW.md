<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Talaria 的即時通知**

[Hermes Agent](https://github.com/NousResearch/hermes-agent) 的外掛，通知一產生就送到 [Talaria](https://github.com/0t2/hermes-talaria-android) Android App。<br>
沒有自己的伺服器：它在你原本在跑的 Hermes 裡面執行。

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;<b>繁體中文</b>&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[安裝](#安裝) · [更新紀錄](../CHANGELOG.md) · [Talaria Android 版](https://github.com/0t2/hermes-talaria-android) · [Talaria 網頁版](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**重點**

- Hermes 上裝一個外掛，手機上裝 ntfy App，在 Talaria 裡打開一個開關：通知從晚幾分鐘變成幾秒內送達。
- 不用另外跑任何東西。推播預設走公開的 `ntfy.sh`，它看到的永遠只是加密過的訊息。
- 選用：在 tailnet 裡架自己的 ntfy 伺服器，這樣沒有東西會離開你的網路，也沒有每日上限。
- 不確定選哪個？把[下面的提示詞](#讓你的-hermes-來設定)交給你的 Hermes：它會查看你的環境，建議其中一種。

> [!NOTE]
> Talaria 是非官方客戶端，並非由 Nous Research 製作、背書或支援。

沒有這個外掛，Talaria 也能用：它會自己檢查排程的回報和回覆完成了沒，只是會晚幾分鐘。在你的 Hermes 上裝了這個外掛之後，通知會在幾秒內送到你註冊的每一台裝置。

## 要安裝什麼

- **在 Hermes 主機上**：這個外掛。它在 Hermes 裡面執行，不用另外啟動其他服務。
- **在每支手機或平板上**：[ntfy](https://ntfy.sh) App，由它接收推播，再交給 Talaria。
- **不用自己的伺服器。** 推播預設走公開的 `ntfy.sh`，它看到的永遠只是加密過的訊息。要不要架自己的 ntfy 伺服器由你決定。

目前只支援 ntfy。Talaria 使用 [UnifiedPush](https://unifiedpush.org)，所以其他分發 App 也許能用，但都沒有測試過。

傳送推播有兩種方式：

| | TL;DR | 適合的情況 |
|---|---|---|
| **`ntfy.sh`**（預設） | 不用跑也不用設定任何東西。有每日訊息上限。 | 想要維護的東西越少越好，或手機不在 tailnet 裡。 |
| **[Tailscale 上自架的 ntfy](#在-tailscale-上自架-ntfy-伺服器)** | 一個容器加一行 `tailscale serve`。沒有上限，也沒有東西會離開你的網路。手機必須一直連著 Tailscale。 | Hermes 主機和你的手機已經在同一個 tailnet 裡。 |

## 安裝

**TL;DR**：在 Hermes 主機上執行兩個指令，再到 App 裡打開一個開關。

Talaria Notify 支援 Hermes 0.23.6 和 1.0.0，並在這兩個版本上測試。它需要啟用 Hermes Mobile 外掛（`hermes-mobile-app-connector`）。只要下載得到，Hermes 預設就會安裝並啟用它。

Hermes 0.23.6 是從線上的外掛目錄取得這個 connector 的條目，所以全新的離線安裝不會有 connector。Hermes 1.0.0 把這個條目放進了內建的目錄，但全新安裝時仍然需要下載外掛本身。

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

Hermes 直接裝在主機上或跑在 Docker 容器裡，都是同樣這兩個指令。不需要重新啟動。

在終端機裡執行時，安裝的最後會出現一個選單，列出外掛的兩項設定。選 **Done**（或按 `q`）：除非你架的 ntfy 伺服器沒有 TLS，否則預設值就是對的。

接著在每台裝置的 Talaria 裡：「設定」→「通知」→「即時通知」。裝置註冊之後，`hermes send -t push "test"` 會送出一則通知走完整條路徑，不會呼叫模型。

Android 的「即時進度」預設關閉。每台裝置可分別開啟，靜默接收 Hermes Mobile 的 `/activity` 更新。這些更新會消耗推播額度。舊版外掛仍可傳送一般通知。

要更新：`hermes plugins update talaria-notify`。Hermes 0.23.6 會自己重新載入外掛並告訴你；如果它改成要求重新啟動，就執行 `hermes gateway restart`（dashboard 如果是另外跑的，也要重新啟動）。

如果原本裝的是中繼位址還沒帶 token 的版本（見 [CHANGELOG.md](../CHANGELOG.md)），更新後一定要重新啟動閘道，另外跑的 dashboard 也要：在那之前，Hermes 交給各個 App 的仍然是舊位址，而更新後的中繼已經不回應那個位址。重新啟動之後，每個設定檔都要重新配對。Talaria 下次同步時會自己做；打開 App，或把即時通知關掉再打開，則會馬上做。在裝置完成配對之前，通知靠 App 自己的檢查送達，會晚幾分鐘。

要移除：先在 App 裡關掉即時通知，再執行 `hermes plugins remove talaria-notify`，然後重新啟動 Hermes（`hermes gateway restart`，另外跑的 dashboard 也要）。Hermes 卸載外掛時，外掛就會停止監聽；遇到不會卸載它的 Hermes，重新啟動可以確保它停下來。留下來的是最上層 Hermes 主目錄裡的 `plugin-data/talaria-notify/`：`devices.json`（每台裝置的推播端點和公鑰）、`relay-token`，以及 `devices.json.lock`（檔案如果損壞過，還會有 `devices.json.corrupt`）。外掛移除之後，再把這個資料夾刪掉。之所以要先處理 App，是因為還在配對中的設定檔會把中繼位址留在 Hermes 裡，而那個位址已經沒有東西會回應。

### 讓你的 Hermes 來設定

**TL;DR**：把這段貼到和你的 Hermes 的對話裡。它會檢查你的環境、安裝外掛、依你的環境推薦一種推播伺服器，並在執行任何 Hermes 以外的動作之前等你回答。

```text
在這個 Hermes 上替 Talaria 設定即時通知。先讀
https://github.com/0t2/hermes-talaria-notify 的 README，再依照下面的步驟進行。
凡是會更動這台機器上 Hermes 以外的東西，都要先問我。

1. 檢查下列項目，並告訴我結果：
   - 你的 Hermes 版本（外掛在 0.23.6 和 1.0.0 上測試過），以及
     `hermes-mobile-app-connector` 外掛有沒有啟用；
   - 你是直接跑在主機上，還是在 Docker 容器裡；
   - 這台機器有沒有 Tailscale（`tailscale status`）和 Docker（`docker version`）；
   - 這裡是不是已經有 ntfy 伺服器在跑。

2. 安裝外掛：`hermes plugins install 0t2/hermes-talaria-notify --enable`，再執行
   `hermes talaria-notify doctor`。把 doctor 印出來的內容給我看。安裝時如果跳出
   設定選單，維持預設值。不要更改 Hermes 的其他任何設定。

3. 推薦一種傳送推播的方式，用兩三句話說明，並點出你在步驟 1 查到的情況，
   然後等我回答：
   - 公開的 `ntfy.sh`：不用跑任何東西，有每日訊息上限，手機只要能上網就行。
     這台機器沒有 Tailscale 或沒有 Docker，或我想要維護的東西越少越好時，
     推薦這個。
   - 在我的 tailnet 裡架自己的 ntfy：一個容器加一行 `tailscale serve`，沒有上限，
     沒有東西會離開我的網路，但手機必須一直連著 Tailscale。這台機器在 tailnet
     裡而且有 Docker 可用時，推薦這個，並問我手機是不是在同一個 tailnet。
   - 自己的 ntfy 但不用 HTTPS：只有我開口要求時才做。它需要外掛設定
     `allow_http_endpoints: true`。

4. 如果我選自己的 ntfy，照 README 的
   "Example: ntfy in Docker behind tailscale serve" 做。先看 `tailscale serve status`，
   挑一個沒被占用的 HTTPS 連接埠，已經在提供的東西不要動。完成後，透過 tailnet
   位址檢查 `/v1/health`。如果你在容器裡，沒辦法執行 Docker 或 Tailscale，就把
   依這台機器填好的指令給我，等我說執行過了再繼續。如果 Hermes 跑在容器裡，
   也要從容器裡面確認 ntfy 的位址解析得到，而且有回應。

5. 最後告訴我在手機上要做什麼，並填上實際的位址：安裝 ntfy App；如果用的是
   我自己的伺服器，在 ntfy 的設定裡把它設成預設伺服器；然後在 Talaria 開啟
   「設定」→「通知」→「即時通知」並打開它（原本就開著的話，關掉再打開）。
   提醒我不要手動訂閱主題。
   接著問我要不要執行 `hermes send -t push "test"`，並在閘道的 log 裡找
   `talaria-notify: sent to <host>` 這一行，確認它走的是哪一台伺服器。
```

## 運作方式

```
Hermes 完成一個排程工作或一則回覆
  -> Hermes Mobile 外掛把通知送到這個外掛（走 loopback）
  -> 這個外掛替每台已註冊的裝置加密通知（Web Push，RFC 8291），再送到
     該裝置的 ntfy 端點
  -> 裝置上的 ntfy App 把它交給 Talaria，由 Talaria 解密並發出通知
```

- 外掛只監聽 `127.0.0.1:8377`。不會對網路開放任何東西，只會發出對外的請求。
- 這個監聽器只回應 Hermes 主機上的程式。它會拒絕由網頁發出的請求（帶有 `Origin`，或 `Host` 不是 `127.0.0.1:8377` 或 `localhost:8377`）、經過代理而來的請求（`X-Forwarded-…`、`Forwarded` 或 `Via`），以及外掛自己送出的請求，這樣裝置的端點就沒辦法把通知再導回來。不要在它前面放代理。
- Hermes 送通知的位址結尾是一個隨機 token，第一次使用時產生，存在 `plugin-data/talaria-notify/relay-token`，只有你讀得到。沒帶 token 的請求會得到 `404`，所以這台機器上其他使用者執行的程式沒辦法讓任何東西送到你的裝置，也不會得知有哪些裝置、推播的結果如何。你自己執行的程式讀得到那個檔案，就像它們讀得到你 Hermes 主目錄裡的其他東西一樣。
- 以上只在 Hermes 占著這個連接埠時成立。如果有程式比 Hermes 先監聽 `127.0.0.1:8377`，或在閘道停止時監聽，Hermes 送到那裡的東西就會被它收走：帶著 token 的位址，以及 Hermes 加密過的通知，後者它讀不了。這時外掛會在 log 裡說明（`port 8377 is held by a program that does not answer as this plugin's relay`），`doctor` 也會失敗。這台機器上的任何程式也都能讓監聽器忙不過來，使通知改由 App 自己的檢查送達，也就是晚到。在和你不信任的人共用的機器上，讓閘道保持執行，通知停掉時看一下 `doctor`。
- 除了通知的種類之外，它不讀取內容，原樣轉送 Hermes Mobile 外掛送來的東西。通知的文字已經由 Hermes 用只有你的裝置持有的金鑰加密，並且會替每台裝置再加密一次。
- 有哪些通知、工作在什麼情況下不出聲，是由 Hermes Mobile 外掛決定的，不是這裡。
- 裝置透過受 Hermes 登入保護的路由註冊。註冊資料存在 Hermes 主目錄的 `plugin-data/talaria-notify/devices.json`，只有你讀得到，內容是每台裝置的推播端點和公鑰。
- 刪除 `relay-token` 會產生一個新的。之後每個設定檔都要重新配對，和「安裝」裡提到的那次更新之後一樣。
- Log 只記錄推播伺服器的主機名稱和結果，絕不記錄端點、金鑰或任何文字。

## 限制

- **`ntfy.sh` 免費使用時有每日訊息上限。** 每則通知在每台裝置各算一次。達到上限時外掛不會重試；App 自己的檢查之後仍會把回報帶來。想維持在上限以內，可以在 App 裡選擇裝置要收哪幾類通知，或是架自己的 ntfy 伺服器。
- **沒有在 Windows 上試過。** 監聽器在那裡會獨占連接埠，但還沒有在上面實際執行過。
- **同一個設定檔不能同時和官方的 Hermes Mobile App 配對。** Hermes 每個設定檔只保留一個中繼位址。
- **在 `plugins.isolation: host` 底下完全沒有推播通知**，因為 Hermes Mobile 外掛本身在那裡無法執行。
- 每次嘗試推播的總時限是 10 秒，包含查詢伺服器名稱、建立連線、送出推播和讀取回應。遇到連不上、逾時、`408`、可重試的 `5xx` 或名稱查詢名額已滿等暫時性問題時，只要佇列有空位，最多可重試三次。三次重試分別排在前一次失敗後的 1、2、4 秒，和第一次嘗試分開執行，同時最多四個。如果三次都重試且不必排隊，每次都立即出錯約需 7 秒，每次都逾時約需 47 秒。重試結束後如果仍未送達，就捨棄要送給該裝置的這則通知。名稱查詢名額已滿不會增加裝置的失敗次數。
- Hermes 停止或卸載外掛時，排隊中的推播會被丟棄，正在傳送的推播也可能中斷。Talaria 之後會透過自己的檢查取得回報。
- 裝置的 ntfy App 沒有連上 ntfy 時（已解除安裝，或還沒設定好），ntfy 會回 `507`。這種情況不會重試，註冊也會保留。
- 連續五則通知都沒送到的裝置，會從每次都試改成每 15 分鐘試一次，直到有一則推播送達為止；狀態路由會顯示這一點，`doctor` 也會註明。這次檢查還在排隊或進行中時，其他通知會略過該裝置。連續 30 天沒有成功，它的註冊就會被移除；推播伺服器回報端點已經不存在（`404`、`410`）時則立刻移除。App 下次同步時會自己重新註冊。無法加密或被 `allow_http_endpoints` 阻擋的推播不計入這些限制。
- 通知太長、一則推播放不下時（約 4 KB），會換成一則不含內文的簡短訊息。Talaria 不會為這則訊息顯示任何東西；之後由它自己的檢查把回報帶來。
- 每個設定檔最多 16 台裝置，有裝置的設定檔最多 64 個。
- `doctor` 顯示中繼啟動後，每筆現有註冊的最新推播結果，以及所有設定檔中最近 32 筆自動移除的原因。重新註冊會清除先前的結果。
- 中繼在首次傳送和每次重試前都會檢查註冊資料。若註冊已移除或替換，或裝置仍在冷卻期內，中繼就會跳過該裝置。若使用同一筆註冊資料的測試推播成功，排隊中的通知仍會送出。更新後，若 dashboard 仍在執行舊版程式，請先重新啟動再註冊。舊版在同一秒內寫入兩筆內容完全相同的註冊時，中繼無法區分。
- 萬一 `devices.json` 損壞，就不會轉送任何東西，每次有通知時 log 都會記下這件事，`doctor` 也會失敗。下一台來註冊的裝置會開始一個新檔案；外掛會把舊檔留在旁邊、改名為 `devices.json.corrupt`，不會覆寫它。舊檔裡的裝置需要把即時通知關掉再打開。打不開的 `devices.json` 或 `relay-token`（擁有者或權限被改過）會維持原狀，並以同樣的方式回報：把權限改對即可，不需要重新配對。檔案損壞時，刪除裝置會回傳錯誤，並把檔案留在原處。

## 設定

在最上層 Hermes 主目錄的 `config.yaml` 裡，位於 `plugins.entries.talaria-notify.settings` 底下：

| 鍵 | 預設值 | 意義 |
|---|---|---|
| `port` | `8377` | 中繼使用的 loopback 連接埠 |
| `private_inbox` | `false` | 允許 `talaria-cli` 發送 Android 私人收件匣提醒，不含訊息正文或標題。配對後用 `talaria push NAME CODE` 啟用，`talaria push NAME off` 停用。 |
| `allow_http_endpoints` | `false` | 也送到 `http://` 端點：沒有 TLS 的自架 ntfy |

使用 `ntfy.sh` 時不用設定任何東西：它的端點本來就是 `https://`，Hermes 也不需要為這個外掛準備憑證。

改了 `port` 之後要重新啟動 Hermes：監聽器這時才會搬過去，各個 App 會在下次同步時用新位址重新配對。`allow_http_endpoints` 每次傳送時都會讀取：關掉之後，外掛就不再送到它開著時註冊的 `http://` 端點。無法使用的設定（連接埠不在 1024 到 65535 之間、設定讀不出來）會改用預設值，而且 `doctor` 會一直失敗，直到改正為止。

## 在 Tailscale 上自架 ntfy 伺服器

**TL;DR**：在 Hermes 旁邊跑 ntfy，放到 `tailscale serve` 後面取得 HTTPS，再把 ntfy App 指向它。外掛不需要為此做任何設定。

選用。在 tailnet 裡有一台 ntfy 伺服器，通知就完全不會離開你自己的網路，也和 `ntfy.sh` 及它的限制無關。這個外掛不需要為此做任何更動：ntfy App 交給 Talaria 哪個端點，它就送到哪個端點。

需要做的事：

1. **執行 ntfy**：在 tailnet 裡的一台機器上跑，用 Hermes 主機本身就可以。見 [ntfy 的安裝說明](https://docs.ntfy.sh/install/)。
2. **透過 Tailscale 替它加上 HTTPS**，這樣就符合外掛的預設（只送到 `https://` 端點）。tailnet 開啟 MagicDNS 和 HTTPS 憑證之後，[`tailscale serve`](https://tailscale.com/kb/1312/serve) 會把 ntfy 的連接埠放到 `https://<machine>.<tailnet>.ts.net` 後面，並附上真正的憑證。
3. **設定 ntfy 的 `base-url`**：設成那個位址，並加上 `behind-proxy: true`。裝置拿到的端點是用 `base-url` 組出來的；設錯的話，Hermes 會被送到一個它連不到的位址。
4. **如果你開啟了 ntfy 的存取控制**，要讓任何人都能發布到 UnifiedPush 的主題：`ntfy access '*' 'up*' write-only`。主題名稱就是秘密，和 `ntfy.sh` 上一樣。
5. **在每台裝置的 ntfy App 裡**，把那個位址設成預設伺服器，再把 Talaria 的即時通知關掉再打開，讓每台裝置在你的伺服器上註冊端點。

### 範例：Docker 裡的 ntfy 搭配 tailscale serve

**TL;DR**：在 Hermes 主機上執行三個指令，在手機上改兩項設定。

這是這個外掛實際用過的一種配置：Hermes 直接裝在 Mac 上，ntfy 在同一台機器的 Docker 裡，手機在同一個 tailnet。把 `<machine>.<tailnet>.ts.net` 換成這台機器的 tailnet 名稱（`tailscale status` 會顯示），`8447` 換成 `tailscale serve status` 還沒列出的任何 HTTPS 連接埠。

```sh
# 1. ntfy，只監聽 loopback，並告訴它裝置會使用哪個位址
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. 只在 tailnet 內提供 HTTPS，使用 Tailscale 的憑證
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. 透過手機會使用的位址檢查
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

在手機上，連著 Tailscale 的情況下：

1. 在 ntfy App 裡：右上角的選單 →「設定」（Settings）→「預設伺服器」（Default server），填入 `https://<machine>.<tailnet>.ts.net:8447`。不要手動訂閱主題：那不會改變預設伺服器，而且 Talaria 會建立自己的主題。
2. 在 Talaria 裡：「設定」→「通知」→「即時通知」。把它打開，原本就開著的話關掉再打開，讓裝置在你的伺服器上註冊。之後 ntfy 的清單裡會多出一個 Talaria 的項目。

3. 選用：對不是 `ntfy.sh` 的伺服器，ntfy App 會建議改用 WebSocket，比較省電。接受它的提示（「Use WebSockets」），或到「設定」（Settings）→「進階」（Advanced）→「連線協定」（Connection protocol）設定。伺服器端什麼都不用改：`tailscale serve` 會讓 WebSocket 通過（透過 tailnet 位址，`/<topic>/ws` 會回應 `101 Switching Protocols`）。如果之後 App 回報連線錯誤，把同一項設定改回去。

要確認通知走了哪裡，在 Hermes 閘道的 log 裡找外掛的這一行：`talaria-notify: sent to <host>: HTTP 200`。如果它寫的還是 `ntfy.sh`，表示裝置還沒有在你的伺服器上註冊。

這裡的伺服器不需要登入：tailnet 裡的任何裝置都能發布和訂閱，主題名稱就是秘密，和 `ntfy.sh` 上一樣。從 tailnet 外面什麼都連不到，因為 `tailscale serve`（不同於 `tailscale funnel`）只在 tailnet 內提供。外掛的 `allow_http_endpoints` 維持 `false`：位址是 `https://`。

要復原：`tailscale serve --https=8447 off` 和 `docker rm -f ntfy`。

沒有試過：Docker 容器裡的 Hermes 連到 tailnet 位址。

### 需要知道的事

- **使用哪台伺服器由裝置決定，不是外掛。** 外掛會送到每台裝置註冊時用的端點。換伺服器要在 ntfy App 裡做，再從 Talaria 重新註冊；更新或重新啟動外掛不會搬動任何東西。
- **每台裝置都必須一直連著 Tailscale。** 沒連上的期間收不到推播；Talaria 自己的檢查之後仍會把回報帶來。Android 一次只能跑一個 VPN。
- **Hermes 主機必須連得到 ntfy 的位址。** Hermes 在 Docker 容器裡時，要從容器裡面確認 tailnet 名稱解析得到，而且有回應。
- 對不是 `ntfy.sh` 的伺服器，ntfy App 會自己保持一條連線，連線期間會顯示一則常駐通知。
- 不用 HTTPS 的話，把步驟 2 換成設定 `allow_http_endpoints: true`。Tailscale 本來就會加密連線，每則通知也會替它的裝置另外加密。

## 這個外掛依賴什麼

它位在 Hermes 自己的 Hermes Mobile 外掛後面，依賴那個外掛目前有做、卻沒有為第三方寫成文件的兩件事：它接受 loopback `http://` 上的中繼，以及它送到那裡的內容格式。只要其中一項改變，即時通知就會停止，Talaria 會退回自己的檢查，直到這個外掛更新為止。

這個外掛會從 Hermes 內部啟動一個小型的 HTTP 監聽器。Hermes 的外掛文件既沒有提供這種做法，也沒有禁止。

## 給 App 開發者

這個外掛沒有綁定 Talaria。任何能收 UnifiedPush 的 app 都能收到同樣的通知：

1. 向 UnifiedPush distributor（例如 ntfy）註冊，拿到 endpoint 和它的 Web Push 金鑰。
2. 透過 Hermes 登入後的路由，把裝置登記到這個外掛。
3. 用這個外掛 status 路由給的 relay 位址，把 profile 和 Hermes Mobile 外掛配對。留下它回傳的 `install_id` 和 `preview_key`。
4. 每則推播先解開 Web Push，再用 `preview_key` 打開封住的部分。沒有封住部分的訊息就丟掉。

路由、步驟和訊息格式寫在 [docs/protocol.md](protocol.md)。

開始做之前要知道：

- **不支援瀏覽器推播。** 推播不帶 VAPID 標頭，而瀏覽器的推播服務需要它，所以網頁無法透過瀏覽器本身的推播收到通知。
- **只試過 ntfy** 這個 distributor。UnifiedPush 的 distributor 有 Android 和 Linux 版，iOS 沒有。
- **一個 profile 只有一個 relay。** 透過這個外掛配對的 profile 就不再和官方 Hermes Mobile app 配對，反過來也一樣。

## 開發

```sh
python -m pytest --no-skips    # 需要 pytest、cryptography、fastapi 和 httpx；少了後兩個，路由測試會被略過
```

每個 pull request 都會在 GitHub 上執行同樣的測試（`.github/workflows/test.yml`）。開 PR 修改程式碼之前，先跑 pytest，並在 Hermes 0.23.6 和 1.0.0 上測試。在每個版本上安裝外掛、執行 `hermes talaria-notify doctor`，再用 `hermes send -t push "test"` 送一則測試通知到一台註冊在本機推播伺服器上的裝置。

修改程式碼時哪些事必須維持不變，見 [AGENTS.md](../AGENTS.md)。

## 專案狀態

版本 0.2.0。私人收件匣的到件提醒預設關閉。目前在一支 Android 手機上用過，走過 `ntfy.sh`，也走過放在 Tailscale 後面的自架 ntfy（[上面的範例](#範例docker-裡的-ntfy-搭配-tailscale-serve)），另外也對本機的推播伺服器用過。

## 致謝

Talaria 的靈感來自 kaishi00 的 iOS 客戶端 [hermes-conduit](https://github.com/kaishi00/hermes-conduit)。它是獨立的專案，對照 Hermes 原生 API 從零實作：沒有共用 hermes-conduit 的程式碼，也不相容 Conduit 的外掛和通訊協定。名稱取自 Hermes 的飛翼涼鞋。[Hermes Agent](https://github.com/NousResearch/hermes-agent) 由 Nous Research 開發。推播經由 [UnifiedPush](https://unifiedpush.org) 和 [ntfy](https://ntfy.sh) 傳送。

## 授權

與 [hermes-conduit](https://github.com/kaishi00/hermes-conduit) 相同，採用 [MIT](../LICENSE) 授權。這個外掛沒有內含任何第三方程式碼：它使用 Hermes 隨附的 `cryptography` 和 FastAPI 套件。
