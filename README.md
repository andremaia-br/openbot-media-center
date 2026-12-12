# OpenBot Media Center

**One place for every video and image your [OpenBot](https://github.com/nightly-labs/openbot) agents deliver, opened right inside the chat.** Each project is a folder. Versions sent to a review card arrive by themselves, the approved piece moves to `final/`, and old versions are cleaned up after you approve and the original is on Google Drive.

It works with [OpenBot Video Review](https://github.com/andremaia-br/openbot-video-review) and [OpenBot Image Review](https://github.com/andremaia-br/openbot-image-review), and it also works without them.

[Leia em português](README.pt-BR.md)

> The interface and the commands are in Brazilian Portuguese.

## Why

Agents that make videos and images leave files everywhere: versions next to tests, copies in two folders, raw footage nobody remembers. When you want the approved piece from last week, you have to ask an agent to find it. Disk space fills up with versions nobody will watch again.

The Media Center fixes this with one rule, **a project is a folder**, and with one chat card where you see and clean everything.

## What you get

| | |
|---|---|
| **A card in the chat** | A 16:9 cover with thumbnails and an **Acessar Central de Mídia** button. A tap opens the full page inside the card, and ✕ goes back to the cover. It works on the iPhone app, the desktop app and the web. |
| **Videos and Images tabs** | Each project shows its current piece, its status (in production, in review, approved), its versions, its material and the Drive link. |
| **Automatic intake** | Every version an agent sends to a review card is copied into `versoes/`. When you approve the card, the last version goes to `final/`. Agents' own test reviews can be excluded. |
| **Loose files, grouped** | Videos and images lying loose in your art folders appear under "Fora de projeto", grouped by folder. Move each one into a project's `material/`, or delete it. |
| **Hidden area** | A closed section that lists every loose video on the server, biggest folders first, so you can clean up by hand. |
| **Delete a folder** | Delete a whole project folder, or every loose file of a group. Both need two taps, and projects in review or approved without a Drive link are protected. |
| **Cleanup** | 7 days after approval, previews, old versions and the agent's work folders go away. After 30 days the last version goes too, and only `final/` stays. Nothing is cleaned until the project has a Drive link. |
| **Light copies** | Videos are served as small H.264 copies and images as 1600 px JPEGs, with thumbnails, so the page stays fast on a phone. |

Every move and delete is written to a log.

## How it works

```
Arte/2026-12/<project>/
  projeto.json   title, agent, linked reviews, Drive link, approval date
  material/      assets for this project
  versoes/       <project>-v01, -v02…   (carousel: -v02-1, -v02-2…)
  final/         the approved piece
```

- `videoteca.py servir` serves the page and its small JSON API on `127.0.0.1`. Your reverse proxy publishes it under a path. The page lives under a secret key in the URL, like the review cards.
- `videoteca.py ciclo` runs every 10 minutes. It imports from the review cards, applies the cleanup and prepares the light copies.
- Agents use the `centraldemidia` command (a symlink to `videoteca.py`). See [docs/GUIA-DO-AGENTE.md](docs/GUIA-DO-AGENTE.md).

## Setup

Requirements: Linux, Python 3.8 or later, `ffmpeg` and `ffprobe`, and a reverse proxy with HTTPS (examples use Caddy). The program uses `/usr/bin/ffmpeg` when executable; otherwise it searches for `ffmpeg` on `PATH`.

1. Clone the repository into `/opt/openbot-media-center` and give it to the OpenBot user. The secret key is created next to the script the first time it is needed.
2. Copy `deploy/config.example.json` to `/opt/openbot-media-center/config.json` and edit it (see the table below). You can also point `CENTRAL_CONFIG` to another path.
3. Link the agents' command: `ln -s /opt/openbot-media-center/videoteca.py /usr/local/bin/centraldemidia`.
4. Install the units in `deploy/`, then enable them: `systemctl enable --now central-de-midia.service central-de-midia-ciclo.timer`.
5. Add the route in `deploy/Caddyfile` to your site and reload the proxy.
6. Put `docs/GUIA-DO-AGENTE.md` in your agents' shared folder and tell them to follow it.
7. Ask an agent to run `centraldemidia cartao` and post the HTML with `openbot.html_render`.

Run `./teste.sh` to check the whole flow in a throwaway folder. It does not touch your files or your `config.json`.

### Configuration

| Key | What it is |
|---|---|
| `base` | OpenBot data folder (it has `Shared/` and `Agents/`). The hidden area searches here. |
| `raizes` | Folders that hold projects. Reviews whose files come from the second folder become projects there; all others go to the first one. |
| `revisao`, `revisao_imagem` | Data folders of the video and image review cards. |
| `ignorar_origens` | Reviews whose files come from these folders are ignored. Use this for an agent's test reviews. |
| `site` | Where light copies and thumbnails are stored. |
| `url` | Public address of the page, ending with `/`. The secret key is added after it. |
| `porta` | Local port of the page server. |
| `dono` | Name written in the logs when you move or delete something. |
| `log_limpeza`, `log_movimentos` | Log files. |
| `fora_da_busca` | Extra folders the hidden area must skip. |

An optional `agentes.json` next to the script maps agent ids to names, so the hidden area shows "Videomaker" instead of `agent-455c…`.

Default paths still target the OpenBot data layout for compatibility. To run elsewhere, use `CENTRAL_CONFIG` to select a JSON file with environment paths for `base`, `raizes`, `revisao` and `revisao_imagem`. Generic example for both review inputs:

```json
{
  "base": "/srv/media-center/data",
  "raizes": ["/srv/media-center/projects", "/srv/media-center/personal-projects"],
  "revisao": "/srv/reviews/video",
  "revisao_imagem": "/srv/reviews/image",
  "site": "/srv/media-center/site",
  "url": "https://media.example/",
  "log_limpeza": "/srv/media-center/logs/cleanup.log",
  "log_movimentos": "/srv/media-center/logs/moves.log"
}
```

`CENTRAL_CONFIG=/etc/media-center/config.json python3 /opt/media-center/videoteca.py importar` runs the local CLI import. `videoteca.py servir` serves the page and its HTTP API for Media Center actions; it is not a review webhook endpoint. The `cartao` command only generates HTML for an OpenBot card, which an agent can post with `openbot.html_render`. Card delivery is OpenBot-specific; the CLI and Media Center web server can be used without it. Review completion events belong to the review producer projects.

## Security

- The page has no login. Like the review cards, it is protected only by the secret key in its address, and the key only appears inside the chat. Anyone with the address can move and delete loose files. Never share it outside OpenBot. To revoke it, delete the `chave` file and restart the service; the old address stops working.
- The server only moves and deletes files it listed itself, never a path sent by the page. It refuses to delete a folder that holds another project, a project in review, or an approved project without a Drive link.
- The systemd units run as the OpenBot user with a read-only system and write access only where the files live.

## Limits

- One server, one owner. There are no accounts or permissions per person.
- The page cannot attach itself to the OpenBot login, because OpenBot runs cards isolated from your session.
- `.MOV` files from an iPhone in the hidden area are served as originals. They play in Safari but may not play in Chrome.
- There are no screenshots yet, because the real collection is private.

## License

MIT
