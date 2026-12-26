# Proxy-lists

> [!IMPORTANT]
> **The lists have moved to https://github-proxy-list.shawty.club**
>
> Files in this repository are no longer updated and contain no proxies.
> `raw.githubusercontent.com` cannot redirect, so please update your links using the table below.

Public HTTP, HTTPS, SOCKS4 and SOCKS5 proxies collected from open sources, validated for format and deduplicated.

## Download

| List | Link |
|---|---|
| All protocols, `ip:port` | https://github-proxy-list.shawty.club/all.txt |
| All unique IPs without ports | https://github-proxy-list.shawty.club/all_no_ports.txt |
| HTTP | https://github-proxy-list.shawty.club/http.txt |
| HTTPS | https://github-proxy-list.shawty.club/https.txt |
| SOCKS4 | https://github-proxy-list.shawty.club/socks4.txt |
| SOCKS5 | https://github-proxy-list.shawty.club/socks5.txt |

```bash
curl -fsSLO https://github-proxy-list.shawty.club/all.txt
curl -fsS https://github-proxy-list.shawty.club/http.txt | head
```

One entry per line. The order is shuffled. A proxy can appear in several lists if sources report several protocols.

Responses are cached for a few minutes, so there is no need to download a file more often than every 10 minutes.

## Old link → new link

| Old | New |
|---|---|
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/all.txt` | https://github-proxy-list.shawty.club/all.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/all_no_ports.txt` | https://github-proxy-list.shawty.club/all_no_ports.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/http.txt` | https://github-proxy-list.shawty.club/http.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/https.txt` | https://github-proxy-list.shawty.club/https.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/socks4.txt` | https://github-proxy-list.shawty.club/socks4.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/socks5.txt` | https://github-proxy-list.shawty.club/socks5.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/sorted/all.txt` | https://github-proxy-list.shawty.club/all.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/sorted/all_no_ports.txt` | https://github-proxy-list.shawty.club/all_no_ports.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/sorted/http.txt` | https://github-proxy-list.shawty.club/http.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/sorted/https.txt` | https://github-proxy-list.shawty.club/https.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/sorted/socks4.txt` | https://github-proxy-list.shawty.club/socks4.txt |
| `https://raw.githubusercontent.com/Tsprnay/Proxy-lists/master/proxies/sorted/socks5.txt` | https://github-proxy-list.shawty.club/socks5.txt |

## Run locally

```bash
pip install -r requirements.txt
python main.py
```

The result is written to `dist/`. Sources are listed in `sites.json`.

## Disclaimer

The proxies come from public lists and are not checked for availability or safety. Do not send sensitive data through them. You use them at your own risk.
