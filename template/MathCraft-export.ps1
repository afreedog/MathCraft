# Called by TeXstudio with the selected master. Its F6 preview is independent.
[CmdletBinding()]
param(
    [Parameter(Mandatory, Position=0)]
    [ValidateSet('blank', 'full', 'both', 'check')]
    [string]$Edition,
    [Parameter(Mandatory, Position=1)]
    [string]$RootFile,
    # Use "both <master.tex> -Serial" when only one XeLaTeX process is available.
    [switch]$Serial
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$project = Split-Path -Parent $PSScriptRoot
$source = Get-Item -LiteralPath $RootFile
if ($source.DirectoryName -ne $project -or $source.Extension -ne '.tex' -or
    $source.BaseName -match '[%#{}^~$]|[. ]$' -or -not $source.BaseName) {
    throw '请选择与 mathcraft.cls 同目录的 .tex 主文件，文件名不要含 TeX 特殊字符。'
}
$text = [IO.File]::ReadAllText($source.FullName) -replace '(?m)%.*$', ''
# 仅允许示例入口选择 examples 下的一份完整主文件。原有主文件检查仍然有效。
if ($source.Name -eq 'MathCraft-examples.tex' -and
    $text -match '^\s*\\input\{examples/([a-zA-Z0-9_-]+\.tex)\}\s*$') {
    $example = Join-Path (Join-Path $project 'examples') $Matches[1]
    $text = [IO.File]::ReadAllText($example) -replace '(?m)%.*$', ''
}
if ($text -notmatch '\\documentclass\s*(\[[^\]]*\]\s*)?\{\s*mathcraft\s*\}' -or
    $text -match '\\usepackage\s*\{template/MathCraft-manual\}' -or $source.Name -eq 'MathCraft-manual.tex') {
    throw '请选择 MathCraft 讲义主文件。手册只需用 F6 编译。'
}

# The basic checks use only Windows PowerShell and the XeLaTeX recorder.
function Get-ContentDigest([string]$value) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($value))).Replace('-', '')
    } finally { $sha.Dispose() }
}

function Get-SourceDigest([string]$file) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $data = [IO.File]::OpenRead($file)
    try { return [BitConverter]::ToString($sha.ComputeHash($data)).Replace('-', '') }
    finally { $data.Dispose(); $sha.Dispose() }
}

