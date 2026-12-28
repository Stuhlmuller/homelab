# Rackula

[Open Rackula](https://rackula.stinkyboi.com) on the tailnet with an
infrastructure administrator's Pocket ID account. Register the native
client with the repository Pocket ID client tool using `--app rackula`.
The web proxy connects to the API over loopback.

The single writer uses `rackula-data` on NFS. Export layouts before upgrades.
For a full backup stop the writer and archive all of /data, including assets
and hidden files, off the share. Verify the archive before restarting.
To recover, stop the writer, preserve the current directory separately,
restore the archive to an empty volume writable by UID 65534, and restart.
Check a saved layout and its images after signing in.
