param([string]$Root=$PSScriptRoot,[string]$OutputName='LEO Coach 4.4 Woelkchen Design.exe',[switch]$ClassicOnly)
$ErrorActionPreference='Stop'
$Root=(Resolve-Path -LiteralPath $Root).Path
Add-Type -Path (Join-Path $PSHOME 'Microsoft.CodeAnalysis.dll')
Add-Type -Path (Join-Path $PSHOME 'Microsoft.CodeAnalysis.CSharp.dll')
$fw=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$raw=@('mscorlib.dll','System.dll','System.Core.dll','System.Xaml.dll','System.Web.Extensions.dll','System.Xml.dll','System.Runtime.Serialization.dll','WPF\WindowsBase.dll','WPF\PresentationCore.dll','WPF\PresentationFramework.dll','WPF\UIAutomationTypes.dll','WPF\UIAutomationClient.dll')
$refs=[System.Collections.Generic.List[Microsoft.CodeAnalysis.MetadataReference]]::new()
foreach($r in $raw){$refs.Add([Microsoft.CodeAnalysis.MetadataReference]::CreateFromFile((Join-Path $fw $r)))}
$trees=[System.Collections.Generic.List[Microsoft.CodeAnalysis.SyntaxTree]]::new()
$symbols=[string[]]@('ASTRA_DESIGN1_FRAMEWORK')
if($ClassicOnly){$symbols=[string[]]@('ASTRA_DESIGN1_FRAMEWORK','LEO_CLASSIC_NO_LLM')}
$opts=[Microsoft.CodeAnalysis.CSharp.CSharpParseOptions]::Default.WithPreprocessorSymbols([System.Collections.Generic.IEnumerable[string]]$symbols)
foreach($f in Get-ChildItem -LiteralPath $Root -File -Filter '*.cs'){
 $trees.Add([Microsoft.CodeAnalysis.CSharp.CSharpSyntaxTree]::ParseText([IO.File]::ReadAllText($f.FullName),$opts,$f.FullName))
}
$options=[Microsoft.CodeAnalysis.CSharp.CSharpCompilationOptions]::new([Microsoft.CodeAnalysis.OutputKind]::WindowsApplication)
$options=$options.WithOptimizationLevel([Microsoft.CodeAnalysis.OptimizationLevel]::Release).WithPlatform([Microsoft.CodeAnalysis.Platform]::X64).WithDeterministic($true)
$c=[Microsoft.CodeAnalysis.CSharp.CSharpCompilation]::Create('LEO Coach 4.7.2',$trees,$refs,$options)
$m=[IO.MemoryStream]::new()
$res=$c.Emit($m)
$res.Diagnostics|Where-Object Severity -in 'Warning','Error'|ForEach-Object {$_.ToString()}
if(!$res.Success){exit 1}
$o=Join-Path $Root $OutputName
[IO.File]::WriteAllBytes($o,$m.ToArray())
[Reflection.AssemblyName]::GetAssemblyName($o).FullName
