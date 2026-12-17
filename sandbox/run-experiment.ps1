param(
  [Parameter(Mandatory=$true)][string]$Script,
  [int]$TimeoutSeconds = 180
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$experimentRoot = Join-Path $repo 'experiments'
$requestedScript = if ([System.IO.Path]::IsPathRooted($Script)) { $Script } else { Join-Path $repo $Script }
$scriptPath = [System.IO.Path]::GetFullPath($requestedScript)
if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) { throw "Experiment script not found: $scriptPath" }
if (-not $scriptPath.StartsWith($experimentRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
  throw 'Experiment script must be inside experiments/.'
}
$relative = $scriptPath.Substring($repo.TrimEnd([char]92).Length + 1).Replace([char]92,'/')
docker build -f (Join-Path $PSScriptRoot 'Dockerfile') -t mcp-router-rsi-sandbox:local $PSScriptRoot
if ($LASTEXITCODE -ne 0) { throw 'Sandbox image build failed.' }
$outputDir = Join-Path $env:TEMP ("rsi-output-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $outputDir | Out-Null
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = (Get-Command docker).Source
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$argv = @('run','--rm','--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
  '--pids-limit','64','--memory','512m','--cpus','1','--tmpfs','/tmp:rw,noexec,nosuid,size=64m',
  '--mount',"type=bind,source=$experimentRoot,target=/work/experiments,readonly",
  '--mount',"type=bind,source=$outputDir,target=/work/output",'--workdir','/work','--user','10001:10001',
  '--env','PYTHONDONTWRITEBYTECODE=1','mcp-router-rsi-sandbox:local','python',"/work/$relative")
$quoted = foreach($arg in $argv) { '"' + ([string]$arg).Replace('"','\\"') + '"' }
$psi.Arguments = $quoted -join ' '
$proc = [System.Diagnostics.Process]::new()
$proc.StartInfo = $psi
[void]$proc.Start()
$stdoutTask = $proc.StandardOutput.ReadToEndAsync()
$stderrTask = $proc.StandardError.ReadToEndAsync()
if (-not $proc.WaitForExit($TimeoutSeconds * 1000)) {
  $proc.Kill($true)
  throw "Experiment exceeded timeout of $TimeoutSeconds seconds; sandbox process was terminated."
}
$stdout = $stdoutTask.GetAwaiter().GetResult()
$stderr = $stderrTask.GetAwaiter().GetResult()
if ($stdout) { Write-Output $stdout.TrimEnd() }
if ($stderr) { Write-Error $stderr }
if ($proc.ExitCode -ne 0) { throw "Experiment failed with exit code $($proc.ExitCode)." }
try {
  $candidate = $stdout | ConvertFrom-Json -ErrorAction Stop
  if ($candidate.result -and $candidate.evidence) {
    $candidateResult = [ordered]@{run_id=[guid]::NewGuid().ToString('N');candidate_output=$candidate;independent_verdict='PENDING';requires_human_verification=$true;recorded_at=[DateTime]::UtcNow.ToString('o')}
    [System.IO.File]::WriteAllText((Join-Path $outputDir 'candidate-result.json'),($candidateResult|ConvertTo-Json -Depth 10),[System.Text.UTF8Encoding]::new($false))
    New-Item -ItemType Directory -Force (Join-Path $repo 'sandbox/runs') | Out-Null
    Copy-Item (Join-Path $outputDir 'candidate-result.json') (Join-Path $repo 'sandbox/runs/candidate-result.json') -Force
  }
} catch {}
Remove-Item $outputDir -Recurse -Force -ErrorAction SilentlyContinue
