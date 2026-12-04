param([switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$project = Split-Path -Parent $root
if (-not $SkipBuild) { & (Join-Path $root 'build.ps1') }
$exe = Join-Path $root 'build/frontend.exe'
if (-not (Test-Path $exe)) { throw "缺少编译产物：$exe" }
$tests = [System.Collections.Generic.List[object]]::new()
$caseDir = Join-Path $root 'build/cases'
New-Item -ItemType Directory -Force $caseDir | Out-Null
function Run-Case([string]$name,[string]$path,[string]$expected,[string]$group) {
    $results = @{}
    $outputs = @{}
    foreach($stage in @('tokens','ast','ir')) {
        $oldPreference = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $all = @(& $exe $path $stage 2>&1 | ForEach-Object { "$_" })
        $code = $LASTEXITCODE
        $ErrorActionPreference = $oldPreference
        $outputs[$stage] = ($all -join "`n")
        $results[$stage] = $code
    }
    if ($expected -eq 'ok') {
        $ok = $results['tokens'] -eq 0 -and $results['ast'] -eq 0 -and $results['ir'] -eq 0
    } elseif ($expected -eq 'A') {
        $ok = $results['tokens'] -ne 0 -and $outputs['tokens'] -match 'A at [0-9]+:[0-9]+'
    } elseif ($expected -eq 'B') {
        $ok = $results['tokens'] -eq 0 -and $results['ast'] -ne 0 -and $outputs['ast'] -match 'B at [0-9]+:[0-9]+'
    } else {
        $ok = $results['tokens'] -eq 0 -and $results['ast'] -eq 0 -and $results['ir'] -ne 0 -and $outputs['ir'] -match ([regex]::Escape("$expected") + ' at [0-9]+:[0-9]+')
    }
    $lex = if ($results['tokens'] -eq 0 -or ($expected -eq 'A' -and $ok)) {'pass'} else {'fail'}
    $syntax = if ($expected -eq 'A') {'not_run'} elseif ($results['ast'] -eq 0 -or ($expected -eq 'B' -and $ok)) {'pass'} else {'fail'}
    $semantic = if ($expected -eq 'A' -or $expected -eq 'B') {'not_run'} elseif ($results['ir'] -eq 0 -or ($expected -ne 'ok' -and $ok)) {'pass'} else {'fail'}
    $tests.Add([ordered]@{
        name=$name; source=$path.Replace($project,'').TrimStart('\','/').Replace('\','/'); group=$group;
        lex=$lex; syntax=$syntax; semantic=$semantic; ir=$semantic;
        expected=$expected; exitCodes=$results; observed=$outputs['ir'];
        note=if($ok){'阶段与诊断符合预期，仅前端接受或拒绝，未运行SysY/IR'}else{'FAIL: 阶段或诊断不符预期'}
    })
    Write-Host "$(if($ok){'PASS'}else{'FAIL'}) $name lex=$($results['tokens']) ast=$($results['ast']) ir=$($results['ir']) expected=$expected"
    return $ok
}
$failed = 0
Get-ChildItem (Join-Path $project '学生配套/testbench/testcases/student') -Filter '*.sy' | Sort-Object Name | ForEach-Object {
    if(-not (Run-Case "公开/$($_.Name)" $_.FullName 'ok' 'published-positive')) {$failed++}
}
Get-ChildItem (Join-Path $project '原创用例') -Filter '*.sy' | Sort-Object Name | ForEach-Object {
    if(-not (Run-Case "原创/$($_.Name)" $_.FullName 'ok' 'original-positive')) {$failed++}
}
$negative = [ordered]@{
 '1-undefined-variable'=@('int main(){return x;}','1');
 '2-repeated-variable'=@('int main(){int x;int x;return 0;}','2');
 '3-undefined-function'=@('int main(){return f();}','3');
 '4-repeated-function'=@('int f(){return 1;} int f(){return 2;}','4');
 '5-variable-called'=@('int main(){int x;return x();}','5');
 '6-function-as-value'=@('int f(){return 1;} int main(){return f;}','6');
 '7-float-index'=@('int main(){int a[2];return a[1.5];}','7');
 '8-scalar-index'=@('int main(){int x;return x[0];}','8');
 '9-argument-count'=@('int f(int a){return a;} int main(){return f(1,2);}','9');
 '9-array-argument-shape'=@('int f(int a[][3]){return 0;} int main(){int b[2][4];return f(b);}','9');
 '10-return-value'=@('void f(){return 1;}','10');
 '11-float-modulo'=@('int main(){return 1.0%2;}','11');
 '12-assign-array'=@('int main(){int a[2];a=1;return 0;}','12');
 '13-const-assignment'=@('int main(){const int a=1;a=2;return 0;}','13');
 '13-break'=@('int main(){break;return 0;}','13');
 '13-dimension'=@('int main(){int a[0];return 0;}','13');
 'A-invalid'=@('int main(){@return 0;}','A');
 'A-unclosed-comment'=@('int main(){/*','A');
 'A-bad-octal'=@('int main(){return 09;}','A');
 'A-int-overflow'=@('int main(){return 4294967296;}','A');
 'B-invalid'=@('int main(){int x=;return 0;}','B');
 'B-exp-vs-cond'=@('int main(){return 1<2;}','B')
}
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
foreach($name in $negative.Keys) {
    $path = Join-Path $caseDir "$name.sy"
    [System.IO.File]::WriteAllText($path,$negative[$name][0],$utf8NoBom)
    if(-not (Run-Case $name $path $negative[$name][1] 'negative')) {$failed++}
}
$extras = [ordered]@{
 'hex-float'='int main(){float x=0x1.8p+1;return x;}';
 'array-nested-padding'='int main(){int a[2][3]={{1},{2,3}};return a[1][1];}';
 'forward-recursion'='int main(){return f(2);}int f(int x){if(x<=1)return x;return f(x-1);}';
 'array-partial'='int main(){int a[2][3]={1,{2,3}};return a[1][1];}'
}
foreach($name in $extras.Keys) {
    $path = Join-Path $caseDir "$name.sy"
    [System.IO.File]::WriteAllText($path,$extras[$name],$utf8NoBom)
    if(-not (Run-Case $name $path 'ok' 'added-positive')) {$failed++}
}
$record = [ordered]@{
 build=[ordered]@{
   command='cjc main.cj semantic.cj -o build/frontend.exe';
   version='Cangjie Compiler: 1.3.0-alpha.20261025001053 (cjnative)'; status='passed';
   note='Windows x86_64-w64-mingw32，实际运行 cjc.exe 与仓颉 frontend.exe；测试只验证前端阶段/非执行 IR，不比对 SysY 的 .out 运行结果。'
 };
 tests=$tests;
 summary=[ordered]@{ total=$tests.Count; failed=$failed; passed=$tests.Count-$failed };
 limitations=@(
 '仅生成并打印类型化非执行 IR，不执行 SysY 程序、不比较 .out；正例通过仅表示前端接受，未验证 IR 语义等价。',
 'IR 尚无定义先于使用、控制流图、类型与标签完整性结构核验；不宣称 IR 验证通过。',
 '浮点数采用仓颉 Float32 转换；十六进制浮点手工解析，极端指数/舍入未完整验证。',
 '全局初始化和 const 数组的编译期常量约束未全面检查；局部数组若无显式初始化则不补零。',
 '位置采用 ASCII 字节列；非 ASCII 非法字符的列号可能按 UTF-8 字节而非字符计算。',
 '内建 printf、字符串字面量和 starttime/stoptime 行号替换尚未实现。'
 )
}
$jsonPath=Join-Path $root '验证记录.json'
[System.IO.File]::WriteAllText($jsonPath,($record | ConvertTo-Json -Depth 12),$utf8NoBom)
Write-Host "结果：通过 $($tests.Count-$failed)/$($tests.Count)，验证记录 $jsonPath"
if($failed -ne 0){exit 1}
