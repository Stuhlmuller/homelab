# Homepage

[Compass](https://compass.stinkyboi.com) uses Pocket ID. The gateway checks
`client_groups` in the verified ID token. Admin sees the full catalog, and
other memberships combine the allowed origins in [access.json](access.json).
The registration helper reads the same policy. Add hostname aliases in
[catalog.cjs](catalog.cjs) when an app ID differs from its DNS label.
Keep each application protected independently.

Homepage listens only on loopback. The gateway limits the initial page, service API
and status requests to visible cards. Keep bookmarks and widgets empty.
Sessions last five minutes and end on gateway restart. Use
[sign out](https://compass.stinkyboi.com/logout) to clear the Compass session.
The Pocket ID session stays independent.

Run `node --test clusters/homelab/apps/homepage/catalog.test.cjs` and check
the [OpenWiki runbook](../../../../openwiki/runbooks/homepage.md) before updates.
Verify the pinned image still ships NextAuth, openid-client and the expected
Next.js page format. A format change must fail closed.
