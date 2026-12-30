# Saves the CA certificates behind your API's host as api_ca.pem.
#   powershell -ExecutionPolicy Bypass -File .\get_api_ca.ps1 api.example.com
param([Parameter(Mandatory=$true)][string]$hostName)
$script:pems = @()
$callback = [System.Net.Security.RemoteCertificateValidationCallback]{
    param($sender, $cert, $chain, $errors)
    if ($errors -ne [System.Net.Security.SslPolicyErrors]::None) { return $false }
    $i = 0
    foreach ($el in $chain.ChainElements) {
        $c = $el.Certificate
        Write-Host ("[{0}] {1}  expires {2:yyyy-MM-dd}" -f $i, $c.Subject, $c.NotAfter)
        if ($i -gt 0) {   # element 0 is the site's own certificate
            $b64 = [Convert]::ToBase64String($c.RawData, [Base64FormattingOptions]::InsertLineBreaks) -replace "`r", ""
            $script:pems += "-----BEGIN CERTIFICATE-----`n$b64`n-----END CERTIFICATE-----`n"
        }
        $i++
    }
    return $true
}
$tcp = New-Object System.Net.Sockets.TcpClient($hostName, 443)
try {
    $ssl = New-Object System.Net.Security.SslStream($tcp.GetStream(), $false, $callback)
    $ssl.AuthenticateAsClient($hostName)
} finally { $tcp.Close() }
$out = Join-Path (Get-Location) "api_ca.pem"
[System.IO.File]::WriteAllText($out, ($script:pems -join ""), [System.Text.Encoding]::ASCII)
Write-Host "Saved $($script:pems.Count) CA certificate(s) to $out"
