# Run your own Tamberlight server

This runs a world for you and your friends. It needs no graphics card, no account and nothing else installed.

## Start it

1. Unzip this folder anywhere you like.
2. On Windows, open `start-server.bat`. On Linux, run `./start-server.sh`.
3. Wait for a line that begins with `LISTENING`. The server is ready.

If Windows asks whether to allow the program on your network, allow it on private networks. If friends will join over the internet, allow public networks too.

Stop it with Ctrl+C. It saves first, and your friends' games wait for it to come back.

## Let friends join

- **On this computer:** connect to `127.0.0.1`.
- **On your home network:** connect to this computer's local address, such as `192.168.1.20`.
- **Over the internet:** forward **UDP** port 28250 on your router to this computer, then give friends your public address.

Anyone who can reach the server can join it while there is a free place, so share the address only with people you trust.

## Settings

Add these after the program's name in the start file.

| Option | Meaning | Default |
|---|---|---|
| `--save FOLDER` | Where the world is kept | `tamberlight-world` |
| `--players N` | Most players at once. Tested with 4 | 4 |
| `--port N` | UDP port | 28250 |
| `--bind ADDRESS` | Network address to listen on | all of them |

## Your world

Everything is in the `tamberlight-world` folder.

- `world.tlsave` is the world. To back it up, stop the server and copy the whole folder.
- `server.key` is how your friends' games recognise this server. Keep it secret, and keep it with the save. If it is lost, players are warned that the server has changed.

If the power goes or the server is killed, money, items and jobs are as they were. A ship in flight can go back by up to ten seconds.

To update, stop the server, unzip the new version into a new folder, and copy `tamberlight-world` into it. Keep the old folder until you have seen the new one work.

## If something goes wrong

| What you see | What to do |
|---|---|
| `already open, probably in another running server` | Another server is already running on this world. Stop that one, or give this one another `--save` folder. |
| `Address already in use`, or similar | Something else uses the port. Choose another with `--port`. |
| Friends cannot connect | Check that the forwarded port is UDP, not TCP, and that the firewall allows the program. |
| `GLIBC` not found, on Linux | Your system is older than the one this was built on. Build the server from the source instead. |
