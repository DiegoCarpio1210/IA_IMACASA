# Recolecta en la computadora donde vive el modelo v0.6.1 lo que solo existe ahí.
# No entrena, no modifica el modelo ni borra nada: solo COPIA, calcula SHA-256 y llama a la API.
# Uso (desde la raíz del repo, con el entorno "enderezado" activo y Docker con la API corriendo):
#   powershell -ExecutionPolicy Bypass -File scripts/recolectar_v061.ps1
$ErrorActionPreference = "Stop"
$art    = "ml/enderezado/artifacts/enderezado-patchcore-v0.6.1-resnet18"
$ev     = "docs/evidencias/modelo"
$rel    = "release/modelo-v0.6.1"
New-Item -ItemType Directory -Force $ev, $rel, "$ev/resultados_v0.6.1" | Out-Null

# 1. Artefacto: zip + SHA-256 (para el release; NO se sube a Git)
if (-not (Test-Path "$art/metadata.json")) { throw "No encuentro $art (memory_bank.npy + metadata.json)" }
Compress-Archive -Path $art -DestinationPath "$rel/enderezado-patchcore-v0.6.1-resnet18.zip" -Force
$h = @()
foreach ($f in @("$art/memory_bank.npy", "$art/metadata.json", "$rel/enderezado-patchcore-v0.6.1-resnet18.zip")) {
  $h += "{0}  {1}" -f (Get-FileHash $f -Algorithm SHA256).Hash.ToLower(), $f
}
$h | Set-Content -Encoding utf8 "$ev/SHA256_modelo_v0.6.1.txt"
Copy-Item "$art/metadata.json" "$ev/metadata_v0.6.1.json" -Force
$meta = Get-Content "$art/metadata.json" -Raw | ConvertFrom-Json
"backbone: $($meta.backbone.name)  manifest_sha256: $($meta.dataset.manifest_sha256)"

# 2. Resultados reales de v0.6.1 (umbral_y_metricas.py). Se copian tal cual, con su fecha.
Get-ChildItem datos-locales/resultados_patchcore -File | ForEach-Object {
  Copy-Item $_.FullName "$ev/resultados_v0.6.1/" -Force
  "{0}  {1}" -f $_.LastWriteTime.ToString("s"), $_.Name
} | Set-Content -Encoding utf8 "$ev/resultados_v0.6.1/FECHAS.txt"

# 3. Respuestas JSON reales de la API (credenciales leídas del .env; no se guardan)
$envs = Get-Content .env | Where-Object { $_ -match '^(API_USER|API_PASSWORD)=' } | ConvertFrom-StringData
$U = "$($envs.API_USER):$($envs.API_PASSWORD)"
$usada = (Get-ChildItem dataset/good/test/usada_imacasa -File | Select-Object -First 1)
curl.exe -s -u $U http://localhost:8000/info -o "$ev/info.json"
curl.exe -s -u $U -F "file=@muestras/ok/m11-4_caraA_ok_01.jpg" http://localhost:8000/predict -o "$ev/ok_01.json"
curl.exe -s -u $U -F "file=@muestras/defecto/m11-4_caraA_golpe_01.jpg" http://localhost:8000/predict -o "$ev/golpe_01.json"
curl.exe -s -u $U -F "file=@$($usada.FullName)" http://localhost:8000/predict -o "$ev/falla_usada.json"
"foto del caso que falla: dataset/good/test/usada_imacasa/$($usada.Name)" | Set-Content -Encoding utf8 "$ev/falla_usada_origen.txt"
foreach ($j in "info", "ok_01", "golpe_01", "falla_usada") {
  $t = Get-Content "$ev/$j.json" -Raw
  if ($t -match '"detail"') { throw "$j.json trae un error de la API: $t" }
  "$j.json -> $t"
}

# 4. Prueba de humo del artefacto (mismo camino que /predict, sin Docker)
$env:PYTHONPATH = "ml/enderezado/src"
python scripts/smoke_artefacto.py $art --json "$ev/smoke_v0.6.1.json" | Tee-Object "$ev/smoke_v0.6.1.txt"
"Listo. Revisa $ev y sube el zip de $rel como release (no con git add)."
