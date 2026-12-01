param([Parameter(Mandatory=$true)][string]$Database,[Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference='Stop'
$connection=New-Object -ComObject ADODB.Connection
$providers=@('Microsoft.ACE.OLEDB.12.0','Microsoft.ACE.OLEDB.16.0')
if(-not [Environment]::Is64BitProcess -and [IO.Path]::GetExtension($Database) -ieq '.mdb'){$providers+= 'Microsoft.Jet.OLEDB.4.0'}
$selectedProvider=$null
$openErrors=@()
try {
  foreach($provider in $providers){
    if(-not (Test-Path ('Registry::HKEY_CLASSES_ROOT\'+$provider))){continue}
    try {
      $connection.Open('Provider='+$provider+';Data Source='+$Database+';Mode=Read;')
      $selectedProvider=$provider
      break
    } catch {$openErrors+=$_.Exception.Message}
  }
  if(-not $selectedProvider){
    if($openErrors.Count){throw ('PQ_DATABASE_OPEN_FAILED: '+($openErrors -join ' | '))}
    throw 'PQ_PROVIDER_MISSING'
  }
  $schema=$connection.OpenSchema(20)
  $names=@()
  while(!$schema.EOF){if($schema.Fields.Item('TABLE_TYPE').Value -eq 'TABLE'){$names+=$schema.Fields.Item('TABLE_NAME').Value};$schema.MoveNext()}
  $schema.Close()
  $tables=[System.Collections.Generic.List[object]]::new()
  foreach($name in $names){
    $record=$connection.Execute('SELECT * FROM ['+$name.Replace(']',']]')+']')
    $columns=@()
    for($i=0;$i -lt $record.Fields.Count;$i++){$field=$record.Fields.Item($i);$columns+=@{name=$field.Name;type=$field.Type}}
    $rows=[System.Collections.Generic.List[object]]::new()
    while(!$record.EOF){
      $row=[ordered]@{}
      for($i=0;$i -lt $record.Fields.Count;$i++){
        $field=$record.Fields.Item($i);$value=$field.Value
        if($value -is [DBNull]){$value=$null}
        if($value -is [datetime]){$value=$value.ToString('yyyy-MM-ddTHH:mm:ss.fff')}
        if($value -is [byte[]]){$value=@{base64=[Convert]::ToBase64String($value);bytes=$value.Length}}
        $row[$field.Name]=$value
      }
      $rows.Add($row);$record.MoveNext()
    }
    $tables.Add(@{table=$name;columns=$columns;count=$rows.Count;rows=$rows.ToArray()});$record.Close()
  }
  $tables.ToArray()|ConvertTo-Json -Depth 15|Set-Content -LiteralPath $Output -Encoding utf8
  Write-Output ('PQ_PROVIDER='+$selectedProvider+';BITS='+([IntPtr]::Size*8)+';TABLES='+$tables.Count)
} finally {
  if($connection.State -ne 0){$connection.Close()}
}
