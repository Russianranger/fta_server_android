param(
    [string]$SourceRoot = 'F:\Downloads\Paladin\challengepaladin_red_ai2x_png',
    [string]$OutputRoot = 'F:\Downloads\Paladin\challengepaladin_red_ai2x_mpq'
)

$ErrorActionPreference = 'Stop'
$converter = 'F:\Downloads\Paladin\BLPConverter.exe'

$files = @(
    @{ Name = 'helm_plate_challengepaladin_d_01red.png'; Path = 'Item\ObjectComponents\Head'; Format = 'BLP_DXT5' },
    @{ Name = 'plate_challengepaladin_d_01red.png'; Path = 'Item\ObjectComponents\Shoulder'; Format = 'BLP_DXT5' },
    @{ Name = 'plate_challengepaladin_d_01red_belt_lu_u.png'; Path = 'Item\TextureComponents\LegUpperTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_belt_tl_u.png'; Path = 'Item\TextureComponents\TorsoLowerTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_boot_fo_u.png'; Path = 'Item\TextureComponents\FootTexture'; Format = 'BLP_PAL_A0' },
    @{ Name = 'plate_challengepaladin_d_01red_boot_ll_u.png'; Path = 'Item\TextureComponents\LegLowerTexture'; Format = 'BLP_PAL_A1' },
    @{ Name = 'plate_challengepaladin_d_01red_bracer_al_u.png'; Path = 'Item\TextureComponents\ArmLowerTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_chest_tl_f.png'; Path = 'Item\TextureComponents\TorsoLowerTexture'; Format = 'BLP_PAL_A0' },
    @{ Name = 'plate_challengepaladin_d_01red_chest_tl_m.png'; Path = 'Item\TextureComponents\TorsoLowerTexture'; Format = 'BLP_PAL_A0' },
    @{ Name = 'plate_challengepaladin_d_01red_chest_tu_f.png'; Path = 'Item\TextureComponents\TorsoUpperTexture'; Format = 'BLP_PAL_A0' },
    @{ Name = 'plate_challengepaladin_d_01red_chest_tu_m.png'; Path = 'Item\TextureComponents\TorsoUpperTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_glove_al_u.png'; Path = 'Item\TextureComponents\ArmLowerTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_glove_ha_u.png'; Path = 'Item\TextureComponents\HandTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_pant_ll_u.png'; Path = 'Item\TextureComponents\LegLowerTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_pant_lu_u.png'; Path = 'Item\TextureComponents\LegUpperTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_sleeve_al_u.png'; Path = 'Item\TextureComponents\ArmLowerTexture'; Format = 'BLP_PAL_A8' },
    @{ Name = 'plate_challengepaladin_d_01red_sleeve_au_u.png'; Path = 'Item\TextureComponents\ArmUpperTexture'; Format = 'BLP_PAL_A8' }
)

function Repair-RectangularBlpMips([string]$Path) {
    $bytes = [System.Collections.Generic.List[byte]]::new()
    $bytes.AddRange([System.IO.File]::ReadAllBytes($Path))
    if ($bytes[8] -ne 1) { return }

    function Read-U32([int]$At) { [BitConverter]::ToUInt32($bytes.ToArray(), $At) }
    function Write-U32([int]$At, [uint32]$Value) {
        $raw = [BitConverter]::GetBytes($Value)
        for ($i = 0; $i -lt 4; ++$i) { $bytes[$At + $i] = $raw[$i] }
    }

    $alphaDepth = $bytes[9]
    $width = Read-U32 12
    $height = Read-U32 16
    $count = 0
    for ($i = 0; $i -lt 16; ++$i) { if ((Read-U32 (20 + 4 * $i)) -ne 0) { ++$count } }
    $target = [int]([Math]::Floor([Math]::Log([Math]::Max($width, $height), 2)) + 1)

    while ($count -lt $target) {
        $oldWidth = [Math]::Max(1, [int]($width -shr ($count - 1)))
        $oldHeight = [Math]::Max(1, [int]($height -shr ($count - 1)))
        $newWidth = [Math]::Max(1, [int]($oldWidth -shr 1))
        $newHeight = [Math]::Max(1, [int]($oldHeight -shr 1))
        $oldOffset = Read-U32 (20 + 4 * ($count - 1))
        $pixelCount = $oldWidth * $oldHeight
        $next = [System.Collections.Generic.List[byte]]::new()
        $packedAlpha = [byte]0
        $packedCount = 0

        for ($y = 0; $y -lt $newHeight; ++$y) {
            for ($x = 0; $x -lt $newWidth; ++$x) {
                $sourceIndex = ([Math]::Min($oldHeight - 1, $y * 2) * $oldWidth) + [Math]::Min($oldWidth - 1, $x * 2)
                $next.Add($bytes[[int]$oldOffset + $sourceIndex])
            }
        }
        if ($alphaDepth -eq 8) {
            for ($y = 0; $y -lt $newHeight; ++$y) {
                for ($x = 0; $x -lt $newWidth; ++$x) {
                    $sourceIndex = ([Math]::Min($oldHeight - 1, $y * 2) * $oldWidth) + [Math]::Min($oldWidth - 1, $x * 2)
                    $next.Add($bytes[[int]$oldOffset + $pixelCount + $sourceIndex])
                }
            }
        } elseif ($alphaDepth -eq 1) {
            for ($y = 0; $y -lt $newHeight; ++$y) {
                for ($x = 0; $x -lt $newWidth; ++$x) {
                    $sourceIndex = ([Math]::Min($oldHeight - 1, $y * 2) * $oldWidth) + [Math]::Min($oldWidth - 1, $x * 2)
                    $alphaByte = $bytes[[int]$oldOffset + $pixelCount + [int]($sourceIndex / 8)]
                    if (($alphaByte -band (1 -shl ($sourceIndex % 8))) -ne 0) { $packedAlpha = $packedAlpha -bor (1 -shl $packedCount) }
                    ++$packedCount
                    if ($packedCount -eq 8) { $next.Add($packedAlpha); $packedAlpha = 0; $packedCount = 0 }
                }
            }
            if ($packedCount -ne 0) { $next.Add($packedAlpha) }
        }
        $newOffset = [uint32]$bytes.Count
        $bytes.AddRange($next)
        Write-U32 (20 + 4 * $count) $newOffset
        Write-U32 (84 + 4 * $count) ([uint32]$next.Count)
        ++$count
    }
    [System.IO.File]::WriteAllBytes($Path, $bytes.ToArray())
}

foreach ($file in $files) {
    $destination = Join-Path $OutputRoot $file.Path
    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    $png = Join-Path $SourceRoot $file.Name
    $blp = Join-Path $destination ([IO.Path]::ChangeExtension($file.Name, '.blp'))
    $formatOption = "/F$($file.Format)"
    & $converter $formatOption $png $blp | Out-Null
    Repair-RectangularBlpMips $blp
}

Write-Host "Packaged $($files.Count) BLPs in $OutputRoot"
