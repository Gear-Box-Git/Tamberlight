# Run your own Tamberlight server

This runs a world for you and your friends. It needs no graphics card, no account and nothing else installed.

## Start it

1. Unzip this folder anywhere you like.
2. On Windows, open `start-server.bat`. On Linux, run `./start-server.sh`.
3. Wait for `The server is ready`. Under it are the addresses to type in the game.

Windows may say it doesn't know this program, because it isn't signed. Choose "More info", then "Run anyway".

If Windows asks whether to allow the program on your network, allow it on private networks. If friends will join over the internet, allow public networks too.

Stop it with Ctrl+C. It saves first, and your friends' games wait for it to come back.

## Let friends join

Everyone needs the game from the same download as this server. `version.txt` in both folders must say the same.

In the game, choose **Multiplayer**, type a name and the server's address, and press **Join**.

| Where they are | What they type |
|---|---|
| On this computer | `127.0.0.1` |
| On your home network | The address the server shows, such as `192.168.1.20` |
| Somewhere else | Your public address, which your router's settings page shows |

For friends somewhere else, first set your router to forward **UDP** port 28250 to this computer. The page for it is often called "port forwarding". It works only if your internet provider gives you a public address of your own. If the address on the router's page starts with `10.`, or with `100.64.` to `100.127.`, ask them for one.

The server's window says who joins and leaves. Friends, parties, companies and mentors are on, under **Friends and party** in the menu. Two players cannot have one name: the second gets a number behind it.

Anyone who can reach the server can join it while there is a free place, so share the address only with people you trust.

## Settings

Add these after the program's name in the start file, or after the start file's name in a terminal, such as `start-server.bat --players 3`.

| Option | Meaning | Default |
|---|---|---|
| `--save FOLDER` | Where the world is kept | `tamberlight-world` |
| `--players N` | Most players at once. Tested with 4 | 4 |
| `--port N` | UDP port | 28250 |
| `--preview NAME` | Switch on an unfinished feature, such as `combat` for ship weapons or `bases` for building. Use it once for each. `--help` lists the options, and a wrong name lists the features | none |
| `--bind ADDRESS` | Network address to listen on | all of them |

## Your world

Everything is in the `tamberlight-world` folder.

- `world.tlsave` is the world. To back it up, stop the server and copy the whole folder.
- `server.key` is how your friends' games recognise this server. Keep it secret, and keep it with the save. If it is lost, players are warned that the server has changed.

If the power goes or the server is killed, money, items and jobs are as they were. A ship in flight can go back by up to ten seconds.

## Update

Your friends' games update themselves, and then need a server of the same version. Two ways, both with the server stopped:

- **By hand:** unzip the new version into a new folder, and copy `tamberlight-world` into it. Keep the old folder until you have seen the new one work.
- **With the installer**, from the same page as the game. In a terminal, in a folder for your server, run `Tamberlight-Setup.exe --server`, or `./tamberlight-setup --server` on Linux. The first time it makes a folder `server` there: copy your `tamberlight-world` into it. After that the same command fetches what changed and leaves your world alone. It refuses while the server runs. Copy the world somewhere safe first all the same.

## If something goes wrong

| What you see | What to do |
|---|---|
| `already open, probably in another running server` | Another server is already running on this world. Stop that one, or give this one another `--save` folder. |
| `Address already in use`, or similar | Something else uses the port. Choose another with `--port`. Friends then type it after the address, such as `192.168.1.20:7000`. |
| "The server did not answer" | Check the address, then that the firewall allows the program. On Linux with `ufw`, run `sudo ufw allow 28250/udp`. Over the internet, check that the forwarded port is UDP, not TCP. |
| It works for friends elsewhere but not for you | Use the home network address or `127.0.0.1` yourself. Many routers don't let you use your own public address from inside. |
| "That server runs a different version" | Get the same download for the server and everyone's game. |
| "This address now belongs to a different server" | The server lost its `server.key`. Put back the one from your copy of the world folder. |
| `GLIBC` not found, on Linux | Your system is older than the one this was built on. Build the server from the source instead. |
