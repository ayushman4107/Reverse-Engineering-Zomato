"""Host-side bootstrap. A restart keeps the Docker volumes and account credentials."""
from pathlib import Path
import json,subprocess,sys,os,time,ipaddress
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'phase75'))
from cluster import build
def run(*args):
    subprocess.run([sys.executable,str(ROOT/'phase75/cluster.py'),*args],check=True)
def network():
    command="""$ErrorActionPreference='Stop'
    $items=@(Get-NetConnectionProfile | Where-Object NetworkCategory -eq 'Private' | ForEach-Object {
      Get-NetIPAddress -AddressFamily IPv4 -InterfaceIndex $_.InterfaceIndex | Select-Object -ExpandProperty IPAddress
    })
    ConvertTo-Json -InputObject $items -Compress"""
    values=json.loads(subprocess.check_output(['powershell.exe','-NoProfile','-Command',command],text=True))
    choices=[s for s in values if any(ipaddress.IPv4Address(s) in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))]
    if not choices:raise SystemExit('No trusted private network detected. Use the USB launcher. Firewall settings were not changed.')
    from phones import choose
    return choose(choices,'Select the trusted private network address')
def main():
    lan=network() if '--lan' in sys.argv else None
    if subprocess.run(['docker','info'],capture_output=True).returncode:
        subprocess.run(['docker','desktop','start','--timeout','120'],check=True)
    build()
    run('up',*(['--lan',lan] if lan else []))
    if lan:
        run('trust')
        print('Use the study certificate only on test devices. See the guide before connecting.')
    print('Open Staff Codes only for initial partner registration. Keep it private.')
if __name__=='__main__':main()
