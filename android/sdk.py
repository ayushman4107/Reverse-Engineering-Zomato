"""Build fresh, test-signed APKs using JDK 17 and Android SDK 35."""
import hashlib,json,os,shutil,secrets,tempfile
from pathlib import Path
from android.build import HERE,ROOT,roles,package,run

def main():
    home=os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT')
    if not home:raise SystemExit('Set ANDROID_HOME to your Android SDK directory')
    sdk=Path(home).resolve()
    platform=sdk/'platforms/android-35/android.jar'
    tools=sdk/'build-tools/35.0.0'
    def tool(name):
        suffix=('.bat' if name in ('d8','apksigner') else '.exe') if os.name=='nt' else ''
        return tools/(name+suffix)
    if not platform.is_file() or not tool('d8').is_file():
        raise SystemExit('Install platforms;android-35 and build-tools;35.0.0')
    out=ROOT/'android/apks'
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        classes=work/'classes'
        classes.mkdir()
        run('javac','-proc:none','--release','8','-classpath',platform,'-d',classes,HERE/'Lane.java')
        run('jar','cf',work/'app.jar','-C',classes,'.')
        run(tool('d8'),'--min-api','26','--lib',platform,'--output',work,work/'app.jar')
        package(work,platform,tool('aapt2'))
        pwd=work/'password'
        pwd.write_text(secrets.token_hex(24))
        key=work/'key.p12'
        run('keytool','-genkeypair','-alias','demo','-keyalg','RSA','-keysize','2048',
            '-dname','CN=Tiffin Lane local study','-validity','3650','-keystore',key,
            '-storetype','PKCS12','-storepass:file',pwd)
        manifest={}
        for role,(name,_,_) in roles.items():
            file='Tiffin-'+name+'.apk'
            apk=work/file
            run(tool('zipalign'),'-f','4',work/(role+'.zip'),work/'aligned.apk')
            run(tool('apksigner'),'sign','--ks',key,'--ks-pass','file:'+str(pwd),
                '--out',apk,work/'aligned.apk')
            run(tool('apksigner'),'verify','--verbose',apk)
            manifest[file]=hashlib.sha256(apk.read_bytes()).hexdigest()
        out.mkdir(exist_ok=True)
        for file in manifest:shutil.copyfile(work/file,out/file)
        (out/'hashes.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
