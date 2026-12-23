# Last step of the Windows test VM's installation (tasks/vm.py), run once by the admin account.
# Makes the standard account sign in by itself from the next start, then shuts the VM down, which is
# the signal that the image is ready for its clean checkpoint. Runs under Windows PowerShell 5.1.
$ErrorActionPreference = 'Stop'

# Tests have to run in a real desktop session of the standard account: Windows refuses that
# account's junctions, and so everything Scoop installed, in a remote one.
$winlogon = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
Set-ItemProperty $winlogon AutoAdminLogon '1'
Set-ItemProperty $winlogon DefaultUserName 'tester'
Set-ItemProperty $winlogon DefaultDomainName $env:COMPUTERNAME
Set-ItemProperty $winlogon DefaultPassword 'pulse-test'
Remove-ItemProperty $winlogon AutoLogonCount -ErrorAction SilentlyContinue

# A test VM must not restart for updates, or fall asleep, in the middle of a run.
$updates = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU'
New-Item $updates -Force | Out-Null
Set-ItemProperty $updates NoAutoUpdate 1 -Type DWord
powercfg.exe /change standby-timeout-ac 0
powercfg.exe /change monitor-timeout-ac 0

shutdown.exe /s /t 5
