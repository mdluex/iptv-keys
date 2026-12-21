# Sets the key service's three secrets and starts the job. Run it from the project folder:
#   .\iptv-keys\set-secrets.ps1
# It asks for the two Quran Foundation values; the TMDB key is read from the app's git history.
$repo = 'mdluex/iptv-keys'
$id = Read-Host 'Quran Foundation client ID'
$secret = Read-Host 'Quran Foundation client secret'
if (-not $id -or -not $secret) { Write-Host 'Nothing set: both values are needed.'; exit 1 }
$id.Trim() | gh secret set QF_CLIENT_ID --repo $repo
$secret.Trim() | gh secret set QF_CLIENT_SECRET --repo $repo
$src = git -C "$PSScriptRoot\.." show 7382f73:app/js/tmdb.js | Out-String
$tmdb = [regex]::Match($src, "TMDB_KEY = '([^']+)'").Groups[1].Value
if ($tmdb) { $tmdb | gh secret set TMDB_KEY --repo $repo } else { Write-Host 'TMDB key not found in history: set TMDB_KEY by hand.' }
gh workflow run keys --repo $repo
Write-Host 'Done. The page updates in about a minute.'
