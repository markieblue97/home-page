# White Elephant

A phone-friendly multiplayer companion for a physical gift exchange, linked from Mark’s personal homepage.

## Run locally

From the Home Page folder:

```sh
python3 white-elephant/server.py
```

Open http://localhost:8000/white-elephant/ on the Mac. On phones connected to the same Wi-Fi, use the Mac’s network IP followed by `:8000/white-elephant/`. Allow Python incoming connections if macOS asks. Guest Wi-Fi or school networks may prevent device-to-device connections.

Create a room, share its code, and join on each phone. For testing with one device, use separate browser profiles or a private window. Each browser remembers its player so refreshing rejoins the game.

The host starts the game. Before starting, label physical gifts using each contributor’s lobby gift number. All four powers and the selected first-version rules are explained inside the game.

## Tests

```sh
python3 -m unittest discover -s white-elephant -v
```

## Hosting

This app needs the Python server for shared rooms. Hosting only the HTML on a static website will not provide multiplayer. The current version is for trusted local parties; rooms live in memory and disappear when the server stops. An internet release needs a Python-capable host, HTTPS, durable room storage, and abuse protection. The personal homepage remains unchanged except for its new game link.
