# open_demo_windows.ps1
# Open the REAL chat server + three client terminals for a CSC 154 video.
# Run from PowerShell: .\open_demo_windows.ps1 -Mode ciphertext
# All windows are interactive. Do not use the paced demo at the same time.

param(
    [ValidateSet("ciphertext", "recipient", "redirect", "replay")]
    [string]$Mode = "ciphertext",
    [int]$Port = 5000
)

$folder = Split-Path -Parent $MyInvocation.MyCommand.Path
$escapedFolder = $folder.Replace("'", "''")
$venvPython = Join-Path $folder ".venv\Scripts\python.exe"

if (Test-Path -LiteralPath $venvPython) {
    $escapedPython = $venvPython.Replace("'", "''")
    $python = "& '$escapedPython'"
} else {
    $python = "python"
}

function Open-ChatTerminal([string]$title, [string]$commandArguments) {
    $cmd = "Set-Location -LiteralPath '$escapedFolder'; `$Host.UI.RawUI.WindowTitle = '$title'; $python $commandArguments"
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit -Command `"$cmd`"" -WorkingDirectory $folder
}

Write-Host "Opening SERVER, Alice, Bob and Carol terminals for the $Mode demo..."
Open-ChatTerminal "CSC154 SERVER - $Mode" "server.py $Port $Mode"
Start-Sleep -Seconds 2
Open-ChatTerminal "CSC154 Alice" "client.py 127.0.0.1 $Port"
Open-ChatTerminal "CSC154 Bob" "client.py 127.0.0.1 $Port"
Open-ChatTerminal "CSC154 Carol" "client.py 127.0.0.1 $Port"

Write-Host ""
Write-Host "1. In the three client windows, register as Alice, Bob and Carol."
Write-Host "2. Each terminal prints its public-key fingerprint."
Write-Host "3. Bob: KEY Alice  (paste Alice's fingerprint)"
Write-Host "4. Carol: KEY Alice  (paste Alice's fingerprint)"
Write-Host "5. Alice: KEY Bob  (paste Bob's fingerprint)"
Write-Host "6. Alice: MSG Bob Hello Bob"
Write-Host ""
Write-Host "Watch Bob or Carol reject the attack and the server show ciphertext."
Write-Host "Close the four windows before running another mode."
