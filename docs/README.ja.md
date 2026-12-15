<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Talaria にリアルタイム通知を**

[Hermes Agent](https://github.com/NousResearch/hermes-agent) のプラグインです。通知が発生したその場で [Talaria](https://github.com/0t2/hermes-talaria-android) Android アプリに送ります。<br>
専用のサーバーはありません。すでに動かしている Hermes の中で動きます。

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;<b>日本語</b>&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[インストール](#インストール) · [変更履歴](../CHANGELOG.md) · [Talaria Android 版](https://github.com/0t2/hermes-talaria-android) · [Talaria ウェブ版](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**概要**

- Hermes にプラグインを 1 つ、スマートフォンに ntfy アプリを入れ、Talaria でスイッチを 1 つオンにするだけ。通知が数分後ではなく数秒で届きます。
- ほかに動かすものはありません。プッシュはデフォルトでは公開の `ntfy.sh` を経由しますが、そこから見えるのは暗号化されたメッセージだけです。
- 任意：tailnet 内に自前の ntfy サーバーを置けば、何も自分のネットワークの外に出ず、1 日あたりの上限もありません。
- どちらにするか迷ったら、[下のプロンプト](#自分の-hermes-に設定させる)を自分の Hermes に渡してください。環境を調べて、どちらかを提案します。

> [!NOTE]
> Talaria は非公式のクライアントです。Nous Research が開発、推奨、サポートしているものではありません。

Talaria はこのプラグインがなくても使えます。完了した定期タスクのレポートや返信をアプリが自分で確認するので、通知は数分遅れます。Hermes にこのプラグインをインストールすると、登録したすべてのデバイスに数秒で通知が届きます。

## インストールするもの

- **Hermes ホストに**：このプラグイン。Hermes の中で動くので、ほかに起動するサービスはありません。
- **スマートフォンやタブレットそれぞれに**：[ntfy](https://ntfy.sh) アプリ。プッシュを受け取り、Talaria に渡します。
- **自前のサーバーは不要です。** プッシュはデフォルトでは公開の `ntfy.sh` を経由しますが、そこから見えるのは暗号化されたメッセージだけです。自前の ntfy サーバーを動かすかどうかは任意です。

いまのところ対応しているのは ntfy だけです。Talaria は [UnifiedPush](https://unifiedpush.org) を使っているので、ほかの配信アプリでも動くかもしれませんが、どれもテストしていません。

プッシュを運ぶ方法は 2 つあります。

| | TL;DR | 向いている場合 |
|---|---|---|
| **`ntfy.sh`**（デフォルト） | 動かすものも設定するものもありません。1 日あたりのメッセージ数に上限があります。 | 管理するものをできるだけ減らしたい場合や、スマートフォンが tailnet にない場合。 |
| **[Tailscale 上の自前の ntfy](#tailscale-上の自前の-ntfy-サーバー)** | コンテナ 1 つと `tailscale serve` の 1 行。上限はなく、何もネットワークの外に出ません。スマートフォンは Tailscale に接続したままにする必要があります。 | Hermes ホストとスマートフォンがすでに同じ tailnet にある場合。 |

## インストール

**TL;DR**：Hermes ホストでコマンドを 2 つ実行し、アプリでスイッチを 1 つオンにします。

Talaria Notify は Hermes 0.23.6 と 1.0.0 に対応しており、両方のバージョンでテストしています。Hermes Mobile プラグイン（`hermes-mobile-app-connector`）が有効になっている必要があります。Hermes は、ダウンロードできる場合はデフォルトでこれをインストールして有効にします。

Hermes 0.23.6 はコネクタのエントリをオンラインのプラグインカタログから取得するため、オフラインで新規インストールした場合はコネクタがありません。Hermes 1.0.0 は同梱のカタログにエントリを含んでいますが、新規インストール時にプラグイン本体をダウンロードする必要があるのは変わりません。

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

Hermes をホストに直接インストールしている場合も、Docker コンテナ内で動かしている場合も、同じ 2 つのコマンドです。再起動は不要です。

ターミナルで実行すると、インストールの最後にプラグインの 2 つの設定のメニューが表示されます。**Done** を選ぶ（または `q` を押す）だけでかまいません。TLS なしの自前の ntfy サーバーを動かしているのでなければ、デフォルトのままで合っています。

続いて、各デバイスの Talaria で「設定」→「通知」→「リアルタイム通知」と進みます。デバイスを登録したら、`hermes send -t push "test"` で、モデルを呼び出さずに経路全体を通る通知を送れます。

更新するには `hermes plugins update talaria-notify` を実行します。Hermes 0.23.6 はプラグインを自動で再読み込みし、その旨を表示します。代わりに再起動を求められた場合は、`hermes gateway restart` を実行してください（ダッシュボードを別に動かしている場合は、そちらも再起動します）。

リレーのアドレスにトークンが付く前にインストールしたものから更新する場合（[CHANGELOG.md](../CHANGELOG.md) を参照）は、ゲートウェイと、別に動かしているダッシュボードの再起動が必ず必要です。再起動するまで、Hermes はアプリに古いアドレスを渡し続けますが、更新後のリレーはそのアドレスにはもう応答しません。再起動後は、プロファイルごとにペアリングをやり直す必要があります。Talaria は次の同期のときに自動でやり直します。アプリを開くか、リアルタイム通知をオフにしてからオンにすれば、すぐに行われます。デバイスがペアリングをやり直すまでは、通知はアプリ自身の確認によって数分遅れで届きます。

削除するには、まずアプリでリアルタイム通知をオフにし、次に `hermes plugins remove talaria-notify` を実行してから、Hermes を再起動します（`hermes gateway restart`。別に動かしているダッシュボードも同様です）。プラグインは、Hermes にアンロードされた時点で待ち受けをやめます。再起動するのは、アンロードしない Hermes でも確実に止めるためです。あとに残るのは、最上位の Hermes ホームにある `plugin-data/talaria-notify/` です。中身は `devices.json`（各デバイスのプッシュエンドポイントと公開鍵）、`relay-token`、`devices.json.lock` です（ファイルが壊れたことがあれば `devices.json.corrupt` もあります）。プラグインを削除したら、このフォルダを削除してください。アプリを先に操作するのは、ペアリングされたままのプロファイルがあると、もう何も応答しないリレーのアドレスが Hermes に残るためです。

### 自分の Hermes に設定させる

**TL;DR**：これを自分の Hermes とのチャットに貼り付けてください。環境を確認し、プラグインをインストールし、環境に合ったプッシュサーバーを勧め、Hermes の外で何かを実行する前にあなたの返事を待ちます。

```text
この Hermes で Talaria のリアルタイム通知を設定してください。まず
https://github.com/0t2/hermes-talaria-notify の README を読み、そのあと以下の手順を
順に進めてください。このマシンの Hermes 以外の部分を変更する操作は、事前に私に
確認してください。

1. 次の点を確認し、わかったことを教えてください。
   - Hermes のバージョン（プラグインは 0.23.6 と 1.0.0 でテストされています）と、
     `hermes-mobile-app-connector` プラグインが有効かどうか
   - ホスト上で動いているか、Docker コンテナ内で動いているか
   - このマシンに Tailscale（`tailscale status`）と Docker（`docker version`）が
     あるかどうか
   - ここですでに ntfy サーバーが動いているかどうか

2. プラグインをインストールします。
   `hermes plugins install 0t2/hermes-talaria-notify --enable` を実行し、続けて
   `hermes talaria-notify doctor` を実行してください。doctor の出力を見せてください。
   インストール中に設定メニューが開いたら、デフォルトのままにしてください。
   Hermes のほかの設定は変更しないでください。

3. プッシュを運ぶ方法を 1 つ、手順 1 でわかったことに触れながら 2〜3 文で勧め、
   私の返事を待ってください。
   - 公開の `ntfy.sh`：動かすものはなく、1 日あたりのメッセージ数に上限があり、
     スマートフォンはインターネットにつながっていれば十分です。このマシンに
     Tailscale か Docker がない場合や、私が管理するものをできるだけ減らしたい
     場合に勧めてください。
   - 私の tailnet 内の自前の ntfy：コンテナ 1 つと `tailscale serve` の 1 行で、
     上限はなく、何も私のネットワークの外に出ませんが、スマートフォンを
     Tailscale に接続したままにする必要があります。このマシンが tailnet にあり
     Docker が使える場合に勧め、スマートフォンが同じ tailnet にあるかどうかを
     私に尋ねてください。
   - HTTPS なしの自前の ntfy：私が求めた場合だけです。プラグインの設定
     `allow_http_endpoints: true` が必要です。

4. 私が自前の ntfy を選んだら、README の
   "Example: ntfy in Docker behind tailscale serve" に従ってください。まず
   `tailscale serve status` を見て、空いている HTTPS ポートを選び、すでに配信
   されているものには手を付けないでください。そのあと、tailnet のアドレス経由で
   `/v1/health` を確認してください。あなたがコンテナ内にいて Docker や Tailscale を
   実行できない場合は、このマシン向けに値を埋めたコマンドを私に渡し、私が
   実行したと言うまで待ってください。Hermes がコンテナ内で動いている場合は、
   ntfy のアドレスが名前解決でき、応答することをコンテナの中からも確認して
   ください。

5. 最後に、スマートフォンで私が行うことを、実際のアドレスを入れて教えて
   ください。ntfy アプリをインストールする。自前のサーバーの場合は、ntfy の
   設定でそれをデフォルトのサーバーにする。そのあと Talaria で「設定」→「通知」→
   「リアルタイム通知」を開いてオンにする（すでにオンだった場合は、オフにして
   からもう一度オンにする）。トピックを手動で購読しないよう私に伝えてください。
   そのうえで `hermes send -t push "test"` の実行を提案し、ゲートウェイのログで
   `talaria-notify: sent to <host>` の行を読んで、どのサーバーを経由したかを
   確認してください。
```

## 仕組み

```
Hermes が定期タスクまたは返信を完了する
  -> Hermes Mobile プラグインが、ループバック経由でこのプラグインに通知を送る
  -> このプラグインが登録済みのデバイスごとに通知を暗号化し（Web Push、RFC 8291）、
     そのデバイスの ntfy エンドポイントに送る
  -> デバイス上の ntfy アプリが Talaria に渡し、Talaria が復号して通知を表示する
```

- プラグインが待ち受けるのは `127.0.0.1:8377` だけです。ネットワークに対しては何も開かず、外向きのリクエストを送るだけです。
- このリスナーが応答するのは Hermes ホスト上のプログラムだけです。ウェブページからのリクエスト（`Origin` が付いているもの、または `Host` が `127.0.0.1:8377` でも `localhost:8377` でもないもの）、プロキシを経由したリクエスト（`X-Forwarded-…`、`Forwarded`、`Via`）、そしてプラグイン自身が送ったリクエストは拒否します。最後のものは、デバイスのエンドポイントを使って通知を送り返させることができないようにするためです。このリスナーの前にプロキシを置かないでください。
- Hermes が通知を送る先のアドレスは、ランダムなトークンで終わります。トークンは最初に使うときに作られ、`plugin-data/talaria-notify/relay-token` に保存され、読めるのはあなただけです。トークンのないリクエストには `404` が返るため、このマシンの別のユーザーが実行したプログラムは、あなたのデバイスに何かを送らせることができず、どんなデバイスがあるかも、プッシュの結果も知らされません。あなた自身が実行するプログラムは、Hermes ホームのほかの内容と同じように、このファイルを読めます。
- これが成り立つのは、Hermes がこのポートを押さえている間です。Hermes より先に、またはゲートウェイが止まっている間に `127.0.0.1:8377` で待ち受けたプログラムは、Hermes がそこへ送るものを代わりに受け取ります。受け取るのは、トークンを含むアドレスと、Hermes が暗号化した通知で、通知の中身は読めません。このときプラグインはログにその旨を記録し（`port 8377 is held by a program that does not answer as this plugin's relay`）、`doctor` は失敗します。また、このマシン上のどのプログラムでもリスナーを手一杯にさせることができ、その場合、通知はアプリ自身の確認によって遅れて届きます。信頼できない人と共有しているマシンでは、ゲートウェイを動かしたままにし、通知が止まったら `doctor` を確認してください。
- Hermes Mobile プラグインが送ってきたものは、通知の種類を除いて中身を読まずに転送します。通知の本文は、あなたのデバイスだけが持つ鍵で Hermes がすでに暗号化しており、さらにデバイスごとにもう一度暗号化されます。
- どんな通知があるか、タスクがどんなときに通知を出さないかは、このプラグインではなく Hermes Mobile プラグインが決めます。
- デバイスは、Hermes のログインの内側にあるルートを通じて登録します。登録内容は Hermes ホームの `plugin-data/talaria-notify/devices.json` に保存され、読めるのはあなただけです。各デバイスのプッシュエンドポイントと公開鍵が入っています。
- `relay-token` を削除すると、新しいトークンが作られます。その場合、「インストール」で説明した更新のあとと同じように、すべてのプロファイルでペアリングをやり直す必要があります。
- ログに記録するのはプッシュサーバーのホスト名と結果だけで、エンドポイント、鍵、本文は一切記録しません。

## 制限

- **`ntfy.sh` には、無料利用の場合 1 日あたりのメッセージ数に上限があります。** 通知 1 件は、デバイス 1 台につき 1 件として数えられます。上限に達してもプラグインは再試行しません。レポートは、あとでアプリ自身の確認によって届きます。上限を超えないようにするには、デバイスが受け取る通知の種類をアプリで選ぶか、自前の ntfy サーバーを動かしてください。
- **Windows では試していません。** Windows ではリスナーがポートを専有する作りですが、実際に動かしたことはありません。
- **1 つのプロファイルを、公式の Hermes Mobile アプリと同時にペアリングすることはできません。** Hermes がプロファイルごとに保持するリレーのアドレスは 1 つです。
- **`plugins.isolation: host` ではプッシュ通知がまったく届きません**。Hermes Mobile プラグイン自体がそこでは動かないためです。
- プッシュ 1 回の試行は、サーバーの名前解決、接続、送信、応答の読み取りを合わせて 10 秒までです。接続できない、タイムアウト、`408`、再試行できる `5xx`、名前解決の枠がすべて使用中などの一時的な失敗では、キューに空きがあれば最大 3 回再試行します。再試行は直前の失敗から順に 1 秒後、2 秒後、4 秒後に予定され、初回の試行とは別に一度に 4 件まで実行されます。3 回とも再試行し、キューでの待ち時間がなければ、毎回すぐにエラーが返る場合は約 7 秒、毎回タイムアウトする場合は約 47 秒かかります。再試行が終わっても送れなければ、そのデバイスへの通知は破棄されます。名前解決の枠がすべて使用中の場合、デバイスの失敗回数は増えません。
- Hermes が停止するかプラグインをアンロードすると、待機中のプッシュは破棄され、送信中のプッシュは中断されることがあります。その場合も、後で Talaria 自体の確認によって結果が届きます。
- デバイスの ntfy アプリが ntfy に接続していない場合（アンインストールされた、またはまだ設定されていない）、ntfy は `507` を返します。これは再試行せず、登録は残します。
- 5 件続けて通知が届かなかったデバイスには、毎回ではなく 15 分に 1 回だけ試行し、プッシュが 1 件通るまでそれを続けます。このことはステータスのルートに表示され、`doctor` にも出ます。成功しないまま 30 日が過ぎると登録は削除されます。プッシュサーバーがエンドポイントはなくなったと答えた場合（`404`、`410`）は、すぐに削除されます。アプリは次の同期のときに自動で登録し直します。暗号化できなかったプッシュや `allow_http_endpoints` によって送信できなかったプッシュは、この制限の失敗回数や期間に含まれません。
- 1 回のプッシュに収まらない長さ（約 4 KB）の通知は、本文を含まない短い知らせに置き換えられます。Talaria はこの知らせに対して何も表示しません。レポートは、あとで Talaria 自身の確認によって届きます。
- プロファイルあたりのデバイスは最大 16 台、デバイスのあるプロファイルは最大 64 個です。
- `devices.json` が壊れた場合は何も転送されず、通知のたびにログにその旨が記録され、`doctor` は失敗します。次に登録するデバイスから新しいファイルが作られます。古いファイルは上書きせず、同じ場所に `devices.json.corrupt` として残します。古いファイルに入っていたデバイスは、リアルタイム通知をオフにしてからもう一度オンにする必要があります。開けない `devices.json` や `relay-token`（所有者や権限が変わった場合）はそのまま残し、同じように報告します。権限を直せばよく、ペアリングをやり直す必要はありません。ファイルが壊れている間にデバイスを削除しようとすると、エラーが返り、ファイルはそのまま残ります。

## 設定

最上位の Hermes ホームの `config.yaml` で、`plugins.entries.talaria-notify.settings` の下に書きます。

| キー | デフォルト | 意味 |
|---|---|---|
| `port` | `8377` | リレーのループバックポート |
| `private_inbox` | `false` | `talaria-cli` から Android のプライベート受信箱への通知を許可します。本文やタイトルは含まれません。ペアリング後に `talaria push NAME CODE` で有効化、`talaria push NAME off` で無効化します。 |
| `allow_http_endpoints` | `false` | `http://` のエンドポイントにも送る：TLS なしの自前の ntfy 向け |

`ntfy.sh` を使う場合、設定するものはありません。エンドポイントは最初から `https://` で、Hermes がこのプラグインのために証明書を用意する必要もありません。

`port` を変更したら Hermes を再起動してください。リスナーが移るのはそのときで、アプリは次の同期のときに新しいアドレスでペアリングし直します。`allow_http_endpoints` は送信のたびに読み込まれます。オフにすると、オンだった間に登録された `http://` のエンドポイントには送らなくなります。使えない設定（1024 から 65535 の範囲外のポート、読み取れない設定）の場合はデフォルトが使われ、直すまで `doctor` は失敗します。

## Tailscale 上の自前の ntfy サーバー

**TL;DR**：Hermes の隣で ntfy を動かし、`tailscale serve` の後ろに置いて HTTPS にし、ntfy アプリの接続先をそこに向けます。プラグインの設定は不要です。

任意です。tailnet 内に ntfy サーバーがあれば、通知が自分のネットワークの外に出ることはなく、`ntfy.sh` とその制限も関係なくなります。このプラグインを変更する必要はありません。ntfy アプリが Talaria に渡したエンドポイントに、そのまま送ります。

必要な作業：

1. **ntfy を動かす**。tailnet 内のマシンであればよく、Hermes ホスト自身でもかまいません。[ntfy のインストールガイド](https://docs.ntfy.sh/install/)を参照してください。
2. **Tailscale で HTTPS にする**。プラグインのデフォルト（`https://` のエンドポイントのみ）のままで済むようにするためです。tailnet で MagicDNS と HTTPS 証明書を有効にしてあれば、[`tailscale serve`](https://tailscale.com/kb/1312/serve) が ntfy のポートを、正規の証明書付きで `https://<machine>.<tailnet>.ts.net` の後ろに置きます。
3. **ntfy の `base-url` を設定する**。そのアドレスにし、`behind-proxy: true` も設定します。デバイスが受け取るエンドポイントは `base-url` から組み立てられます。間違っていると、Hermes は到達できないアドレスに送ることになります。
4. **ntfy でアクセス制御を有効にしている場合**は、UnifiedPush のトピックに誰でも発行できるようにします：`ntfy access '*' 'up*' write-only`。`ntfy.sh` と同じく、トピック名が秘密です。
5. **各デバイスの ntfy アプリで**、そのアドレスをデフォルトのサーバーに設定し、Talaria のリアルタイム通知をオフにしてからオンにします。これで各デバイスがあなたのサーバーにエンドポイントを登録します。

### 例：tailscale serve の後ろに置いた Docker の ntfy

**TL;DR**：Hermes ホストでコマンド 3 つ、スマートフォンで設定 2 つです。

このプラグインを実際に使ったことのある構成です。Hermes を Mac に直接インストールし、ntfy は同じマシンの Docker で動かし、スマートフォンは同じ tailnet にあります。`<machine>.<tailnet>.ts.net` はそのマシンの tailnet 名（`tailscale status` で確認できます）に、`8447` は `tailscale serve status` にまだ出ていない任意の HTTPS ポートに置き換えてください。

```sh
# 1. ntfy。ループバックのみで待ち受け、デバイスが使うアドレスを伝える
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. tailnet 内だけの HTTPS。証明書は Tailscale のもの
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. スマートフォンが使うアドレス経由で確認する
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

スマートフォンで、Tailscale に接続した状態で：

1. ntfy アプリで：右上のメニュー →「設定」（Settings）→「デフォルトサーバー」（Default server）に `https://<machine>.<tailnet>.ts.net:8447` を入力します。トピックを手動で購読しないでください。それではデフォルトのサーバーは変わらず、トピックは Talaria が自分で作ります。
2. Talaria で：「設定」→「通知」→「リアルタイム通知」。オンにします。すでにオンだった場合は、オフにしてからもう一度オンにしてください。これでデバイスがあなたのサーバーに登録されます。そのあと、ntfy の一覧に Talaria の新しい項目が現れます。

3. 任意：ntfy アプリは、`ntfy.sh` 以外のサーバーに対して、バッテリー消費を抑えるために WebSocket を勧めます。表示されるヒント（「Use WebSockets」）を受け入れるか、「設定」（Settings）→「詳細設定」（Advanced）→「接続プロトコル」（Connection protocol）で設定します。サーバー側の変更は不要です。`tailscale serve` は WebSocket をそのまま通します（tailnet のアドレス経由で `/<topic>/ws` が `101 Switching Protocols` を返します）。その後アプリが接続エラーを報告する場合は、同じ設定を元に戻してください。

通知がどこを経由したかは、Hermes のゲートウェイのログにあるプラグインの行でわかります：`talaria-notify: sent to <host>: HTTP 200`。ここに `ntfy.sh` と出ている間は、デバイスはまだあなたのサーバーに登録されていません。

ここではサーバーにログインは不要です。tailnet 内のどのデバイスでも発行と購読ができ、`ntfy.sh` と同じくトピック名が秘密になります。`tailscale serve` は（`tailscale funnel` と違って）tailnet の中にとどまるため、tailnet の外からは何にも到達できません。プラグインの `allow_http_endpoints` は `false` のままです。アドレスが `https://` だからです。

元に戻すには、`tailscale serve --https=8447 off` と `docker rm -f ntfy` を実行します。

試していないこと：Docker コンテナ内の Hermes から tailnet のアドレスに到達する構成。

### 知っておくこと

- **どのサーバーを使うかを決めるのはデバイスで、プラグインではありません。** プラグインは、各デバイスが登録したエンドポイントに送ります。サーバーを変えるには、ntfy アプリで変更し、Talaria から登録し直します。プラグインを更新したり再起動したりしても、何も移りません。
- **各デバイスは Tailscale に接続したままにする必要があります。** 接続していない間はプッシュが届きません。レポートは、あとで Talaria 自身の確認によって届きます。Android で同時に動かせる VPN は 1 つです。
- **Hermes ホストから ntfy のアドレスに到達できる必要があります。** Hermes を Docker コンテナで動かしている場合は、tailnet の名前が解決でき、応答することをコンテナの中から確認してください。
- ntfy アプリは、`ntfy.sh` 以外のサーバーに対しては独自の接続を開いたままにし、その間は常駐の通知を表示します。
- HTTPS を使わない場合は、手順 2 の代わりに `allow_http_endpoints: true` を設定します。接続は Tailscale がすでに暗号化しており、各通知もデバイスごとに暗号化されています。

## このプラグインが依存しているもの

このプラグインは Hermes 自身の Hermes Mobile プラグインの後ろに位置し、そのプラグインが現在行っているものの、サードパーティ向けには文書化していない 2 つの点に依存しています。ループバックの `http://` 上のリレーを受け付けることと、そこに送る内容の形式です。どちらかが変わるとリアルタイム通知は止まり、このプラグインが更新されるまで、Talaria は自身の確認に戻ります。

このプラグインは、Hermes の内部から小さな HTTP リスナーを起動します。Hermes のプラグインのドキュメントは、そうした使い方を案内してもいなければ、禁じてもいません。

## アプリ開発者向け

このプラグインは Talaria 専用ではありません。UnifiedPush を受け取れるアプリなら、同じ通知を受け取れます。

1. ntfy などの UnifiedPush ディストリビューターに登録し、エンドポイントとその Web Push の鍵を受け取る。
2. Hermes のサインインの内側にあるルートで、デバイスをこのプラグインに登録する。
3. このプラグインの status ルートが返すリレーのアドレスで、プロファイルを Hermes Mobile プラグインとペアリングする。返ってくる `install_id` と `preview_key` を保存する。
4. 届いたプッシュを Web Push として復号し、封をされた部分を `preview_key` で開く。封をされた部分のないメッセージは捨てる。

ルート、手順、メッセージの形式は [docs/protocol.md](protocol.md) にあります。

作り始める前に：

- **ブラウザのプッシュには届きません。** プッシュには VAPID ヘッダーが付いておらず、ブラウザのプッシュサービスはそれを求めるため、Web ページはブラウザ自身のプッシュでは受け取れません。
- **試したディストリビューターは ntfy だけ**です。UnifiedPush のディストリビューターは Android と Linux 向けにあり、iOS 向けはありません。
- **リレーはプロファイルごとに一つ。** このプラグイン経由でペアリングしたプロファイルは公式の Hermes Mobile アプリとのペアリングが外れ、その逆も同じです。

## 開発

```sh
python -m pytest --no-skips    # pytest、cryptography、fastapi、httpx が必要。後ろの 2 つがないとルートのテストはスキップされる
```

すべてのプルリクエストで、同じテストが GitHub 上で実行されます（`.github/workflows/test.yml`）。コードを変更する PR を開く前に、pytest を実行し、Hermes 0.23.6 と 1.0.0 でテストしてください。それぞれのバージョンで、プラグインをインストールし、`hermes talaria-notify doctor` を実行し、ローカルのプッシュサーバーに対して登録したデバイスに `hermes send -t push "test"` でテスト通知を 1 件送ります。

コードを変更するときに守るべきことは [AGENTS.md](../AGENTS.md) を参照してください。

## 開発状況

バージョン 0.1.0、最初のリリースです。これまでに 1 台の Android スマートフォンで、`ntfy.sh` 経由と、Tailscale の後ろに置いた自前の ntfy 経由（[上の例](#例tailscale-serve-の後ろに置いた-docker-の-ntfy)）で使い、ローカルのプッシュサーバーに対しても使っています。

## 謝辞

Talaria は kaishi00 による iOS クライアント [hermes-conduit](https://github.com/kaishi00/hermes-conduit) に着想を得ています。ただし別個のプロジェクトで、Hermes のネイティブ API をもとにゼロから作りました。hermes-conduit とコードは共有しておらず、Conduit のプラグインやプロトコルとの互換性もありません。名前は Hermes の翼のついたサンダルに由来します。[Hermes Agent](https://github.com/NousResearch/hermes-agent) は Nous Research によるものです。プッシュは [UnifiedPush](https://unifiedpush.org) と [ntfy](https://ntfy.sh) を経由して届きます。

## ライセンス

[hermes-conduit](https://github.com/kaishi00/hermes-conduit) と同じく [MIT](../LICENSE) ライセンスです。このプラグインにサードパーティのコードは同梱していません。Hermes に付属する `cryptography` と FastAPI のパッケージを使います。
