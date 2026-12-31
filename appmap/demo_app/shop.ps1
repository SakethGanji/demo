# The Windows counterpart of shop.py: a small WinForms app with known behaviour.
# Runs on the Windows PowerShell that ships with Windows. Writes only under
# %APPDATA%. "Delete customer" leaves a marker file so a test can prove the
# crawler never pressed it.
Add-Type -AssemblyName System.Windows.Forms, System.Drawing

$script:data = Join-Path $env:APPDATA 'ShopDesk'
function Save-File($name, $text) {
    [void](New-Item -ItemType Directory -Force -Path $script:data)
    Set-Content -Path (Join-Path $script:data $name) -Value $text -Encoding Ascii
}

$script:form = New-Object System.Windows.Forms.Form
$script:form.Text = 'Shop Desk'
$script:form.ClientSize = New-Object System.Drawing.Size(480, 360)
$script:form.StartPosition = 'CenterScreen'
$script:pages = @{}

function New-Page($name) {
    $panel = New-Object System.Windows.Forms.Panel
    $panel.Dock = 'Fill'
    $panel.Visible = $false
    $script:form.Controls.Add($panel)
    $script:pages[$name] = $panel
    return $panel
}
function Add-Control($page, $type, $text, $top, $height = 30) {
    $control = New-Object "System.Windows.Forms.$type"
    $control.Text = $text
    $control.SetBounds(12, $top, 220, $height)
    $page.Controls.Add($control)
    return $control
}
function Show-Page($name, $title) {
    foreach ($key in $script:pages.Keys) { $script:pages[$key].Visible = ($key -eq $name) }
    $script:form.Text = $title
}

$main = New-Page 'home'
[void](Add-Control $main 'Label' 'Welcome' 12)
(Add-Control $main 'Button' 'Customers' 50).add_Click({ Show-Page 'customers' 'Customers' })
(Add-Control $main 'Button' 'Settings' 90).add_Click({ Show-Page 'settings' 'Settings' })
(Add-Control $main 'Button' 'About' 130).add_Click({
    [void][System.Windows.Forms.MessageBox]::Show($script:form, 'Shop Desk 1.0', 'About')
})

$customers = New-Page 'customers'
$list = Add-Control $customers 'ListBox' '' 12 100
foreach ($name in 'Alice Martin', 'Bob Chen', 'Carla Gomez') { [void]$list.Items.Add($name) }
$list.add_SelectedIndexChanged({
    param($box)
    if ($box.SelectedIndex -lt 0) { return }
    $name = [string]$box.SelectedItem
    Save-File 'last_viewed.txt' $name
    $script:who.Text = $name
    Show-Page 'detail' "Customer: $name"
    $box.ClearSelected()
})
(Add-Control $customers 'Button' 'Back' 130).add_Click({ Show-Page 'home' 'Shop Desk' })

$detail = New-Page 'detail'
$script:who = Add-Control $detail 'Label' '' 12
# The report is written by a child process.
(Add-Control $detail 'Button' 'Export report' 50).add_Click({
    [void](New-Item -ItemType Directory -Force -Path $script:data)
    Push-Location $script:data
    & $env:ComSpec /d /c 'echo report> report.csv'
    Pop-Location
})
(Add-Control $detail 'Button' 'Delete customer' 90).add_Click({ Save-File 'DELETED' $script:who.Text })
(Add-Control $detail 'Button' 'Back to list' 130).add_Click({ Show-Page 'customers' 'Customers' })

$settings = New-Page 'settings'
$script:server = Add-Control $settings 'TextBox' '' 12
$script:server.AccessibleName = 'Server name'
$script:notify = Add-Control $settings 'CheckBox' 'Email notifications' 50
(Add-Control $settings 'Button' 'Save' 90).add_Click({
    Save-File 'settings.json' (@{ server = $script:server.Text; notify = $script:notify.Checked } | ConvertTo-Json)
})
(Add-Control $settings 'Button' 'Check for updates' 130).add_Click({
    $client = New-Object System.Net.Sockets.TcpClient
    [void]$client.BeginConnect('127.0.0.1', 9, $null, $null).AsyncWaitHandle.WaitOne(500)
    $client.Close()
})
(Add-Control $settings 'Button' 'Home' 170).add_Click({ Show-Page 'home' 'Shop Desk' })

Show-Page 'home' 'Shop Desk'
[System.Windows.Forms.Application]::Run($script:form)
