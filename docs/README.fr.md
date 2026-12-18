<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Notifications en temps réel pour Talaria**

Une extension pour [Hermes Agent](https://github.com/NousResearch/hermes-agent) qui envoie les notifications à l’app Android [Talaria](https://github.com/0t2/hermes-talaria-android) à l’instant où elles surviennent.<br>
Aucun serveur propre : elle s’exécute dans le Hermes que vous avez déjà.

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;<b>Français</b>&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[Installation](#installation) · [Journal des modifications](../CHANGELOG.md) · [Talaria pour Android](https://github.com/0t2/hermes-talaria-android) · [Talaria pour le web](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**En bref**

- Une extension sur Hermes, l’app ntfy sur le téléphone, un interrupteur dans Talaria : les notifications arrivent en quelques secondes au lieu de quelques minutes.
- Rien d’autre à faire tourner. Par défaut, le push passe par le `ntfy.sh` public, qui ne voit jamais qu’un message chiffré.
- Facultatif : votre propre serveur ntfy à l’intérieur d’un tailnet, pour que rien ne quitte votre réseau et qu’il n’y ait aucune limite quotidienne.
- Vous hésitez entre les deux ? Donnez [le prompt ci-dessous](#laisser-votre-hermes-sen-charger) à votre Hermes : il examine votre installation et suggère l’un des deux.

> [!NOTE]
> Talaria est un client non officiel. Il n’est ni conçu, ni approuvé, ni pris en charge par Nous Research.

Talaria fonctionne sans cette extension : il vérifie lui-même si une tâche planifiée a remis son rapport ou si une réponse est terminée, avec quelques minutes de retard. Une fois l’extension installée sur votre Hermes, la notification arrive en quelques secondes, sur chaque appareil que vous avez enregistré.

## Ce que vous installez

- **Sur la machine Hermes :** cette extension. Elle s’exécute dans Hermes ; il n’y a aucun autre service à démarrer.
- **Sur chaque téléphone ou tablette :** l’app [ntfy](https://ntfy.sh), qui reçoit le push et le transmet à Talaria.
- **Aucun serveur à vous.** Par défaut, le push passe par le `ntfy.sh` public, qui ne voit jamais qu’un message chiffré. Faire tourner votre propre serveur ntfy est facultatif.

Seul ntfy est pris en charge pour l’instant. Talaria parle [UnifiedPush](https://unifiedpush.org) : d’autres distributeurs peuvent donc fonctionner, mais aucun n’a été testé.

Deux façons d’acheminer le push :

| | TL;DR | À choisir quand |
|---|---|---|
| **`ntfy.sh`** (par défaut) | Rien à faire tourner ni à régler. Une limite quotidienne de messages s’applique. | Vous voulez le moins d’entretien possible, ou votre téléphone n’est pas sur un tailnet. |
| **[Votre propre ntfy sur Tailscale](#votre-propre-serveur-ntfy-sur-tailscale)** | Un conteneur et une ligne `tailscale serve`. Aucune limite, et rien ne quitte votre réseau. Le téléphone doit rester connecté à Tailscale. | La machine Hermes et votre téléphone sont déjà sur le même tailnet. |

## Installation

**TL;DR :** deux commandes sur la machine Hermes, puis un interrupteur dans l’app.

Talaria Notify prend en charge Hermes 0.23.6 et 1.0.0 et est testé avec ces deux versions. Il lui faut l’extension Hermes Mobile (`hermes-mobile-app-connector`) activée. Hermes l’installe et l’active par défaut quand il peut la télécharger.

Hermes 0.23.6 obtient l’entrée du connecteur depuis le catalogue d’extensions en ligne : une installation neuve hors ligne n’a donc pas de connecteur. Hermes 1.0.0 inclut cette entrée dans son catalogue intégré, mais doit tout de même télécharger l’extension elle-même lors d’une installation neuve.

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

Les deux mêmes commandes fonctionnent pour une installation directe sur l’hôte comme dans un conteneur Docker. Aucun redémarrage n’est nécessaire.

Lancée dans un terminal, l’installation se termine par un menu des deux réglages de l’extension. Choisissez **Done** (ou appuyez sur `q`) : les valeurs par défaut conviennent, sauf si vous faites tourner votre propre serveur ntfy sans TLS.

Ensuite, dans Talaria sur chaque appareil : Paramètres, Notifications, Notifications en temps réel. Une fois un appareil enregistré, `hermes send -t push "test"` envoie une notification à travers toute la chaîne sans appeler de modèle.

Sur Android, **Progression en direct** est désactivée par défaut. Activez-la sur chaque appareil pour recevoir en silence les mises à jour `/activity` de Hermes Mobile. Elles comptent dans votre quota de notifications. Les anciennes versions du plugin envoient toujours les notifications habituelles.

Pour mettre à jour : `hermes plugins update talaria-notify`. Hermes 0.23.6 recharge l’extension de lui-même et le signale ; s’il demande plutôt un redémarrage, lancez `hermes gateway restart` (et redémarrez le tableau de bord, si vous en faites tourner un séparément).

La mise à jour depuis une copie installée avant que l’adresse du relais ne comporte un jeton (voir [CHANGELOG.md](../CHANGELOG.md)) exige toujours ce redémarrage, celui de la passerelle et celui d’un tableau de bord lancé séparément : d’ici là, Hermes donne encore aux apps l’ancienne adresse, à laquelle le relais mis à jour ne répond plus. Après le redémarrage, chaque profil doit être associé de nouveau. Talaria le fait de lui-même à sa prochaine synchronisation ; ouvrir l’app, ou désactiver puis réactiver les notifications en temps réel, le fait tout de suite. Tant qu’un appareil ne l’a pas fait, les notifications arrivent par la vérification de l’app elle-même, avec quelques minutes de retard.

Pour désinstaller : désactivez d’abord les notifications en temps réel dans l’app, puis lancez `hermes plugins remove talaria-notify`, puis redémarrez Hermes (`hermes gateway restart`, ainsi qu’un tableau de bord lancé séparément). L’extension cesse d’écouter quand Hermes la décharge ; le redémarrage s’en assure sur un Hermes qui ne le fait pas. Ce qui reste, c’est `plugin-data/talaria-notify/` dans le répertoire Hermes racine : `devices.json` (l’endpoint de push et la clé publique de chaque appareil), `relay-token` et un `devices.json.lock` (plus `devices.json.corrupt` si le fichier a un jour été endommagé). Supprimez le dossier une fois l’extension retirée. L’app passe en premier parce qu’un profil encore associé garde dans Hermes l’adresse du relais, où plus rien ne répond.

### Laisser votre Hermes s’en charger

**TL;DR :** collez ceci dans une discussion avec votre Hermes. Il vérifie votre installation, installe l’extension, recommande un serveur de push adapté à votre environnement et attend votre réponse avant de lancer quoi que ce soit en dehors de Hermes.

```text
Configure les notifications en temps réel pour Talaria sur ce Hermes. Commence par lire le
README à l’adresse https://github.com/0t2/hermes-talaria-notify puis suis les étapes
ci-dessous. Demande-moi avant toute action qui modifie cette machine en dehors de
Hermes.

1. Vérifie, et dis-moi ce que tu as trouvé :
   - ta version de Hermes (l’extension est testée avec 0.23.6 et 1.0.0) et si l’extension
     `hermes-mobile-app-connector` est activée ;
   - si tu tournes sur l’hôte ou dans un conteneur Docker ;
   - si cette machine a Tailscale (`tailscale status`) et Docker (`docker version`) ;
   - si un serveur ntfy tourne déjà ici.

2. Installe l’extension : `hermes plugins install 0t2/hermes-talaria-notify --enable`,
   puis `hermes talaria-notify doctor`. Montre-moi ce que doctor a affiché. Si
   l’installation ouvre un menu de réglages, garde les valeurs par défaut. Ne modifie
   aucun autre réglage de Hermes.

3. Recommande une façon d’acheminer le push, en deux ou trois phrases qui citent ce que
   tu as trouvé à l’étape 1, et attends ma réponse :
   - Le `ntfy.sh` public : rien à faire tourner, une limite quotidienne de messages, et
     le téléphone n’a besoin que d’Internet. Recommande-le quand cette machine n’a pas
     Tailscale ou pas Docker, ou quand je veux le moins d’entretien possible.
   - Mon propre ntfy à l’intérieur de mon tailnet : un conteneur et une ligne
     `tailscale serve`, aucune limite, rien ne quitte mon réseau, mais le téléphone doit
     rester connecté à Tailscale. Recommande-le quand cette machine est sur un tailnet
     et que Docker est disponible, et demande-moi si mon téléphone est sur le même
     tailnet.
   - Mon propre ntfy sans HTTPS : seulement si je le demande. Il faut alors le réglage
     `allow_http_endpoints: true` de l’extension.

4. Si je choisis mon propre ntfy, suis "Example: ntfy in Docker behind tailscale serve"
   dans le README. Regarde d’abord `tailscale serve status`, choisis un port HTTPS libre
   et ne touche pas à ce qui est déjà servi. Vérifie ensuite `/v1/health` via l’adresse
   du tailnet. Si tu es dans un conteneur et que tu ne peux pas lancer Docker ou
   Tailscale, donne-moi les commandes complétées pour cette machine et attends que je te
   dise qu’elles ont été exécutées. Si Hermes tourne dans un conteneur, vérifie aussi
   depuis l’intérieur de celui-ci que l’adresse ntfy est résolue et répond.

5. Termine par ce que je dois faire sur mon téléphone, avec la vraie adresse renseignée :
   installer l’app ntfy ; avec mon propre serveur, le définir comme serveur par défaut
   dans les paramètres de ntfy ; puis, dans Talaria, ouvrir Paramètres, Notifications,
   Notifications en temps réel et les activer (les désactiver puis les réactiver si
   elles l’étaient déjà). Dis-moi de ne pas m’abonner à un sujet (topic) à la main.
   Propose ensuite de lancer `hermes send -t push "test"`, et lis dans le journal de la
   passerelle la ligne `talaria-notify: sent to <host>` pour confirmer par quel serveur
   la notification est passée.
```

## Fonctionnement

```
Hermes termine une tâche planifiée ou une réponse
  -> l’extension Hermes Mobile envoie la notification à cette extension, en loopback
  -> cette extension la chiffre pour chaque appareil enregistré (Web Push, RFC 8291) et l’envoie
     à l’endpoint ntfy de l’appareil
  -> l’app ntfy de l’appareil la transmet à Talaria, qui la déchiffre et vous notifie
```

- L’extension n’écoute que sur `127.0.0.1:8377`. Rien n’est ouvert sur le réseau ; elle ne fait que des requêtes sortantes.
- Cet écouteur ne répond qu’aux programmes de la machine Hermes. Il refuse une requête faite par une page web (une requête avec un `Origin`, ou avec un `Host` autre que `127.0.0.1:8377` ou `localhost:8377`), une requête passée par un proxy (`X-Forwarded-…`, `Forwarded` ou `Via`) et une requête que l’extension a elle-même envoyée, afin que l’endpoint d’un appareil ne puisse pas faire revenir une notification à l’intérieur. Ne placez pas de proxy devant lui.
- L’adresse à laquelle Hermes envoie les notifications se termine par un jeton aléatoire, créé à la première utilisation et conservé dans `plugin-data/talaria-notify/relay-token`, lisible par vous seul. Une requête sans ce jeton reçoit `404` : un programme lancé par un autre utilisateur de la machine ne peut donc rien faire envoyer à vos appareils, et n’apprend ni quels appareils existent ni comment les push se sont passés. Les programmes que vous lancez vous-même peuvent lire ce fichier, comme ils peuvent lire le reste de votre répertoire Hermes.
- Cela vaut tant que Hermes tient le port. Un programme qui écoute sur `127.0.0.1:8377` avant Hermes, ou pendant que la passerelle est arrêtée, reçoit à sa place ce que Hermes y envoie : l’adresse avec son jeton, et les notifications telles que Hermes les a chiffrées, qu’il ne peut pas lire. L’extension le signale alors dans le journal (`port 8377 is held by a program that does not answer as this plugin's relay`) et `doctor` échoue. N’importe quel programme de la machine peut aussi tenir l’écouteur occupé, si bien que les notifications arrivent en retard, par la vérification de l’app elle-même. Sur une machine que vous partagez avec des personnes en qui vous n’avez pas confiance, gardez la passerelle en marche et consultez `doctor` quand les notifications s’arrêtent.
- Elle transmet ce qu’envoie l’extension Hermes Mobile sans le lire, hormis le type de la notification. Le texte d’une notification est déjà chiffré par Hermes avec une clé que seuls vos appareils détiennent, et il est chiffré une fois de plus pour chaque appareil.
- C’est l’extension Hermes Mobile, et non celle-ci, qui décide quelles notifications existent et quand une tâche reste silencieuse.
- Un appareil s’enregistre via des routes protégées par votre connexion à Hermes. Les enregistrements sont conservés dans `plugin-data/talaria-notify/devices.json`, dans votre répertoire Hermes, lisible par vous seul. Ils contiennent l’endpoint de push et la clé publique de chaque appareil.
- Supprimer `relay-token` en fait créer un nouveau. Chaque profil doit alors être associé de nouveau, comme après la mise à jour décrite dans Installation.
- Les journaux indiquent l’hôte du serveur de push et le résultat, jamais un endpoint, une clé ni le moindre texte.

## Limites

- **`ntfy.sh` impose une limite quotidienne de messages** pour l’usage gratuit. Chaque notification compte une fois par appareil. Une fois la limite atteinte, l’extension ne réessaie pas ; la vérification de l’app elle-même apporte tout de même le rapport plus tard. Pour rester en dessous, choisissez dans l’app quels types de notification un appareil reçoit, ou faites tourner votre propre serveur ntfy.
- **Non essayé sous Windows.** L’écouteur y prend le port pour lui seul, mais rien n’y a été exécuté.
- **Un profil ne peut pas être associé en même temps à l’app officielle Hermes Mobile.** Hermes conserve une seule adresse de relais par profil.
- **Avec `plugins.isolation: host`, il n’y a aucune notification push**, car l’extension Hermes Mobile elle-même ne peut pas s’y exécuter.
- Chaque tentative dispose de 10 secondes au total pour résoudre le nom du serveur, se connecter, envoyer le push et lire la réponse. Les échecs temporaires, comme une connexion impossible, un délai dépassé, un `408`, un `5xx` qui justifie un nouvel essai ou la saturation des résolutions de noms, peuvent donner lieu à trois nouvelles tentatives au plus si la file d’attente a de la place. Elles sont prévues 1, 2 et 4 secondes après l’échec précédent et s’exécutent à part des premières tentatives, quatre à la fois. Avec les trois nouvelles tentatives et sans attente dans la file, il faut environ 7 secondes pour des erreurs immédiates et 47 secondes pour des délais dépassés à chaque tentative. Si le push échoue encore à la fin des tentatives, la notification est abandonnée pour cet appareil. La saturation des résolutions de noms laisse le compteur d’échecs de l’appareil inchangé.
- Lorsque Hermes s’arrête ou décharge l’extension, les envois en attente sont abandonnés et ceux en cours peuvent être interrompus. La vérification de Talaria récupère le rapport plus tard.
- ntfy répond `507` pour un appareil dont l’app ntfy n’est pas connectée au serveur (désinstallée, ou pas encore configurée). Il n’y a pas de nouvelle tentative, et l’enregistrement est conservé.
- Un appareil que cinq notifications de suite n’ont pas atteint n’est plus essayé qu’une fois toutes les 15 minutes, au lieu de l’être à chaque fois, jusqu’à ce qu’un push passe ; la route d’état l’indique et `doctor` le signale. Tant que cette vérification est en attente ou en cours, les autres notifications ignorent cet appareil. Après 30 jours sans succès, son enregistrement est supprimé, comme il l’est immédiatement quand le serveur de push indique que l’endpoint n’existe plus (`404`, `410`). L’app s’enregistre de nouveau d’elle-même à sa prochaine synchronisation. Les envois que l’extension n’a pas pu chiffrer ou que `allow_http_endpoints` a bloqués sont exclus de ces limites.
- Une notification trop longue pour un seul push (environ 4 Ko) est remplacée par une courte note sans son texte. Talaria n’affiche rien pour cette note ; sa propre vérification apporte le rapport plus tard.
- Au plus 16 appareils par profil, et 64 profils ayant des appareils.
- `doctor` affiche le dernier résultat de chaque inscription active depuis le démarrage du relais et les motifs des 32 dernières suppressions automatiques, tous profils confondus. Réinscrire un appareil efface son résultat précédent.
- Le relais vérifie l’inscription avant la première tentative et les suivantes. Il ignore l’appareil si l’inscription a été supprimée ou remplacée, ou si l’appareil est encore en pause. Si un test réussit pour la même inscription, le relais envoie la notification en attente. Après une mise à jour, redémarrez tout tableau de bord qui utilise encore l’ancien code avant de réinscrire l’appareil. Avec ce code, le relais ne peut pas distinguer deux inscriptions identiques effectuées à la même seconde.
- Si `devices.json` est un jour endommagé, rien n’est transmis, le journal le signale à chaque notification et `doctor` échoue. Le prochain appareil à s’enregistrer démarre un nouveau fichier ; l’extension garde l’ancien à côté sous le nom `devices.json.corrupt` au lieu de l’écraser. Les appareils qui y figuraient doivent désactiver puis réactiver les notifications en temps réel. Un `devices.json` ou un `relay-token` qui ne peut pas être ouvert (son propriétaire ou ses permissions ont changé) est laissé tel quel et signalé de la même façon : corrigez les permissions, rien n’est à associer de nouveau. Si le fichier est endommagé, la suppression d’un appareil renvoie une erreur et laisse le fichier en place.

## Réglages

Dans le `config.yaml` du répertoire Hermes racine, sous `plugins.entries.talaria-notify.settings` :

| Clé | Valeur par défaut | Signification |
|---|---|---|
| `port` | `8377` | Port loopback du relais |
| `private_inbox` | `false` | Autoriser les alertes Android de `talaria-cli` pour la boîte privée, sans texte ni titre. Après l’association, utiliser `talaria push NAME CODE` pour les activer ou `talaria push NAME off` pour les arrêter. |
| `allow_http_endpoints` | `false` | Envoyer aussi aux endpoints `http://` : un ntfy auto-hébergé sans TLS |

Avec `ntfy.sh`, il n’y a rien à régler : ses endpoints sont déjà en `https://`, et Hermes n’a besoin d’aucun certificat pour cette extension.

Redémarrez Hermes après avoir modifié `port` : l’écouteur ne change de port qu’à ce moment-là, et les apps s’associent de nouveau avec la nouvelle adresse à leur prochaine synchronisation. `allow_http_endpoints` est lu à chaque envoi : une fois désactivé, l’extension cesse d’envoyer aux endpoints `http://` qui se sont enregistrés pendant qu’il était activé. Un réglage inutilisable (un port en dehors de 1024 à 65535, une configuration illisible) cède la place à la valeur par défaut, et `doctor` échoue jusqu’à ce qu’il soit corrigé.

## Votre propre serveur ntfy sur Tailscale

**TL;DR :** faites tourner ntfy à côté de Hermes, placez-le derrière `tailscale serve` pour le HTTPS, faites pointer l’app ntfy dessus. L’extension n’a besoin d’aucun réglage pour cela.

Facultatif. Avec un serveur ntfy à l’intérieur de votre tailnet, les notifications ne quittent jamais votre propre réseau, et `ntfy.sh` et ses limites n’entrent plus en jeu. Cette extension n’a besoin d’aucune modification pour cela : elle envoie à l’endpoint que l’app ntfy remet à Talaria, quel qu’il soit.

Ce qu’il faut :

1. **Faites tourner ntfy** sur une machine de votre tailnet ; la machine Hermes elle-même convient. Voir le [guide d’installation de ntfy](https://docs.ntfy.sh/install/).
2. **Donnez-lui HTTPS via Tailscale**, pour que le comportement par défaut de l’extension (endpoints `https://` uniquement) reste valable. Avec MagicDNS et les certificats HTTPS activés pour le tailnet, [`tailscale serve`](https://tailscale.com/kb/1312/serve) place le port de ntfy derrière `https://<machine>.<tailnet>.ts.net` avec un vrai certificat.
3. **Réglez le `base-url` de ntfy** sur cette adresse, et `behind-proxy: true`. L’endpoint que reçoit un appareil est construit à partir de `base-url` ; s’il est faux, Hermes est envoyé vers une adresse qu’il ne peut pas joindre.
4. **Si vous avez activé le contrôle d’accès dans ntfy**, autorisez tout le monde à publier dans les sujets (topics) UnifiedPush : `ntfy access '*' 'up*' write-only`. Le nom du sujet est le secret, comme sur `ntfy.sh`.
5. **Dans l’app ntfy de chaque appareil**, définissez cette adresse comme serveur par défaut, puis désactivez et réactivez les notifications en temps réel dans Talaria, pour que chaque appareil enregistre un endpoint sur votre serveur.

### Exemple : ntfy dans Docker derrière tailscale serve

**TL;DR :** trois commandes sur la machine Hermes, deux réglages sur le téléphone.

C’est une configuration avec laquelle l’extension a été utilisée : Hermes installé directement sur un Mac, ntfy dans Docker sur la même machine, et le téléphone sur le même tailnet. Remplacez `<machine>.<tailnet>.ts.net` par le nom de la machine sur le tailnet (`tailscale status` l’affiche), et `8447` par n’importe quel port HTTPS que `tailscale serve status` ne liste pas encore.

```sh
# 1. ntfy, en loopback uniquement, informé de l’adresse que les appareils utiliseront
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. HTTPS à l’intérieur du tailnet uniquement, avec le certificat de Tailscale
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. Vérifier via l’adresse que le téléphone utilisera
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

Sur le téléphone, avec Tailscale connecté :

1. Dans l’app ntfy : le menu en haut à droite, Paramètres (Settings), Serveur par défaut (Default server), `https://<machine>.<tailnet>.ts.net:8447`. Ne vous abonnez pas à un sujet à la main : cela ne change pas le serveur par défaut, et Talaria crée le sien.
2. Dans Talaria : Paramètres, Notifications, Notifications en temps réel. Activez-les, ou désactivez-les puis réactivez-les si elles l’étaient déjà, pour que l’appareil s’enregistre sur votre serveur. Une nouvelle entrée pour Talaria apparaît alors dans la liste de ntfy.

3. Facultatif : l’app ntfy suggère WebSocket pour un serveur autre que `ntfy.sh`, afin de consommer moins de batterie. Acceptez sa suggestion (« Use WebSockets »), ou réglez-le dans Paramètres, Avancé (Advanced), Protocole de connexion (Connection protocol). Rien ne change sur le serveur : `tailscale serve` laisse passer WebSocket (`/<topic>/ws` répond `101 Switching Protocols` via l’adresse du tailnet). Si l’app signale ensuite une erreur de connexion, remettez ce même réglage comme avant.

Pour voir par où une notification est passée, cherchez la ligne de l’extension dans le journal de la passerelle Hermes : `talaria-notify: sent to <host>: HTTP 200`. Tant qu’elle mentionne encore `ntfy.sh`, l’appareil ne s’est pas encore enregistré sur votre serveur.

Ici, le serveur ne demande aucune authentification : n’importe quel appareil du tailnet peut publier et s’abonner, et le nom du sujet est le secret, comme sur `ntfy.sh`. Rien n’est joignable depuis l’extérieur du tailnet, car `tailscale serve` (contrairement à `tailscale funnel`) reste à l’intérieur. Le réglage `allow_http_endpoints` de l’extension reste à `false` : l’adresse est en `https://`.

Pour revenir en arrière : `tailscale serve --https=8447 off` et `docker rm -f ntfy`.

Non essayé : Hermes dans un conteneur Docker qui joint l’adresse du tailnet.

### À savoir

- **C’est l’appareil qui décide quel serveur est utilisé, pas l’extension.** L’extension envoie à l’endpoint avec lequel chaque appareil s’est enregistré. Changer de serveur se fait dans l’app ntfy, puis en s’enregistrant de nouveau depuis Talaria ; mettre à jour ou redémarrer l’extension ne déplace rien.
- **Chaque appareil doit rester connecté à Tailscale.** Tant qu’il ne l’est pas, aucun push n’arrive ; la vérification de Talaria lui-même apporte tout de même le rapport plus tard. Android ne fait tourner qu’un seul VPN à la fois.
- **La machine Hermes doit pouvoir joindre l’adresse ntfy.** Avec Hermes dans un conteneur Docker, vérifiez depuis l’intérieur du conteneur que le nom du tailnet est résolu et répond.
- L’app ntfy garde sa propre connexion ouverte vers un serveur autre que `ntfy.sh`, et affiche une notification permanente pendant ce temps.
- Sans HTTPS, réglez `allow_http_endpoints: true` au lieu de l’étape 2. Tailscale chiffre déjà la connexion, et chaque notification est en plus chiffrée pour son appareil.

## Ce sur quoi repose cette extension

Elle se place derrière l’extension Hermes Mobile de Hermes lui-même et dépend de deux choses que cette extension fait aujourd’hui sans les documenter pour les tiers : elle accepte un relais en `http://` sur loopback, et la forme de ce qu’elle y envoie. Si l’une ou l’autre change, les notifications en temps réel s’arrêtent et Talaria revient à ses propres vérifications jusqu’à ce que cette extension soit mise à jour.

L’extension démarre un petit écouteur HTTP depuis l’intérieur de Hermes. La documentation des extensions de Hermes ne le propose ni ne l’interdit.

## Pour les développeurs d’apps

Rien dans cette extension n’est lié à Talaria. Toute app qui reçoit UnifiedPush peut recevoir les mêmes notifications :

1. S’inscrire auprès d’un distributeur UnifiedPush, comme ntfy. Il donne à l’app un endpoint et ses clés Web Push.
2. Enregistrer l’appareil auprès de cette extension, par une route protégée par la connexion à Hermes.
3. Appairer le profil avec l’extension Hermes Mobile en lui donnant l’adresse du relais fournie par la route de statut de cette extension. Garder l’`install_id` et la `preview_key` qu’elle renvoie.
4. Déchiffrer chaque push (Web Push), puis ouvrir sa partie scellée avec la `preview_key`. Ignorer un message sans partie scellée.

Les routes, les étapes et le format des messages sont décrits dans [docs/protocol.md](protocol.md).

Avant de bâtir dessus :

- **Pas de push navigateur.** Les push ne portent pas d’en-tête VAPID, que les services de push des navigateurs attendent : une page web ne peut donc pas les recevoir par le push du navigateur lui-même.
- **Seul ntfy a été essayé** comme distributeur. Il existe des distributeurs UnifiedPush pour Android et Linux ; il n’y en a aucun pour iOS.
- **Un relais par profil.** Un profil appairé via cette extension n’est plus appairé avec l’app officielle Hermes Mobile, et inversement.

## Développement

```sh
python -m pytest --no-skips    # nécessite pytest, cryptography, fastapi et httpx ; sans les deux derniers, les tests des routes sont ignorés
```

Chaque pull request lance la même chose sur GitHub (`.github/workflows/test.yml`). Avant d’ouvrir une PR avec une modification du code, lancez pytest et testez sur Hermes 0.23.6 et 1.0.0. Sur chaque version, installez l’extension, lancez `hermes talaria-notify doctor`, et envoyez une notification de test à un appareil enregistré auprès d’un serveur de push local avec `hermes send -t push "test"`.

Voir [AGENTS.md](../AGENTS.md) pour ce qui doit rester vrai quand on modifie le code.

## État du projet

Version 0.2.0. Les notifications de la boîte de réception privée sont désactivées par défaut. Elle a été utilisée sur un seul téléphone Android, via `ntfy.sh` et via un ntfy auto-hébergé derrière Tailscale ([l’exemple ci-dessus](#exemple--ntfy-dans-docker-derrière-tailscale-serve)), ainsi qu’avec un serveur de push local.

## Remerciements

Talaria s’inspire de [hermes-conduit](https://github.com/kaishi00/hermes-conduit), le client iOS de kaishi00. C’est un projet indépendant, écrit de zéro sur l’API native de Hermes : il ne partage aucun code avec hermes-conduit et n’est compatible ni avec l’extension de Conduit ni avec son protocole. Il doit son nom aux sandales ailées d’Hermes. [Hermes Agent](https://github.com/NousResearch/hermes-agent) est développé par Nous Research. Les push passent par [UnifiedPush](https://unifiedpush.org) et [ntfy](https://ntfy.sh).

## Licence

[MIT](../LICENSE), comme [hermes-conduit](https://github.com/kaishi00/hermes-conduit). L’extension n’embarque aucun code tiers : elle utilise les paquets `cryptography` et FastAPI fournis avec Hermes.
