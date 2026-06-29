param(
    [string]$InputFile = "input.txt",
    [string]$OutputFile = "output.txt",
    [int]$From,
    [int]$To
)

if (-not (Test-Path -LiteralPath $InputFile)) {
    Write-Error "Khong tim thay file input: $InputFile"
    exit 1
}

$hasRange = $PSBoundParameters.ContainsKey("From") -and $PSBoundParameters.ContainsKey("To")
$min = [Math]::Min($From, $To)
$max = [Math]::Max($From, $To)

$uids = foreach ($line in Get-Content -LiteralPath $InputFile) {
    $text = $line.Trim()

    if ($text -match '^(\d+)\s+(\d+)$') {
        $uid = $Matches[1]
        $index = [int]$Matches[2]

        if (-not $hasRange -or ($index -ge $min -and $index -le $max)) {
            $uid
        }
    }
}

$uids | Set-Content -LiteralPath $OutputFile
$uids
