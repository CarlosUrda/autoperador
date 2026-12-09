param(
    [Parameter(Mandatory=$true)][ValidatePattern('^DP-003-\{[0-9A-Fa-f-]{36}\}$')][string]$Titulo,
    [Parameter(Mandatory=$true)][ValidateSet('grid-wpf','grid-wpf-ausente','grid-wpf-alterada')][string]$Modo,
    [Parameter(Mandatory=$true)][string]$Ready
)
$ErrorActionPreference = 'Stop'
try {
    if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') { throw 'sta' }
    Add-Type -AssemblyName PresentationFramework
    Add-Type -AssemblyName System.Data
    $u = -join ([char[]]@(0xE1,0x20,0xE9,0x20,0xF1,0x20,0x6F22,0x5B57,0x20,0x3A9,0x20,0xD83D,0xDE00,0x20,0x65,0x301))
    $app = [System.Windows.Application]::new()
    $window = [System.Windows.Window]::new()
    $window.Title = $Titulo
    $window.Width = 420
    $window.Height = 200
    $window.ShowActivated = $false
    if ($Modo -eq 'grid-wpf-ausente') {
        $window.Content = [System.Windows.Controls.TextBlock]::new()
    } else {
        $source = [System.Data.DataTable]::new()
        [void]$source.Columns.Add('Nombre', [string])
        [void]$source.Columns.Add('Valor', [string])
        [void]$source.Rows.Add([object[]]@(('Fila ' + $u), $u))
        $primera = if ($Modo -eq 'grid-wpf-alterada') { 'no-vacia' } else { '' }
        [void]$source.Rows.Add([object[]]@([string]$primera, ('Final ' + $u)))
        $grid = [System.Windows.Controls.DataGrid]::new()
        $grid.ItemsSource = $source.DefaultView
        $grid.CanUserAddRows = $false
        $grid.CanUserDeleteRows = $false
        $grid.CanUserSortColumns = $false
        $grid.CanUserReorderColumns = $false
        $grid.EnableRowVirtualization = $false
        $grid.EnableColumnVirtualization = $false
        $grid.IsReadOnly = $true
        [System.Windows.Automation.AutomationProperties]::SetAutomationId($grid, 'DP003-Matriz')
        $window.Content = $grid
    }
    $window.Show()
    $window.UpdateLayout()
    $handle = [System.Windows.Interop.WindowInteropHelper]::new($window).Handle
    if ($handle -eq [IntPtr]::Zero) { throw 'hwnd' }
    [IO.File]::WriteAllText($Ready + '.tmp', $handle.ToInt64().ToString([Globalization.CultureInfo]::InvariantCulture), [Text.Encoding]::ASCII)
    [IO.File]::Move($Ready + '.tmp', $Ready)
    [void]$app.Run()
    exit 0
} catch {
    # Never publish exception text, paths or control contents.
    try { [IO.File]::WriteAllText($Ready + '.error', 'fixture-wpf-no-disponible', [Text.Encoding]::ASCII) } catch {}
    exit 2
}