function Get-InputDigests([string]$base) {
    $result = @{}
    $prefix = $project + '\'
    $seen = @{}
    foreach ($line in [IO.File]::ReadLines("$base.fls")) {
        if (-not $line.StartsWith('INPUT ')) { continue }
        $file = $line.Substring(6)
        if ($seen.ContainsKey($file)) { continue }
        $seen[$file] = $true
        if (-not [IO.Path]::IsPathRooted($file)) { $file = Join-Path $project $file }
        $file = [IO.Path]::GetFullPath($file)
        if (-not $file.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { continue }
        $rel = $file.Substring($prefix.Length).Replace('\','/')
        if ($rel -like 'output/*' -or $result.ContainsKey($rel)) { continue }
        $result[$rel] = (Get-SourceDigest $file)
    }
    if (-not $result.ContainsKey($source.Name) -or -not $result.ContainsKey('mathcraft.cls')) {
        throw '未获取完整的 XeLaTeX 输入记录。'
    }
    return $result
}

function Test-InputsCurrent($inputsMap) {
    foreach ($entry in $inputsMap.PSObject.Properties) {
        $file = [IO.Path]::GetFullPath((Join-Path $project $entry.Name))
        if (-not $file.StartsWith(($project+'\'), [StringComparison]::OrdinalIgnoreCase) -or
            -not [IO.File]::Exists($file) -or (Get-SourceDigest $file) -ne $entry.Value) {
            return $false
        }
    }
    return $true
}

# Resolve simple inline edition switches as text, never run user macros while checking.
function Get-EditionText([string]$s, [string]$ed) {
    $branch = if ($ed -eq 'blank') { '$1' } else { '$2' }
    return ($s -creplace '\\ifHandoutBlank\b\s*((?:(?!\\(?:if\w*|else|fi)\b).)*?)(?:\\else\b\s*((?:(?!\\(?:if\w*|else|fi)\b).)*?))?\\fi\b', $branch).Trim()
}

function Read-EditionRecord([string]$base, [string]$ed, [string]$log) {
    # Only the second pass is authoritative. Long reference names may wrap in the log.
    if ($log -match '(?m)^LaTeX Warning: (?:There were undefined references\.|(?:Reference|Hyper reference) [^\r\n]*\bundefined\b[^\r\n]*)') {
        throw "$ed 仍有未定义的交叉引用。$($Matches[0]) 请检查 $base.log"
    }
    if ($ed -eq 'blank' -and $log -match '(?m)^Package MathCraft-space Warning: Question too tall[^\r\n]*') {
        throw "学生版题干和最小作答区超过一页，请拆分题目或调整留白。$($Matches[0])"
    }
    $fields = [ordered]@{}
    $questions = [Collections.Generic.List[object]]::new()
    $question = $null
    $complete = $false
    foreach ($line in [IO.File]::ReadLines("$base.mca")) {
        if ($line -cnotmatch '^([A-Za-z]+)=(.*)$') { throw "记录损坏，检查 $base.mca" }
        $key = $Matches[1]
        $value = Get-EditionText $Matches[2] $ed
        switch -CaseSensitive ($key) {
            'done'     { $complete = $value -eq 'yes' }
            'question' {
                $question = [ordered]@{kind=$value; choices=''; solution='missing'}
                $questions.Add($question)
            }
            'stem'     {
                # Options get their own fingerprint and diagnostic.
                $question.stem = Get-ContentDigest ($value -creplace '\\begin\s*\{choices\}.*?\\end\s*\{choices\}', '')
                $question.manualAnswer = $value.Contains('\HandoutChoiceAnswer')
            }
            'choices'  { if ($question) { $question.choices += Get-ContentDigest $value
                         if ($value -cnotmatch '\\item\s*\*') { $question.unmarked = $true } } }
            'solution' { if ($question) { $question.solution = $value } }
            'spaceMin' { if ($question) { $question.spaceMin = [int]$value } }
            'flowSplit' { if ($question) { $question.flowSplit = $value } }
            'grouped'  { $question.grouped = $value }
            'number'   { $question.number = $value }
            'location' { $question.location = $value }
            default    {
                if ($key -in 'source','sourceChapter','sourceNumber','sourcePage','knowledge','error') {
                    $question[$key] = $value
                } else { $fields[$key] = $value }
            }
        }
    }
    if ($fields.mode -eq 'practice' -and $fields.studentInfo -eq 'yes' -and
        (-not $fields.Contains('name') -or -not $fields.Contains('period'))) { throw '首页学生信息记录不完整。' }
    if ($fields.mode -eq 'practice') {
        foreach ($key in 'sourcePolicy','knowledgePolicy','errorPolicy') {
            if ($fields[$key] -cnotin 'true','false','full') { throw "$ed 错题题头显示规则缺失或无效。" }
        }
    }
    if (-not $complete -or $fields.edition -cne $ed -or $fields.mode -notin 'book','handout','practice') {
        throw "$ed 版本或编译记录不完整。"
    }
    $fields.Remove('edition')
    $marks = [regex]::Matches($log, '(?m)^MATHCRAFT-STEM: (start|end|space) (\d+) (-?\d+)')
    $pos = 0
    if ($fields.studentInfo -eq 'yes' -and $fields.printedTotal -cne [string]$questions.Count) {
        throw "$ed 首页题数为 $($fields.printedTotal)，实际为 $($questions.Count)。"
    }
    $expectedNumber = 0
    $previousGroup = ''
    for ($i=0; $i -lt $questions.Count; $i++) {
        $q = $questions[$i]
        if ($pos+1 -ge $marks.Count) { throw "$ed 题干位置记录不完整。" }
        $first = $marks[$pos].Groups
        $last = $marks[$pos+1].Groups
        $pos += 2
        $q.page = [int]$first[2].Value
        $q.endPage = [int]$last[2].Value
        $label = "$ed 第 $($i+1) 题（PDF 第 $($q.page) 页）"
        if (-not $q.number -or -not $q.stem -or $first[1].Value -ne 'start' -or
            $last[1].Value -ne 'end' -or $q.page -lt 1 -or $q.page -gt $q.endPage) { throw "$label 题号或题干记录不完整。" }
        if ($fields.mode -eq 'practice') {
            $group = ''
            $prefix = ''
            if ($fields['practiceNumbering'] -eq 'section') {
                $parts = $q.location.Split('.')[1,2]
                $group = $parts -join '.'
                $prefix = ($parts -ne '0') -join '.'
                if ($prefix) { $prefix += '-' }
            } elseif ($fields['practiceNumbering'] -eq 'chapter') {
                $group = $q.location.Split('.')[1]
            }
            if ($group -ne $previousGroup) { $expectedNumber = 0 }
            $previousGroup = $group
            $expectedNumber++
            $expected = "$prefix$expectedNumber"
            if ($q.number -cne $expected) { throw "$label 题号应为 $expected，实际为 $($q.number)。" }
        }
        if ($ed -eq 'blank' -and $q.grouped -eq 'yes') {
            if (-not $q.Contains('spaceMin')) {
                throw "$label 缺少作答区。请在题组内指定 solution 或 \HandoutAnswerSpace，无需留白可用 [none]。"
            }
            if ($q.page -ne $q.endPage -and $q.flowSplit -ne 'yes') { throw "$label 题干跨页，请调整分页。" }
            if ($pos -lt $marks.Count -and $marks[$pos].Groups[1].Value -eq 'space') {
                $end = $marks[$pos].Groups
                $pos++
                if ([int]$end[2].Value -ne $q.endPage) { throw "$label 作答区与题干分在不同页。" }
                # Both coordinates are in scaled points from the paper bottom. Allow 1pt for rounding.
                $bottom = [int]$end[3].Value
                if ($bottom -lt [int]$fields.bodyBottom - 65536) { throw "$label 作答区超出版心下缘。" }
                if ([int]$last[3].Value - $bottom -lt $q.spaceMin - 65536) { throw "$label 作答区不足设定的最小高度。" }
            } elseif ($q.spaceMin -gt 0) { throw "$label 未找到作答区的结束位置。" }
        }
        if ($ed -eq 'full') {
            if ($q.solution -eq 'empty' -or ($q.grouped -eq 'yes' -and $q.solution -eq 'missing')) {
                throw "$label 缺少非空的 solution 解答。"
            }
            if ($q.unmarked -and -not $q.manualAnswer) {
                $warnings.Add("$label 选项中未识别到正确项标记，请核对。")
            }
        }
    }
    if ($pos -ne $marks.Count) { throw "$ed 题干或作答区位置数量与题目数量不符。" }
    # 记录只含题目序号和物理页码。检查通过后才发布两份 PDF。
    if ($log -match '(?m)^MATHCRAFT-TEACH: (inline|section|chapter|end) (yes|no)\r?$') {
        $fields.solutions = $Matches[1]
        $fields.answerKey = $Matches[2]
        $solved = [regex]::Matches($log, '(?m)^MATHCRAFT-SOLUTION: (\d+) (\d+)')
        $keyed = [regex]::Matches($log, '(?m)^MATHCRAFT-KEY: (\d+) (\d+)')
        $wanted = @()
        if ($ed -eq 'full' -and $fields.solutions -ne 'inline') {
            $wanted = @(for ($i=0; $i -lt $questions.Count; $i++) {
                if ($questions[$i].solution -eq 'present') { $i + 1 }
            })
        }
        $actual = @($solved | ForEach-Object { $_.Groups[1].Value })
        if (($wanted -join ',') -ne ($actual -join ',')) { throw "$ed 集中解析记录与原题不匹配。" }
        $count = if ($ed -eq 'full' -and $fields.answerKey -eq 'yes') { $questions.Count } else { 0 }
        if ($keyed.Count -ne $count) { throw "$ed 答案速查条数异常。" }
        for ($i=0; $i -lt $keyed.Count; $i++) {
            if ([int]$keyed[$i].Groups[1].Value -ne ($i+1)) { throw "$ed 答案速查顺序异常。" }
        }
    }
    $sections = foreach ($line in [IO.File]::ReadLines("$base.aux")) {
        if ($line -match '^\\@writefile\{toc\}\{\\contentsline\s*(\{(?:part|chapter|section|subsection)\}\{.*\})\{[^{}]*\}\{[^{}]*\}') { $Matches[1] }
    }
    $fields.structure = Get-ContentDigest ($sections -join [char]10)
    $fields.slots = ([regex]::Matches($log,'(?m)^HANDOUT-SLOT: (\S+)') | ForEach-Object { $_.Groups[1].Value }) -join ','
    $hashes = [ordered]@{}
    foreach ($ext in 'pdf','log','aux','toc') {
        if ([IO.File]::Exists("$base.$ext")) { $hashes[$ext]=(Get-SourceDigest "$base.$ext") }
    }
    return [pscustomobject]@{
        schema=1; job=$stem; version=$ed; run=$runId; time=[DateTime]::UtcNow.ToString('o')
        template=(Get-SourceDigest "$project/mathcraft.cls")
        fields=[pscustomobject]$fields; count=$questions.Count
        questions=@($questions | ForEach-Object { [pscustomobject]$_ })
        inputs=[pscustomobject](Get-InputDigests $base); hashes=[pscustomobject]$hashes
    }
}

function Compare-EditionRecords($student, $teacher) {
    $head = [ordered]@{ mode='文档模式'; printStyle='打印方式'; coverMode='封面'; examYear='考试年份'; practiceNumbering='习题编号'; practiceToc='习题目录'; solutions='解析位置'; answerKey='答案速查'; mistakeBook='错题本模式'; studentInfo='学生信息栏'
        sourcePolicy='出处显示规则'; knowledgePolicy='知识点显示规则'; errorPolicy='原错因显示规则'
        title='主标题'; subtitle='副标题'; name='学生姓名'; period='收录时间'; printedTotal='首页题数' }
    foreach ($k in $head.Keys) {
        if ($student.fields.$k -cne $teacher.fields.$k) { return "$($head[$k])不一致。" }
    }
    if ($student.count -ne $teacher.count) { return "学生版 $($student.count) 题，解析版 $($teacher.count) 题。" }
    $props = [ordered]@{ kind='题目环境'; number='题号'; location='所属章节或专题'; source='题目出处'
        sourceChapter='来源章节'; sourceNumber='原题号'; sourcePage='出处页码'; knowledge='知识点'
        error='原错因'; choices='选项或正确项标记'; stem='题干或顺序' }
    for ($i=0; $i -lt $student.count; $i++) {
        $a=$student.questions[$i]
        $b=$teacher.questions[$i]
        foreach ($k in $props.Keys) {
            if ($a.$k -cne $b.$k) {
                return "第 $($i+1) 题的$($props[$k])不一致（学生版第 $($a.page) 页，解析版第 $($b.page) 页）。"
            }
        }
    }
    if ($student.fields.slots -cne $teacher.fields.slots) { return '选择题答题位置或题号不一致。' }
    if ($student.fields.structure -cne $teacher.fields.structure) { return '篇章目录不一致。' }
}

function Get-OtherEditionStatus($current) {
    $ed = if ($current.version -eq 'blank') { 'full' } else { 'blank' }
    $base = "$build/$ed/document"
    $target = "$project/output/$ed/$stem.pdf"
    if (-not [IO.File]::Exists($target)) { return "另一版（$ed）尚未导出。" }
    try {
        if ([IO.File]::Exists("$base.pending")) { throw '上次导出未完成' }
        $other = [IO.File]::ReadAllText("$base.json") | ConvertFrom-Json
        if ($other.schema -ne 1 -or $other.job -ne $stem -or $other.version -ne $ed -or
            $other.hashes.pdf -ne (Get-SourceDigest $target) -or
            -not $other.inputs -or -not (Test-InputsCurrent $other.inputs)) { throw '源文件或 PDF 已变化' }
        $diff = if ($ed -eq 'full') { Compare-EditionRecords $current $other }
                else { Compare-EditionRecords $other $current }
        if ($diff) { throw $diff }
    } catch { return "另一版（$ed）过期或无法核实，请重新导出。$($_.Exception.Message)" }
}

# Each edition has its own output directory. Finish both first passes before
# starting the second passes, and leave all checks and publishing to the caller.
function Invoke-MathCraftBuild([object[]]$Tasks) {
    foreach ($pass in 1,2) {
        $running = @{}
        $exitCodes = @{}
        try {
            foreach ($task in $Tasks) {
                $ed = $task.Version
                Write-Host "MathCraft | $($source.Name) | $ed | XeLaTeX $pass/2"
                $inputLine = "\def\MathCraftAudit{1}\def\HandoutEdition{$ed}\input{./$($source.Name)}"
                $options = @('-interaction=batchmode','-halt-on-error','-no-shell-escape','-recorder',
                             '-jobname=document',"-output-directory=$($task.Work)")
                if ($Tasks.Count -eq 1) {
                    & $engine @options $inputLine | Out-Host
                    $exitCodes[$ed] = $LASTEXITCODE
                } else {
                    # Windows PowerShell 5.1 has no ProcessStartInfo.ArgumentList.
                    # Only the last argument can contain spaces. Do not invoke a shell.
                    $start = [Diagnostics.ProcessStartInfo]::new($engine)
                    $start.WorkingDirectory = $project
                    $start.UseShellExecute = $false
                    $start.CreateNoWindow = $true
                    $start.Arguments = ($options -join ' ') + ' "' + $inputLine + '"'
                    $running[$ed] = [Diagnostics.Process]::Start($start)
                }
            }
        } finally {
            # A failed launch or compile must not leave a sibling writing during cleanup.
            foreach ($ed in $running.Keys) {
                $child = $running[$ed]
                try {
                    $child.WaitForExit()
                    $exitCodes[$ed] = $child.ExitCode
                } finally { $child.Dispose() }
            }
        }
        foreach ($task in $Tasks) {
            if ($exitCodes[$task.Version] -ne 0) {
                throw "$($task.Version) XeLaTeX 第 $pass 遍编译失败。请检查 $($task.Base).log"
            }
            if ($pass -eq 1) { $task.Initial = [pscustomobject](Get-InputDigests "$($task.Temp)/document") }
        }
    }
}

$engine = (Get-Command xelatex -CommandType Application | Select-Object -First 1).Source
$versions = if ($Edition -eq 'both') { 'blank', 'full' } else { $Edition.ToLowerInvariant() }
$runId = [guid]::NewGuid().ToString('N')
$warnings = [Collections.Generic.List[string]]::new()
$stem = $source.BaseName
$build = Join-Path $project "output/build/$stem"
[void][IO.Directory]::CreateDirectory($build)
# Avoid two jobs publishing the same document at once.
$lock = [IO.FileStream]::new("$build/export.lock", [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::Write, [IO.FileShare]::None, 1, [IO.FileOptions]::DeleteOnClose)
Push-Location -LiteralPath $project
$report = if ($Edition -in 'blank','full') { "$build/$versions/basic-check.txt" } else { "$build/basic-check.txt" }
$fullReport="$project/output/build/$stem-check.txt"
$utf8 = [Text.UTF8Encoding]::new($true)
$heading="MathCraft   $stem   $Edition   $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
$tasks = @()
try {
    if ($Edition -eq 'check') {
        [IO.File]::WriteAllText($fullReport,"$heading   完整检查未完成，请检查 Python 3 和 PyMuPDF。",$utf8)
        if (-not (Get-Command python -CommandType Application -ErrorAction SilentlyContinue)) {
            throw '未找到 Python 3，完整检查未完成。正常导出不受影响。'
        }
        & python -B -X utf8 template/MathCraft-check.py $source.Name
        if ($LASTEXITCODE -ne 0) { throw "完整检查有待处理项，详见 $fullReport" }
        return
    }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($report))
    [IO.File]::WriteAllText($report,"$heading   基础检查未完成。",$utf8)
    [IO.File]::WriteAllText($fullReport,"$heading   完整检查未完成。请确认导出成功后重新运行检查。",$utf8)
    $tasks = foreach ($version in $versions) {
        $folder = Join-Path $build $version
        $base = Join-Path $folder 'document'
        # Some Windows TeX Live builds corrupt non-ASCII -output-directory values.
        $work = "output/build/.mc-$runId-$version"
        $temp = Join-Path $project $work
        $dest = Join-Path $project "output/$version"
        [void][IO.Directory]::CreateDirectory($dest)
        [void][IO.Directory]::CreateDirectory($folder)
        # Invalidate only checks that depend on the edition being rebuilt.
        if ([IO.File]::Exists("$folder/check.txt")) {
            [IO.File]::WriteAllText("$folder/check.txt","$heading   $version 单版检查未完成，请重新检查。",$utf8)
        }
        # Do not check yesterday's PDF against today's incomplete build.
        [IO.File]::WriteAllText("$base.pending", 'Export incomplete')
        [pscustomobject]@{
            Version=$version; Folder=$folder; Base=$base; Work=$work; Temp=$temp
            Target=(Join-Path $dest "$stem.pdf"); Initial=$null
        }
    }
    try {
        foreach ($task in $tasks) {
            [void][IO.Directory]::CreateDirectory($task.Temp)
            # Carry forward cross references when a long book needs more passes.
            foreach ($ext in 'aux','out','toc') {
                $previous = "$($task.Base).$ext"
                if ([IO.File]::Exists($previous)) { [IO.File]::Copy($previous,"$($task.Temp)/document.$ext") }
            }
        }
        if ($Serial) {
            foreach ($task in $tasks) { Invoke-MathCraftBuild $task }
        } else {
            Invoke-MathCraftBuild $tasks
        }
    } finally {
        # Archive both runs, including diagnostic logs on compilation errors.
        foreach ($task in $tasks) {
            if (-not [IO.Directory]::Exists($task.Temp)) { continue }
            foreach ($f in [IO.Directory]::EnumerateFiles($task.Temp)) {
                $to = Join-Path $task.Folder ([IO.Path]::GetFileName($f))
                [IO.File]::Copy($f,$to,$true)
                [IO.File]::Delete($f)
            }
            [IO.Directory]::Delete($task.Temp,$false)
        }
    }
    $files = foreach ($task in $tasks) {
        $base = $task.Base
        $version = $task.Version
        $log = [IO.File]::ReadAllText("$base.log")
        if ($log -notmatch "(?m)^MATHCRAFT-OUTPUT: $version\r?$" -or
            $log -notmatch 'Output written on ' -or -not [IO.File]::Exists("$base.pdf")) {
            throw "未生成预期的 $version 版本。请检查 $base.log"
        }
        if (-not (Test-InputsCurrent $task.Initial)) { throw '两遍编译之间源文件有改动，请保存后重试。' }
        $record = Read-EditionRecord $base $version $log
        [pscustomobject]@{
            Record = $record
            Base = $base
            Target = $task.Target
            Backup = "$base.$([guid]::NewGuid()).bak"
        }
    }

    if ($Edition -eq 'both') {
        $diff = Compare-EditionRecords $files[0].Record $files[1].Record
        if ($diff) { throw $diff }
    } else {
        $status = Get-OtherEditionStatus $files.Record
        if ($status) { $warnings.Add($status) }
    }
    foreach ($item in $files) {
        if (-not (Test-InputsCurrent $item.Record.inputs)) { throw '导出期间源文件有改动，请保存后重试。' }
        [IO.File]::WriteAllText("$($item.Base).json",($item.Record | ConvertTo-Json -Depth 8),$utf8)
    }
    # Publish only after every requested edition has passed both runs.
    $published = @()
    try {
        foreach ($item in $files) {
            if ([IO.File]::Exists($item.Target)) {
                [IO.File]::Replace("$($item.Base).pdf", $item.Target, $item.Backup)
            } else {
                [IO.File]::Move("$($item.Base).pdf", $item.Target)
            }
            $published += $item
        }
    } catch {
        foreach ($item in $published) {
            if ([IO.File]::Exists($item.Backup)) {
                [IO.File]::Replace($item.Backup, $item.Target, "$($item.Base).pdf")
            } else {
                [IO.File]::Move($item.Target, "$($item.Base).pdf")
            }
        }
        throw "发布失败，请关闭占用目标 PDF 的程序后重试。$($_.Exception.Message)"
    }
    foreach ($item in $files) {
        [IO.File]::Delete($item.Backup)
        [IO.File]::Delete("$($item.Base).pending")
        Write-Host "MathCraft OK | $($item.Target)"
    }
    $lines = @("$heading   基础检查通过")
    foreach ($item in $files) { $lines += "$($item.Record.version)  $($item.Record.fields.mode)  $($item.Record.count) 题" }
    foreach ($msg in $warnings) { $lines += "提示  $msg"; Write-Warning $msg }
    $lines += "导出编号  $runId"
    $lines += '已核验编译记录和文件指纹。PDF 显示与答案外露请另做完整检查。'
    [IO.File]::WriteAllLines($report,[string[]]$lines,$utf8)
    Write-Host "基础检查通过。$report"
} catch {
    if ($Edition -ne 'check') {
        [IO.File]::WriteAllText($report,"$heading   导出失败  $($_.Exception.Message)",$utf8)
    }
    throw
} finally {
    try {
        # One edition may have finished even if the other failed before validation.
        foreach ($task in $tasks) { [IO.File]::Delete("$($task.Base).mca") }
    } finally {
        Pop-Location
        $lock.Dispose()
    }
}
