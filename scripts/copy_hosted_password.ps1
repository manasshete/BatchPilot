$ErrorActionPreference = 'Stop'
$passwordPath = Join-Path $env:LOCALAPPDATA 'BatchPilot\hosted-owner-password.xml'
if (-not (Test-Path -LiteralPath $passwordPath -PathType Leaf)) { throw 'The hosted owner password is not set up on this computer.' }
$securePassword = Import-Clixml -LiteralPath $passwordPath
if ($securePassword -isnot [System.Security.SecureString]) { throw 'The saved owner password has an unexpected format.' }
Set-Clipboard -Value ([System.Net.NetworkCredential]::new('', $securePassword).Password)
Write-Output 'BatchPilot owner password copied. Sign in with username owner.'
