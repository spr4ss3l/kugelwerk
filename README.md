# Kugelwerk

**Paint your own animations for the Govee H6850 ball lights and load them over Bluetooth or Wi-Fi – no account, no cloud, no install.**

Govee's app only lets you pick from its own scenes. Kugelwerk lets you paint every LED of both balls yourself
(28 × 10 points, up to 10 frames, own speed, hard cut or soft fade) and uploads the film straight from the
browser. The lamp then plays it on its own.

> As far as we know this is the first public tool that puts **own animations** on these lamps.
> Still pictures over BLE were shown before on Govee curtains; animations, and anything at all on the H6850, not.

## Try it

1. Open **[the Kugelwerk page](https://spr4ss3l.github.io/kugelwerk/)** in Chrome (Android, Windows, macOS, Linux).
2. Close the Govee app (the lamp takes only one Bluetooth connection) and stand near the lamp.
3. Tap an effect (✨ Sparkle, 🔥 Fire, 💓 Heartbeat, 🌈 Rainbow, 🎄 Christmas, 🚨 Police …), pick a colour if you like,
   and tap **Put it on my lamp**. That's it – the page connects by itself.

Also on the page:

- **Colour** – every effect in any colour (sparkle in blue, fire in green …)
- **Speed & brightness** sliders, smooth fades on/off
- **📷 Your picture** – any photo or emoji picture becomes a 14 × 10 picture on both balls
- **🔮 Live ball preview** – both balls with round glowing LEDs, turning slowly, at the real speed and with fades
- **✏️ Paint yourself** – tap the LEDs right on the balls (turn them to reach the back) or paint flat; up to 10 pictures as an animation
- **🔗 Share** – the whole effect is inside the link; whoever opens it can put it on their own lamp

iPhone browsers do not support Web Bluetooth. The page has to be served over https (GitHub Pages is fine).

### 📶 New: over Wi-Fi, no phone next to the lamp

The same film also goes over your home network (Govee LAN API). Turn on **LAN Control** for the lamp in the
Govee app, then from any computer in the same network:

```
python kugelwerk.py sparkle --wifi 192.168.1.50          # the lamp's IP address
python kugelwerk.py kugelwerk-film.json --wifi 192.168.1.50
```

About 3 seconds later the upload is done, after about 5 the ball plays the film. Handy for timers and home
automation – the lamp can sit in the garden while the computer stays inside. Details in PROTOCOL.md, section 5.

⚠️ The film replaces the scene stored on the lamp. To get a Govee scene back, pick it again in the Govee app.
Use at your own risk.

## What's inside

| File | |
|---|---|
| `index.html` | the whole tool: effects, colours, painter, preview, share links, Bluetooth upload (one file, no dependencies) |
| `kugelwerk.py` | reference implementation in Python (standard library only): builds and decodes the packets, `--selftest` |
| `PROTOCOL.md` | how it works – connection, encryption, film format, upload |

```
python kugelwerk.py --selftest
python kugelwerk.py sparkle --speed 7 --brightness 80    # print the packets
python kugelwerk.py kugelwerk-film.json                  # packets of a film saved by the page
python kugelwerk.py sparkle --wifi 192.168.1.50          # upload over Wi-Fi
```

## Tested with

Govee **H6850** (pair of ball lights, firmware as of December 2026). Other Govee lamps with the encrypted
BLE protocol may work with a different image size – reports welcome.

## Not yet

- Wi-Fi upload from the web page (browsers can't send UDP) – for now use `kugelwerk.py --wifi`.
- More than 10 frames per film.

## Credits

Built on ideas from [smokkelaar/govee-individual-led-control](https://github.com/smokkelaar/govee-individual-led-control),
[lasswellt/govee-homeassistant](https://github.com/lasswellt/govee-homeassistant) and
[wez/govee2mqtt](https://github.com/wez/govee2mqtt) (all MIT). See PROTOCOL.md.

Not affiliated with or endorsed by Govee. "Govee" is a trademark of its owner and is used only to say which
lamps this works with.

---

### Kurz auf Deutsch

Kugelwerk bringt eigene Lichteffekte auf die Govee-Kugellampen H6850 – per Bluetooth direkt aus dem Browser
(Chrome, kein Konto, keine Cloud) oder übers WLAN mit `kugelwerk.py --wifi <IP>` (in der Govee-App „LAN-Steuerung“ einschalten). Effekt antippen, Farbe wählen, großer Knopf – fertig. Dazu eigene Bilder,
selbst malen (bis zu 10 Bilder als Animation) und Teilen per Link. Der Film ersetzt die auf der Lampe gespeicherte Szene;
in der Govee-App lässt sie sich wieder auswählen. Nutzung auf eigene Gefahr.

Made by **Sprassel** · MIT licence
