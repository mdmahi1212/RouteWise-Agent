param([string]$File)
# Adds a fade transition to every slide and staggered entrance animations to
# shapes named aN_*: group 1 starts after the slide appears, each next group
# follows the previous one. Charts wipe up; everything else fades in.
$pp = New-Object -ComObject PowerPoint.Application
$p = $pp.Presentations.Open($File, $false, $false, $false)
$count = 0
foreach ($s in $p.Slides) {
  $s.SlideShowTransition.EntryEffect = 3849   # ppEffectFadeSmoothly
  $s.SlideShowTransition.Duration = 0.6
  $groups = @{}
  foreach ($sh in $s.Shapes) {
    if ($sh.Name -match '^a(\d+)_(\d+)$') {
      $n = [int]$Matches[1]
      if (-not $groups.ContainsKey($n)) { $groups[$n] = New-Object System.Collections.ArrayList }
      [void]$groups[$n].Add($sh)
    }
  }
  $seq = $s.TimeLine.MainSequence
  foreach ($n in ($groups.Keys | Sort-Object)) {
    $first = $true
    foreach ($sh in $groups[$n]) {
      $isChart = $sh.HasChart -eq -1
      $effectId = if ($isChart) { 22 } else { 10 }   # msoAnimEffectWipe / Fade
      $trigger = if ($first) { 3 } else { 2 }         # after previous / with previous
      $e = $seq.AddEffect($sh, $effectId, 0, $trigger)
      $e.Timing.Duration = if ($isChart) { 0.8 } else { 0.45 }
      if ($isChart) { $e.EffectParameters.Direction = 4 }  # from bottom
      if ($first) { $e.Timing.TriggerDelayTime = 0.15 }
      $first = $false
      $count++
    }
  }
}
$p.Save()
$p.Close()
$pp.Quit()
"animated shapes: $count"
