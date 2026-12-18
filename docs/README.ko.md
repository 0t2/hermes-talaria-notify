<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Talaria를 위한 실시간 알림**

[Hermes Agent](https://github.com/NousResearch/hermes-agent)용 플러그인으로, 알림이 생기는 즉시 [Talaria](https://github.com/0t2/hermes-talaria-android) Android 앱으로 보냅니다.<br>
자체 서버는 없습니다. 이미 사용 중인 Hermes 안에서 실행됩니다.

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;<b>한국어</b>&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[설치](#설치) · [변경 내역](../CHANGELOG.md) · [Talaria Android 버전](https://github.com/0t2/hermes-talaria-android) · [Talaria 웹 버전](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**한눈에 보기**

- Hermes에 플러그인 하나, 휴대폰에 ntfy 앱, Talaria에서 스위치 하나면 됩니다. 알림이 몇 분이 아니라 몇 초 만에 도착합니다.
- 그 밖에 실행할 것은 없습니다. 기본적으로 푸시는 공개 `ntfy.sh`를 거치며, `ntfy.sh`에는 암호화된 메시지만 보입니다.
- 선택 사항: tailnet 안에서 직접 운영하는 ntfy 서버. 아무것도 내 네트워크 밖으로 나가지 않고 하루 한도도 없습니다.
- 어느 쪽이 맞을지 모르겠다면 [아래 프롬프트](#hermes에게-설정-맡기기)를 사용 중인 Hermes에 건네세요. 환경을 살펴보고 하나를 제안합니다.

> [!NOTE]
> Talaria는 비공식 클라이언트입니다. Nous Research가 만들거나 보증하거나 지원하는 앱이 아닙니다.

Talaria는 이 플러그인 없이도 작동합니다. 완료된 예약 작업 보고서와 답변을 직접 확인하며, 이때는 몇 분 늦습니다. 사용 중인 Hermes에 이 플러그인을 설치하면 등록한 모든 기기에 알림이 몇 초 안에 도착합니다.

## 설치할 것

- **Hermes 컴퓨터에:** 이 플러그인. Hermes 안에서 실행되며, 따로 시작할 서비스는 없습니다.
- **휴대폰이나 태블릿마다:** [ntfy](https://ntfy.sh) 앱. 푸시를 받아 Talaria에 넘겨 줍니다.
- **자체 서버는 필요 없습니다.** 기본적으로 푸시는 공개 `ntfy.sh`를 거치며, `ntfy.sh`에는 암호화된 메시지만 보입니다. ntfy 서버를 직접 운영하는 것은 선택 사항입니다.

지금은 ntfy만 지원합니다. Talaria는 [UnifiedPush](https://unifiedpush.org)를 사용하므로 다른 배포 앱도 작동할 수 있지만, 테스트한 것은 없습니다.

푸시를 전달하는 두 가지 방법:

| | TL;DR | 이럴 때 선택하세요 |
|---|---|---|
| **`ntfy.sh`**(기본값) | 실행하거나 설정할 것이 없습니다. 하루 메시지 한도가 적용됩니다. | 관리할 것을 최소로 하고 싶거나, 휴대폰이 tailnet에 없을 때. |
| **[Tailscale에서 직접 운영하는 ntfy](#tailscale에서-직접-운영하는-ntfy-서버)** | 컨테이너 하나와 `tailscale serve` 한 줄. 한도가 없고, 아무것도 내 네트워크 밖으로 나가지 않습니다. 휴대폰이 Tailscale에 계속 연결되어 있어야 합니다. | Hermes 컴퓨터와 휴대폰이 이미 같은 tailnet에 있을 때. |

## 설치

**TL;DR:** Hermes 컴퓨터에서 명령 두 개, 그다음 앱에서 스위치 하나.

Talaria Notify는 Hermes 0.23.6과 1.0.0을 지원하며 두 버전에서 모두 테스트합니다. Hermes Mobile 플러그인(`hermes-mobile-app-connector`)이 활성화되어 있어야 합니다. Hermes는 이 플러그인을 내려받을 수 있으면 기본으로 설치하고 활성화합니다.

Hermes 0.23.6은 커넥터 항목을 온라인 플러그인 카탈로그에서 가져오므로, 오프라인에서 새로 설치하면 커넥터가 없습니다. Hermes 1.0.0은 내장 카탈로그에 이 항목이 들어 있지만, 새로 설치한 경우 플러그인 자체는 여전히 내려받아야 합니다.

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

같은 두 명령이 호스트에 설치한 경우에도, Docker 컨테이너 안에서도 작동합니다. 재시작은 필요 없습니다.

터미널에서 실행하면 설치는 플러그인의 두 가지 설정을 보여 주는 메뉴로 끝납니다. **Done**을 선택하세요(또는 `q`를 누르세요). TLS 없이 ntfy 서버를 직접 운영하는 경우가 아니라면 기본값 그대로가 맞습니다.

그다음 기기마다 Talaria에서 설정 → 알림 → 실시간 알림으로 이동하세요. 기기가 등록되고 나면 `hermes send -t push "test"`로 모델을 호출하지 않고 전체 경로를 거치는 알림을 보낼 수 있습니다.

Android의 **실시간 진행 상황**은 기본적으로 꺼져 있습니다. 기기별로 켜면 Hermes Mobile의 `/activity` 업데이트를 소리 없이 받습니다. 이 업데이트는 푸시 한도를 사용합니다. 이전 플러그인에서도 일반 알림은 계속 전달됩니다.

업데이트하려면 `hermes plugins update talaria-notify`를 실행하세요. Hermes 0.23.6은 플러그인을 스스로 다시 불러오고 그렇게 했다고 알려 줍니다. 그 대신 재시작을 요구하면 `hermes gateway restart`를 실행하세요(대시보드를 따로 실행하고 있다면 대시보드도 재시작하세요).

릴레이 주소에 토큰이 들어가기 전에 설치한 사본([CHANGELOG.md](../CHANGELOG.md) 참고)에서 업데이트할 때는 이 재시작이 항상 필요합니다. 게이트웨이도, 따로 실행 중인 대시보드도 재시작해야 합니다. 그때까지 Hermes는 앱에 예전 주소를 계속 건네는데, 업데이트된 릴레이는 그 주소에 더 이상 응답하지 않습니다. 재시작한 뒤에는 프로필마다 다시 페어링해야 합니다. Talaria는 다음에 동기화할 때 스스로 페어링하며, 앱을 열거나 실시간 알림을 껐다 켜면 바로 페어링됩니다. 기기가 다시 페어링하기 전까지 알림은 앱 자체 확인을 통해 몇 분 늦게 도착합니다.

제거하려면 먼저 앱에서 실시간 알림을 끄고, `hermes plugins remove talaria-notify`를 실행한 다음, Hermes를 재시작하세요(`hermes gateway restart`, 그리고 따로 실행 중인 대시보드). 플러그인은 Hermes가 언로드할 때 수신을 멈춥니다. 언로드하지 않는 Hermes에서도 재시작하면 확실히 멈춥니다. 남는 것은 루트 Hermes 홈의 `plugin-data/talaria-notify/`입니다. `devices.json`(각 기기의 푸시 엔드포인트와 공개 키), `relay-token`, `devices.json.lock`이 있고, 파일이 손상된 적이 있다면 `devices.json.corrupt`도 있습니다. 플러그인을 제거한 뒤에 이 폴더를 삭제하세요. 앱을 먼저 꺼야 하는 이유는, 아직 페어링된 프로필이 Hermes에 릴레이 주소를 남겨 두는데 그 주소에서는 더 이상 아무것도 응답하지 않기 때문입니다.

### Hermes에게 설정 맡기기

**TL;DR:** 사용 중인 Hermes와의 채팅에 이것을 붙여 넣으세요. 환경을 확인하고, 플러그인을 설치하고, 환경에 맞는 푸시 서버를 추천한 다음, Hermes 밖에서 무언가를 실행하기 전에 답을 기다립니다.

```text
이 Hermes에 Talaria의 실시간 알림을 설정해 주세요. 먼저
https://github.com/0t2/hermes-talaria-notify 의 README를 읽고, 아래 단계를 차례로
진행하세요. Hermes 밖에서 이 컴퓨터를 바꾸는 일은 하기 전에 저에게 물어보세요.

1. 다음을 확인하고, 확인한 내용을 알려 주세요:
   - Hermes 버전(플러그인은 0.23.6과 1.0.0에서 테스트됩니다), 그리고
     `hermes-mobile-app-connector` 플러그인이 활성화되어 있는지;
   - 호스트에서 실행 중인지, Docker 컨테이너 안에서 실행 중인지;
   - 이 컴퓨터에 Tailscale(`tailscale status`)과 Docker(`docker version`)가 있는지;
   - 여기서 ntfy 서버가 이미 실행 중인지.

2. 플러그인을 설치하세요: `hermes plugins install 0t2/hermes-talaria-notify --enable`,
   그다음 `hermes talaria-notify doctor`. doctor가 출력한 내용을 보여 주세요. 설치
   중에 설정 메뉴가 열리면 기본값 그대로 두세요. Hermes의 다른 설정은 바꾸지 마세요.

3. 푸시를 전달할 방법 하나를, 1단계에서 확인한 내용을 들어 두세 문장으로 추천하고
   제 답을 기다리세요:
   - 공개 `ntfy.sh`: 실행할 것이 없고, 하루 메시지 한도가 있으며, 휴대폰은 인터넷만
     되면 됩니다. 이 컴퓨터에 Tailscale이나 Docker가 없을 때, 또는 제가 관리할 것을
     최소로 하고 싶을 때 추천하세요.
   - 제 tailnet 안의 제 ntfy: 컨테이너 하나와 `tailscale serve` 한 줄, 한도가 없고
     아무것도 제 네트워크 밖으로 나가지 않지만, 휴대폰이 Tailscale에 계속 연결되어
     있어야 합니다. 이 컴퓨터가 tailnet에 있고 Docker를 쓸 수 있을 때 추천하고, 제
     휴대폰이 같은 tailnet에 있는지 물어보세요.
   - HTTPS 없는 제 ntfy: 제가 요청할 때만. 플러그인 설정
     `allow_http_endpoints: true`가 필요합니다.

4. 제가 제 ntfy를 선택하면 README의 "Example: ntfy in Docker behind tailscale serve"를
   따르세요. 먼저 `tailscale serve status`를 보고, 비어 있는 HTTPS 포트를 고르고,
   이미 제공 중인 것은 건드리지 마세요. 그런 다음 tailnet 주소를 통해 `/v1/health`를
   확인하세요. 컨테이너 안에 있어서 Docker나 Tailscale을 실행할 수 없다면, 이
   컴퓨터에 맞게 채운 명령을 저에게 주고 제가 실행했다고 말할 때까지 기다리세요.
   Hermes가 컨테이너에서 실행 중이라면, 컨테이너 안에서도 ntfy 주소가 해석되고
   응답하는지 확인하세요.

5. 마지막으로 제가 휴대폰에서 할 일을 실제 주소를 채워서 알려 주세요: ntfy 앱을
   설치하고, 제 서버를 쓴다면 ntfy 설정에서 그 서버를 기본 서버로 지정한 다음,
   Talaria에서 설정 → 알림 → 실시간 알림을 열어 켭니다(이미 켜져 있었다면 껐다가
   다시 켭니다). 토픽을 직접 구독하지 말라고 알려 주세요. 그런 다음
   `hermes send -t push "test"`를 실행해 줄지 물어보고, 게이트웨이 로그에서
   `talaria-notify: sent to <host>` 줄을 읽어 어느 서버를 거쳤는지 확인하세요.
```

## 작동 방식

```
Hermes가 예약 작업이나 답변을 마칩니다
  -> Hermes Mobile 플러그인이 루프백으로 이 플러그인에 알림을 보냅니다
  -> 이 플러그인이 등록된 기기마다 알림을 암호화해(Web Push, RFC 8291) 그 기기의
     ntfy 엔드포인트로 보냅니다
  -> 기기의 ntfy 앱이 Talaria에 넘겨 주고, Talaria가 복호화해 알림을 띄웁니다
```

- 플러그인은 `127.0.0.1:8377`에서만 수신합니다. 네트워크에 열리는 것은 없으며, 밖으로 나가는 요청만 보냅니다.
- 이 리스너는 Hermes 컴퓨터에 있는 프로그램에만 응답합니다. 웹 페이지가 보낸 요청(`Origin`이 있거나, `Host`가 `127.0.0.1:8377`이나 `localhost:8377`이 아닌 요청), 프록시를 거쳐 온 요청(`X-Forwarded-…`, `Forwarded` 또는 `Via`), 그리고 플러그인 자신이 보낸 요청은 거부합니다. 기기의 엔드포인트가 알림을 다시 안으로 들여보내지 못하게 하기 위해서입니다. 리스너 앞에 프록시를 두지 마세요.
- Hermes가 알림을 보내는 주소는 무작위 토큰으로 끝납니다. 토큰은 처음 사용할 때 만들어져 `plugin-data/talaria-notify/relay-token`에 보관되며, 나만 읽을 수 있습니다. 토큰이 없는 요청은 `404`를 받으므로, 이 컴퓨터의 다른 사용자가 실행한 프로그램은 내 기기로 아무것도 보내게 할 수 없고, 어떤 기기가 있는지나 푸시가 어떻게 되었는지도 알 수 없습니다. 내가 직접 실행하는 프로그램은 Hermes 홈의 나머지 파일을 읽을 수 있듯이 이 파일도 읽을 수 있습니다.
- 이것은 Hermes가 그 포트를 잡고 있는 동안에만 성립합니다. Hermes보다 먼저, 또는 게이트웨이가 멈춰 있는 동안 `127.0.0.1:8377`에서 수신하는 프로그램은 Hermes가 그곳에 보내는 것을 대신 받습니다. 토큰이 붙은 주소와, Hermes가 암호화한 그대로의 알림입니다. 그 알림을 읽을 수는 없습니다. 이때 플러그인은 로그에 그 사실을 남기고(`port 8377 is held by a program that does not answer as this plugin's relay`) `doctor`가 실패합니다. 또한 이 컴퓨터의 어떤 프로그램이든 리스너를 계속 바쁘게 만들 수 있으며, 그러면 알림은 앱 자체 확인을 통해 늦게 도착합니다. 신뢰하지 않는 사람과 함께 쓰는 컴퓨터에서는 게이트웨이를 계속 실행해 두고, 알림이 멈추면 `doctor`를 확인하세요.
- Hermes Mobile 플러그인이 보내는 것을, 알림의 종류 말고는 읽지 않고 그대로 전달합니다. 알림의 본문은 내 기기만 가진 키로 Hermes가 이미 암호화한 상태이며, 기기마다 한 번 더 암호화됩니다.
- 어떤 알림이 있는지, 작업이 언제 알림 없이 조용히 끝나는지는 이 플러그인이 아니라 Hermes Mobile 플러그인이 결정합니다.
- 기기는 Hermes 로그인 뒤에 있는 경로를 통해 등록됩니다. 등록 정보는 Hermes 홈의 `plugin-data/talaria-notify/devices.json`에 보관되며, 나만 읽을 수 있습니다. 각 기기의 푸시 엔드포인트와 공개 키가 들어 있습니다.
- `relay-token`을 삭제하면 새 토큰이 만들어집니다. 그러면 ‘설치’에서 설명한 업데이트 뒤와 마찬가지로 모든 프로필을 다시 페어링해야 합니다.
- 로그에는 푸시 서버의 호스트와 결과가 남으며, 엔드포인트나 키, 본문은 절대 남지 않습니다.

## 제한 사항

- **`ntfy.sh`에는 하루 메시지 한도가 있습니다**(무료 사용 기준). 알림 하나는 기기마다 한 번씩 계산됩니다. 한도에 도달하면 플러그인은 다시 시도하지 않으며, 보고서는 나중에 앱 자체 확인으로 도착합니다. 한도를 넘지 않으려면 기기가 받을 알림 종류를 앱에서 고르거나, ntfy 서버를 직접 운영하세요.
- **Windows에서는 시험해 보지 않았습니다.** Windows에서는 리스너가 포트를 혼자 차지하도록 되어 있지만, 실제로 실행해 본 적은 없습니다.
- **프로필 하나를 공식 Hermes Mobile 앱과 동시에 페어링할 수는 없습니다.** Hermes는 프로필마다 릴레이 주소를 하나만 보관합니다.
- **`plugins.isolation: host`에서는 푸시 알림이 전혀 오지 않습니다.** Hermes Mobile 플러그인 자체가 그 환경에서는 실행될 수 없기 때문입니다.
- 푸시 시도 한 번의 제한 시간은 10초이며, 서버 이름 조회부터 연결, 푸시 전송, 응답 읽기까지 포함합니다. 연결 실패, 시간 초과, `408`, 재시도할 수 있는 `5xx`, 이름 조회 슬롯이 모두 사용 중인 경우처럼 일시적인 오류는 대기열에 자리가 있으면 최대 세 번 재시도합니다. 재시도는 앞선 실패로부터 각각 1초, 2초, 4초 뒤에 예정되며 첫 시도와 별도로 한 번에 최대 네 건이 실행됩니다. 대기열에서 기다리지 않고 세 번 모두 재시도하면, 매번 즉시 오류가 날 때는 약 7초, 매번 시간이 초과될 때는 약 47초가 걸립니다. 재시도가 끝날 때까지 푸시를 보내지 못하면 그 기기에 대한 알림을 버립니다. 이름 조회 슬롯이 모두 사용 중인 경우에는 기기의 실패 횟수가 늘어나지 않습니다.
- Hermes가 중지되거나 플러그인을 언로드하면 대기 중인 푸시는 버려지고, 전송 중인 푸시는 중단될 수 있습니다. 보고서는 나중에 Talaria 자체 확인으로 도착합니다.
- ntfy 앱이 서버에 연결되어 있지 않은 기기(앱을 삭제했거나 아직 설정하지 않은 경우)에 대해 ntfy는 `507`로 응답합니다. 이 경우는 재시도하지 않으며 등록은 유지됩니다.
- 알림이 다섯 번 연속으로 닿지 않은 기기에는, 푸시가 한 번 성공할 때까지 매번이 아니라 15분에 한 번만 시도합니다. 상태 경로가 이를 알려 주고 `doctor`도 표시합니다. 이 확인이 대기 중이거나 진행 중이면 다른 알림은 해당 기기를 건너뜁니다. 30일 동안 한 번도 성공하지 못하면 등록이 삭제되며, 푸시 서버가 엔드포인트가 사라졌다고 알리면(`404`, `410`) 즉시 삭제됩니다. 앱은 다음에 동기화할 때 스스로 다시 등록합니다. 암호화할 수 없었거나 `allow_http_endpoints` 설정에 막힌 푸시는 이 제한에 포함되지 않습니다.
- 푸시 한 번에 담기에 너무 긴 알림(약 4 KB)은 본문이 없는 짧은 메모로 대체됩니다. Talaria는 이 메모에 대해 아무것도 표시하지 않으며, 보고서는 나중에 Talaria 자체 확인으로 도착합니다.
- 프로필당 기기는 최대 16대, 기기가 있는 프로필은 최대 64개입니다.
- `doctor`는 릴레이가 시작된 이후 현재 등록된 기기별로 마지막 전송 결과를 보여 줍니다. 자동으로 등록이 해제된 이유는 모든 프로필을 합쳐 최근 32건까지 표시합니다. 다시 등록하면 이전 결과가 지워집니다.
- 릴레이는 첫 전송과 각 재시도 직전에 등록 정보를 확인합니다. 등록이 삭제되거나 교체된 기기와 전송이 일시 중지된 기기는 건너뜁니다. 같은 등록 정보로 테스트 전송에 성공하면 대기 중인 알림도 보냅니다. 업데이트 후에도 대시보드가 이전 코드로 실행 중이라면 다시 등록하기 전에 대시보드를 재시작하세요. 이전 코드가 같은 초에 기록한 동일한 등록 정보는 릴레이가 구분할 수 없습니다.
- `devices.json`이 손상되면 아무것도 전달되지 않고, 알림이 올 때마다 로그에 그 사실이 남으며, `doctor`가 실패합니다. 그다음에 등록하는 기기부터 새 파일이 시작됩니다. 플러그인은 예전 파일을 덮어쓰지 않고 그 옆에 `devices.json.corrupt`로 보관합니다. 그 파일에 있던 기기는 실시간 알림을 껐다가 다시 켜야 합니다. 열 수 없는 `devices.json`이나 `relay-token`(소유자나 권한이 바뀐 경우)은 그대로 두고 같은 방식으로 알립니다. 권한을 바로잡으면 되고, 다시 페어링할 것은 없습니다. 파일이 손상된 상태에서 기기를 삭제하면 오류가 반환되고 파일은 그대로 유지됩니다.

## 설정

루트 Hermes 홈의 `config.yaml`에서 `plugins.entries.talaria-notify.settings` 아래에 둡니다.

| 키 | 기본값 | 의미 |
|---|---|---|
| `port` | `8377` | 릴레이의 루프백 포트 |
| `private_inbox` | `false` | `talaria-cli`의 Android 개인 받은편지함 알림을 허용합니다. 본문과 제목은 전송하지 않습니다. 페어링 후 `talaria push NAME CODE`로 켜고 `talaria push NAME off`로 끕니다. |
| `allow_http_endpoints` | `false` | `http://` 엔드포인트로도 보내기: TLS 없이 직접 호스팅하는 ntfy |

`ntfy.sh`를 쓴다면 설정할 것이 없습니다. `ntfy.sh`의 엔드포인트는 이미 `https://`이고, Hermes는 이 플러그인 때문에 인증서가 필요하지 않습니다.

`port`를 바꾼 뒤에는 Hermes를 재시작하세요. 그때에야 리스너가 옮겨 가고, 앱은 다음 동기화 때 새 주소로 다시 페어링합니다. `allow_http_endpoints`는 보낼 때마다 읽습니다. 끄면 플러그인은 켜져 있던 동안 등록된 `http://` 엔드포인트로 보내기를 멈춥니다. 쓸 수 없는 설정(1024~65535를 벗어난 포트, 읽을 수 없는 구성)은 기본값으로 대체되며, 바로잡을 때까지 `doctor`가 실패합니다.

## Tailscale에서 직접 운영하는 ntfy 서버

**TL;DR:** Hermes 옆에서 ntfy를 실행하고, HTTPS를 위해 `tailscale serve` 뒤에 두고, ntfy 앱이 그 서버를 가리키게 하세요. 플러그인에는 이를 위한 설정이 필요 없습니다.

선택 사항입니다. tailnet 안에 ntfy 서버를 두면 알림이 내 네트워크 밖으로 나가지 않고, `ntfy.sh`와 그 한도도 상관없어집니다. 이 플러그인은 바꿀 것이 없습니다. ntfy 앱이 Talaria에 건네는 엔드포인트가 무엇이든 그곳으로 보냅니다.

필요한 것:

1. **ntfy를 실행하세요.** tailnet에 있는 컴퓨터면 되고, Hermes 컴퓨터 자체여도 괜찮습니다. [ntfy 설치 가이드](https://docs.ntfy.sh/install/)를 참고하세요.
2. **Tailscale을 통해 HTTPS를 붙이세요.** 그래야 플러그인의 기본 동작(`https://` 엔드포인트만)이 그대로 통합니다. tailnet에 MagicDNS와 HTTPS 인증서가 켜져 있으면 [`tailscale serve`](https://tailscale.com/kb/1312/serve)가 ntfy 포트를 실제 인증서와 함께 `https://<machine>.<tailnet>.ts.net` 뒤에 둡니다.
3. **ntfy의 `base-url`을 그 주소로 설정하고**, `behind-proxy: true`도 설정하세요. 기기가 받는 엔드포인트는 `base-url`로 만들어지므로, 잘못 설정하면 Hermes가 닿을 수 없는 주소로 보내게 됩니다.
4. **ntfy에서 접근 제어를 켰다면**, 누구나 UnifiedPush 토픽에 게시할 수 있게 하세요: `ntfy access '*' 'up*' write-only`. `ntfy.sh`에서와 마찬가지로 토픽 이름이 곧 비밀입니다.
5. **기기마다 ntfy 앱에서** 그 주소를 기본 서버로 지정한 다음, Talaria에서 실시간 알림을 껐다가 켜세요. 그러면 각 기기가 내 서버에 엔드포인트를 등록합니다.

### 예시: tailscale serve 뒤의 Docker ntfy

**TL;DR:** Hermes 컴퓨터에서 명령 세 개, 휴대폰에서 설정 두 가지.

이 플러그인을 실제로 사용해 본 구성입니다. Hermes는 Mac에 직접 설치하고, ntfy는 같은 컴퓨터의 Docker에서 실행하며, 휴대폰은 같은 tailnet에 있습니다. `<machine>.<tailnet>.ts.net`은 그 컴퓨터의 tailnet 이름(`tailscale status`에 표시됩니다)으로, `8447`은 `tailscale serve status`에 아직 없는 HTTPS 포트로 바꾸세요.

```sh
# 1. ntfy. 루프백에서만 수신하고, 기기가 사용할 주소를 알려 줍니다
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. Tailscale의 인증서로, tailnet 안에서만 HTTPS 제공
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. 휴대폰이 사용할 주소로 확인
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

Tailscale에 연결된 휴대폰에서:

1. ntfy 앱에서: 오른쪽 위 메뉴 → 설정(Settings) → 기본 서버(Default server)에 `https://<machine>.<tailnet>.ts.net:8447`을 지정합니다. 토픽을 직접 구독하지 마세요. 그렇게 해도 기본 서버는 바뀌지 않으며, Talaria가 자기 토픽을 직접 만듭니다.
2. Talaria에서: 설정 → 알림 → 실시간 알림. 켜거나, 이미 켜져 있었다면 껐다가 다시 켜세요. 그래야 기기가 내 서버에 등록됩니다. 그러면 ntfy의 목록에 Talaria 항목이 새로 나타납니다.

3. 선택 사항: ntfy 앱은 `ntfy.sh`가 아닌 서버에 대해 배터리를 덜 쓰도록 WebSocket을 제안합니다. 앱의 안내(‘Use WebSockets’)를 받아들이거나, 설정 → 고급(Advanced) → 연결 프로토콜(Connection protocol)에서 지정하세요. 서버에서는 바꿀 것이 없습니다. `tailscale serve`가 WebSocket을 그대로 통과시킵니다(tailnet 주소를 통해 `/<topic>/ws`가 `101 Switching Protocols`로 응답합니다). 그 뒤 앱이 연결 오류를 알리면 같은 설정을 원래대로 되돌리세요.

알림이 어디로 갔는지 보려면 Hermes 게이트웨이 로그에서 플러그인이 남긴 줄을 찾으세요: `talaria-notify: sent to <host>: HTTP 200`. 여기에 아직 `ntfy.sh`가 나온다면 기기가 내 서버에 아직 등록되지 않은 것입니다.

여기서 서버는 로그인을 요구하지 않습니다. tailnet의 어떤 기기든 게시하고 구독할 수 있으며, `ntfy.sh`에서와 마찬가지로 토픽 이름이 곧 비밀입니다. `tailscale serve`는 (`tailscale funnel`과 달리) tailnet 안에만 머물기 때문에 tailnet 밖에서는 아무것도 접근할 수 없습니다. 플러그인의 `allow_http_endpoints`는 `false` 그대로입니다. 주소가 `https://`이기 때문입니다.

되돌리려면 `tailscale serve --https=8447 off`와 `docker rm -f ntfy`를 실행하세요.

시험해 보지 않은 것: Docker 컨테이너 안의 Hermes가 tailnet 주소에 접근하는 경우.

### 알아 둘 점

- **어느 서버를 쓸지는 플러그인이 아니라 기기가 결정합니다.** 플러그인은 각 기기가 등록할 때 쓴 엔드포인트로 보냅니다. 서버를 바꾸려면 ntfy 앱에서 바꾸고 Talaria에서 다시 등록해야 합니다. 플러그인을 업데이트하거나 재시작해도 아무것도 옮겨지지 않습니다.
- **각 기기는 Tailscale에 계속 연결되어 있어야 합니다.** 연결되어 있지 않은 동안에는 푸시가 도착하지 않으며, 보고서는 나중에 Talaria 자체 확인으로 도착합니다. Android는 한 번에 VPN 하나만 실행합니다.
- **Hermes 컴퓨터가 ntfy 주소에 접근할 수 있어야 합니다.** Hermes를 Docker 컨테이너에서 실행한다면, 컨테이너 안에서 tailnet 이름이 해석되고 응답하는지 확인하세요.
- ntfy 앱은 `ntfy.sh`가 아닌 서버에 대해 자체 연결을 계속 열어 두며, 그동안 고정 알림을 표시합니다.
- HTTPS 없이 쓰려면 2단계 대신 `allow_http_endpoints: true`를 설정하세요. 연결은 이미 Tailscale이 암호화하고, 알림 하나하나도 해당 기기에 맞춰 암호화됩니다.

## 이 플러그인이 의존하는 것

이 플러그인은 Hermes 자체의 Hermes Mobile 플러그인 뒤에 놓이며, 그 플러그인이 지금은 하고 있지만 서드파티를 위해 문서화하지는 않은 두 가지에 의존합니다. 루프백 `http://`의 릴레이를 받아 준다는 것, 그리고 그곳에 보내는 내용의 형태입니다. 둘 중 하나라도 바뀌면 실시간 알림이 멈추고, 이 플러그인이 업데이트될 때까지 Talaria는 자체 확인으로 돌아갑니다.

플러그인은 Hermes 안에서 작은 HTTP 리스너를 시작합니다. Hermes의 플러그인 문서는 이를 제공하지도 금지하지도 않습니다.

## 앱 개발자용

이 플러그인은 Talaria 전용이 아닙니다. UnifiedPush를 받을 수 있는 앱이라면 같은 알림을 받을 수 있습니다.

1. ntfy 같은 UnifiedPush 디스트리뷰터에 등록해 엔드포인트와 Web Push 키를 받습니다.
2. Hermes 로그인 뒤에 있는 경로로 기기를 이 플러그인에 등록합니다.
3. 이 플러그인의 status 경로가 알려 주는 릴레이 주소로 프로필을 Hermes Mobile 플러그인과 페어링합니다. 돌려받은 `install_id`와 `preview_key`를 보관합니다.
4. 푸시를 받으면 Web Push를 복호화한 뒤, 봉인된 부분을 `preview_key`로 엽니다. 봉인된 부분이 없는 메시지는 버립니다.

경로, 단계, 메시지 형식은 [docs/protocol.md](protocol.md)에 있습니다.

만들기 전에 알아 둘 것:

- **브라우저 푸시는 안 됩니다.** 푸시에 VAPID 헤더가 없는데 브라우저의 푸시 서비스는 이를 요구하므로, 웹 페이지는 브라우저 자체 푸시로 받을 수 없습니다.
- **시험해 본 디스트리뷰터는 ntfy뿐**입니다. UnifiedPush 디스트리뷰터는 Android와 Linux용이 있고 iOS용은 없습니다.
- **프로필마다 릴레이는 하나.** 이 플러그인으로 페어링한 프로필은 공식 Hermes Mobile 앱과의 페어링이 풀리고, 반대도 마찬가지입니다.

## 개발

```sh
python -m pytest --no-skips    # pytest, cryptography, fastapi, httpx가 필요합니다. 뒤의 둘이 없으면 경로 테스트를 건너뜁니다
```

모든 풀 리퀘스트는 GitHub에서 같은 테스트를 실행합니다(`.github/workflows/test.yml`). 코드 변경이 있는 PR을 열기 전에 pytest를 실행하고 Hermes 0.23.6과 1.0.0에서 테스트하세요. 버전마다 플러그인을 설치하고, `hermes talaria-notify doctor`를 실행하고, 로컬 푸시 서버에 등록된 기기로 `hermes send -t push "test"`를 써서 테스트 알림을 하나 보내세요.

코드를 바꿀 때 반드시 지켜져야 하는 것은 [AGENTS.md](../AGENTS.md)를 참고하세요.

## 현재 상태

버전 0.2.0입니다. 개인 수신함 알림은 기본적으로 꺼져 있습니다. Android 휴대폰 한 대에서 `ntfy.sh`를 거쳐서, 그리고 Tailscale 뒤에 직접 호스팅한 ntfy([위 예시](#예시-tailscale-serve-뒤의-docker-ntfy))를 거쳐서 사용했고, 로컬 푸시 서버를 상대로도 사용했습니다.

## 감사의 말

Talaria는 kaishi00이 만든 iOS 클라이언트 [hermes-conduit](https://github.com/kaishi00/hermes-conduit)에서 영감을 받았습니다. 다만 별개의 프로젝트로, Hermes 네이티브 API를 바탕으로 처음부터 새로 만들었습니다. hermes-conduit과 코드를 공유하지 않으며, Conduit의 플러그인이나 프로토콜과도 호환되지 않습니다. 이름은 Hermes의 날개 달린 샌들에서 따왔습니다. [Hermes Agent](https://github.com/NousResearch/hermes-agent)는 Nous Research가 만들었습니다. 푸시는 [UnifiedPush](https://unifiedpush.org)와 [ntfy](https://ntfy.sh)를 통해 전달됩니다.

## 라이선스

[hermes-conduit](https://github.com/kaishi00/hermes-conduit)과 마찬가지로 [MIT](../LICENSE) 라이선스입니다. 이 플러그인에는 서드파티 코드가 들어 있지 않습니다. Hermes에 함께 들어 있는 `cryptography`와 FastAPI 패키지를 사용합니다.
