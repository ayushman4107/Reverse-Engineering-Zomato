"""Offline checks. No device is contacted by these tests."""
from types import SimpleNamespace
from pathlib import Path
import tempfile,zipfile,struct
from android import connect

def run_tests():
    calls=[]
    mapping=''
    result='Status: ok'
    def mock(args,**kw):
        calls.append(args)
        return SimpleNamespace(stdout=mapping if '--list' in args else result)
    def start(role,install=True):connect.launch('adb','phone',role,install,mock)
    for label,(role,port) in connect.ROLES.items():
        calls.clear()
        start(label)
        assert len(calls)==4 and all(a[:3]==['adb','-s','phone'] for a in calls)
        assert calls[1][3:5]==['install','-r']
        assert Path(calls[1][-1]).name=='Tiffin-'+label+'.apk'
        assert calls[2][3:]==['reverse','--no-rebind',f'tcp:{port}',f'tcp:{port}']
        assert calls[3][-1]=='study.tiffin.'+role+'/study.tiffin.Lane'
        apk=Path(calls[1][-1])
        with zipfile.ZipFile(apk) as z:
            assert not z.testzip() and z.read('classes.dex').startswith(b'dex\n')
            table=z.getinfo('resources.arsc')
            assert table.compress_type==0
            assert (table.header_offset+30+sum(struct.unpack_from('<HH',apk.read_bytes(),table.header_offset+26)))%4==0
    mapping='usb tcp:8711 tcp:8711'
    calls.clear()
    start('Customer',False)
    assert len(calls)==2
    mapping='usb tcp:8711 tcp:8765'
    calls.clear()
    try:start('Customer')
    except SystemExit:assert len(calls)==1
    else:raise AssertionError('Port conflict missed')
    mapping=''
    result='Error: Activity not found'
    try:start('Rider',False)
    except SystemExit:pass
    else:raise AssertionError('Activity failure missed')
    print('Three APKs, USB role mappings, existing port, conflicting port and launch errors passed')
if __name__=='__main__':run_tests()
