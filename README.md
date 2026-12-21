# Mdluex IPTV key service

Gives the Mdluex IPTV app the keys it needs, without any secret being written in the app.

- The secrets are this repository's **Actions secrets**: `QF_CLIENT_ID`, `QF_CLIENT_SECRET` (Quran Foundation),
  `TMDB_KEY`. Optional variable `QF_ENV` = `prelive` for a pre-production Quran Foundation client.
- Every 20 minutes the `keys` workflow asks Quran Foundation for a fresh access token (it lasts an hour), checks that
  it works, and publishes `keys.json` on the `gh-pages` branch: the TMDB key, the client id and that short-lived
  token. The client secret is never published.
- `keys.json` is published scrambled, so opening the link shows nothing readable. That keeps casual visitors
  out; it is not a vault, because the app (which is public) holds the phrase that unscrambles it.
- The app reads `keys.json`, keeps it on the device, and works without it too (the Quran through Quran.com's public
  API, TMDB with its built-in key). A failed run keeps the last good file.

Change a key: `gh secret set NAME --repo mdluex/iptv-keys`, then run the workflow (`gh workflow run keys --repo mdluex/iptv-keys`).
