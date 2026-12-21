<# A spoken test sentence as a 16 kHz mono WAV, made with the voice built into Windows. Nothing is played
   aloud. For scripts\check_voice_early.py only: never for a video. #>
param([string]$Text = "Draw a red fire truck with a long ladder", [string]$Out = "runs\voice_check\sentence.wav")
$repo = Split-Path -Parent $PSScriptRoot
$path = Join-Path $repo $Out
New-Item -ItemType Directory -Force (Split-Path $path) | Out-Null
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$s.SetOutputToWaveFile($path, $fmt)
$s.Speak($Text)
$s.Dispose()
Write-Output ("wrote " + $path)
