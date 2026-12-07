# Server scripts, vaults and the client's content

## Minimal WSL scripts (placeholders)

`<server-home>` is the server's user directory, `<bin>` the folder with `nwserver-linux`. The `server` block calls them
with `wsl -d <distro> -- bash <dir>/start.sh` and so on.

`start.sh`: starts the server fully detached, the server process writes its own pid file, then returns.

```
#!/bin/bash
H=<server-home>; PIDFILE="$H/server.pid"
if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then echo "already running"; exit 1; fi
# with a database: start it here or check that it runs (see "A database started by start.sh")
cd <bin>
setsid -f bash -c 'echo $$ > "$0"; exec "$@"' "$PIDFILE" ./nwserver-linux -userdirectory "$H" -module testmod \
  -port 5121 -servervault 0 > "$H/nwserver.out" 2>&1 < /dev/null
sleep 1; echo "started $(cat "$PIDFILE")"
```

`status.sh`: exit 0 while the server runs.

```
#!/bin/bash
PIDFILE=<server-home>/server.pid
[ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null
```

`stop.sh`: ends the server (and what `start.sh` started, e.g. the database), then removes the pid file.

```
#!/bin/bash
PIDFILE=<server-home>/server.pid
if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  pid=$(cat "$PIDFILE"); kill -TERM "$pid"
  for i in $(seq 15); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
  kill -0 "$pid" 2>/dev/null && kill -KILL "$pid"
fi
rm -f "$PIDFILE"
# with a database started by start.sh: stop it here
```

Why `setsid -f`: a plain `setsid ... &` can die with the `wsl` call that started it (seen in 3 of 7 starts), which
ends the run with `no log line matched ready_regex within <n> s; status exit 1`. With NWNX, `start.sh` sets the NWNX
environment before `exec` and its output goes to `nwserver.out`, one more entry of `logs`.

## A database started by start.sh

The runner calls `start.sh` without a terminal: nothing can type a password. `sudo service mysql start` there
hangs or fails until `ready_timeout`. Pick one:

- the database already runs as a service of the WSL distro (systemd enabled in `/etc/wsl.conf`, the unit enabled):
  `start.sh` only checks it, for example `mysqladmin ping`;
- the user allows exactly that command without a password (a `sudoers.d` rule for the service command; the user
  sets it up, never the agent);
- a database the user's own account owns and starts without root, for example `mysqld_safe --defaults-file=<file> &`
  with its data folder under the server home.

## Server vault and local vault

- `character` is copied into the profile's `localvault/`: the client offers it on the server's character list when
  the server allows local characters (`-servervault 0` above).
- A server that allows only server-vault characters (`-servervault 1`) looks for the character in its own
  `servervault/<player name>/`. Put the `.bic` there yourself (the framework copies nothing to the server) and set
  `player_name` to that same name.

## The client's content

The client connects to a module that needs HAKs and a TLK only when its profile has them: pass the module's HAKs with
`-LinkHak <name>,..` (or `-Hak <file>`) and its TLK with `-Tlk <name>` on every `-Server` run, as in single player.
A missing HAK shows on the `join_*.png` frames as a refused connection.

## Profiles made before a template change

A profile keeps the `settings.tml` it got at its first run; later changes of `runner/profile-template/settings.tml`
do not reach it. To refresh a profile, delete its `settings.tml` (or the whole profile folder under `profiles_dir`);
the next run makes it again from the template.
