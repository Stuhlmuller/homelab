# PlexTraktSync

The media CronJob runs at minute 17 each hour. It syncs matched movies and
episodes for **one linked Plex profile** on the QNAP with one Trakt account.
It fills missing ratings in both directions and leaves differing ratings alone.
It skips watchlists, collections, playlists and playback positions. Trakt watch
dates do not transfer to Plex. A Trakt show reset can mark episodes unwatched
on Plex. Check the preview for resets before enabling writes.

## Pair privately

Wait for Argo CD to sync the app and platform DNS. On an operator workstation
with kubectl pointed at the homelab and jq installed, run from the repo root
in a private terminal.

```sh
scripts/plextraktsync-pair.sh
```

1. Sign in to Plex in the terminal. Select the QNAP and your own profile.
2. Use a [Trakt app](https://developer.trakt.tv/apps/new) with redirect URI
   `urn:ietf:wg:oauth:2.0:oob`. Enter its client ID and leave the secret
   blank if the app has none. Follow the device authorization prompt.
3. Review the dry run. Type `SYNC` to enable scheduled writes. Anything else
   leaves the job idle. Rerun the command to preview again.

The helper creates a short-lived pod from the deployed job template. Login and
preview use an interactive exec session to keep private output out of pod logs.
Never paste credentials, activation codes or the preview into Git or chat.

## Verify and recover

Check `kubectl -n media get cronjob plextraktsync` and
`kubectl -n media logs -l app.kubernetes.io/name=plextraktsync -c sync`.
Look for `Completed Plex and Trakt sync`. A successful job saying it is
waiting for pairing has made no changes. Check a watched title from each
side in the other account and verify that existing ratings are intact.

The retained local claim on zimaboard-1 holds refreshable tokens, cache and
rotating logs under /var/lib/plextraktsync. Only the ownership init runs as
root. Keep this data private. It has no backup. After disk loss, revoke the
old grants and pair again. Argo CD Image Updater owns the stable release pin.

To pause, set `spec.suspend: true` in cronjob.yaml through GitOps and wait
for active jobs to finish. For a new account, revoke the existing grants
and pair on a fresh volume before resuming. Revert the registration and
workload together to remove it. The volume is retained. Revoking access
or rolling back the job cannot undo changes already made in either account.
