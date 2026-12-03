$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Nuevo-Secreto([int]$n) {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $b = New-Object byte[] $n; $rng.GetBytes($b); $rng.Dispose()
    return [BitConverter]::ToString($b).Replace('-', '').ToLower()
}
if (-not (Test-Path -LiteralPath '.env')) {
    @("API_TOKEN=$(Nuevo-Secreto 20)", 'UI_USER=pimientero', 'UI_PASSWORD=') | Set-Content -LiteralPath '.env' -Encoding ascii
    Write-Host 'Se creo .env con el token de la API.'
} else {
    Write-Host 'Ya existe .env. Se conservaron las credenciales existentes.'
}
# Entrega 2: credenciales HTTP Basic de la API de inferencia (las que van en la portada del informe).
$actual = Get-Content -LiteralPath '.env'
if (-not ($actual -match '^API_USER=')) {
    Add-Content -LiteralPath '.env' -Value 'API_USER=pimientero' -Encoding ascii
    Add-Content -LiteralPath '.env' -Value "API_PASSWORD=$(Nuevo-Secreto 12)" -Encoding ascii
    Write-Host 'Se agregaron API_USER y API_PASSWORD a .env (credenciales Basic de /info y /predict).'
}
Write-Host 'No publiques .env. Las cuentas de la interfaz se crean con python -m app.manage create-user (ver README).'
